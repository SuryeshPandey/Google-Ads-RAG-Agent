// frontend/src/lib/api.js
export async function analyze(queryOrPayload) {
    const payload =
      typeof queryOrPayload === "string"
        ? { query: queryOrPayload }
        : queryOrPayload;
  
    try {
      const res = await fetch("/api/analyze", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify(payload),
      });
  
      const data = await res.json();
      if (!res.ok || data.ok === false) {
        throw new Error(data.error || data.detail || "Backend error");
      }
      return normalizeResponse(data);
    } catch (err) {
      return {
        answer_markdown: `⚠️ ${err.message}`,
        payload: [],
      };
    }
  }
  
  export async function ping() {
    const r = await fetch("/api/healthz");
    return r.json();
  }
  
  function normalizeResponse(data) {
    if (data.mode === "freeform") {
      return {
        answer_markdown: data.answer_markdown || data.echo || "(no answer)",
        payload: [],
      };
    }
  
    if (data.mode === "structured") {
      return {
        answer_markdown:
          "### Structured Trend Result\n```json\n" +
          JSON.stringify(data.summary || data, null, 2) +
          "\n```",
        payload: Array.isArray(data.data) ? data.data : [],
      };
    }
  
    if (data.mode === "chat") {
      return {
        answer_markdown: data.answer_markdown || "(no chat response)",
        payload: [],
      };
    }
  
    return {
      answer_markdown: "```json\n" + JSON.stringify(data, null, 2) + "\n```",
      payload: [],
    };
  }
  