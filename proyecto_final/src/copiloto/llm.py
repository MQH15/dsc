"""Capa de acceso al LLM.

Proveedor por defecto: Azure AI Foundry usando Microsoft Agent Framework
(`agent_framework.openai.OpenAIChatClient` + `DefaultAzureCredential`), igual que en los
laboratorios del curso. Alternativas: OpenAI (API key) u "offline" (sin LLM: el copiloto usa
router por reglas y redacción extractiva, útil para pruebas reproducibles sin costo).
"""
from __future__ import annotations

import json
import time
from functools import lru_cache
from typing import Any, Optional, Type

from pydantic import BaseModel

from .config import get_settings


class LLMUnavailable(RuntimeError):
    pass


def _estimate_tokens(text: str) -> int:
    try:
        import tiktoken
        return len(tiktoken.get_encoding("o200k_base").encode(text))
    except Exception:
        return max(1, len(text) // 4)


@lru_cache(maxsize=1)
def _chat_client():
    s = get_settings()
    from agent_framework.openai import OpenAIChatClient

    if s.llm_provider == "azure_foundry":
        if not s.foundry_endpoint or not s.foundry_deployment:
            raise LLMUnavailable("Faltan FOUNDRY_MODEL_ENDPOINT / FOUNDRY_MODEL_DEPLOYMENT en .env")
        if s.foundry_api_key:
            return OpenAIChatClient(model=s.foundry_deployment, base_url=s.foundry_endpoint, api_key=s.foundry_api_key)
        from azure.identity import DefaultAzureCredential
        return OpenAIChatClient(model=s.foundry_deployment, base_url=s.foundry_endpoint,
                                credential=DefaultAzureCredential())
    if s.llm_provider == "openai":
        if not s.openai_api_key:
            raise LLMUnavailable("Falta OPENAI_API_KEY en .env")
        return OpenAIChatClient(model=s.openai_model, api_key=s.openai_api_key)
    raise LLMUnavailable("LLM_PROVIDER=offline")


def llm_available() -> bool:
    if get_settings().llm_provider == "offline":
        return False
    try:
        _chat_client()
        return True
    except Exception:
        return False


async def complete(
    purpose: str,
    instructions: str,
    prompt: str,
    run_trace=None,
    response_format: Optional[Type[BaseModel]] = None,
) -> tuple[Any, dict]:
    """Ejecuta un agente de Agent Framework de un solo turno y registra uso en la traza.

    Devuelve (texto o instancia pydantic, usage) .
    """
    from agent_framework import Agent

    s = get_settings()
    agent = Agent(client=_chat_client(), name=f"copiloto_{purpose}", instructions=instructions)
    t0 = time.perf_counter()
    if response_format is not None:
        resp = await agent.run(prompt, options={"response_format": response_format})
    else:
        resp = await agent.run(prompt)
    latency = (time.perf_counter() - t0) * 1000

    usage = getattr(resp, "usage_details", None) or {}
    tin = usage.get("input_token_count") if isinstance(usage, dict) else getattr(usage, "input_token_count", None)
    tout = usage.get("output_token_count") if isinstance(usage, dict) else getattr(usage, "output_token_count", None)
    estimated = False
    if not tin or not tout:
        estimated = True
        tin = tin or _estimate_tokens(instructions + prompt)
        tout = tout or _estimate_tokens(resp.text or "")
    info = {"input_tokens": int(tin), "output_tokens": int(tout), "latency_ms": latency, "estimated": estimated}
    if run_trace is not None:
        run_trace.add_llm_call(purpose, s.model_name, int(tin), int(tout), latency, estimated)

    if response_format is not None:
        value = getattr(resp, "value", None)
        if value is None:
            txt = (resp.text or "").strip().removeprefix("```json").removesuffix("```").strip()
            value = response_format.model_validate(json.loads(txt))
        return value, info
    return resp.text, info
