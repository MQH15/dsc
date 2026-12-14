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
    "deposito_plazo_fijo": "Depósito a Plazo Fijo",
    "visa_light": "Visa Light", "visa_clasica": "Visa Clásica", "visa_clasica_latam": "Visa Clásica LATAM Pass",
    "visa_oro_latam": "Visa Oro LATAM Pass", "visa_platinum_latam": "Visa Platinum LATAM Pass",
    "visa_signature_latam": "Visa Signature LATAM Pass", "visa_infinite_latam": "Visa Infinite LATAM Pass",
    "amex_clasica_latam": "American Express Clásica LATAM Pass", "amex_oro_latam": "American Express Oro LATAM Pass",
    "amex_platinum_latam": "American Express Platinum LATAM Pass", "amex_black_latam": "American Express Black LATAM Pass",
    "prestamo_personal": "Préstamo Personal",
    "credito_hipotecario": "Crédito Hipotecario", "credito_vehicular": "Crédito Vehicular",
    "credito_pyme_capital_trabajo": "Crédito Pyme Capital de Trabajo",
    "credito_pyme_activo_fijo": "Crédito Pyme Activo Fijo",
}
CREDIT_PRODUCTS = ["prestamo_personal", "credito_hipotecario", "credito_vehicular",
                   "credito_pyme_capital_trabajo", "credito_pyme_activo_fijo"]

CARDS = ["visa_light", "visa_clasica", "visa_clasica_latam", "visa_oro_latam", "visa_platinum_latam",
         "visa_signature_latam", "visa_infinite_latam", "amex_clasica_latam", "amex_oro_latam",
         "amex_platinum_latam", "amex_black_latam"]
# segmento -> {(marca, latam): product_id}; marca None = no se dijo
CARD_SEGMENTS = {
    "light": {("visa", False): "visa_light"},
    "clasica": {("visa", False): "visa_clasica", ("visa", True): "visa_clasica_latam", ("amex", True): "amex_clasica_latam"},
    "oro": {("visa", True): "visa_oro_latam", ("amex", True): "amex_oro_latam"},
    "platinum": {("visa", True): "visa_platinum_latam", ("amex", True): "amex_platinum_latam"},
    "signature": {("visa", True): "visa_signature_latam"},
    "infinite": {("visa", True): "visa_infinite_latam"},
    "black": {("amex", True): "amex_black_latam"},
}
BRAND_RE = r"\b(visa|amex|american express)\b"
LATAM_RE = r"latam|\blp\b|millas"


def extract_cards(n: str) -> tuple[list[str], list[str]]:
    """Tarjetas mencionadas en un texto normalizado -> (identificadas, candidatas si el nombre es incompleto).

    "Visa Oro" -> visa_oro_latam (única Oro Visa); "la Platinum" -> candidatas Visa y Amex Platinum;
    "Visa Clásica" -> visa_clasica (la Clásica LATAM Pass se nombra con "LATAM").
    """
    found: list[str] = []
    cand: list[str] = []
    for m in re.finditer(r"\b(light|clasica|oro|platinum|signature|infinite|black)\b", n):
        seg = m.group(1)
        before, after = n[max(0, m.start() - 22):m.start()], n[m.end():m.end() + 14]
        b = re.findall(BRAND_RE, before)
        brand = ("visa" if b[-1] == "visa" else "amex") if b else None
        latam = bool(re.search(LATAM_RE, after))
        opts = CARD_SEGMENTS[seg]
        hits = [pid for (br, lp), pid in opts.items() if (brand is None or br == brand) and (lp or not latam)]
        if brand and not latam and (brand, False) in opts:
            hits = [opts[(brand, False)]]
        if not hits:
            hits = [pid for (br, _), pid in opts.items() if brand is None or br == brand] or list(opts.values())
        if seg == "oro" and not brand and not re.search(r"tarjeta|visa|amex|american|la oro|\boro\b (latam|lp)", n):
            continue  # "oro" suelto puede no referirse a una tarjeta
        target = found if len(hits) == 1 else cand
        target += [h for h in hits if h not in target]
    if not found and not cand:
        if re.search(r"american express|\bamex\b", n):
            cand = [c for c in CARDS if c.startswith("amex")]
        elif re.search(r"\bvisa\b", n):
            cand = [c for c in CARDS if c.startswith("visa")]
        elif re.search(r"cashback", n):
            found = ["visa_light"]
        elif re.search(r"latam pass|millas", n):
            cand = [c for c in CARDS if c.endswith("latam")]
    return found, [c for c in cand if c not in found]


# alias -> productos (orden: de más específico a más genérico)
ALIASES: list[tuple[str, list[str]]] = [
    (r"cuenta sueldo|adelanto de sueldo|haberes|planilla", ["cuenta_sueldo"]),
    (r"plazo fijo|deposito a plazo|depositos a plazo", ["deposito_plazo_fijo"]),
    (r"cuenta de ahorro|cuenta ahorro|cuenta de ahorros|ahorro junior", ["cuenta_ahorros"]),
    (r"prestamo personal|credito personal|libre disponibilidad|consolidar deudas|consolidacion de deudas",
     ["prestamo_personal"]),
    (r"hipotecari|hipoteca|vivienda|departamento|comprar (una )?casa", ["credito_hipotecario"]),
    (r"vehicular|vehiculo|auto nuevo|comprar (un )?(auto|carro)|carro", ["credito_vehicular"]),
    (r"capital de trabajo|mercaderia|insumos", ["credito_pyme_capital_trabajo"]),
    (r"activo fijo|maquinaria|equipos? para (mi )?(negocio|empresa)", ["credito_pyme_activo_fijo"]),
]
AMBIGUOUS: list[tuple[str, list[str], str]] = [
    (r"tarjeta(s)? de credito|\btarjetas?\b(?! de debito)", CARDS, "tarjeta"),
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
# preguntas que recorren todas las tarjetas ("¿qué tarjetas no cobran membresía?", "la de menor ingreso")
CROSS_CARD = (r"\b(que|cuales|cual|alguna|algunas|ninguna) tarjetas?\b|todas las tarjetas|\bno cobran?\b|sin membresia"
              r"|\b(menor|mayor|mas bajo|mas alto|minimo mas) (ingreso|membresia|tasa|tea|requisito)|\b(mas|menos) (barata|cara|economica)")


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
    found, card_cand = extract_cards(n)
    for pat, pids in ALIASES:
        if re.search(pat, n):
            for p in pids:
                if p not in found:
                    found.append(p)
    amb = None
    if not found and card_cand:
        amb = (card_cand, "tarjeta")
    elif not found:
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
- is_ambiguous=true si piden un dato de producto pero no se sabe cuál (p. ej. "¿cuál es la tasa?" sin producto, o "tarjeta de crédito" sin indicar cuál de las 11 tarjetas).
- Tarjetas: usa el id solo si el nombre identifica una tarjeta ("Visa Oro" -> visa_oro_latam). "La Platinum" sin marca puede ser Visa o American Express: no elijas una.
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


def _options_plan(p: Plan, products: list[str], query: str) -> Plan:
    """Ficha (una búsqueda por producto) + datos vigentes de la API para cada opción."""
    p.product_ids, p.intent, p.action = list(products), "consulta_producto", "execute_flow"
    p.tools = [{"name": "buscar_documentos", "args": {"consulta": query, "product_ids": [x], "top_k": 3,
                                                          "solo_productos": True}}
               for x in products]
    p.tools += [{"name": "consultar_producto", "args": {"product_id": x}} for x in products]
    return p


def _cards_overview(p: Plan, family: list[str], query: str, memory: ConversationMemory) -> Plan:
    """Pregunta general sobre tarjetas: catálogo y cuadro comparativo, más lo específico de la consulta."""
    p.intent, p.action, p.product_ids = "consulta_documental", "execute_flow", []
    p.tools = [
        {"name": "buscar_documentos", "args": {"consulta": query, "product_ids": family}},
        {"name": "buscar_documentos", "args": {"consulta": "cuadro comparativo para elegir una tarjeta de crédito: línea, "
                                                           "ingreso mínimo, TEA de compras y membresía anual",
                                               "product_ids": family, "top_k": 2}},
    ]
    memory.options_offered, memory.options_query = list(family), query
    return p


# "¿Cómo saco la Visa Light?": el nombre de la tarjeta domina la búsqueda y trae su ficha y su FAQ, pero no el
# procedimiento (común a todas las tarjetas). Se agrega una búsqueda fija de los pasos, documentos y canales.
APPLY_WORDS = r"\b(sacar|saco|solicit\w*|pedir|pido|tramit\w*|obten\w*|adquir\w*|afiliar\w*)\b"
HOW_WORDS = r"\b(como|donde|pasos?|canal\w*|documentos?|proceso|tramite|requisitos?)\b"


def _add_apply_steps(p: Plan, text: str, cards: list[str]) -> Plan:
    if cards and re.search(APPLY_WORDS, text) and re.search(HOW_WORDS, text):
        p.tools.append({"name": "buscar_documentos", "args": {
            "consulta": "pasos para sacar o solicitar una tarjeta de crédito: requisitos, documentos y canales",
            "product_ids": cards, "top_k": 3}})
    return p


async def plan(query: str, memory: ConversationMemory, use_llm: bool, run_trace=None) -> Plan:
    pending = memory.pending
    offered, offered_query = memory.options_offered, memory.options_query
    memory.options_offered, memory.options_query = [], ""  # duran un solo turno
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
    # Tarjetas: manda la extracción determinista (el LLM tiende a elegir una marca que el usuario no dijo)
    if any(x in CARDS for x in rp):
        decision.product_ids = [x for x in decision.product_ids if x not in CARDS] + [x for x in rp if x in CARDS]
    elif amb and amb[1] == "tarjeta":
        decision.product_ids = [x for x in decision.product_ids
                                if x not in CARDS or (x in amb[0] and x in memory.product_ids)]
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

    # Respuesta corta que elige una de las opciones presentadas antes ("la platinum")
    chosen, camb = extract_products(query)
    chosen = chosen or (camb[0] if camb and len(camb[0]) <= 3 else [])
    if offered and chosen and set(chosen) <= set(offered) and len(query.split()) <= 6:
        p.standalone_query = f"{offered_query} ({', '.join(PRODUCT_NAMES[x] for x in chosen)})"
        return _options_plan(p, chosen, p.standalone_query)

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

    family = amb[0] if amb else []
    nq = normalize(effective)
    cards_family = bool(amb) and amb[1] == "tarjeta"
    if (decision.intent == "comparacion" and len(pids) < 2 and cards_family and len(family) > 3):
        return _cards_overview(p, family, p.standalone_query, memory)  # "¿cuál tarjeta me conviene?"

    if decision.intent == "comparacion":
        if len(pids) < 2:
            cand = amb[0] if amb else []
            if len(cand) >= 2:
                pids = cand
            else:
                return clarify("¿Qué productos deseas comparar? Indica al menos dos (por ejemplo, Visa Clásica y Visa Oro LATAM Pass).",
                               ["product_ids"])
        p.product_ids = pids
        p.tools = [{"name": "comparar_productos", "args": {"product_ids": pids}}]
        if decision.needs_documents:
            p.tools.insert(0, {"name": "buscar_documentos", "args": {"consulta": p.standalone_query, "product_ids": pids}})
        return p

    # Familia de productos sin especificar ("quiero sacar una tarjeta de crédito"): si la familia es corta,
    # se consulta la ficha y los datos vigentes de cada opción para responder con las alternativas
    # en lugar de buscar sin filtro (que mezclaba secciones irrelevantes y terminaba en derivación).
    general = (not pids and family and decision.intent in ("consulta_documental", "consulta_producto")
               and not re.search(PROCEDURE_TOPICS + r"|debito|perdi|robo", nq))
    rate = bool(re.search(RATE_WORDS, nq))
    # un dato puntual de una familia genérica ("¿cuál es la TEA de la tarjeta?") sigue pidiendo aclaración;
    # en tarjetas con nombre incompleto ("la Platinum": Visa o Amex) se responden ambas opciones
    if general and len(family) <= 3 and (not rate or cards_family):
        memory.options_offered, memory.options_query = list(family), effective
        return _options_plan(p, family, effective)
    # Las 11 tarjetas: panorama desde el catálogo y el cuadro comparativo, y luego se elige una
    choosing = re.search(r"\b(sacar|solicit\w*|quiero|quisiera|requisitos?|necesito|tramit\w*|obten\w*|conviene|recomiend\w*"
                         r"|elegir|escoger|opciones|ofrecen|beneficios)\b", nq)
    if general and cards_family and (re.search(CROSS_CARD, nq) or (choosing and not rate)):
        return _cards_overview(p, family, p.standalone_query, memory)

    if decision.intent == "consulta_producto" or decision.needs_product_data:
        if not pids or (decision.is_ambiguous and len(pids) != 1):
            opts = [PRODUCT_NAMES[x] for x in (amb[0] if amb else pids)] if (amb or pids) else []
            what = "tarjeta de crédito" if cards_family else "producto"
            msg = (f"¿Sobre qué {what} deseas la información? " + ("Opciones: " + ", ".join(opts) + "." if opts else
                   "Por ejemplo: Préstamo Personal, Crédito Hipotecario o Visa Clásica."))
            return clarify(msg, ["product_id"], opts)
        if decision.needs_documents or decision.intent == "consulta_documental":
            p.tools.append({"name": "buscar_documentos", "args": {"consulta": p.standalone_query, "product_ids": pids}})
        for pid in pids[:3]:
            p.tools.append({"name": "consultar_producto", "args": {"product_id": pid}})
        p.intent = "consulta_producto"
        return _add_apply_steps(p, normalize(f"{effective} {p.standalone_query}"), [x for x in pids if x in CARDS])

    # consulta documental (RAG); "tarjeta de crédito" sin cuál prioriza los manuales de tarjetas
    boost = family if cards_family and "debito" not in nq else None
    p.tools = [{"name": "buscar_documentos", "args": {"consulta": p.standalone_query, "product_ids": pids or boost}}]
    cards = [x for x in pids if x in CARDS] or (family if cards_family and "debito" not in nq else [])
    return _add_apply_steps(p, normalize(f"{effective} {p.standalone_query}"), cards)
