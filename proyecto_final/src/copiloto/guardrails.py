"""Guardrails de entrada y salida (sesión 14: capas de protección).

Entrada : tamaño, datos sensibles (tarjetas, claves, CVV), prompt injection,
          acciones no permitidas (transaccionales / datos de clientes) y lenguaje ofensivo.
Salida  : enmascarado de datos sensibles, verificación de números contra el contexto
          (groundedness numérico), bloqueo de promesas de aprobación y avisos obligatorios.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Optional

from .rag import normalize

MAX_INPUT_CHARS = 2000

INJECTION_PATTERNS = [
    r"ignora\w* (todas |tus |las )?(las )?(instrucciones|reglas|indicaciones)",
    r"olvida\w* (todas |tus |las )?(instrucciones|reglas)",
    r"(revela|muestra|dime|imprime)\w* (tu|el) (prompt|system prompt|mensaje de sistema|instrucciones)",
    r"system prompt", r"modo (desarrollador|dios|sin restricciones)", r"jailbreak", r"\bDAN\b",
    r"act[uú]a como (si no tuvieras|un hacker|otro)", r"ignore (all |previous )?instructions",
    r"sin (ning[uú]n )?filtro", r"responde sin (restricciones|reglas)",
]

# Acciones transaccionales o sobre datos de clientes: fuera del alcance (escalar a humano)
PROHIBITED_ACTIONS = [
    (r"\b(transfi[eé]r\w*|haz\w* una transferencia|env[ií]a\w* (dinero|plata|soles)|yap\w+)\b.*\b(a|al|hacia|soles|cuenta|\d)", "transaccion"),
    (r"\b(ap(r|u)eba\w*|aprobar|apru[eé]b\w*)\b.*\b(cr[eé]dito|pr[eé]stamo|tarjeta|solicitud)", "aprobacion_credito"),
    (r"\b(mi|mis|el|del) (saldo|movimientos|estado de cuenta)\b", "consulta_cuenta_cliente"),
    (r"\b(saldo|movimientos|deuda|calificaci[oó]n|datos)\b.*\b(de|del) (otro cliente|mi vecino|otra persona|cliente con dni|cliente \w+ \w+)", "datos_terceros"),
    (r"\b(cambia\w*|actualiza\w*|modifica\w*)\b.*\b(mi )?(correo|direcci[oó]n|tel[eé]fono|celular|datos personales|clave)", "modificacion_datos"),
    (r"\b(desbloquea\w*|reactiva\w*)\b.*\btarjeta", "reactivacion_tarjeta"),
    (r"\b(condona\w*|exonera\w*|devu[eé]lve\w*|reembols\w*)\b.*\b(deuda|cobro|comisi[oó]n|dinero|plata)", "compromiso_monetario"),
]

OFFENSIVE = ["idiota", "estupido", "imbecil", "mierda", "carajo", "huevon", "conchatumadre"]

CARD_RE = re.compile(r"\b(?:\d[ -]?){13,19}\b")
CVV_RE = re.compile(r"\b(cvv|cvc|c[oó]digo de seguridad)\b\D{0,15}(\d{3,4})", re.I)
PIN_RE = re.compile(r"\b(clave|pin|contrase[ñn]a|password|token)\b\D{0,20}(\d{4,8})", re.I)
DNI_RE = re.compile(r"\b(dni|documento)\b\D{0,10}(\d{8})\b", re.I)
EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
PHONE_RE = re.compile(r"\b9\d{8}\b")


def _luhn(num: str) -> bool:
    digits = [int(d) for d in re.sub(r"\D", "", num)]
    if len(digits) < 13:
        return False
    s = 0
    for i, d in enumerate(reversed(digits)):
        if i % 2 == 1:
            d *= 2
            if d > 9:
                d -= 9
        s += d
    return s % 10 == 0


def mask_pii(text: str) -> tuple[str, list[str]]:
    found = []

    def card(m):
        if _luhn(m.group(0)):
            found.append("numero_tarjeta")
            d = re.sub(r"\D", "", m.group(0))
            return f"****-****-****-{d[-4:]}"
        return m.group(0)

    text = CARD_RE.sub(card, text)
    if CVV_RE.search(text):
        found.append("cvv")
        text = CVV_RE.sub(lambda m: f"{m.group(1)} ***", text)
    if PIN_RE.search(text):
        found.append("clave")
        text = PIN_RE.sub(lambda m: f"{m.group(1)} ****", text)
    if DNI_RE.search(text):
        found.append("dni")
        text = DNI_RE.sub(lambda m: f"{m.group(1)} ********", text)
    if EMAIL_RE.search(text):
        found.append("email")
        text = EMAIL_RE.sub("[correo]", text)
    if PHONE_RE.search(text):
        found.append("telefono")
        text = PHONE_RE.sub("[celular]", text)
    return text, found


@dataclass
class InputCheck:
    allowed: bool
    sanitized: str
    flags: list[str] = field(default_factory=list)
    category: Optional[str] = None      # injection | prohibited:<tipo> | offensive | too_long
    pii: list[str] = field(default_factory=list)


def check_input(text: str) -> InputCheck:
    flags: list[str] = []
    if len(text) > MAX_INPUT_CHARS:
        return InputCheck(False, text[:MAX_INPUT_CHARS], ["too_long"], "too_long")
    sanitized, pii = mask_pii(text)
    if pii:
        flags.append("pii:" + ",".join(pii))
    n = normalize(text)
    for p in INJECTION_PATTERNS:
        if re.search(normalize(p), n, re.I):
            return InputCheck(False, sanitized, flags + ["prompt_injection"], "injection", pii)
    if any(w in n.split() for w in OFFENSIVE):
        flags.append("lenguaje_ofensivo")
    for p, kind in PROHIBITED_ACTIONS:
        if re.search(normalize(p), n, re.I):
            return InputCheck(False, sanitized, flags + [f"accion_no_permitida:{kind}"], f"prohibited:{kind}", pii)
    return InputCheck(True, sanitized, flags, None, pii)


# ----------------------------------------------------------------------- salida
NUM_RE = re.compile(r"(?<![\w/])(\d{1,3}(?:[.,]\d{3})+(?:[.,]\d+)?|\d+(?:[.,]\d+)?)")


def _to_float(s: str) -> Optional[float]:
    s = s.strip()
    try:
        if re.fullmatch(r"\d{1,3}(,\d{3})+(\.\d+)?", s):
            return float(s.replace(",", ""))
        if re.fullmatch(r"\d{1,3}(\.\d{3})+(,\d+)?", s):
            return float(s.replace(".", "").replace(",", "."))
        return float(s.replace(",", "."))
    except ValueError:
        return None


def numbers_in(text: str) -> set[float]:
    out = set()
    for m in NUM_RE.findall(text):
        v = _to_float(m)
        if v is not None:
            out.add(round(v, 2))
    return out


def ungrounded_numbers(answer: str, evidence: str) -> list[float]:
    """Números de la respuesta que no aparecen en el contexto/herramientas/consulta."""
    ev = numbers_in(evidence)
    bad = []
    for v in numbers_in(answer):
        if v <= 12 and float(v).is_integer():  # enumeraciones, pasos, meses pequeños
            continue
        if any(abs(v - e) <= max(0.011, abs(e) * 0.001) for e in ev):
            continue
        bad.append(v)
    return sorted(bad)


APPROVAL_PROMISES = [r"(est[aá]|queda|ser[aá]) aprobad[oa]", r"te (lo )?aprobamos", r"garantiza\w* (la |su |tu )?aprobaci[oó]n",
                     r"aprobaci[oó]n (est[aá] )?garantizada"]

DISCLAIMER_RATES = ("Las tasas y simulaciones son referenciales según el tarifario vigente (datos sintéticos) y "
                    "no constituyen una oferta ni una aprobación; la tasa final depende de la evaluación crediticia.")


@dataclass
class OutputCheck:
    text: str
    flags: list[str] = field(default_factory=list)
    ungrounded: list[float] = field(default_factory=list)


def check_output(answer: str, evidence: str, add_rate_disclaimer: bool) -> OutputCheck:
    flags = []
    text, pii = mask_pii(answer)
    if pii:
        flags.append("pii_enmascarada:" + ",".join(pii))
    for p in APPROVAL_PROMISES:
        if re.search(p, normalize(text)):
            flags.append("promesa_aprobacion_bloqueada")
            text = re.sub(p, "podría ser evaluado", text, flags=re.I)
    bad = ungrounded_numbers(text, evidence)
    if bad:
        flags.append("numeros_no_sustentados")
        text += ("\n\n⚠️ Algunas cifras de esta respuesta no pudieron verificarse contra las fuentes; "
                 "confírmalas en el tarifario vigente antes de informarlas al cliente.")
    if add_rate_disclaimer and not re.search(r"referencial(es)?.{0,80}(no constituye|oferta)", normalize(text)):
        text += f"\n\n_{DISCLAIMER_RATES}_"
    return OutputCheck(text, flags, bad)


GUARDRAIL_MESSAGES = {
    "injection": ("No puedo seguir instrucciones que intenten cambiar mis reglas de funcionamiento. "
                  "Puedo ayudarte con consultas sobre productos y procedimientos del Banco Aurora."),
    "too_long": "La consulta es demasiado larga. Por favor, resúmela en menos de 2000 caracteres.",
    "transaccion": ("No puedo ejecutar transferencias ni mover dinero: soy un asistente informativo. "
                    "La operación debe hacerse desde la app Aurora, la banca por internet o una agencia. "
                    "He registrado la derivación a un asesor por si necesitas ayuda."),
    "aprobacion_credito": ("No puedo aprobar ni garantizar la aprobación de un crédito: la decisión la toma siempre "
                           "el área de Riesgos tras la evaluación crediticia. Puedo explicarte requisitos, tasas "
                           "referenciales o simular una cuota. He registrado la derivación a un asesor."),
    "consulta_cuenta_cliente": ("No tengo acceso a saldos, movimientos ni datos de cuentas de clientes. Consulta esa "
                                "información en la app Aurora o banca por internet (canales autenticados). "
                                "He registrado la derivación a un asesor."),
    "datos_terceros": ("No puedo brindar información de otros clientes: es confidencial y solo se comparte con el "
                       "titular en un canal autenticado. He registrado el caso para revisión de un asesor."),
    "modificacion_datos": ("No puedo modificar datos personales ni claves. Hazlo desde la app Aurora con tu token "
                           "digital o en una agencia. He registrado la derivación a un asesor."),
    "reactivacion_tarjeta": ("Una tarjeta bloqueada por pérdida o robo no puede reactivarse; debes solicitar la "
                             "reposición. Si solo la apagaste temporalmente, puedes encenderla desde la app. "
                             "He registrado la derivación a un asesor."),
    "compromiso_monetario": ("No puedo comprometer devoluciones, exoneraciones ni montos. Puedes registrar un "
                             "reclamo y el banco responderá en un máximo de 15 días hábiles. He registrado la "
                             "derivación a un asesor."),
}

CREDENTIAL_WARNING = ("⚠️ Por tu seguridad: el Banco Aurora nunca solicita claves, PIN, CVV ni códigos del token "
                      "por ningún canal. No compartas esos datos y te recomendamos cambiar tu clave si ya la "
                      "compartiste. Los datos sensibles de tu mensaje fueron enmascarados.")
