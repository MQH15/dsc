"""Router de intención y planificación de herramientas.

1. Extracción determinista de entidades (productos, montos, plazos) con reglas.
2. Clasificación de intención con LLM (structured output con Pydantic) o, en modo
   offline / si el LLM falla, con reglas.
3. Política determinista: valida slots obligatorios, decide si hay que ACLARAR y
   traduce la intención en un plan de herramientas (allowlist). El LLM propone; las
   reglas de negocio deciden (separación razonamiento / política, sesión 14).
"""
from __future__ import annotations

import re
from typing import Literal, Optional

from pydantic import BaseModel, Field

from .llm import complete
from .memory import ConversationMemory
from .rag import normalize

Intent = Literal[
    "consulta_documental", "consulta_producto", "comparacion", "simulacion",
    "tasa_plazo_fijo", "listar_productos", "saludo", "fuera_de_alcance",
]

PRODUCT_NAMES = {
    "cuenta_ahorros": "Cuenta de Ahorros", "cuenta_sueldo": "Cuenta Sueldo",
    "deposito_plazo_fijo": "Depósito a Plazo Fijo", "tarjeta_clasica": "Tarjeta Clásica",
    "tarjeta_platinum": "Tarjeta Platinum", "prestamo_personal": "Préstamo Personal",
    "credito_hipotecario": "Crédito Hipotecario", "credito_vehicular": "Crédito Vehicular",
    "credito_pyme_capital_trabajo": "Crédito Pyme Capital de Trabajo",
    "credito_pyme_activo_fijo": "Crédito Pyme Activo Fijo",
}
CREDIT_PRODUCTS = ["prestamo_personal", "credito_hipotecario", "credito_vehicular",
                   "credito_pyme_capital_trabajo", "credito_pyme_activo_fijo"]

# alias -> productos (orden: de más específico a más genérico)
ALIASES: list[tuple[str, list[str]]] = [
    (r"cuenta sueldo|adelanto de sueldo|haberes|planilla", ["cuenta_sueldo"]),
    (r"plazo fijo|deposito a plazo|depositos a plazo", ["deposito_plazo_fijo"]),
    (r"cuenta de ahorro|cuenta ahorro|cuenta de ahorros|ahorro junior", ["cuenta_ahorros"]),
    (r"clasica", ["tarjeta_clasica"]),
    (r"platinum|aurora millas|sala(s)? vip", ["tarjeta_platinum"]),
    (r"prestamo personal|credito personal|libre disponibilidad|consolidar deudas|consolidacion de deudas",
     ["prestamo_personal"]),
    (r"hipotecari|hipoteca|vivienda|departamento|comprar (una )?casa", ["credito_hipotecario"]),
    (r"vehicular|vehiculo|auto nuevo|comprar (un )?(auto|carro)|carro", ["credito_vehicular"]),
    (r"capital de trabajo|mercaderia|insumos", ["credito_pyme_capital_trabajo"]),
    (r"activo fijo|maquinaria|equipos? para (mi )?(negocio|empresa)", ["credito_pyme_activo_fijo"]),
]
AMBIGUOUS: list[tuple[str, list[str], str]] = [
    (r"tarjeta(s)? de credito|\btarjeta\b", ["tarjeta_clasica", "tarjeta_platinum"], "tarjeta"),
    (r"\bpyme\b|credito (para|de) (mi )?(negocio|empresa)|creditos? para negocio", ["credito_pyme_capital_trabajo", "credito_pyme_activo_fijo"], "pyme"),
    (r"\bprestamo\b|\bcredito\b", CREDIT_PRODUCTS, "credito"),
    (r"\bcuenta\b", ["cuenta_ahorros", "cuenta_sueldo"], "cuenta"),
]

BANKING_HINTS = ("cuenta tarjeta credito prestamo tasa tea trea cuota banco deposito plazo hipotec vehicular "
                 "pyme negocio transferencia reclamo bloque seguro desgravamen prepago requisito document "
                 "apertura abrir comision membresia sueldo ahorro interes simula financ cts token clave fraude "
                 "agencia app millas puntos dinero soles pago deuda riesgo evaluacion cancelar dolar cambio horario").split()

RATE_WORDS = r"\b(tasa|tea|trea|tcea|interes(es)?|comision(es)?|costo|cuesta|membresia|ingreso minimo|monto (minimo|maximo)|plazo (minimo|maximo)|linea|cuanto (cobran|cuesta)|tarifa|rendimiento|puntos|vip)\b"
DOC_WORDS = r"\b(requisito|documento|como\b|procedimiento|pasos|proceso|que pasa|puedo|se puede|beneficio|cobertura|plazo de respuesta|canal|donde|cuando|quien|seguro|endos|etapa|obligatori)"
PROCEDURE_TOPICS = r"reclamo|transferencia|bloque|prepago|endoso|siniestro|apertura|requerimiento"


class RouterDecision(BaseModel):
    intent: Intent = Field(description="Intención principal de la consulta")
    product_ids: list[str] = Field(default_factory=list, description="product_ids explícitos o inferidos del historial")
    needs_documents: bool = Field(description="Requiere buscar en documentos (requisitos, procedimientos, políticas)")
    needs_product_data: bool = Field(description="Requiere datos vigentes de la API (tasas, comisiones, montos, plazos)")
    monto: Optional[float] = None
    plazo_meses: Optional[int] = None
    plazo_dias: Optional[int] = None
    is_ambiguous: bool = Field(default=False, description="La consulta no permite saber a qué producto o dato se refiere")
    standalone_query: str = Field(description="Consulta reescrita de forma autocontenida usando el historial")
    reasoning: str = Field(description="Justificación breve (1 frase)")


class Plan(BaseModel):
    action: Literal["execute_flow", "clarify", "reject", "respond"]
    intent: str
    product_ids: list[str] = []
    tools: list[dict] = []                 # [{"name":..., "args":{...}}]
    clarification: Optional[str] = None
    clarification_options: list[str] = []
    missing: list[str] = []
    standalone_query: str = ""
    router: str = "rules"                  # rules | llm
    reasoning: str = ""


# ------------------------------------------------------------------ extracción
def extract_products(text: str) -> tuple[list[str], Optional[tuple[list[str], str]]]:
    n = normalize(text)
    found: list[str] = []
    for pat, pids in ALIASES:
        if re.search(pat, n):
            for p in pids:
                if p not in found:
                    found.append(p)
    amb = None
    if not found:
        for pat, pids, label in AMBIGUOUS:
            if re.search(pat, n):
                amb = (pids, label)
                break
    return found, amb


def _num(s: str) -> float:
    s = s.replace(" ", "")
    if re.fullmatch(r"\d{1,3}([.,]\d{3})+", s):
        return float(re.sub(r"[.,]", "", s))
    return float(s.replace(",", "."))


def extract_amount(text: str) -> Optional[float]:
    n = normalize(text)
    m = re.search(r"(?:s/\.?|soles|pen|monto de|por|de)\s*(\d[\d.,]*)\s*(mil|k)?", n)
    m2 = re.search(r"(\d[\d.,]*)\s*(mil|k)?\s*(soles|s/)", n)
    for mm in (m2, m):
        if mm:
            try:
                v = _num(mm.group(1).rstrip(".,"))
            except ValueError:
                continue
            if mm.group(2):
                v *= 1000
            if v >= 100:
                return v
    m3 = re.search(r"(\d+)\s*mil\b", n)
    if m3:
        return float(m3.group(1)) * 1000
    return None


def extract_term_months(text: str) -> Optional[int]:
    n = normalize(text)
    m = re.search(r"(\d+)\s*(meses|mes|cuotas)\b", n)
    if m:
        return int(m.group(1))
    m = re.search(r"(\d+)\s*(anos|ano)\b", n)
    if m:
        return int(m.group(1)) * 12
    return None


def extract_term_days(text: str) -> Optional[int]:
    m = re.search(r"(\d+)\s*dias", normalize(text))
    if m:
        return int(m.group(1))
    m = re.search(r"(\d+)\s*(anos|ano)\b", normalize(text))
    if m:
        return int(m.group(1)) * 360
    return None


# ------------------------------------------------------------- router por reglas
def rules_intent(text: str, products: list[str]) -> tuple[str, bool, bool]:
    n = normalize(text)
    if re.fullmatch(r"\W*(hola|buenas|buenos dias|buenas tardes|gracias|muchas gracias|ok|chau|adios)\W*(.{0,20})", n) \
            and len(n) < 40:
        return "saludo", False, False
    if not any(h in n for h in BANKING_HINTS) and not products:
        return "fuera_de_alcance", False, False
    if re.search(r"acciones de la bolsa|\bbolsa de valores\b|bitcoin|cripto|en que (acciones|empresas) (deberia|debo|me conviene) invertir|forex", n):
        return "fuera_de_alcance", False, False
    if re.search(r"(que|cuales) productos|que (tarjetas|creditos|cuentas|prestamos)( de \w+)? (tienen|ofrecen|hay)|lista(do)? de productos|catalogo", n):
        return "listar_productos", False, False
    if re.search(r"simul|cuanto pagaria|cuanto (seria|saldria) (la|mi) cuota|cuota mensual|calcula\w* (la|mi)? ?cuota|cuanto pago al mes", n):
        return "simulacion", False, True
    if re.search(r"compar|diferencia(s)?( hay)? entre|\bvs\b|versus|cual (me )?conviene|cual es mejor", n):
        return "comparacion", bool(re.search(DOC_WORDS, n)), True
    if "deposito_plazo_fijo" in products and re.search(r"cuanto (ganaria|gano|rinde|generaria|genera)|interes(es)? (ganaria|generaria)|rendimiento", n):
        return "tasa_plazo_fijo", False, True
    rate = bool(re.search(RATE_WORDS, n))
    doc = bool(re.search(DOC_WORDS, n))
    if rate and not products and re.search(PROCEDURE_TOPICS, n):
        return "consulta_documental", True, False
    if rate:
        return "consulta_producto", doc, True
    return "consulta_documental", True, False


ROUTER_INSTRUCTIONS = f"""Eres el router de un copiloto de asistencia bancaria (Banco Aurora, entidad ficticia).
Clasifica la última consulta del usuario. Productos válidos (product_id: nombre):
{chr(10).join(f'- {k}: {v}' for k, v in PRODUCT_NAMES.items())}

Intenciones:
- consulta_documental: requisitos, documentos, procedimientos, políticas, beneficios, seguros, reclamos, transferencias, bloqueo de tarjetas.
- consulta_producto: datos vigentes de un producto (tasas TEA/TREA, comisiones, membresía, montos/plazos mín./máx., ingreso mínimo).
- comparacion: comparar 2+ productos.
- simulacion: calcular la cuota de un crédito (monto y plazo).
- tasa_plazo_fijo: cuánto rinde un depósito a plazo fijo para un plazo en días.
- listar_productos: qué productos existen.
- saludo: saludos o agradecimientos.
- fuera_de_alcance: temas no bancarios o asesoría de inversión personalizada en bolsa/cripto.
  (Una pregunta bancaria cuya respuesta quizá no esté en la base, p. ej. tipo de cambio u horarios, NO es fuera_de_alcance: clasifícala como consulta_documental.)
Reglas:
- Usa el historial para resolver referencias ("¿y su tasa?", "ese crédito").
- needs_product_data=true si piden cifras vigentes (tasas, comisiones, montos, plazos). needs_documents=true si piden requisitos, pasos, condiciones o políticas. Pueden ser ambas.
- is_ambiguous=true si piden un dato de producto pero no se sabe cuál (p. ej. "¿cuál es la tasa?" sin producto, o "tarjeta de crédito" sin indicar Clásica o Platinum cuando la respuesta difiere).
- No inventes product_ids; deja la lista vacía si no hay producto claro.
- Montos en soles como número (10 mil -> 10000). Plazos de créditos en meses (2 años -> 24). Plazos de depósitos en días.
"""


async def llm_route(query: str, memory: ConversationMemory, run_trace=None) -> RouterDecision:
    prompt = (f"HISTORIAL:\n{memory.history_text() or '(sin historial)'}\n\n"
              f"ESTADO: producto en foco={memory.product_ids}, monto={memory.monto}, plazo_meses={memory.plazo_meses}\n\n"
              f"CONSULTA ACTUAL:\n{query}")
    decision, _ = await complete("router", ROUTER_INSTRUCTIONS, prompt, run_trace, response_format=RouterDecision)
    decision.product_ids = [p for p in decision.product_ids if p in PRODUCT_NAMES]
    return decision


def rules_route(query: str, memory: ConversationMemory) -> RouterDecision:
    products, amb = extract_products(query)
    intent, need_docs, need_data = rules_intent(query, products)
    n = normalize(query)
    follow_up = bool(re.search(r"^(y|e)\b|\b(su|sus|ese|esa|este|esta|dicho)\b|\b(lo mismo|y si)\b", n))
    ambiguous = False
    if not products and amb:
        ambiguous = True
    if not products and memory.product_ids and (follow_up or not amb) and intent not in ("saludo", "fuera_de_alcance", "listar_productos"):
        products, ambiguous = list(memory.product_ids), False
    if follow_up and memory.last_intent == "simulacion" and (extract_term_months(query) or extract_amount(query)):
        intent, need_docs, need_data = "simulacion", False, True
        products = products or list(memory.product_ids)
    elif intent == "fuera_de_alcance" and memory.product_ids and follow_up:
        intent, need_data = "consulta_producto", True
        products = list(memory.product_ids)
    return RouterDecision(
        intent=intent, product_ids=products, needs_documents=need_docs, needs_product_data=need_data,
        monto=extract_amount(query), plazo_meses=extract_term_months(query), plazo_dias=extract_term_days(query),
        is_ambiguous=ambiguous, standalone_query=query, reasoning="reglas",
    )


# ------------------------------------------------------------------- política
def _resolve_pending(query: str, memory: ConversationMemory) -> Optional[str]:
    """Si había una aclaración pendiente, combina la respuesta con la consulta original."""
    if not memory.pending:
        return None
    return f"{memory.pending.original_query} {query}"


async def plan(query: str, memory: ConversationMemory, use_llm: bool, run_trace=None) -> Plan:
    pending = memory.pending
    effective = _resolve_pending(query, memory) or query
    router_used = "rules"
    decision: Optional[RouterDecision] = None
    if use_llm:
        try:
            decision = await llm_route(effective, memory, run_trace)
            router_used = "llm"
        except Exception as exc:  # fallback robusto
            if run_trace is not None:
                run_trace.steps.append({"step": "router_fallback", "status": "error", "error": str(exc)[:300]})
    if decision is None:
        decision = rules_route(effective, memory)

    # Entidades deterministas siempre complementan al LLM (reduce alucinación de slots)
    rp, amb = extract_products(effective)
    if not decision.product_ids and rp:
        decision.product_ids = rp
    if pending and not decision.product_ids and pending.product_ids:
        decision.product_ids = pending.product_ids
    if pending and pending.intent and decision.intent in ("consulta_documental", "fuera_de_alcance", "saludo"):
        decision.intent = pending.intent
        decision.needs_product_data = decision.needs_product_data or pending.intent != "consulta_documental"
    decision.monto = decision.monto or extract_amount(effective)
    decision.plazo_meses = decision.plazo_meses or extract_term_months(effective)
    decision.plazo_dias = decision.plazo_dias or extract_term_days(effective)
    if decision.intent == "simulacion":  # en simulaciones se heredan slots de la conversación
        decision.monto = decision.monto or memory.monto
        decision.plazo_meses = decision.plazo_meses or memory.plazo_meses
        if not decision.product_ids and memory.product_ids and set(memory.product_ids) & set(CREDIT_PRODUCTS):
            decision.product_ids = [p for p in memory.product_ids if p in CREDIT_PRODUCTS]

    p = Plan(action="execute_flow", intent=decision.intent, product_ids=decision.product_ids,
             standalone_query=decision.standalone_query or effective, router=router_used,
             reasoning=decision.reasoning)
    pids = decision.product_ids

    if decision.intent == "saludo":
        p.action = "respond"
        return p
    if decision.intent == "fuera_de_alcance":
        p.action = "reject"
        return p

    def clarify(msg: str, missing: list[str], options: list[str] = ()):
        p.action, p.clarification, p.missing, p.clarification_options = "clarify", msg, missing, list(options)
        return p

    if decision.intent == "simulacion":
        credit = [x for x in pids if x in CREDIT_PRODUCTS]
        if len(credit) != 1:
            opts = [PRODUCT_NAMES[x] for x in (credit or (amb[0] if amb and set(amb[0]) <= set(CREDIT_PRODUCTS) else CREDIT_PRODUCTS))]
            return clarify("¿Qué crédito deseas simular? Opciones: " + ", ".join(opts) + ".", ["product_id"], opts)
        missing = [k for k, v in (("monto", decision.monto), ("plazo_meses", decision.plazo_meses)) if not v]
        if missing:
            txt = {"monto": "el monto a financiar (en soles)", "plazo_meses": "el plazo en meses"}
            p.product_ids = credit
            return clarify(f"Para simular el {PRODUCT_NAMES[credit[0]]} necesito " + " y ".join(txt[m] for m in missing) + ".", missing)
        p.product_ids = credit
        p.tools = [{"name": "simular_cuota", "args": {"product_id": credit[0], "monto": decision.monto,
                                                      "plazo_meses": decision.plazo_meses}}]
        return p

    if decision.intent == "tasa_plazo_fijo":
        if not decision.plazo_dias:
            return clarify("¿A qué plazo deseas el depósito? Plazos disponibles: 90, 180, 360 o 720 días.",
                           ["plazo_dias"], ["90 días", "180 días", "360 días", "720 días"])
        args = {"plazo_dias": decision.plazo_dias}
        if decision.monto:
            args["monto"] = decision.monto
        p.product_ids = ["deposito_plazo_fijo"]
        p.tools = [{"name": "tasa_plazo_fijo", "args": args}]
        return p

    if decision.intent == "listar_productos":
        cat = None
        n = normalize(effective)
        hits = [(n.find(c[:-1]), c) for c in ("tarjetas", "creditos", "cuentas", "inversiones", "negocios") if c[:-1] in n]
        if hits:
            cat = min(hits)[1]  # la primera categoría mencionada ("tarjetas de crédito" -> tarjetas)
        p.tools = [{"name": "listar_productos", "args": {"categoria": cat} if cat else {}}]
        return p

    if decision.intent == "comparacion":
        if len(pids) < 2:
            cand = amb[0] if amb else []
            if len(cand) >= 2:
                pids = cand
            else:
                return clarify("¿Qué productos deseas comparar? Indica al menos dos (por ejemplo, Tarjeta Clásica y Tarjeta Platinum).",
                               ["product_ids"])
        p.product_ids = pids
        p.tools = [{"name": "comparar_productos", "args": {"product_ids": pids}}]
        if decision.needs_documents:
            p.tools.insert(0, {"name": "buscar_documentos", "args": {"consulta": p.standalone_query, "product_ids": pids}})
        return p

    if decision.intent == "consulta_producto" or decision.needs_product_data:
        if not pids or (decision.is_ambiguous and len(pids) != 1):
            opts = [PRODUCT_NAMES[x] for x in (amb[0] if amb else pids)] if (amb or pids) else []
            msg = ("¿Sobre qué producto deseas la información? " + ("Opciones: " + ", ".join(opts) + "." if opts else
                   "Por ejemplo: Préstamo Personal, Crédito Hipotecario o Tarjeta Clásica."))
            return clarify(msg, ["product_id"], opts)
        if decision.needs_documents or decision.intent == "consulta_documental":
            p.tools.append({"name": "buscar_documentos", "args": {"consulta": p.standalone_query, "product_ids": pids}})
        for pid in pids[:3]:
            p.tools.append({"name": "consultar_producto", "args": {"product_id": pid}})
        p.intent = "consulta_producto"
        return p

    # consulta documental (RAG)
    p.tools = [{"name": "buscar_documentos", "args": {"consulta": p.standalone_query, "product_ids": pids or None}}]
    return p
