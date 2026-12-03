"""Agente del Copiloto de tarjetas (el mismo de los Labs 2, 3 y 4).

Código EXTRAÍDO SIN CAMBIOS DE LÓGICA del notebook del Lab 4 (labs/lab04-tools-simuladas/01_tools_copiloto_tarjetas.ipynb,
§6.2 `EstrategiaObservable` y `crear_agente`, y `PROMPT_RESUMEN` de su celda Parámetros): MAF `Agent` con
`store=False`, `InMemoryHistoryProvider` (memoria por sesión) y `SummarizationStrategy` (compactación).
El system prompt NO se reconstruye: se lee el archivo versionado que generó el Lab 4 (`prompts/copiloto_v1.2.md`).
"""

from __future__ import annotations

from pathlib import Path

from agent_framework import Agent, InMemoryHistoryProvider, SummarizationStrategy, included_messages

NOMBRE_AGENTE = "CopilotoTarjetasHorizonte"

PROMPT_RESUMEN = """
Resume los mensajes antiguos de una conversación entre un especialista de Banco Horizonte y el Copiloto
de tarjetas de crédito. Conserva SIEMPRE el perfil del cliente que se está atendiendo (tipo de trabajador,
ingreso, antigüedad, edad), la tarjeta de interés, las decisiones tomadas, los resultados de las herramientas
que sigan siendo relevantes y las preguntas pendientes.
Conserva las cifras exactamente como aparecen. Escribe en texto plano, sin Markdown.
Elimina redundancias y no inventes información.
"""


def cargar_prompt(ruta: str | Path) -> tuple[str, str]:
    """Lee un prompt versionado. Devuelve (encabezado de versión, system prompt sin el encabezado)."""
    texto = Path(ruta).read_text(encoding="utf-8")
    if texto.startswith("<!--"):
        encabezado, _, prompt = texto.partition("\n")
        return encabezado, prompt
    return "", texto


class EstrategiaObservable:
    """Envuelve una estrategia de compactación de MAF y registra qué se envía al modelo en cada llamada (Lab 2/3)."""

    def __init__(self, estrategia):
        self.estrategia = estrategia
        self.nombre = type(estrategia).__name__
        self.eventos = []

    @property
    def requires_client_managed_history(self):
        return getattr(self.estrategia, "requires_client_managed_history", False) is True

    async def __call__(self, messages):
        antes = [m for m in included_messages(messages) if str(m.role) != "system"]
        compacto = await self.estrategia(messages)
        despues = [m for m in included_messages(messages) if str(m.role) != "system"]
        self.eventos.append({"mensajes_antes": len(antes), "mensajes_enviados": len(despues),
                             "compacto": bool(compacto),
                             "contexto_enviado": [{"rol": str(m.role), "texto": (m.text or "")[:500]} for m in despues]})
        return compacto


def crear_agente(client, summarizer_client, system_prompt: str, target_count: int, threshold: int, tools=None,
                 nombre: str = NOMBRE_AGENTE, prompt_resumen: str = PROMPT_RESUMEN):
    """El agente del Lab 2/3 (memoria + compactación); desde el Lab 4 recibe además sus Tools."""
    observable = EstrategiaObservable(SummarizationStrategy(
        client=summarizer_client, target_count=target_count, threshold=threshold, prompt=prompt_resumen))
    agente_nuevo = Agent(
        client=client,
        name=nombre,
        instructions=system_prompt,
        tools=tools or [],
        # IMPORTANTE: desactivar la memoria almacenada por la Responses API
        default_options={"store": False},
        context_providers=[InMemoryHistoryProvider("historial", load_messages=True)],
        compaction_strategy=observable,
    )
    return agente_nuevo, observable
