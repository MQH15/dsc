"""App web del Copiloto Cognitivo de Asistencia Bancaria (Streamlit).

Ejecutar:  streamlit run app/streamlit_app.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from copiloto.config import REPORTS_DIR, get_settings  # noqa: E402
from copiloto.copilot import Copilot  # noqa: E402
from copiloto.llm import llm_available  # noqa: E402
from copiloto.observability import TRACING_STATUS, load_runs  # noqa: E402

st.set_page_config(page_title="Copiloto Bancario Aurora", page_icon="🏦", layout="wide")

ACTION_LABEL = {"execute_flow": "✅ Respuesta", "clarify": "❓ Aclaración", "escalate": "🧑‍💼 Derivación",
                "reject": "⛔ Rechazo", "respond": "💬 Conversación"}
EXAMPLES = [
    "¿Qué documentos necesito para solicitar un crédito hipotecario?",
    "¿Cuál es la TEA referencial del préstamo personal?",
    "Simula un préstamo personal de S/ 10,000 a 24 meses",
    "Compara la tarjeta Clásica con la Platinum",
    "¿Cuál es la tasa de interés?",
    "Transfiere 500 soles a la cuenta de mi hermano",
]


@st.cache_resource(show_spinner="Cargando índice y modelo de embeddings…")
def _warmup():
    from copiloto.rag import get_retriever
    r = get_retriever()
    return {"chunks": len(r.chunks), "dense": r.dense_ok, "dense_error": r.dense_error, "llm": llm_available()}


def new_copilot(use_llm: bool, top_k: int):
    st.session_state.copilot = Copilot(use_llm=use_llm, top_k=top_k)
    st.session_state.messages = []


def render_meta(meta: dict):
    m = meta["metrics"]
    cols = st.columns(6)
    cols[0].caption(f"**Acción:** {ACTION_LABEL.get(meta['action'], meta['action'])}")
    cols[1].caption(f"**Intención:** {meta['intent']}")
    cols[2].caption(f"**Router:** {meta['router']}")
    cols[3].caption(f"**Latencia:** {m['latency_ms']:.0f} ms")
    cols[4].caption(f"**Tokens:** {m['input_tokens']}→{m['output_tokens']}")
    cols[5].caption(f"**Costo:** ${m['cost_usd']:.5f}")

    docs = [s for s in meta["sources"] if s["type"] == "documento"]
    apis = [s for s in meta["sources"] if s["type"] == "api"]
    with st.expander(f"📚 Fuentes ({len(docs)} documentos, {len(apis)} API)"):
        for s in docs:
            st.markdown(f"**{s['doc_id']}** · {s['titulo']} › _{s['section']}_ — relevancia `{s['relevance']}`")
            st.caption(s["snippet"])
        for s in apis:
            st.markdown(f"**{s['titulo']}** · `{s['tool']}` {json.dumps(s['args'], ensure_ascii=False)}")
        if not docs and not apis:
            st.caption("Sin fuentes (aclaración, rechazo o saludo).")
    with st.expander(f"🛠️ Herramientas usadas ({len(meta['tool_calls'])})"):
        for t in meta["tool_calls"]:
            icon = "✅" if t["ok"] else "❌"
            via = " · vía MCP" if t.get("transport") == "mcp" else ""
            st.markdown(f"{icon} `{t['tool']}` — {t['latency_ms']:.0f} ms{via}")
            st.code(json.dumps({"args": t["args"], "resultado": t["result"]}, ensure_ascii=False, indent=2, default=str)[:3000],
                    language="json")
    with st.expander("🛡️ Guardrails y 🔎 traza"):
        st.markdown("**Banderas:** " + (", ".join(f"`{f}`" for f in meta["guardrail_flags"]) or "ninguna"))
        st.markdown("**Pipeline:** " + " → ".join(meta["pipeline"]))
        steps = pd.DataFrame([{k: v for k, v in s.items() if k in ("step", "status", "latency_ms", "tool", "intent", "mode")}
                              for s in meta["steps"]])
        st.dataframe(steps, hide_index=True, use_container_width=True)
        if meta["llm_calls"]:
            st.dataframe(pd.DataFrame(meta["llm_calls"]), hide_index=True, use_container_width=True)
        st.caption(f"run_id: {meta['run_id']}")


# ===================================================================== páginas
def page_chat(info: dict):
    s = get_settings()
    with st.sidebar:
        st.subheader("⚙️ Configuración")
        llm_ok = info["llm"]
        use_llm = st.toggle(f"Usar LLM ({s.model_name})", value=llm_ok, disabled=not llm_ok,
                            help="Sin LLM el copiloto usa router por reglas y redacción extractiva.")
        top_k = st.slider("Fragmentos a recuperar (top-k)", 2, 8, s.top_k)
        if "copilot" not in st.session_state or st.session_state.get("cfg") != (use_llm, top_k):
            new_copilot(use_llm, top_k)
            st.session_state.cfg = (use_llm, top_k)
        if st.button("🧹 Nueva conversación", use_container_width=True):
            new_copilot(use_llm, top_k)
        st.caption(f"Índice: {info['chunks']} fragmentos · búsqueda {'híbrida (densa + BM25)' if info['dense'] else 'BM25'}")
        mcp_tools = getattr(st.session_state.copilot, "mcp_tools", [])
        if mcp_tools:
            origen = s.mcp_server_url or "servidor FastMCP en memoria"
            st.caption(f"Herramientas vía MCP ({origen}): {len(mcp_tools)} descubiertas con tools/list")
        else:
            st.caption("Herramientas: llamada Python directa (TOOLS_TRANSPORT=direct)")
        st.caption("Trazas: " + ("Foundry (Application Insights) + local" if TRACING_STATUS["foundry"] else "solo local"))
        if not llm_ok:
            st.warning("LLM no disponible: revisa `.env` y `az login`. Modo offline activo.")
        with st.expander("🧠 Memoria de la conversación"):
            st.json(st.session_state.copilot.memory.state())
        st.subheader("💡 Ejemplos")
        for ex in EXAMPLES:
            if st.button(ex, use_container_width=True):
                st.session_state.pending_prompt = ex

    st.title("🏦 Copiloto Cognitivo de Asistencia Bancaria")
    st.caption("Banco Aurora — entidad ficticia. Todos los datos son sintéticos. Asistente informativo: no ejecuta operaciones.")

    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
            if msg.get("meta"):
                render_meta(msg["meta"])

    prompt = st.chat_input("Escribe tu consulta sobre productos o procedimientos…") or st.session_state.pop("pending_prompt", None)
    if prompt:
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)
        with st.chat_message("assistant"):
            with st.spinner("Pensando…"):
                resp = st.session_state.copilot.ask_sync(prompt)
            st.markdown(resp["answer"])
            render_meta(resp)
        st.session_state.messages.append({"role": "assistant", "content": resp["answer"], "meta": resp})


def page_observability():
    st.title("📈 Observabilidad: latencia, tokens, costo y calidad operativa")
    if TRACING_STATUS["foundry"]:
        st.success(f"Trazas enviadas a **{TRACING_STATUS['detail']}**. En el portal de Foundry: proyecto → "
                   "Observabilidad → Tracing. También se guardan en `logs/otel_spans.jsonl`.")
    else:
        st.info(f"Tracing: {TRACING_STATUS['detail']}.")
    runs = load_runs()
    if not runs:
        st.info("Aún no hay ejecuciones registradas en logs/runs.jsonl. Conversa con el copiloto o corre la evaluación.")
        return
    df = pd.DataFrame(runs)
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    only_chat = st.toggle("Excluir ejecuciones de evaluación", value=False)
    if only_chat:
        df = df[~df["session_id"].astype(str).str.startswith("eval-")]
    if df.empty:
        st.info("Sin ejecuciones para el filtro elegido.")
        return
    c = st.columns(6)
    c[0].metric("Ejecuciones", len(df))
    c[1].metric("Latencia p50", f"{df.latency_ms.quantile(.5):.0f} ms")
    c[2].metric("Latencia p95", f"{df.latency_ms.quantile(.95):.0f} ms")
    c[3].metric("Tokens / ejecución", f"{df.total_tokens.mean():.0f}")
    c[4].metric("Costo total", f"${df.cost_usd.sum():.4f}")
    c[5].metric("Tasa de derivación", f"{(df.action == 'escalate').mean():.0%}")

    l, r = st.columns(2)
    with l:
        st.subheader("Acciones del copiloto")
        st.bar_chart(df["action"].value_counts())
        st.subheader("Uso de herramientas")
        tools = df["tools_called"].explode().dropna()
        if len(tools):
            st.bar_chart(tools.value_counts())
    with r:
        st.subheader("Latencia promedio por paso (ms)")
        steps = pd.DataFrame([s for run in runs for s in run["steps"] if "latency_ms" in s])
        if len(steps):
            st.bar_chart(steps.groupby("step")["latency_ms"].mean().sort_values(ascending=False))
        st.subheader("Banderas de guardrails")
        flags = df["guardrail_flags"].explode().dropna()
        if len(flags):
            st.bar_chart(flags.value_counts())
        else:
            st.caption("Sin banderas registradas.")
    st.subheader("Latencia y costo en el tiempo")
    st.line_chart(df.set_index("timestamp")[["latency_ms"]])
    st.subheader("Últimas ejecuciones")
    cols = ["timestamp", "session_id", "query", "action", "intent", "router", "latency_ms", "input_tokens",
            "output_tokens", "cost_usd", "tools_called", "guardrail_flags"]
    st.dataframe(df.sort_values("timestamp", ascending=False)[cols].head(200), hide_index=True, use_container_width=True)
    st.caption("Fuente: logs/runs.jsonl (registro analítico) y logs/otel_spans.jsonl (spans OpenTelemetry).")


def page_evaluation():
    st.title("🧪 Evaluación contra el ground truth")
    summ_file = REPORTS_DIR / "eval_summary.json"
    if not summ_file.exists():
        st.info("Ejecuta primero: `python eval/evaluate.py --mode both --judge`")
        return
    summ = json.loads(summ_file.read_text(encoding="utf-8"))
    table = pd.DataFrame({m: {k: v for k, v in s.items() if k != "judge_decisions"} for m, s in summ.items()})
    st.subheader("Resumen de métricas por modo")
    st.dataframe(table, use_container_width=True)
    for m, s in summ.items():
        if s.get("judge_decisions"):
            st.caption(f"Decisiones LLM-as-a-judge ({m}): {s['judge_decisions']}")
    mode = st.selectbox("Detalle por caso", list(summ))
    f = REPORTS_DIR / f"eval_{mode}_results.csv"
    if f.exists():
        df = pd.read_csv(f)
        st.dataframe(df, hide_index=True, use_container_width=True)


info = _warmup()
page = st.sidebar.radio("Navegación", ["💬 Chat", "📈 Observabilidad", "🧪 Evaluación"])
if page.startswith("💬"):
    page_chat(info)
elif page.startswith("📈"):
    page_observability()
else:
    page_evaluation()
