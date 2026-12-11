"""Event loop persistente en un hilo de fondo.

El cliente HTTP asíncrono del LLM se reutiliza entre turnos; si cada turno usara
`asyncio.run`, el loop se cerraría y el cliente quedaría inválido ("Event loop is closed").
El servidor web (endpoints síncronos) y el script de evaluación, así que ejecutan las corrutinas aquí.
"""
from __future__ import annotations

import asyncio
import threading

_loop: asyncio.AbstractEventLoop | None = None
_lock = threading.Lock()


def _get_loop() -> asyncio.AbstractEventLoop:
    global _loop
    with _lock:
        if _loop is None or _loop.is_closed():
            _loop = asyncio.new_event_loop()
            threading.Thread(target=_loop.run_forever, daemon=True, name="copiloto-loop").start()
        return _loop


def run_sync(coro, timeout: float | None = 300):
    return asyncio.run_coroutine_threadsafe(coro, _get_loop()).result(timeout)
