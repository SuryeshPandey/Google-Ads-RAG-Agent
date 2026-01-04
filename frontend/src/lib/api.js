// frontend/src/lib/api.js

/**
 * Helper: build headers with auth token (if present)
 */
function buildHeaders() {
  const token = localStorage.getItem("auth_token");

  return {
    "Content-Type": "application/json",
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
  };
}

/**
 * Analyze query (main chat endpoint)
 */
export async function analyze(queryOrPayload) {
  const payload =
  typeof queryOrPayload === "string"
    ? { query: queryOrPayload, session_id: localStorage.getItem("active_session") }
    : queryOrPayload;


  try {
    const res = await fetch("/api/analyze", {
      method: "POST",
      headers: buildHeaders(),
      body: JSON.stringify(payload),
    });

    const data = await res.json();

    if (!res.ok || data.ok === false) {
      throw new Error(data.error || data.detail || "Backend error");
    }

    return normalizeResponse(data);
  } catch (err) {
    console.error("❌ analyze() failed:", err);
    return {
      answer_markdown: `⚠️ ${err.message}`,
      payload: [],
    };
  }
}

/**
 * Health check
 */
export async function ping() {
  const res = await fetch("/api/healthz", {
    headers: buildHeaders(),
  });
  return res.json();
}

/**
 * Normalize backend responses to frontend contract
 */
function normalizeResponse(data) {
  // Human / chat mode
  if (data.mode === "chat" || data.mode === "human_chat") {
    return {
      answer_markdown: data.answer_markdown || "(no response)",
      payload: [],
    };
  }

  // Structured / analytics mode
  if (data.mode === "structured") {
    return {
      answer_markdown:
        "### Structured Result\n```json\n" +
        JSON.stringify(data.summary || data, null, 2) +
        "\n```",
      payload: Array.isArray(data.data) ? data.data : [],
    };
  }

  // Fallback (debug / raw)
  return {
    answer_markdown:
      "```json\n" + JSON.stringify(data, null, 2) + "\n```",
    payload: [],
  };
}
// frontend/src/lib/api.js

export async function fetchChatHistory() {
  const token = localStorage.getItem("auth_token");
  if (!token) return null;

  const res = await fetch("/api/chat/history", {
    headers: {
      Authorization: `Bearer ${token}`,
    },
  });

  if (res.status === 401) {
    return null; // auth not ready yet
  }

  if (!res.ok) {
    throw new Error("Failed to fetch history");
  }

  return res.json();
}
