"""Telemetría del Copiloto (Lab 6): tracer de OpenTelemetry y atributos comunes de los spans.

Este módulo NO configura el exportador. La configuración de clase (`use_microsoft_opentelemetry` hacia el
Application Insights compartido `insightscourse`) se ejecuta UNA sola vez en el notebook, antes de crear los clientes
y el agente. `trace.get_tracer()` devuelve un tracer "proxy": los spans que se creen después de esa configuración
salen por el exportador de Azure Monitor, aunque este módulo se haya importado antes.

Solo se registra información 100 % sintética (Banco Horizonte es ficticio). Los textos largos se recortan en la
telemetría; el contexto completo se conserva dentro del agente y del RAG.
"""

from __future__ import annotations

import time

from opentelemetry import trace

tracer = trace.get_tracer("copiloto-tarjetas-monitoring")

# Se completan desde el notebook con configurar(...)
CONTEXTO = {"agent_name": "CopilotoTarjetasHorizonte", "team_id": "GRUPO_XX"}

MAX_TEXTO_ATRIBUTO = 1200   # respuestas y salidas de tools
MAX_TEXTO_CHUNK = 600       # contenido de cada chunk recuperado


def configurar(agent_name: str, team_id: str) -> None:
    CONTEXTO.update(agent_name=agent_name, team_id=team_id)


def atributos_base(span) -> None:
    """Identidad del agente y del equipo: permite filtrar las trazas en 'Agents' de Application Insights."""
    span.set_attribute("gen_ai.agent.name", CONTEXTO["agent_name"])
    span.set_attribute("course.team", CONTEXTO["team_id"])


def recortar(texto, maximo: int = MAX_TEXTO_ATRIBUTO) -> str:
    texto = "" if texto is None else str(texto)
    return texto if len(texto) <= maximo else texto[:maximo] + " …[recortado]"


def marcar_error(span, exc: Exception, atributo_estado: str) -> None:
    span.record_exception(exc)
    span.set_status(trace.Status(trace.StatusCode.ERROR, str(exc)))
    span.set_attribute(atributo_estado, "error")


def duracion_ms(inicio: float) -> float:
    return round((time.perf_counter() - inicio) * 1000, 2)


def trace_id_actual() -> str | None:
    """Trace ID (32 hex) del span activo; en Application Insights es el `operation_Id`."""
    contexto = trace.get_current_span().get_span_context()
    return format(contexto.trace_id, "032x") if contexto.is_valid else None
