"""Frontend web del Copiloto Bancario Aurora: API del agente + interfaz de chat.

Ejecutar desde la raíz del proyecto:
    python app/web/server.py            # abre http://localhost:8080

La interfaz muestra solo las respuestas del agente. La telemetría (latencia, tokens,
costo, herramientas y trazas) se sigue registrando en Azure Application Insights /
Foundry y en logs/.
"""
from __future__ import annotations

import os
import sys
import threading
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from contextlib import asynccontextmanager  # noqa: E402

from fastapi import FastAPI, HTTPException  # noqa: E402
from fastapi.concurrency import run_in_threadpool  # noqa: E402
from fastapi.responses import FileResponse  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402
from pydantic import BaseModel, Field  # noqa: E402

from copiloto.copilot import Copilot  # noqa: E402  (importarlo inicializa el tracing hacia Azure)
from copiloto.observability import TRACING_STATUS  # noqa: E402

STATIC = Path(__file__).parent / "static"
SESSION_TTL_S = 60 * 60  # una hora sin uso
MAX_SESSIONS = 200



@asynccontextmanager
async def lifespan(_app):
    # Carga el índice, el modelo de embeddings y el handshake MCP antes de la primera pregunta.
    await run_in_threadpool(Copilot)
    yield


app = FastAPI(title="Copiloto Bancario Aurora", docs_url=None, redoc_url=None, lifespan=lifespan)
app.mount("/static", StaticFiles(directory=STATIC), name="static")

_sessions: dict[str, tuple[Copilot, float]] = {}
_session_locks: dict[str, threading.Lock] = {}
_lock = threading.Lock()


class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    session_id: str | None = None


class ChatOut(BaseModel):
    session_id: str
    answer: str
    action: str


def _get_copilot(session_id: str | None) -> tuple[str, Copilot, threading.Lock]:
    now = time.time()
    with _lock:
        for sid in [s for s, (_, t) in _sessions.items() if now - t > SESSION_TTL_S]:
            _sessions.pop(sid, None)
            _session_locks.pop(sid, None)
        if session_id and session_id in _sessions:
            cop = _sessions[session_id][0]
        else:
            if len(_sessions) >= MAX_SESSIONS:
                oldest = min(_sessions, key=lambda s: _sessions[s][1])
                _sessions.pop(oldest, None)
                _session_locks.pop(oldest, None)
            session_id = uuid.uuid4().hex[:8]
            cop = Copilot(session_id=session_id)
        _sessions[session_id] = (cop, now)
        lock = _session_locks.setdefault(session_id, threading.Lock())
    return session_id, cop, lock


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok", "tracing": TRACING_STATUS["detail"]}


@app.post("/api/chat", response_model=ChatOut)
def chat(body: ChatIn) -> ChatOut:
    sid, cop, lock = _get_copilot(body.session_id)
    with lock:  # una pregunta a la vez por conversación (la memoria es por sesión)
        try:
            resp = cop.ask_sync(body.message.strip())
        except Exception as exc:  # el detalle queda en los logs/trazas, no en la interfaz
            raise HTTPException(status_code=500, detail="No pude procesar la consulta. Intenta de nuevo.") from exc
    return ChatOut(session_id=sid, answer=resp["answer"], action=resp["action"])


@app.post("/api/reset")
def reset(body: dict | None = None) -> dict:
    sid = (body or {}).get("session_id")
    with _lock:
        _sessions.pop(sid, None)
        _session_locks.pop(sid, None)
    return {"ok": True}


if __name__ == "__main__":
    import uvicorn

    port = int(os.getenv("WEB_PORT", "8080"))
    print(f"Copiloto Aurora en http://localhost:{port} (la primera carga tarda ~1-2 min)")
    uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning")
