"""Observabilidad: trazas OpenTelemetry + registro local por ejecución (latencia, tokens, costo).

- Cada turno del copiloto genera un span raíz `copiloto.turn` y un span hijo por paso
  del pipeline (guardrails, router, retrieval, tools, generación...).
- Los spans se exportan a `logs/otel_spans.jsonl` (siempre) y a **Foundry Tracing** mediante el
  Application Insights conectado al proyecto de Foundry, con `use_microsoft_opentelemetry`, igual que
  en la sesión 11. La connection string se toma de APPLICATIONINSIGHTS_CONNECTION_STRING o se obtiene
  con `az login` a partir de INSIGHTS_SUBSCRIPTION_ID / INSIGHTS_RESOURCE_GROUP / INSIGHTS_APP_NAME.
  También se instrumenta Microsoft Agent Framework, así que las llamadas al LLM aparecen como spans
  GenAI (`chat <modelo>`) con tokens, dentro de la traza de cada turno.
- Además se escribe un registro analítico por ejecución en `logs/runs.jsonl`
  (evidencia para dashboards de calidad, latencia y costo; sesión 15).
"""
from __future__ import annotations

import json
import threading
import time
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, Optional

from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor, SpanExporter, SpanExportResult

from .config import LOGS_DIR, get_settings

LOGS_DIR.mkdir(parents=True, exist_ok=True)
SPANS_FILE = LOGS_DIR / "otel_spans.jsonl"
RUNS_FILE = LOGS_DIR / "runs.jsonl"
_lock = threading.Lock()


class JsonlSpanExporter(SpanExporter):
    """Exportador mínimo de spans a un archivo JSONL local."""

    def export(self, spans):
        with _lock, open(SPANS_FILE, "a", encoding="utf-8") as f:
            for s in spans:
                f.write(json.dumps({
                    "trace_id": format(s.context.trace_id, "032x"),
                    "span_id": format(s.context.span_id, "016x"),
                    "parent_id": format(s.parent.span_id, "016x") if s.parent else None,
                    "name": s.name,
                    "start": s.start_time,
                    "end": s.end_time,
                    "duration_ms": round((s.end_time - s.start_time) / 1e6, 2),
                    "status": s.status.status_code.name,
                    "attributes": {k: (v if isinstance(v, (str, int, float, bool)) else str(v)) for k, v in (s.attributes or {}).items()},
                }, ensure_ascii=False) + "\n")
        return SpanExportResult.SUCCESS

    def shutdown(self):
        pass


_provider_ready = False
TRACING_STATUS: dict[str, Any] = {"foundry": False, "detail": "solo local (logs/otel_spans.jsonl)"}


def _resolve_connection_string(settings) -> str:
    if settings.appinsights_connection_string:
        return settings.appinsights_connection_string
    if not (settings.insights_subscription_id and settings.insights_resource_group and settings.insights_app_name):
        return ""
    from azure.identity import DefaultAzureCredential
    from azure.mgmt.applicationinsights import ApplicationInsightsManagementClient
    client = ApplicationInsightsManagementClient(DefaultAzureCredential(), settings.insights_subscription_id)
    return client.components.get(settings.insights_resource_group, settings.insights_app_name).connection_string


def _init_foundry_tracing(settings) -> bool:
    """Exporta las trazas al Application Insights del proyecto de Foundry (patrón de la sesión 11)."""
    import os
    conn = _resolve_connection_string(settings)
    if not conn:
        TRACING_STATUS["detail"] = "Foundry desactivado: falta APPLICATIONINSIGHTS_CONNECTION_STRING o INSIGHTS_*"
        return False
    # Convenciones GenAI antes de crear clientes/agentes
    os.environ.setdefault("AZURE_EXPERIMENTAL_ENABLE_GENAI_TRACING", "true")
    os.environ.setdefault("OTEL_SEMCONV_STABILITY_OPT_IN", "gen_ai_latest_experimental")
    os.environ.setdefault("OTEL_TRACES_SAMPLER", "always_on")
    from azure.identity import DefaultAzureCredential
    from microsoft.opentelemetry import use_microsoft_opentelemetry
    use_microsoft_opentelemetry(
        enable_azure_monitor=True,
        azure_monitor_connection_string=conn,
        azure_monitor_exporter_credential=DefaultAzureCredential(),
        azure_monitor_enable_live_metrics=False,
        enable_console=False,
        resource=Resource.create({"service.name": "copiloto-bancario"}),
        span_processors=[SimpleSpanProcessor(JsonlSpanExporter())],
        instrumentation_options={
            "agent-framework": {"enabled": True, "agent_id": settings.agent_id, "agent_name": settings.agent_id},
        },
    )
    TRACING_STATUS.update(foundry=True, detail=f"Foundry Tracing vía Application Insights ({settings.insights_app_name or 'connection string'})")
    return True


def _init_tracing():
    global _provider_ready
    if _provider_ready:
        return
    settings = get_settings()
    if settings.foundry_tracing:
        try:
            if _init_foundry_tracing(settings):
                _provider_ready = True
                return
        except Exception as exc:  # sin az login o sin permisos: se sigue solo con trazas locales
            TRACING_STATUS["detail"] = f"Foundry no disponible ({type(exc).__name__}); solo local"
            print(f"[observability] Tracing en Foundry no disponible: {exc}")
    provider = TracerProvider(resource=Resource.create({"service.name": "copiloto-bancario"}))
    provider.add_span_processor(SimpleSpanProcessor(JsonlSpanExporter()))
    try:
        trace.set_tracer_provider(provider)
    except Exception:
        pass
    _provider_ready = True


_init_tracing()
tracer = trace.get_tracer("copiloto-bancario")


def cost_usd(input_tokens: int, output_tokens: int) -> float:
    s = get_settings()
    return input_tokens / 1e6 * s.price_input_per_1m + output_tokens / 1e6 * s.price_output_per_1m


class RunTrace:
    """Acumula pasos, llamadas LLM y herramientas de un turno del copiloto."""

    def __init__(self, query: str, session_id: str):
        self.run_id = str(uuid.uuid4())
        self.session_id = session_id
        self.query = query
        self.started = time.perf_counter()
        self.timestamp = datetime.now(timezone.utc).isoformat()
        self.steps: list[dict] = []
        self.llm_calls: list[dict] = []
        self.tool_calls: list[dict] = []
        self._root_cm = tracer.start_as_current_span("copiloto.turn")
        self.root_span = self._root_cm.__enter__()
        self.root_span.set_attribute("copiloto.run_id", self.run_id)
        self.root_span.set_attribute("copiloto.session_id", session_id)
        self.root_span.set_attribute("copiloto.query", query[:500])
        # Identidad del agente para que Foundry agrupe las trazas (sesión 11)
        agent_id = get_settings().agent_id
        self.root_span.set_attribute("gen_ai.operation.name", "invoke_agent")
        self.root_span.set_attribute("gen_ai.agent.id", agent_id)
        self.root_span.set_attribute("gen_ai.agent.name", agent_id)
        self.root_span.set_attribute("gen_ai.conversation.id", session_id)

    @contextmanager
    def step(self, name: str, **attrs: Any):
        rec: dict[str, Any] = {"step": name, "status": "ok", **attrs}
        t0 = time.perf_counter()
        with tracer.start_as_current_span(f"copiloto.{name}") as span:
            try:
                yield rec
            except Exception as exc:
                rec["status"] = "error"
                rec["error"] = str(exc)
                span.set_status(trace.Status(trace.StatusCode.ERROR, str(exc)))
                raise
            finally:
                rec["latency_ms"] = round((time.perf_counter() - t0) * 1000, 2)
                for k, v in rec.items():
                    if isinstance(v, (str, int, float, bool)):
                        span.set_attribute(f"copiloto.{k}", v)
                    elif v is not None:
                        span.set_attribute(f"copiloto.{k}", json.dumps(v, ensure_ascii=False, default=str)[:2000])
                self.steps.append(rec)

    def add_llm_call(self, purpose: str, model: str, input_tokens: int, output_tokens: int,
                     latency_ms: float, estimated: bool = False):
        c = cost_usd(input_tokens, output_tokens)
        self.llm_calls.append({
            "purpose": purpose, "model": model, "input_tokens": input_tokens,
            "output_tokens": output_tokens, "latency_ms": round(latency_ms, 2),
            "cost_usd": round(c, 6), "tokens_estimated": estimated,
        })
        span = trace.get_current_span()
        span.set_attribute("gen_ai.request.model", model)
        span.set_attribute("gen_ai.usage.input_tokens", input_tokens)
        span.set_attribute("gen_ai.usage.output_tokens", output_tokens)

    def add_tool_call(self, name: str, args: dict, ok: bool, latency_ms: float, result_preview: str,
                      transport: str = "direct"):
        self.tool_calls.append({"tool": name, "args": args, "ok": ok, "latency_ms": round(latency_ms, 2),
                                "transport": transport, "result_preview": result_preview[:600]})

    def finish(self, **extra: Any) -> dict:
        total_ms = round((time.perf_counter() - self.started) * 1000, 2)
        tin = sum(c["input_tokens"] for c in self.llm_calls)
        tout = sum(c["output_tokens"] for c in self.llm_calls)
        summary = {
            "run_id": self.run_id,
            "session_id": self.session_id,
            "timestamp": self.timestamp,
            "query": self.query,
            "latency_ms": total_ms,
            "input_tokens": tin,
            "output_tokens": tout,
            "total_tokens": tin + tout,
            "cost_usd": round(sum(c["cost_usd"] for c in self.llm_calls), 6),
            "n_llm_calls": len(self.llm_calls),
            "steps": self.steps,
            "llm_calls": self.llm_calls,
            "tool_calls": self.tool_calls,
            **extra,
        }
        for k in ("latency_ms", "input_tokens", "output_tokens", "cost_usd"):
            self.root_span.set_attribute(f"copiloto.{k}", summary[k])
        if "action" in extra:
            self.root_span.set_attribute("copiloto.action", str(extra["action"]))
        self._root_cm.__exit__(None, None, None)
        with _lock, open(RUNS_FILE, "a", encoding="utf-8") as f:
            f.write(json.dumps(summary, ensure_ascii=False, default=str) + "\n")
        return summary


def load_runs(limit: Optional[int] = None) -> list[dict]:
    if not RUNS_FILE.exists():
        return []
    with open(RUNS_FILE, encoding="utf-8") as f:
        rows = [json.loads(l) for l in f if l.strip()]
    return rows[-limit:] if limit else rows
