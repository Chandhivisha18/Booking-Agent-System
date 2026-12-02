from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
import os
from threading import RLock


@dataclass
class ConversationState:
    intent: str | None = None
    entities: dict = field(default_factory=dict)
    pending_operation: str | None = None
    missing_fields: list[str] = field(default_factory=list)
    last_booking_id: str | None = None
    last_accessed: datetime = field(
        default_factory=lambda: datetime.now(timezone.utc)
    )


class SessionStore:
    def __init__(self):
        self._states = {}
        self._lock = RLock()
        self._max_idle = timedelta(
            seconds=int(os.getenv("SESSION_MAX_IDLE_SECONDS", "3600"))
        )

    def get(self, session_id):
        with self._lock:
            now = datetime.now(timezone.utc)
            state = self._states.get(session_id)
            if state is None or now - state.last_accessed > self._max_idle:
                state = ConversationState()
                self._states[session_id] = state
            state.last_accessed = now
            return state

    def clear(self, session_id):
        with self._lock:
            self._states.pop(session_id, None)

    def snapshot(self, session_id):
        state = self.get(session_id)
        return ConversationState(
            intent=state.intent,
            entities=state.entities.copy(),
            pending_operation=state.pending_operation,
            missing_fields=state.missing_fields.copy(),
            last_booking_id=state.last_booking_id,
            last_accessed=state.last_accessed
        )


session_store = SessionStore()
