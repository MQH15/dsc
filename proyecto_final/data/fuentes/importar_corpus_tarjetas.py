"""Convierte el corpus de tarjetas v2 (Banco Horizonte) al formato del corpus del copiloto (Banco Aurora).

Uso: python data/fuentes/importar_corpus_tarjetas.py data/fuentes/corpus_tarjetas_v2 data/corpus
- Renombra el banco ficticio (Horizonte -> Aurora) y los códigos (HZ-TC-* -> TC-*, códigos de tarjeta -> product_id de la API).
- Agrega el front matter que usa el indexador (doc_id, titulo, tipo, categoria, product_id, version, vigencia).
- Convierte en secciones "## " lo que el indexador no troceaba: el detalle por tarjeta, las preguntas del FAQ
  y los términos del glosario.
- Alinea el límite de endeudamiento con la política general del banco (POL-EVA-001: 40 %).
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

SRC, DST = Path(sys.argv[1]), Path(sys.argv[2])

CARDS = {
    "HZ-TC-VISA-LIGHT": "visa_light",
    "HZ-TC-VISA-CLASICA-LP": "visa_clasica_latam",
    "HZ-TC-VISA-CLASICA": "visa_clasica",
    "HZ-TC-VISA-ORO-LP": "visa_oro_latam",
    "HZ-TC-VISA-PLATINUM-LP": "visa_platinum_latam",
    "HZ-TC-VISA-SIGNATURE-LP": "visa_signature_latam",
    "HZ-TC-VISA-INFINITE-LP": "visa_infinite_latam",
    "HZ-TC-AMEX-CLASICA-LP": "amex_clasica_latam",
    "HZ-TC-AMEX-ORO-LP": "amex_oro_latam",
    "HZ-TC-AMEX-PLATINUM-LP": "amex_platinum_latam",
    "HZ-TC-AMEX-BLACK-LP": "amex_black_latam",
}
TIPOS = {"01": "producto", "02": "tarifario", "03": "contrato", "04": "manual", "05": "procedimiento",
         "06": "manual", "07": "manual", "08": "manual", "09": "procedimiento", "10": "politica",
         "11": "manual", "12": "manual", "13": "manual", "14": "manual", "15": "faq", "16": "glosario"}

manifest = {d["doc_id"]: d for d in json.loads((SRC / "manifest.json").read_text(encoding="utf-8"))}


def rename(text: str) -> str:
    for code, pid in CARDS.items():  # códigos de tarjeta (los más largos primero por el orden del dict)
        text = text.replace(code, pid)
    text = re.sub(r"HZ-TC-(\d\d-[A-Z-]*[A-Z])", r"TC-\1", text)
    text = text.replace("bancohorizonte", "bancoaurora").replace("Horizonte", "Aurora")
    # política general de endeudamiento del banco (POL-EVA-001)
    text = text.replace("menor o igual al 50%", "menor o igual al 40% (política general POL-EVA-001)")
    text = text.replace("Nivel de endeudamiento total máximo de 50% del ingreso neto",
                        "Nivel de endeudamiento total máximo de 40% del ingreso neto (POL-EVA-001)")
    return text


for path in sorted((SRC / "md").glob("HZ-TC-*.md")):
    raw = path.read_text(encoding="utf-8")
    meta = manifest[path.stem]
    num = path.stem.split("-")[2]
    doc_id = "TC-" + path.stem.split("HZ-TC-")[1]
    body = rename(raw)
    lines = body.splitlines()
    title = lines[0].lstrip("# ").strip()
    # quitar encabezado de metadatos y la nota de fuente; se reemplazan por front matter y nota estándar
    rest = [l for l in lines[1:] if not l.startswith("**Banco Aurora** · Documento")
            and not l.startswith("> Banco Aurora - documento ficticio")]
    text = "\n".join(rest).strip("\n")

    if num == "01":  # "### Tarjeta" -> "## Tarjeta" (una sección por tarjeta)
        text = re.sub(r"^## Detalle por tarjeta\s*\n", "", text, flags=re.M)
        text = re.sub(r"^### ", "## ", text, flags=re.M)
        # una frase de contexto para que la tabla se recupere ante "¿qué tarjeta me conviene?"
        text = text.replace("## Cuadro comparativo\n\n", "## Cuadro comparativo\n\nCuadro comparativo para elegir una "
                            "tarjeta de crédito: línea, ingreso mínimo, TEA de compras, membresía anual y programa de "
                            "beneficios de las 11 tarjetas.\n\n")
    elif num == "15":  # FAQ: cada pregunta es una sección
        text = re.sub(r"^### ", "## ", text, flags=re.M)
    elif num == "16":  # glosario: términos agrupados por inicial (definiciones de una línea son fragmentos muy cortos)
        terms = re.findall(r"^\*\*([^*]+?):\*\*\s*(.+)$", text, flags=re.M)
        groups = [("A a C", "abc"), ("D a L", "defghijkl"), ("M a P", "mnop"), ("Q a Z", "qrstuvwxyz")]
        text = "\n\n".join(
            f"## Términos de la {label}\n\n" + "\n".join(f"- **{t}:** {d}" for t, d in terms
                                                         if t[0].lower().translate(str.maketrans("áéíóú", "aeiou")) in letters)
            for label, letters in groups)

    pids = ", ".join(CARDS[c] for c in meta["product_id"])
    fm = (f"---\ndoc_id: {doc_id}\ntitulo: {title}\ntipo: {TIPOS[num]}\ncategoria: tarjetas\n"
          f"product_id: {pids}\nversion: \"{meta['version']}\"\nvigencia: {meta['effective_date']}\n---\n\n"
          f"# {title}\n\n> Documento sintético elaborado para fines académicos. Banco Aurora es una entidad ficticia.\n\n")
    out = DST / f"{doc_id}.md"
    out.write_text(fm + text.strip() + "\n", encoding="utf-8")
    print(out.name, len(re.findall(r"^## ", text, flags=re.M)), "secciones")
