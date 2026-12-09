"""Herramientas del copiloto (allowlist, validación de parámetros, timeouts y registro).

Todas las herramientas son de SOLO LECTURA o de bajo riesgo (nivel "permitido" de la
sesión 14). El copiloto no tiene herramientas para mover dinero, consultar cuentas de
clientes ni aprobar créditos: esas acciones quedan fuera de su alcance por diseño.
"""
from __future__ import annotations

import asyncio
import json
import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable, Optional

import httpx

from .api_productos import app as products_app, _catalogo
from .config import get_settings
from .rag import get_retriever

TOOL_TIMEOUT_S = 8.0
VALID_PRODUCTS = set(_catalogo()["productos"].keys())


@dataclass
class ToolResult:
    tool: str
    args: dict
    ok: bool
    data: Any = None
    error: Optional[str] = None
    latency_ms: float = 0.0
    transport: str = "direct"

    def preview(self) -> str:
        payload = self.data if self.ok else {"error": self.error}
        return json.dumps(payload, ensure_ascii=False, default=str)


def _client() -> httpx.AsyncClient:
    url = get_settings().products_api_url
    if url:  # API levantada como servicio (uvicorn)
        return httpx.AsyncClient(base_url=url, timeout=TOOL_TIMEOUT_S)
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=products_app), base_url="http://api-simulada",
                             timeout=TOOL_TIMEOUT_S)


async def _api(method: str, path: str, **kw) -> Any:
    async with _client() as c:
        r = await c.request(method, path, **kw)
        if r.status_code >= 400:
            detail = r.json().get("detail", r.text) if r.headers.get("content-type", "").startswith("application/json") else r.text
            raise ValueError(f"API {r.status_code}: {detail}")
        return r.json()


def _check_product(pid: str):
    if pid not in VALID_PRODUCTS:
        raise ValueError(f"product_id inválido '{pid}'")


# --------------------------------------------------------------------------- tools
async def buscar_documentos(consulta: str, product_ids: Optional[list[str]] = None, top_k: Optional[int] = None,
                            consulta_original: Optional[str] = None):
    if not consulta or len(consulta) > 1000:
        raise ValueError("consulta vacía o demasiado larga")
    extra = [consulta_original] if consulta_original else None
    return await asyncio.to_thread(get_retriever().search, consulta, top_k, product_ids, extra)


async def consultar_producto(product_id: str):
    _check_product(product_id)
    return await _api("GET", f"/productos/{product_id}")


async def comparar_productos(product_ids: list[str]):
    for p in product_ids:
        _check_product(p)
    return await _api("GET", "/comparar", params={"ids": ",".join(product_ids)})


async def simular_cuota(product_id: str, monto: float, plazo_meses: int):
    _check_product(product_id)
    return await _api("POST", "/simulador/cuota", json={"product_id": product_id, "monto": float(monto),
                                                         "plazo_meses": int(plazo_meses)})


async def tasa_plazo_fijo(plazo_dias: int, monto: Optional[float] = None):
    params = {"plazo_dias": int(plazo_dias)}
    if monto:
        params["monto"] = float(monto)
    return await _api("GET", "/tasa_plazo_fijo", params=params)


async def listar_productos(categoria: Optional[str] = None):
    return await _api("GET", "/productos", params={"categoria": categoria} if categoria else None)


async def derivar_a_asesor(motivo: str):
    """Simula la creación de un ticket de derivación a un asesor humano (human-in-the-loop)."""
    return {"ticket": f"TCK-{uuid.uuid4().hex[:8].upper()}", "motivo": motivo[:200],
            "canal": "Banca por teléfono / agencia", "estado": "registrado (simulado)"}


TOOLS: dict[str, Callable[..., Awaitable[Any]]] = {
    "buscar_documentos": buscar_documentos,
    "consultar_producto": consultar_producto,
    "comparar_productos": comparar_productos,
    "simular_cuota": simular_cuota,
    "tasa_plazo_fijo": tasa_plazo_fijo,
    "listar_productos": listar_productos,
    "derivar_a_asesor": derivar_a_asesor,
}

TOOL_DESCRIPTIONS = {
    "buscar_documentos": "Busca en la base documental (productos, procedimientos, políticas). Args: consulta, product_ids?",
    "consultar_producto": "Obtiene tasas, comisiones y condiciones vigentes de un producto. Args: product_id",
    "comparar_productos": "Compara características de 2+ productos. Args: product_ids (lista)",
    "simular_cuota": "Simula la cuota mensual de un crédito. Args: product_id, monto, plazo_meses",
    "tasa_plazo_fijo": "TREA e interés estimado de un depósito a plazo. Args: plazo_dias, monto?",
    "listar_productos": "Lista productos disponibles. Args: categoria? (cuentas, inversiones, tarjetas, creditos, negocios)",
    "derivar_a_asesor": "Registra una derivación a un asesor humano. Args: motivo",
}


# --------------------------------------------------------------------------- MCP
def _mcp_client():
    """Cliente MCP: servidor externo por Streamable HTTP o el servidor FastMCP en memoria."""
    from fastmcp import Client
    url = get_settings().mcp_server_url
    if url:
        return Client(url, timeout=TOOL_TIMEOUT_S)
    from .mcp_server import mcp as server
    return Client(server, timeout=TOOL_TIMEOUT_S)


def _mcp_payload(result) -> Any:
    sc = result.structured_content
    if isinstance(sc, dict) and set(sc) == {"result"}:
        return sc["result"]
    if sc is not None:
        return sc
    text = "".join(getattr(c, "text", "") for c in result.content)
    try:
        return json.loads(text)
    except ValueError:
        return text


async def _call_via_mcp(name: str, args: dict) -> Any:
    clean = {k: v for k, v in args.items() if v is not None}
    async with _mcp_client() as client:
        result = await client.call_tool(name, clean, raise_on_error=False)
    if result.is_error:
        msg = "".join(getattr(c, "text", "") for c in result.content)
        raise ValueError(msg.split(": ", 1)[-1] if msg.startswith("Error calling tool") else msg)
    return _mcp_payload(result)


async def list_mcp_tools() -> list[dict]:
    """Descubrimiento de herramientas (tools/list) tal como las publica el servidor MCP."""
    async with _mcp_client() as client:
        tools = await client.list_tools()
    return [{"name": t.name, "description": t.description, "input_schema": t.input_schema} for t in tools]


def tools_transport() -> str:
    return "mcp" if get_settings().tools_transport == "mcp" else "direct"


async def run_tool(name: str, args: dict, run_trace=None) -> ToolResult:
    """Ejecuta una herramienta de la allowlist con timeout y registro en la traza.

    La allowlist se aplica aquí, antes de cualquier llamada: el servidor MCP solo recibe
    herramientas permitidas. Con TOOLS_TRANSPORT=mcp la llamada viaja por el protocolo MCP.
    """
    t0 = time.perf_counter()
    transport = tools_transport()
    if name not in TOOLS:
        res = ToolResult(name, args, False, error="Herramienta no permitida (fuera de la allowlist)")
    else:
        try:
            call = _call_via_mcp(name, args) if transport == "mcp" else TOOLS[name](**args)
            data = await asyncio.wait_for(call, timeout=TOOL_TIMEOUT_S)
            res = ToolResult(name, args, True, data=data)
        except asyncio.TimeoutError:
            res = ToolResult(name, args, False, error="timeout")
        except Exception as exc:
            res = ToolResult(name, args, False, error=str(exc))
    res.latency_ms = round((time.perf_counter() - t0) * 1000, 2)
    res.transport = transport
    if run_trace is not None:
        run_trace.add_tool_call(name, args, res.ok, res.latency_ms, res.preview(), transport=transport)
    return res
