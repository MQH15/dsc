"""Base de conocimiento del Copiloto en ChromaDB local.

Código EXTRAÍDO SIN CAMBIOS DE LÓGICA del notebook del Lab 4 (labs/lab04-tools-simuladas/01_tools_copiloto_tarjetas.ipynb,
§1.2), que a su vez es el del Lab 3: documentos desde el manifest del corpus, chunking por sección
(structure_based_chunking) y colección con embedding_function=None, hnsw cosine y upsert idempotente.
Se mueve a un módulo para que el Lab 5 (y los siguientes) lo IMPORTEN en lugar de copiarlo.
"""

from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path

import chromadb


def normalizar(texto: str) -> str:
    texto = unicodedata.normalize("NFD", (texto or "").lower())
    return "".join(c for c in texto if unicodedata.category(c) != "Mn")


def slug(texto: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", normalizar(texto)).strip("_")


def cargar_documentos(ruta_manifest: str | Path, ruta_corpus_md: str | Path, excluidos: list[str],
                      categoria_por_tipo: dict[str, str]) -> list[dict]:
    manifest = json.loads(Path(ruta_manifest).read_text(encoding="utf-8"))
    documentos = []
    for entrada in manifest:
        if entrada["doc_id"] in excluidos:
            continue
        documentos.append({
            "id": entrada["doc_id"],
            "titulo": entrada["title"],
            "contenido": (Path(ruta_corpus_md) / f"{entrada['doc_id']}.md").read_text(encoding="utf-8"),
            "categoria": categoria_por_tipo[entrada["doc_type"]],
            "tipo_documento": entrada["doc_type"],
            "fuente": Path(entrada["pdf"]).name,
            "product_id": entrada["product_id"][0] if len(entrada["product_id"]) == 1 else "TODAS",
            "version": entrada["version"],
            "vigente": bool(entrada["vigente"]),
            "fecha_vigencia": entrada["effective_date"],
        })
    return documentos


def dividir_por_secciones(contenido: str) -> list[tuple[str, str]]:
    partes = re.split(r"(?m)^## ", contenido)
    return [(p.partition("\n")[0].strip(), p.partition("\n")[2].strip()) for p in partes[1:]]


def partir_por_parrafos(texto: str, maximo: int) -> list[str]:
    bloques, actual = [], ""
    for parrafo in texto.split("\n\n"):
        if actual and len(actual) + len(parrafo) + 2 > maximo:
            bloques.append(actual)
            actual = parrafo
        else:
            actual = f"{actual}\n\n{parrafo}" if actual else parrafo
    return bloques + ([actual] if actual else [])


def structure_based_chunking(documento: dict, max_caracteres: int) -> list[dict]:
    estado = "VIGENTE" if documento["vigente"] else "NO VIGENTE"
    chunks_doc = []
    for seccion, texto_seccion in dividir_por_secciones(documento["contenido"]):
        for parte in partir_por_parrafos(texto_seccion, max_caracteres):
            numero = len(chunks_doc) + 1
            chunks_doc.append({
                "id": f"{documento['id']}_chunk_{numero}",
                "text": (f"Documento: {documento['titulo']} ({documento['id']}, versión {documento['version']}, {estado})\n"
                         f"Sección: {seccion}\n{parte}"),
                "metadata": {
                    "fuente": documento["fuente"], "titulo": documento["titulo"], "categoria": documento["categoria"],
                    "numero_chunk": numero, "doc_id": documento["id"], "tipo_documento": documento["tipo_documento"],
                    "seccion": seccion, "seccion_id": slug(seccion), "product_id": documento["product_id"],
                    "version": documento["version"], "vigente": documento["vigente"],
                    "fecha_vigencia": documento["fecha_vigencia"],
                },
            })
    return chunks_doc


async def construir_coleccion(chunks: list[dict], ruta_chroma: str | Path, nombre_coleccion: str,
                              espacio_distancia: str, embeber):
    """Crea o actualiza la colección (idempotente). `embeber` es la función async del notebook/tool_rag."""
    chroma = chromadb.PersistentClient(path=str(ruta_chroma))
    coleccion = chroma.get_or_create_collection(
        name=nombre_coleccion,
        embedding_function=None,
        configuration={"hnsw": {"space": espacio_distancia}},
    )
    ids_actuales = {chunk["id"] for chunk in chunks}
    obsoletos = sorted(set(coleccion.get(include=[])["ids"]) - ids_actuales)
    if obsoletos:
        coleccion.delete(ids=obsoletos)

    if coleccion.count() != len(chunks):
        textos = [chunk["text"] for chunk in chunks]
        vectores = await embeber(textos, paso="embeddings de los chunks")
        if vectores:
            coleccion.upsert(ids=[c["id"] for c in chunks], documents=textos,
                             metadatas=[c["metadata"] for c in chunks], embeddings=vectores)
    else:
        print("La colección ya tiene todos los chunks: no se vuelven a calcular embeddings.")
    return coleccion
