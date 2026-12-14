"""Memoria de conversación (sesión 3: memoria de corto plazo y compactación).

- Ventana deslizante de los últimos N turnos (contexto conversacional).
- Compactación: los turnos que salen de la ventana se resumen en `summary`.
- Slots de estado: producto(s) en foco, monto, plazo y aclaración pendiente, para
  resolver preguntas de seguimiento ("¿y su tasa?") y respuestas a aclaraciones.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class PendingClarification:
    intent: str
    missing: list[str]
    product_ids: list[str] = field(default_factory=list)
    options: list[str] = field(default_factory=list)
    original_query: str = ""


@dataclass
class ConversationMemory:
    window: int = 6
    turns: list[dict] = field(default_factory=list)
    summary: str = ""
    product_ids: list[str] = field(default_factory=list)
    monto: Optional[float] = None
    plazo_meses: Optional[int] = None
    plazo_dias: Optional[int] = None
    last_intent: Optional[str] = None
    pending: Optional[PendingClarification] = None
    options_offered: list[str] = field(default_factory=list)  # opciones presentadas en el turno anterior
    options_query: str = ""
    compactions: int = 0

    def add(self, role: str, content: str):
        self.turns.append({"role": role, "content": content})
        max_msgs = self.window * 2
        if len(self.turns) > max_msgs:
            overflow = self.turns[:-max_msgs]
            self.turns = self.turns[-max_msgs:]
            self._compact(overflow)

    def _compact(self, old: list[dict]):
        # Compactación determinista y barata: conserva solo las preguntas del usuario
        # (las respuestas se pueden regenerar y suelen ser largas).
        qs = [t["content"][:140] for t in old if t["role"] == "user"]
        if qs:
            self.summary = (self.summary + " | " if self.summary else "") + " | ".join(qs)
            self.summary = self.summary[-1200:]
            self.compactions += 1

    def update_slots(self, product_ids=None, monto=None, plazo_meses=None, plazo_dias=None, intent=None):
        if product_ids:
            self.product_ids = list(product_ids)
        if monto:
            self.monto = monto
        if plazo_meses:
            self.plazo_meses = plazo_meses
        if plazo_dias:
            self.plazo_dias = plazo_dias
        if intent:
            self.last_intent = intent

    def history_text(self, max_turns: int = 6) -> str:
        lines = []
        if self.summary:
            lines.append(f"[Resumen de turnos anteriores] {self.summary}")
        for t in self.turns[-max_turns * 2:]:
            who = "Usuario" if t["role"] == "user" else "Copiloto"
            lines.append(f"{who}: {t['content'][:600]}")
        return "\n".join(lines)

    def state(self) -> dict:
        return {
            "product_ids": self.product_ids, "monto": self.monto, "plazo_meses": self.plazo_meses,
            "plazo_dias": self.plazo_dias, "last_intent": self.last_intent,
            "pending_clarification": self.pending.__dict__ if self.pending else None,
            "turns_in_window": len(self.turns) // 2, "summary": self.summary, "compactions": self.compactions,
        }
