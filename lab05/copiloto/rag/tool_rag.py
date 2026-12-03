"""Tool RAG del Copiloto: buscar_documentos (RAG del Lab 3 convertido en Tool en el Lab 4, D-017).

Código EXTRAÍDO SIN CAMBIOS DE LÓGICA del notebook del Lab 4 (labs/lab04-tools-simuladas/01_tools_copiloto_tarjetas.ipynb,
§1.3 `recuperar_fragmentos` y §5.A `buscar_documentos_politica` / `buscar_documentos`). Mismo nombre, descripción,
parámetros, política de recuperación (3 vigentes + 1 no vigente) y contrato de respuesta.

Único agregado (Lab 5, D-022), dentro de la tool existente y sin duplicarla:
- `registro_tools.append({"tool_name": "buscar_documentos", "arguments": ...})` en la lista compartida de api.py.
- `registro_fragmentos`: los fragmentos que la tool DEVOLVIÓ al agente (evidencia `retrieved_contexts` de Groundedness).

Uso: `configurar(coleccion, cliente_embeddings, ...)` una vez y luego registrar `buscar_documentos` en el agente.
"""

from __future__ import annotations

import json
import time
from datetime import datetime
from typing import Annotated

from agent_framework import tool
from agent_framework.exceptions import AgentFrameworkException
from azure.core.exceptions import ClientAuthenticationError
from pydantic import Field

from copiloto.api_productos import api

CATEGORIAS_POR_DEFECTO = ("politicas", "procedimientos", "productos", "tarifas")

_ESTADO: dict = {"coleccion": None, "cliente_embeddings": None, "top_k": 3, "top_k_no_vigentes": 1,
                 "categorias_validas": sorted(CATEGORIAS_POR_DEFECTO), "registrar_error": None}

# Lab 5: fragmentos devueltos por buscar_documentos (se vacía con .clear() antes de cada caso)
registro_fragmentos: list[dict] = []


def configurar(coleccion, cliente_embeddings, top_k: int = 3, top_k_no_vigentes: int = 1,
               categorias_validas=CATEGORIAS_POR_DEFECTO, registrar_error=None) -> None:
    """Conecta la tool con la colección de ChromaDB y el cliente de embeddings del notebook."""
    _ESTADO.update(coleccion=coleccion, cliente_embeddings=cliente_embeddings, top_k=top_k,
                   top_k_no_vigentes=top_k_no_vigentes, categorias_validas=sorted(categorias_validas),
                   registrar_error=registrar_error)


def _registrar_error(paso, error):
    if _ESTADO["registrar_error"] is not None:
        _ESTADO["registrar_error"](paso, error)
    else:
        print(f"{paso} falló: {type(error).__name__}: {error}")


async def embeber(textos, paso="embeddings"):
    """Vectoriza textos con el deployment de embeddings. Devuelve la lista de vectores o None."""
    if _ESTADO["cliente_embeddings"] is None:
        raise RuntimeError("tool_rag no configurado: llamar a tool_rag.configurar(...) antes de usarlo.")
    try:
        resultado = await _ESTADO["cliente_embeddings"].get_embeddings(textos)
    except (AgentFrameworkException, ClientAuthenticationError) as error:
        _registrar_error(paso, error)
        return None
    return [list(item.vector) for item in resultado]


async def recuperar_fragmentos(pregunta: str, categoria: str | None = None, top_k: int | None = None,
                               vigente: bool | None = None):
    coleccion = _ESTADO["coleccion"]
    top_k = _ESTADO["top_k"] if top_k is None else top_k
    if coleccion is None or coleccion.count() == 0:
        return []
    embedding = await embeber([pregunta], paso=f"embedding de la pregunta: {pregunta[:40]}")
    if not embedding:
        return []
    parametros = {"query_embeddings": [embedding[0]], "n_results": min(top_k, coleccion.count()),
                  "include": ["documents", "metadatas", "distances"]}
    filtros = [f for f in ({"categoria": categoria} if categoria is not None else None,
                           {"vigente": vigente} if vigente is not None else None) if f]
    if filtros:
        parametros["where"] = filtros[0] if len(filtros) == 1 else {"$and": filtros}
    resultados = coleccion.query(**parametros)
    return [{"id": i, "text": t, "metadata": m, "distancia": d} for i, t, m, d in zip(
        resultados["ids"][0], resultados["documents"][0], resultados["metadatas"][0], resultados["distances"][0])]


async def buscar_documentos_politica(pregunta: str, categoria: str | None = None) -> dict:
    """Lógica de la Tool RAG: validaciones + política de recuperación del Lab 3. Se prueba sin el agente."""
    categorias_validas = _ESTADO["categorias_validas"]
    if not isinstance(pregunta, str) or not pregunta.strip():
        return {"estado": "ERROR", "mensaje": "La pregunta no puede estar vacía.", "sugerencias": [], "datos": None}
    if categoria is not None and categoria not in categorias_validas:
        return {"estado": "ERROR", "mensaje": f"Categoría '{categoria}' no válida.", "sugerencias": categorias_validas,
                "datos": None}
    fragmentos = await recuperar_fragmentos(pregunta, categoria=categoria, top_k=_ESTADO["top_k"], vigente=True)
    if _ESTADO["top_k_no_vigentes"]:
        fragmentos += await recuperar_fragmentos(pregunta, categoria=categoria, top_k=_ESTADO["top_k_no_vigentes"],
                                                 vigente=False)
    if not fragmentos:
        return {"estado": "NO_ENCONTRADO", "mensaje": "No se encontraron documentos relacionados.", "sugerencias": [],
                "datos": []}
    datos = [{"id": f["id"], "fuente": f["metadata"]["fuente"], "doc_id": f["metadata"]["doc_id"],
              "version": f["metadata"]["version"], "vigente": f["metadata"]["vigente"],
              "seccion": f["metadata"]["seccion"], "distancia": round(f["distancia"], 4), "texto": f["text"]}
             for f in fragmentos]
    return {"estado": "OK",
            "mensaje": (f"{len(datos)} fragmentos. Verifica que contengan el dato exacto: una alta similitud no "
                        "garantiza la respuesta. Los fragmentos NO VIGENTES solo sirven para advertir."),
            "sugerencias": [], "datos": datos}


@tool(
    name="buscar_documentos",
    description="Busca en los documentos oficiales (ficticios) de Banco Horizonte: fichas de producto, tarifarios, "
                "procedimientos y políticas. Úsala para documentos requeridos, procedimientos (bloqueo, reclamo, "
                "aumento de línea, pagos, cancelación), políticas de atención, condiciones y vigencia de un documento.",
    approval_mode="never_require",
)
async def buscar_documentos(
    pregunta: Annotated[str, Field(description="Consulta autocontenida: incluye la tarjeta y el tema aunque se hayan "
                                               "mencionado antes en la conversación.")],
    categoria: Annotated[str | None, Field(description="Filtro opcional: tarifas, productos, procedimientos o "
                                                       "politicas. Omitir si no hay certeza.")] = None,
) -> str:
    api.registro_tools.append({"tool_name": "buscar_documentos",
                               "arguments": {"pregunta": pregunta, "categoria": categoria}})  # Lab 5
    inicio = time.perf_counter()
    resultado = await buscar_documentos_politica(pregunta, categoria)
    registro_fragmentos.extend(resultado["datos"] or [])  # Lab 5: lo que efectivamente recibió el agente
    api.REGISTRO_INVOCACIONES.append({
        "timestamp": datetime.now().isoformat(timespec="seconds"), "tool": "buscar_documentos",
        "params": {"pregunta": pregunta, "categoria": categoria}, "estado": resultado["estado"],
        "latencia_ms": round((time.perf_counter() - inicio) * 1000, 2)})
    print(f"[Tool ejecutada] buscar_documentos: {pregunta[:60]} (categoria={categoria}) → {resultado['estado']}")
    return json.dumps(resultado, ensure_ascii=False)
