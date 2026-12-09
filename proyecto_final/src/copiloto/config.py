"""Configuración central del copiloto (lee variables de entorno / .env)."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")

DATA_DIR = ROOT / "data"
CORPUS_DIR = DATA_DIR / "corpus"
API_DATA = DATA_DIR / "api" / "productos.json"
GROUND_TRUTH = DATA_DIR / "ground_truth" / "ground_truth.json"
INDEX_DIR = ROOT / "storage" / "chroma"
LOGS_DIR = ROOT / "logs"
REPORTS_DIR = ROOT / "reports"


def _f(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, default))
    except ValueError:
        return default


@dataclass
class Settings:
    # Proveedor LLM: "azure_foundry" (Agent Framework + Entra ID), "openai" o "offline"
    llm_provider: str = field(default_factory=lambda: os.getenv("LLM_PROVIDER", "azure_foundry").strip().lower())
    foundry_endpoint: str = field(default_factory=lambda: os.getenv("FOUNDRY_MODEL_ENDPOINT", ""))
    foundry_deployment: str = field(default_factory=lambda: os.getenv("FOUNDRY_MODEL_DEPLOYMENT", ""))
    foundry_api_key: str = field(default_factory=lambda: os.getenv("FOUNDRY_API_KEY", ""))
    openai_api_key: str = field(default_factory=lambda: os.getenv("OPENAI_API_KEY", ""))
    openai_model: str = field(default_factory=lambda: os.getenv("OPENAI_MODEL", "gpt-4o-mini"))

    # Retrieval
    embedding_model: str = field(default_factory=lambda: os.getenv("EMBEDDING_MODEL", "paraphrase-multilingual-MiniLM-L12-v2"))
    top_k: int = field(default_factory=lambda: int(os.getenv("RETRIEVAL_TOP_K", "4")))
    min_relevance: float = field(default_factory=lambda: _f("RETRIEVAL_MIN_SCORE", 0.45))

    # API simulada de productos (si está vacío se usa en proceso vía ASGI)
    products_api_url: str = field(default_factory=lambda: os.getenv("PRODUCTS_API_URL", "").strip())

    # Transporte de herramientas: "mcp" (Model Context Protocol, por defecto) o "direct" (llamada Python)
    tools_transport: str = field(default_factory=lambda: os.getenv("TOOLS_TRANSPORT", "mcp").strip().lower())
    # Servidor MCP externo (Streamable HTTP). Vacío = servidor MCP en memoria dentro del proceso
    mcp_server_url: str = field(default_factory=lambda: os.getenv("MCP_SERVER_URL", "").strip())

    # Memoria
    memory_window: int = field(default_factory=lambda: int(os.getenv("MEMORY_WINDOW_TURNS", "6")))

    # FinOps: precios por 1M de tokens en USD (ilustrativos, ajustar al contrato real)
    price_input_per_1m: float = field(default_factory=lambda: _f("PRICE_INPUT_PER_1M", 1.25))
    price_output_per_1m: float = field(default_factory=lambda: _f("PRICE_OUTPUT_PER_1M", 10.0))

    # Observabilidad opcional en Azure Monitor / Application Insights
    appinsights_connection_string: str = field(default_factory=lambda: os.getenv("APPLICATIONINSIGHTS_CONNECTION_STRING", ""))
    # Tracing en Foundry (como en la sesión 11): Application Insights conectado al proyecto de Foundry.
    # Si no hay connection string, se obtiene con az login a partir de estos datos del recurso.
    foundry_tracing: bool = field(default_factory=lambda: os.getenv("FOUNDRY_TRACING", "true").strip().lower() in ("1", "true", "yes"))
    insights_subscription_id: str = field(default_factory=lambda: os.getenv("INSIGHTS_SUBSCRIPTION_ID", "").strip())
    insights_resource_group: str = field(default_factory=lambda: os.getenv("INSIGHTS_RESOURCE_GROUP", "").strip())
    insights_app_name: str = field(default_factory=lambda: os.getenv("INSIGHTS_APP_NAME", "").strip())
    agent_id: str = field(default_factory=lambda: os.getenv("OTEL_AGENT_ID", "copiloto-bancario"))

    @property
    def model_name(self) -> str:
        if self.llm_provider == "azure_foundry":
            return self.foundry_deployment or "azure-foundry"
        if self.llm_provider == "openai":
            return self.openai_model
        return "offline-rules"


def get_settings() -> Settings:
    return Settings()
