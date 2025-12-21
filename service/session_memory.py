from dataclasses import dataclass, field
from typing import Optional, Dict, Any
from datetime import datetime

_SESSION_STORE: Dict[str, "SessionState"] = {}

@dataclass
class SessionState:
    client: Optional[str] = None
    analysis_type: Optional[str] = None
    date_window: Optional[Dict[str, Any]] = None
    plan: Optional[Dict[str, Any]] = None
    last_query: Optional[str] = None
    last_facts_llm: Optional[Dict[str, Any]] = None
    updated_at: datetime = field(default_factory=datetime.utcnow)


def get_session_state(session_key: str) -> SessionState:
    return _SESSION_STORE.get(session_key, SessionState())


def update_session_state(session_key: str, **kwargs) -> None:
    state = _SESSION_STORE.get(session_key) or SessionState()
    for k, v in kwargs.items():
        setattr(state, k, v)
    state.updated_at = datetime.utcnow()
    _SESSION_STORE[session_key] = state


def reset_session_state(session_key: str) -> None:
    _SESSION_STORE.pop(session_key, None)
