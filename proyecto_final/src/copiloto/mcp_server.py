"""Servidor MCP del copiloto: expone las 7 herramientas de la allowlist vía Model Context Protocol.

Sigue el patrón de la sesión 5 del curso (FastMCP + Streamable HTTP). El copiloto lo consume
de dos formas, según la configuración:

* En memoria (por defecto): el cliente MCP se conecta al objeto servidor dentro del mismo proceso,
  pero cada llamada pasa por el protocolo MCP completo (initialize, tools/list, tools/call).
* Como servicio aparte: con MCP_SERVER_URL=http://127.0.0.1:8002/mcp en el .env, tras levantarlo con

      .venv\\Scripts\\python.exe -m copiloto.mcp_server          (desde src\\)
      .venv\\Scripts\\python.exe src\\copiloto\\mcp_server.py      (desde la raíz)

Los parámetros se validan contra el JSON Schema que FastMCP genera a partir de las firmas.
"""
from __future__ import annotations

import logging
import sys
from pathlib import Path
from typing import Annotated, Any, Optional

if __package__ in (None, ""):  # ejecución directa como script
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    __package__ = "copiloto"

from fastmcp import FastMCP
from pydantic import Field

from copiloto import tools as T

# Los errores de herramientas (p. ej. validación) se devuelven al cliente MCP y quedan en la traza;
# no hace falta imprimir el traceback completo en la consola del servidor.
logging.getLogger("fastmcp").setLevel(logging.CRITICAL)

mcp = FastMCP(
    "CopilotoBancario",
    instructions="Herramientas de solo lectura del Banco Aurora (ficticio): base documental, "
                 "catálogo de productos, simuladores y derivación a asesor.",
    mask_error_details=False,
)


@mcp.tool
async def buscar_documentos(
    consulta: Annotated[str, Field(description="Consulta en lenguaje natural")],
    product_ids: Annotated[Optional[list[str]], Field(description="Filtrar por productos")] = None,
    top_k: Annotated[Optional[int], Field(ge=1, le=10)] = None,
    consulta_original: Annotated[Optional[str], Field(description="Consulta original del usuario")] = None,
    solo_productos: Annotated[bool, Field(description="Devolver solo fragmentos de los product_ids indicados")] = False,
) -> Any:
    """Busca fragmentos relevantes en la base documental (productos, procedimientos y políticas)."""
    return await T.buscar_documentos(consulta, product_ids, top_k, consulta_original, solo_productos)


@mcp.tool
async def consultar_producto(product_id: Annotated[str, Field(description="Ej. prestamo_personal")]) -> Any:
    """Obtiene tasas, comisiones y condiciones vigentes de un producto."""
    return await T.consultar_producto(product_id)


@mcp.tool
async def comparar_productos(product_ids: Annotated[list[str], Field(min_length=2)]) -> Any:
    """Compara las características de dos o más productos."""
    return await T.comparar_productos(product_ids)


@mcp.tool
async def simular_cuota(product_id: str, monto: float, plazo_meses: int) -> Any:
    """Simula la cuota mensual (método francés) de un crédito."""
    return await T.simular_cuota(product_id, monto, plazo_meses)


@mcp.tool
async def tasa_plazo_fijo(plazo_dias: int, monto: Optional[float] = None) -> Any:
    """Devuelve la TREA y el interés estimado de un depósito a plazo fijo."""
    return await T.tasa_plazo_fijo(plazo_dias, monto)


@mcp.tool
async def listar_productos(
    categoria: Annotated[Optional[str], Field(description="cuentas, inversiones, tarjetas, creditos o negocios")] = None,
) -> Any:
    """Lista los productos disponibles, opcionalmente por categoría."""
    return await T.listar_productos(categoria)


@mcp.tool
async def derivar_a_asesor(motivo: str) -> Any:
    """Registra una derivación a un asesor humano (simulada)."""
    return await T.derivar_a_asesor(motivo)


if __name__ == "__main__":
    import os
    port = int(os.getenv("MCP_PORT", "8002"))
    mcp.run(transport="http", host="127.0.0.1", port=port)
