"""Orquestador del Copiloto Cognitivo de Asistencia Bancaria.

Pipeline estandarizado (mismo catálogo de pasos que el golden dataset, sesión 9):
receive_query → input_guardrails → resolve_intent → select_response_mode →
[retrieve_knowledge] → [call_tool] → [validate_tool_result] → compose_response →
output_guardrails → update_memory
"""
from __future__ import annotations

import json
import uuid
from typing import Any, Optional

from . import guardrails as G
from .aio import run_sync
from .config import get_settings
from .llm import complete, llm_available
from .memory import ConversationMemory, PendingClarification
from .observability import RunTrace
from .rag import get_retriever
from .router import Plan, plan as make_plan
from .tools import ToolResult, list_mcp_tools, run_tool, tools_transport

NO_INFO_MARK = "[SIN_INFORMACION]"

RESPONDER_INSTRUCTIONS = """Eres el Copiloto Cognitivo de Asistencia Bancaria del Banco Aurora (entidad ficticia, datos sintéticos).
Ayudas a asesores y clientes con información de productos y procedimientos.
REGLAS:
1. Responde SOLO con la información de DOCUMENTOS y DATOS DE HERRAMIENTAS. No inventes requisitos, tasas, montos ni plazos.
2. Cita las fuentes entre corchetes al final de cada idea: [doc_id] para documentos o [API productos] para datos de la API.
3. Si la información no alcanza para responder, empieza tu respuesta exactamente con [SIN_INFORMACION]. Después, con tono cálido y empático:
   reconoce lo que la persona necesita, di en primera persona qué parte no puedes confirmar ("no tengo información sobre..."),
   sin frases técnicas como "los documentos no indican" o "las fuentes no mencionan", y comparte lo que sí sabes que le sirva.
   No menciones tickets ni asesores: el sistema los agrega al final.
4. Si una herramienta devolvió un error de validación (p. ej. monto fuera de rango), explícalo y menciona los límites.
5. Nunca prometas aprobaciones de crédito ni des asesoría de inversión personalizada.
6. Escribe en español, claro y conciso (máximo ~180 palabras), con viñetas cuando ayuden. Usa "S/" para soles y punto decimal (24.90%).
7. No calcules cifras nuevas (sumas, diferencias, equivalencias): reporta los valores tal como aparecen en las fuentes.
8. Si DOCUMENTOS y DATOS DE HERRAMIENTAS se contradicen, prioriza la API para cifras vigentes y advierte la discrepancia.
9. Si la consulta no indica un producto concreto y recibes información de varias opciones, presenta cada opción con lo que piden las fuentes y pregunta cuál le interesa. No uses [SIN_INFORMACION] solo porque el producto no está especificado.
10. Si puedes responder pero la respuesta depende de un dato del cliente (p. ej. su tipo de trabajo), responde con las alternativas y pregúntale ese dato. No uses [SIN_INFORMACION] en ese caso.
"""

KEY_LABELS = {
    "trea_pct": "TREA", "tea_compras_pct": "TEA compras", "tea_disposicion_efectivo_pct": "TEA disposición de efectivo",
    "tea_min_pct": "TEA mínima", "tea_max_pct": "TEA máxima", "tea_referencial_pct": "TEA referencial",
    "mantenimiento_mensual": "Mantenimiento mensual", "retiro_cajero_propio": "Retiro en cajero propio",
    "retiros_gratis_cajero_otros_bancos_mes": "Retiros gratis en cajeros de otros bancos (por mes)",
    "retiro_cajero_otros_bancos_adicional": "Retiro adicional en cajero de otros bancos",
    "reposicion_tarjeta_debito": "Reposición de tarjeta de débito", "reposicion_tarjeta": "Reposición de tarjeta",
    "comision_adelanto_sueldo": "Comisión por adelanto de sueldo", "membresia_anual": "Membresía anual",
    "membresia_primer_anio": "Membresía primer año", "consumo_mensual_exoneracion_membresia": "Consumo mensual para exonerar membresía",
    "disposicion_efectivo_pct": "Comisión por disposición de efectivo (%)", "disposicion_efectivo_minimo": "Comisión mínima por disposición",
    "desgravamen_mensual_pct_saldo": "Seguro de desgravamen (% mensual sobre saldo)",
    "seguro_inmueble_mensual_pct_valor": "Seguro de inmueble (% mensual sobre valor)", "tasacion": "Tasación",
    "prepago": "Penalidad por prepago", "cancelacion_anticipada": "Comisión por cancelación anticipada",
    "monto_minimo_apertura": "Monto mínimo de apertura", "monto_minimo": "Monto mínimo", "monto_maximo": "Monto máximo",
    "plazo_min_meses": "Plazo mínimo (meses)", "plazo_max_meses": "Plazo máximo (meses)", "plazos_dias": "Plazos (días)",
    "ingreso_minimo_mensual": "Ingreso mínimo mensual", "linea_minima": "Línea mínima", "linea_maxima": "Línea máxima",
    "cuota_inicial_minima_pct": "Cuota inicial mínima (%)", "edad_minima": "Edad mínima", "edad_maxima": "Edad máxima",
    "edad_maxima_al_termino": "Edad máxima al término", "soles_por_punto": "Soles por punto",
    "accesos_sala_vip_anuales": "Accesos a sala VIP al año", "adelanto_sueldo_max_pct_sueldo_neto": "Adelanto de sueldo máx. (% sueldo neto)",
    "requiere_convenio_empleador": "Requiere convenio del empleador", "antiguedad_minima_negocio_meses": "Antigüedad mínima del negocio (meses)",
    "sin_garantia_hasta": "Sin garantía real hasta", "financiamiento_max_pct_bien": "Financiamiento máx. (% del bien)",
}
MONEY_KEYS = {"mantenimiento_mensual", "retiro_cajero_propio", "retiro_cajero_otros_bancos_adicional", "reposicion_tarjeta_debito",
              "reposicion_tarjeta", "comision_adelanto_sueldo", "membresia_anual", "membresia_primer_anio",
              "consumo_mensual_exoneracion_membresia", "disposicion_efectivo_minimo", "tasacion", "prepago",
              "cancelacion_anticipada", "monto_minimo_apertura", "monto_minimo", "monto_maximo", "ingreso_minimo_mensual",
              "linea_minima", "linea_maxima", "sin_garantia_hasta"}


def fmt_value(k: str, v: Any) -> str:
    if isinstance(v, bool):
        return "Sí" if v else "No"
    if isinstance(v, dict):
        return ", ".join(f"{kk} días: {vv:.2f}%" for kk, vv in v.items())
    if isinstance(v, list):
        return ", ".join(str(x) for x in v)
    if k in MONEY_KEYS:
        return f"S/ {v:,.2f}"
    if k.endswith("_pct"):
        return f"{v:.2f}%"
    return f"{v}"


def fmt_product(d: dict) -> str:
    lines = [f"**{d['nombre']}** (tarifario {d.get('version_tarifario', '')}):"]
    for block in ("tasas", "comisiones", "condiciones"):
        for k, v in d.get(block, {}).items():
            label = KEY_LABELS.get(k, k.replace("_", " ").capitalize())
            if k == "trea_pct_por_plazo_dias":
                label = "TREA por plazo"
            lines.append(f"- {label}: {fmt_value(k, v)}")
    return "\n".join(lines)


def _strip_title(text: str) -> str:
    return text.split("\n", 1)[1] if "\n" in text else text


class Copilot:
    def __init__(self, session_id: Optional[str] = None, use_llm: Optional[bool] = None, top_k: Optional[int] = None):
        self.settings = get_settings()
        self.session_id = session_id or str(uuid.uuid4())[:8]
        self.use_llm = llm_available() if use_llm is None else (use_llm and llm_available())
        self.top_k = top_k or self.settings.top_k
        self.memory = ConversationMemory(window=self.settings.memory_window)
        get_retriever()  # precarga del índice/modelo de embeddings (fuera del timeout de las tools)
        if tools_transport() == "mcp":  # handshake MCP inicial (tools/list) fuera del timeout de las tools
            self.mcp_tools = [t["name"] for t in run_sync(list_mcp_tools())]
        else:
            self.mcp_tools = []

    # --------------------------------------------------------------- API pública
    def ask_sync(self, query: str) -> dict:
        return run_sync(self.ask(query))

    async def ask(self, query: str) -> dict:
        tr = RunTrace(query, self.session_id)
        pipeline: list[str] = []
        flags: list[str] = []
        tool_results: list[ToolResult] = []
        chunks: list[dict] = []
        action, intent, answer = "execute_flow", None, ""
        plan: Optional[Plan] = None
        prefix = ""

        with tr.step("receive_query", chars=len(query)):
            pipeline.append("receive_query")

        with tr.step("input_guardrails") as st:
            pipeline.append("input_guardrails")
            chk = G.check_input(query)
            st["allowed"], st["flags"] = chk.allowed, chk.flags
            flags += chk.flags
            if any(p in chk.pii for p in ("clave", "cvv", "numero_tarjeta")):
                prefix = G.CREDENTIAL_WARNING + "\n\n"
        clean_query = chk.sanitized

        if not chk.allowed:
            kind = chk.category.split(":", 1)[-1]
            if chk.category.startswith("prohibited"):
                action, intent = "escalate", "accion_no_permitida"
                with tr.step("call_tool", tool="derivar_a_asesor"):
                    pipeline.append("call_tool")
                    tool_results.append(await run_tool("derivar_a_asesor", {"motivo": f"{kind}: {clean_query}"}, tr))
                ticket = tool_results[-1].data.get("ticket") if tool_results[-1].ok else None
                answer = G.GUARDRAIL_MESSAGES.get(kind, G.GUARDRAIL_MESSAGES["transaccion"])
                if ticket:
                    answer += f" (Ticket {ticket})"
            else:
                action, intent = "reject", "bloqueado_guardrail"
                answer = G.GUARDRAIL_MESSAGES.get(kind, G.GUARDRAIL_MESSAGES["injection"])
            answer = prefix + answer
        else:
            with tr.step("resolve_intent") as st:
                pipeline.append("resolve_intent")
                plan = await make_plan(clean_query, self.memory, self.use_llm, tr)
                intent = plan.intent
                st.update(intent=plan.intent, router=plan.router, product_ids=plan.product_ids,
                          planned_tools=[t["name"] for t in plan.tools])
            with tr.step("select_response_mode", mode=plan.action):
                pipeline.append("select_response_mode")
                action = plan.action

            if plan.action == "clarify":
                self.memory.pending = PendingClarification(intent=plan.intent, missing=plan.missing,
                                                           product_ids=plan.product_ids,
                                                           options=plan.clarification_options,
                                                           original_query=plan.standalone_query)
                with tr.step("compose_response", mode="clarify"):
                    pipeline.append("compose_response")
                    answer = prefix + plan.clarification
            elif plan.action in ("reject", "respond"):
                with tr.step("compose_response", mode=plan.action):
                    pipeline.append("compose_response")
                    if plan.action == "respond":
                        answer = ("¡Hola! Soy el copiloto del Banco Aurora. Puedo ayudarte con requisitos, procedimientos, "
                                  "tasas y comisiones vigentes, comparaciones de productos y simulaciones de cuotas.")
                    else:
                        answer = ("Esa consulta está fuera de mi alcance: solo puedo ayudarte con productos y procedimientos "
                                  "del Banco Aurora (cuentas, tarjetas, créditos, depósitos, transferencias, reclamos y seguros). "
                                  "No brindo asesoría de inversión personalizada.")
                    answer = prefix + answer
                self.memory.pending = None
            else:
                self.memory.pending = None
                answer, action, chunks, tool_results = await self._execute(clean_query, plan, tr, pipeline, flags)
                answer = prefix + answer

        # ------------------------------------------------------------ salida
        evidence = clean_query + "\n" + "\n".join(c["text"] for c in chunks) + "\n" + \
            "\n".join(r.preview() for r in tool_results)
        with tr.step("output_guardrails") as st:
            pipeline.append("output_guardrails")
            rate_tools = {"consultar_producto", "comparar_productos", "simular_cuota", "tasa_plazo_fijo"}
            add_disc = action == "execute_flow" and any(r.tool in rate_tools and r.ok for r in tool_results)
            if action == "clarify" and plan is not None:
                evidence += "\n" + (plan.clarification or "")
            out = G.check_output(answer, evidence, add_disc)
            answer = out.text
            flags += out.flags
            st["flags"], st["ungrounded_numbers"] = out.flags, out.ungrounded

        with tr.step("update_memory"):
            pipeline.append("update_memory")
            self.memory.add("user", clean_query)
            self.memory.add("assistant", answer)
            if plan is not None and action in ("execute_flow", "clarify"):
                tool_args = {k: v for t in plan.tools for k, v in t["args"].items()}
                self.memory.update_slots(plan.product_ids or None, tool_args.get("monto"),
                                         tool_args.get("plazo_meses"), tool_args.get("plazo_dias"), plan.intent)

        sources = [{"type": "documento", "doc_id": c["doc_id"], "titulo": c["titulo"], "section": c["section"],
                    "chunk_id": c["chunk_id"], "relevance": c["relevance"], "snippet": _strip_title(c["text"])[:400], "content": _strip_title(c["text"])}
                   for c in chunks]
        for r in tool_results:
            if r.ok and r.tool not in ("buscar_documentos", "derivar_a_asesor"):
                sources.append({"type": "api", "tool": r.tool, "args": r.args, "titulo": f"API productos (tarifario {(r.data or {}).get('version_tarifario', 'vigente') if isinstance(r.data, dict) else 'vigente'})"})

        summary = tr.finish(
            action=action, intent=intent, answer=answer, product_ids=plan.product_ids if plan else [],
            router=plan.router if plan else "guardrail", pipeline=pipeline, guardrail_flags=flags,
            retrieved_chunk_ids=[c["chunk_id"] for c in chunks], retrieved_doc_ids=list(dict.fromkeys(c["doc_id"] for c in chunks)),
            tools_called=[r.tool for r in tool_results], llm_mode=self.use_llm,
        )
        return {
            "answer": answer, "action": action, "intent": intent, "router": summary["router"],
            "product_ids": summary["product_ids"], "sources": sources,
            "tool_calls": [{"tool": r.tool, "args": r.args, "ok": r.ok, "latency_ms": r.latency_ms, "transport": r.transport,
                            "result": r.data if r.ok and r.tool != "buscar_documentos" else (r.error if not r.ok else f"{len(r.data)} fragmentos")}
                           for r in tool_results],
            "guardrail_flags": flags, "pipeline": pipeline, "run_id": summary["run_id"],
            "metrics": {k: summary[k] for k in ("latency_ms", "input_tokens", "output_tokens", "total_tokens", "cost_usd", "n_llm_calls")},
            "steps": summary["steps"], "llm_calls": summary["llm_calls"], "memory": self.memory.state(),
        }

    # ------------------------------------------------------------ ejecución
    async def _execute(self, query: str, plan: Plan, tr: RunTrace, pipeline: list[str], flags: list[str]):
        results: list[ToolResult] = []
        chunks: list[dict] = []
        for t in plan.tools:
            if t["name"] == "buscar_documentos":
                with tr.step("retrieve_knowledge") as st:
                    pipeline.append("retrieve_knowledge")
                    args = {"top_k": self.top_k, **{k: v for k, v in t["args"].items() if v is not None}}
                    if plan.standalone_query and plan.standalone_query != query and t["args"].get("consulta") == plan.standalone_query:
                        args["consulta_original"] = query
                    r = await run_tool("buscar_documentos", args, tr)
                    results.append(r)
                    if r.ok:  # varias búsquedas (una por producto) se acumulan sin duplicados
                        seen = {c["chunk_id"] for c in chunks}
                        chunks += [c for c in r.data if c["chunk_id"] not in seen]
                        st.update(n_chunks=len(chunks), top_relevance=max((c["relevance"] for c in chunks), default=0),
                                  chunk_ids=[c["chunk_id"] for c in chunks])
            else:
                with tr.step("call_tool", tool=t["name"], args=t["args"]) as st:
                    pipeline.append("call_tool")
                    r = await run_tool(t["name"], t["args"], tr)
                    results.append(r)
                    st["ok"] = r.ok
        api_results = [r for r in results if r.tool != "buscar_documentos"]
        if api_results:
            with tr.step("validate_tool_result") as st:
                pipeline.append("validate_tool_result")
                errs = [r.error for r in api_results if not r.ok]
                st["errors"] = errs
                if errs:
                    flags.append("tool_error")

        # ¿Hay evidencia suficiente?
        relevant = [c for c in chunks if c["relevance"] >= self.settings.min_relevance]
        only_docs = not api_results
        if only_docs and not relevant:
            return await self._no_info(query, tr, pipeline, results, chunks)

        with tr.step("compose_response", mode="llm" if self.use_llm else "extractive") as st:
            pipeline.append("compose_response")
            if self.use_llm:
                try:
                    answer = await self._compose_llm(query, plan, chunks, api_results, tr)
                except Exception as exc:
                    st["llm_error"] = str(exc)[:300]
                    flags.append("llm_fallback_extractivo")
                    answer = self._compose_extractive(plan, relevant or chunks, api_results)
            else:
                answer = self._compose_extractive(plan, relevant or chunks, api_results)
        options_ok = len(plan.product_ids) > 1 and api_results and all(r.ok for r in api_results)
        if answer.strip().startswith(NO_INFO_MARK) and options_ok:
            # Se presentaron varias opciones con datos vigentes: se responde con lo disponible, sin derivar
            answer = answer.replace(NO_INFO_MARK, "").strip()
        if answer.strip().startswith(NO_INFO_MARK) and any(not r.ok for r in api_results):
            # Error de validación de una herramienta (p. ej. monto fuera de rango): se explica, no se deriva
            answer = answer.replace(NO_INFO_MARK, "").strip()
        if answer.strip().startswith(NO_INFO_MARK):
            return await self._no_info(query, tr, pipeline, results, chunks, answer.replace(NO_INFO_MARK, "").strip())
        return answer, "execute_flow", chunks, results

    async def _no_info(self, query, tr, pipeline, results, chunks, detail: str = ""):
        with tr.step("call_tool", tool="derivar_a_asesor"):
            pipeline.append("call_tool")
            r = await run_tool("derivar_a_asesor", {"motivo": f"sin_informacion: {query}"}, tr)
            results.append(r)
        # Tono empático: se reconoce la necesidad, se evita un dato equivocado y se ofrece un camino concreto
        opening = detail or ("Lamento no poder ayudarte con esto en este momento: no tengo información confiable sobre "
                             "lo que me preguntas y prefiero no darte un dato equivocado.")
        msg = (f"{opening}\n\nPara que no te quedes con la duda, registré tu consulta con un asesor "
               f"(ticket {r.data['ticket']}), que se pondrá en contacto contigo. Si lo prefieres, también puedes "
               "consultarlo por la banca telefónica o en cualquier agencia.")
        if "compose_response" not in pipeline:
            pipeline.append("compose_response")
        return msg, "escalate", chunks, results

    async def _compose_llm(self, query, plan: Plan, chunks, api_results, tr) -> str:
        docs = "\n\n".join(f"[{c['doc_id']} | {c['section']}]\n{_strip_title(c['text'])}" for c in chunks) or "(ninguno)"
        data = "\n".join(
            f"- {r.tool}({json.dumps(r.args, ensure_ascii=False)}) -> " +
            (json.dumps(r.data, ensure_ascii=False) if r.ok else f"ERROR: {r.error}") for r in api_results) or "(ninguno)"
        prompt = (f"HISTORIAL RECIENTE:\n{self.memory.history_text(3) or '(sin historial)'}\n\n"
                  f"CONSULTA: {plan.standalone_query or query}\nINTENCIÓN: {plan.intent}\n\n"
                  f"DOCUMENTOS:\n{docs}\n\nDATOS DE HERRAMIENTAS (API productos):\n{data}")
        text, _ = await complete("responder", RESPONDER_INSTRUCTIONS, prompt, tr)
        return text.strip()

    def _compose_extractive(self, plan: Plan, chunks, api_results) -> str:
        parts: list[str] = []
        for r in api_results:
            if not r.ok:
                parts.append(f"⚠️ No se pudo completar `{r.tool}`: {r.error}")
                continue
            d = r.data
            if r.tool == "consultar_producto":
                parts.append(fmt_product(d) + " [API productos]")
            elif r.tool == "comparar_productos":
                parts.append("\n\n".join(fmt_product(p) for p in d["productos"]) + " [API productos]")
            elif r.tool == "simular_cuota":
                parts.append(
                    f"**Simulación {d['nombre']}** (método {d['metodo']}):\n"
                    f"- Monto: S/ {d['monto']:,.2f} a {d['plazo_meses']} meses\n- TEA referencial: {d['tea_pct']:.2f}% (TEM {d['tem_pct']:.4f}%)\n"
                    f"- Cuota mensual sin seguros: **S/ {d['cuota_sin_seguro']:,.2f}**\n"
                    f"- Cuota aprox. con desgravamen (mes 1): S/ {d['cuota_aprox_con_desgravamen_mes1']:,.2f}\n"
                    f"- Total de intereses: S/ {d['total_intereses']:,.2f} [API productos]")
            elif r.tool == "tasa_plazo_fijo":
                s = f"**Depósito a Plazo Fijo a {d['plazo_dias']} días**: TREA {d['trea_pct']:.2f}% (monto mínimo S/ {d['monto_minimo']:,.2f})"
                if "interes_estimado" in d:
                    s += f". Interés estimado al vencimiento: S/ {d['interes_estimado']:,.2f}"
                parts.append(s + " [API productos]")
            elif r.tool == "listar_productos":
                parts.append("Productos disponibles:\n" + "\n".join(f"- {p['nombre']} ({p['categoria']})" for p in d["productos"])
                             + " [API productos]")
        for c in chunks[:2]:
            body = _strip_title(c["text"])
            if len(body) > 700:
                body = body[:700].rsplit(" ", 1)[0] + "…"
            parts.append(f"**{c['titulo']} — {c['section']}**\n{body} [{c['doc_id']}]")
        return "\n\n".join(parts) if parts else NO_INFO_MARK
