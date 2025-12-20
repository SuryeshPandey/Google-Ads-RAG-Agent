const KEY = "pg_sessions_v1";

export function loadSessions() {
  try {
    const raw = localStorage.getItem(KEY);
    return raw ? JSON.parse(raw) : { activeId: null, sessions: {} };
  } catch {
    return { activeId: null, sessions: {} };
  }
}

export function saveSessions(state) {
  localStorage.setItem(KEY, JSON.stringify(state));
}

export function newSessionName() {
  const dt = new Date();
  const iso = dt.toISOString().slice(0, 16).replace("T"," ");
  return `Session ${iso}`;
}

export function uid() {
  return Math.random().toString(36).slice(2, 10);
}
