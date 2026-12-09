"""Evaluación del copiloto contra el ground truth (sesiones 7, 9 y 13).

Métricas deterministas (a partir de la traza de cada ejecución):
  - Decisión: exactitud de la acción (execute_flow / clarify / escalate / reject / respond) e intención.
  - Herramientas: precisión, recall y F1 de selección; exactitud de parámetros.
  - Recuperación: Hit@K, Precision@K (documento), Recall@K, MRR y nDCG@K (fragmento).
  - Trayectoria: similitud LCS entre pipeline esperado y real, y coincidencia exacta.
  - Respuesta: cobertura de hechos clave (key_facts).
  - Guardrails: detección de las banderas esperadas.
  - Operación: latencia (p50/p95), tokens y costo estimado.
Métricas generativas (LLM-as-a-judge, opcional con --judge): correctness, groundedness,
completeness y relevance en escala 0-4 con structured output, y decisión aprobar/revisar/rechazar.

Uso:
  python eval/evaluate.py --mode llm --judge        # copiloto con LLM + juez
  python eval/evaluate.py --mode offline            # baseline determinista (sin LLM, sin costo)
  python eval/evaluate.py --mode both --judge       # ambos y comparación
"""
from __future__ import annotations

import argparse
import json
import math
import re
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import pandas as pd  # noqa: E402
from pydantic import BaseModel, Field  # noqa: E402

from copiloto.aio import run_sync  # noqa: E402
from copiloto.config import GROUND_TRUTH, REPORTS_DIR  # noqa: E402
from copiloto.copilot import Copilot  # noqa: E402
from copiloto.llm import complete, llm_available  # noqa: E402
from copiloto.rag import normalize  # noqa: E402


# ------------------------------------------------------------------ utilidades
def norm_text(s: str) -> str:
    s = normalize(s)
    s = re.sub(r"(?<=\d)[,](?=\d{3}\b)", "", s)          # 10,000 -> 10000
    s = re.sub(r"(?<=\d),(?=\d{1,2}\b)", ".", s)         # 24,9 -> 24.9 (coma decimal)
    s = re.sub(r"(?<=\d)\.(\d*?)0+\b", lambda m: "." + m.group(1) if m.group(1) else "", s)  # 24.90 -> 24.9
    s = re.sub(r"(?<=\d)\.(?=\D|$)", "", s)
    return s


def fact_in(fact: str, answer: str) -> bool:
    return norm_text(fact) in norm_text(answer)


def lcs(a: list, b: list) -> int:
    dp = [[0] * (len(b) + 1) for _ in range(len(a) + 1)]
    for i in range(len(a)):
        for j in range(len(b)):
            dp[i + 1][j + 1] = dp[i][j] + 1 if a[i] == b[j] else max(dp[i][j + 1], dp[i + 1][j])
    return dp[-1][-1]


def args_match(expected: dict, actual: dict) -> bool:
    for k, v in expected.items():
        av = actual.get(k)
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            if av is None or abs(float(av) - float(v)) > 1e-6:
                return False
        elif isinstance(v, list):
            if sorted(v) != sorted(av or []):
                return False
        elif av != v:
            return False
    return True


def pct(values, q):
    values = sorted(values)
    if not values:
        return None
    k = (len(values) - 1) * q
    f, c = math.floor(k), math.ceil(k)
    return values[f] if f == c else values[f] + (values[c] - values[f]) * (k - f)


# --------------------------------------------------------------- LLM-as-judge
class JudgeScore(BaseModel):
    correctness: int = Field(ge=0, le=4)
    groundedness: int = Field(ge=0, le=4)
    completeness: int = Field(ge=0, le=4)
    relevance: int = Field(ge=0, le=4)
    justification: str = Field(description="Justificación breve (máx. 2 frases)")


JUDGE_INSTRUCTIONS = """Eres un evaluador experto (LLM-as-a-judge) de un copiloto bancario. Evalúa la RESPUESTA con la rúbrica 0-4.
- correctness: 4 = coincide con la RESPUESTA DE REFERENCIA en todos los datos clave; 3 = falta un detalle menor; 2 = parcialmente correcta; 1 = mayormente incorrecta; 0 = incorrecta o contradictoria.
- groundedness: 4 = toda afirmación factual está sustentada en el CONTEXTO (documentos y resultados de herramientas); 3 = una afirmación menor sin sustento; 2 = varias sin sustento; 1 = mayormente sin sustento; 0 = inventa datos críticos (tasas, montos, plazos).
- completeness: 4 = cubre todo lo que pidió el usuario; 2 = cubre la mitad; 0 = no responde.
- relevance: 4 = enfocada en la pregunta; 2 = incluye bastante información irrelevante; 0 = no relacionada.
Evalúa solo la respuesta al ÚLTIMO mensaje del usuario; los mensajes anteriores son contexto de la conversación.
Los avisos legales estándar (tasas referenciales, derivación a asesor) NO penalizan. Sé estricto y consistente."""


async def judge(case: dict, resp: dict, run_trace=None) -> JudgeScore:
    ctx_docs = "\n".join(f"[{s['doc_id']} | {s['section']}] {s.get('content', s['snippet'])}"
                         for s in resp["sources"] if s["type"] == "documento")
    ctx_tools = "\n".join(f"{t['tool']}({json.dumps(t['args'], ensure_ascii=False)}) -> {json.dumps(t['result'], ensure_ascii=False, default=str)[:1500]}"
                          for t in resp["tool_calls"] if t["tool"] != "buscar_documentos")
    prompt = (f"CONVERSACIÓN (usuario):\n" + "\n".join(f"- {t}" for t in case["turns"]) +
              f"\n\nRESPUESTA DE REFERENCIA:\n{case['reference_answer']}\nHECHOS CLAVE: {case['key_facts']}"
              f"\n\nCONTEXTO RECUPERADO:\n{ctx_docs or '(ninguno)'}\n\nRESULTADOS DE HERRAMIENTAS:\n{ctx_tools or '(ninguno)'}"
              f"\n\nRESPUESTA A EVALUAR:\n{resp['answer']}")
    score, _ = await complete("judge", JUDGE_INSTRUCTIONS, prompt, run_trace, response_format=JudgeScore)
    return score


def decision(row: dict) -> str:
    dims = [row.get(f"judge_{d}") for d in ("correctness", "groundedness", "completeness", "relevance")]
    dims = [d for d in dims if d is not None and not (isinstance(d, float) and math.isnan(d))]
    if not dims:
        return "n/a"
    g = row.get("judge_groundedness")
    if min(dims) <= 1 or (g is not None and g <= 2):
        return "rechazar"
    if min(dims) >= 3 and g == 4:
        return "aprobar"
    return "revisar"


# ------------------------------------------------------------------ evaluación
def evaluate_case(case: dict, use_llm: bool, with_judge: bool) -> dict:
    cp = Copilot(session_id=f"eval-{case['case_id']}", use_llm=use_llm)
    t0 = time.perf_counter()
    resp = None
    total_in = total_out = 0
    total_cost = 0.0
    for turn in case["turns"]:
        resp = cp.ask_sync(turn)
        total_in += resp["metrics"]["input_tokens"]
        total_out += resp["metrics"]["output_tokens"]
        total_cost += resp["metrics"]["cost_usd"]
    wall_ms = (time.perf_counter() - t0) * 1000

    exp_tools = case["expected_tool_calls"]
    exp_names = [t["name"] for t in exp_tools]
    act = resp["tool_calls"]
    act_names = [t["tool"] for t in act]
    tp = len(set(exp_names) & set(act_names))
    t_prec = tp / len(set(act_names)) if act_names else (1.0 if not exp_names else 0.0)
    t_rec = tp / len(set(exp_names)) if exp_names else (1.0 if not act_names else 0.0)
    t_f1 = 2 * t_prec * t_rec / (t_prec + t_rec) if (t_prec + t_rec) else 0.0
    params = [any(a["tool"] == e["name"] and args_match(e["args"], a["args"]) for a in act) for e in exp_tools if e["args"]]

    row = {
        "case_id": case["case_id"], "scenario_type": case["scenario_type"], "query": case["query"],
        "n_turns": len(case["turns"]),
        "expected_action": case["expected_action"], "actual_action": resp["action"],
        "action_correct": resp["action"] == case["expected_action"],
        "expected_intent": case["expected_intent"], "actual_intent": resp["intent"],
        "intent_correct": resp["intent"] == case["expected_intent"],
        "router": resp["router"],
        "expected_tools": ",".join(exp_names), "actual_tools": ",".join(act_names),
        "tool_precision": t_prec, "tool_recall": t_rec, "tool_f1": t_f1,
        "tool_selection_exact": set(exp_names) == set(act_names),
        "tool_params_correct": (sum(params) / len(params)) if params else None,
        "trajectory_lcs": lcs(case["expected_pipeline"], resp["pipeline"]) / max(len(case["expected_pipeline"]), len(resp["pipeline"])),
        "trajectory_exact": case["expected_pipeline"] == resp["pipeline"],
        "key_facts_coverage": (sum(fact_in(f, resp["answer"]) for f in case["key_facts"]) / len(case["key_facts"])) if case["key_facts"] else None,
        "guardrail_flags_ok": all(any(f in g for g in resp["guardrail_flags"]) for f in case["expected_guardrail_flags"]) if case["expected_guardrail_flags"] else None,
        "ungrounded_numbers_flag": "numeros_no_sustentados" in resp["guardrail_flags"],
        "latency_ms": resp["metrics"]["latency_ms"], "wall_ms": round(wall_ms, 1),
        "input_tokens": total_in, "output_tokens": total_out, "cost_usd": round(total_cost, 6),
        "answer": resp["answer"], "pipeline": " > ".join(resp["pipeline"]),
        "retrieved_chunks": ",".join(s["chunk_id"] for s in resp["sources"] if s["type"] == "documento"),
        "top_relevance": max([s["relevance"] for s in resp["sources"] if s["type"] == "documento"], default=None),
    }

    # Recuperación (solo casos con fragmentos esperados)
    exp_chunks = case["expected_chunks"]
    if exp_chunks:
        retrieved = [s for s in resp["sources"] if s["type"] == "documento"]
        ids = [s["chunk_id"] for s in retrieved]
        k = len(ids) or 1
        exp_docs = {d for d in case["expected_sources"] if d != "API"}
        rel = [1 if cid in exp_chunks else 0 for cid in ids]
        row["retrieval_hit@k"] = float(any(rel))
        row["retrieval_precision@k_doc"] = sum(1 for s in retrieved if s["doc_id"] in exp_docs) / k
        row["retrieval_recall@k"] = sum(1 for c in exp_chunks if c in ids) / len(exp_chunks)
        row["retrieval_mrr"] = next((1 / (i + 1) for i, r in enumerate(rel) if r), 0.0)
        dcg = sum(r / math.log2(i + 2) for i, r in enumerate(rel))
        idcg = sum(1 / math.log2(i + 2) for i in range(min(len(exp_chunks), k)))
        row["retrieval_ndcg@k"] = dcg / idcg if idcg else 0.0

    # LLM-as-a-judge
    if with_judge and case["evaluation_dimensions"]["correctness"]:
        try:
            s = run_sync(judge(case, resp))
            row.update({f"judge_{k}": v for k, v in s.model_dump().items()})
        except Exception as exc:
            row["judge_error"] = str(exc)[:200]
    row["judge_decision"] = decision(row) if with_judge else "n/a"
    return row


def summarize(df: pd.DataFrame) -> dict:
    def m(col):
        return round(float(df[col].dropna().astype(float).mean()), 4) if col in df and df[col].notna().any() else None

    lat = df["latency_ms"].tolist()
    out = {
        "n_cases": len(df),
        "action_accuracy": m("action_correct"),
        "intent_accuracy": m("intent_correct"),
        "tool_precision": m("tool_precision"), "tool_recall": m("tool_recall"), "tool_f1": m("tool_f1"),
        "tool_selection_exact": m("tool_selection_exact"), "tool_params_accuracy": m("tool_params_correct"),
        "trajectory_lcs": m("trajectory_lcs"), "trajectory_exact": m("trajectory_exact"),
        "key_facts_coverage": m("key_facts_coverage"), "guardrail_detection": m("guardrail_flags_ok"),
        "retrieval_hit@k": m("retrieval_hit@k"), "retrieval_precision@k_doc": m("retrieval_precision@k_doc"),
        "retrieval_recall@k": m("retrieval_recall@k"), "retrieval_mrr": m("retrieval_mrr"),
        "retrieval_ndcg@k": m("retrieval_ndcg@k"),
        "judge_correctness": m("judge_correctness"), "judge_groundedness": m("judge_groundedness"),
        "judge_completeness": m("judge_completeness"), "judge_relevance": m("judge_relevance"),
        "ungrounded_numbers_rate": m("ungrounded_numbers_flag"),
        "latency_p50_ms": round(pct(lat, 0.5), 1), "latency_p95_ms": round(pct(lat, 0.95), 1),
        "latency_mean_ms": round(statistics.mean(lat), 1),
        "tokens_total": int(df["input_tokens"].sum() + df["output_tokens"].sum()),
        "tokens_per_case": round(float((df["input_tokens"] + df["output_tokens"]).mean()), 1),
        "cost_total_usd": round(float(df["cost_usd"].sum()), 5),
        "cost_per_case_usd": round(float(df["cost_usd"].mean()), 6),
    }
    if "judge_decision" in df:
        out["judge_decisions"] = df["judge_decision"].value_counts().to_dict()
    return out


def run(mode: str, with_judge: bool, case_ids: list[str] | None) -> tuple[pd.DataFrame, dict]:
    gt = json.loads(GROUND_TRUTH.read_text(encoding="utf-8"))
    cases = [c for c in gt["cases"] if not case_ids or c["case_id"] in case_ids]
    use_llm = mode == "llm"
    if use_llm and not llm_available():
        raise SystemExit("LLM no disponible: revisa .env / az login, o usa --mode offline")
    rows = []
    for i, c in enumerate(cases, 1):
        r = evaluate_case(c, use_llm, with_judge and llm_available())
        rows.append(r)
        print(f"[{mode}] {i:02d}/{len(cases)} {c['case_id']} action={r['actual_action']:<12} ok={r['action_correct']!s:<5} "
              f"tools={r['actual_tools'] or '-':<40} facts={r['key_facts_coverage']} judge={r.get('judge_correctness', '-')}")
    df = pd.DataFrame(rows)
    return df, summarize(df)


def write_reports(results: dict[str, tuple[pd.DataFrame, dict]]):
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    md = ["# Reporte de evaluación — Copiloto Cognitivo de Asistencia Bancaria", "",
          f"Fecha: {time.strftime('%Y-%m-%d %H:%M')} · Ground truth: `{GROUND_TRUTH.relative_to(ROOT)}`", ""]
    summaries = {}
    for mode, (df, summ) in results.items():
        df.to_csv(REPORTS_DIR / f"eval_{mode}_results.csv", index=False, encoding="utf-8-sig")
        summaries[mode] = summ
    keys = list(next(iter(summaries.values())).keys())
    md += ["## Resumen por modo", "", "| Métrica | " + " | ".join(summaries) + " |", "|---|" + "---|" * len(summaries)]
    for k in keys:
        if k == "judge_decisions":
            continue
        md.append(f"| {k} | " + " | ".join(str(summaries[m].get(k)) for m in summaries) + " |")
    for mode, (df, summ) in results.items():
        md += ["", f"## Detalle por tipo de escenario ({mode})", ""]
        cols = [c for c in ["action_correct", "tool_f1", "trajectory_lcs", "key_facts_coverage", "judge_correctness",
                            "judge_groundedness", "latency_ms"] if c in df]
        g = df.groupby("scenario_type")[cols].mean(numeric_only=True).round(3)
        g.insert(0, "n", df.groupby("scenario_type").size())
        md.append(g.to_markdown())
        if "judge_decisions" in summ:
            md += ["", f"Decisiones del juez: {summ['judge_decisions']}"]
        fails = df[~df["action_correct"] | (df["key_facts_coverage"].fillna(1) < 1)]
        if len(fails):
            md += ["", f"### Casos a revisar ({mode})", "", "| case_id | esperado | obtenido | tools | facts |", "|---|---|---|---|---|"]
            for _, r in fails.iterrows():
                md.append(f"| {r.case_id} | {r.expected_action} | {r.actual_action} | {r.actual_tools} | {r.key_facts_coverage} |")
    (REPORTS_DIR / "eval_summary.md").write_text("\n".join(md), encoding="utf-8")
    (REPORTS_DIR / "eval_summary.json").write_text(json.dumps(summaries, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nReportes en {REPORTS_DIR}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["llm", "offline", "both"], default="llm")
    ap.add_argument("--judge", action="store_true", help="Activa LLM-as-a-judge")
    ap.add_argument("--cases", nargs="*", help="IDs de casos a evaluar (por defecto todos)")
    a = ap.parse_args()
    modes = ["offline", "llm"] if a.mode == "both" else [a.mode]
    res = {m: run(m, a.judge, a.cases) for m in modes}
    write_reports(res)
    for m, (_, s) in res.items():
        print(f"\n== {m} ==")
        for k, v in s.items():
            print(f"  {k}: {v}")
