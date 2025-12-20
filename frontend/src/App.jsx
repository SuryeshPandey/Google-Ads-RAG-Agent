import React, { useEffect, useMemo, useRef, useState } from "react";
import { Send, Loader2 } from "lucide-react";
import { motion } from "framer-motion";
import ChatMessage from "./components/ChatMessage";
import Sidebar from "./components/Sidebar";
import Typewriter from "./components/Typewriter";
import { analyze, ping } from "./lib/api";
import { loadSessions, saveSessions, newSessionName, uid } from "./lib/sessionStore";

export default function App() {
  const [state, setState] = useState(loadSessions);
  const [query, setQuery] = useState("");
  const [loading, setLoading] = useState(false);
  const [streaming, setStreaming] = useState(false);
  const chatContainerRef = useRef(null);

  // Ensure at least one session
  useEffect(() => {
    if (!state.activeId) {
      const id = uid();
      setState({
        activeId: id,
        sessions: { [id]: { name: newSessionName(), messages: [] } },
      });
    }
  }, []);

  // Persist to localStorage
  useEffect(() => saveSessions(state), [state]);

  const active = useMemo(
    () => state.sessions[state.activeId] || { name: "", messages: [] },
    [state]
  );

  // ✅ Smooth auto-scroll to bottom
  useEffect(() => {
    if (!chatContainerRef.current) return;
    const container = chatContainerRef.current;
    container.scrollTo({
      top: container.scrollHeight,
      behavior: "smooth",
    });
  }, [active.messages.length, loading, streaming]);

  // Ping backend health on load
  useEffect(() => {
    ping().catch(() => {});
  }, []);

  const newSession = () => {
    const id = uid();
    setState((s) => ({
      activeId: id,
      sessions: { ...s.sessions, [id]: { name: newSessionName(), messages: [] } },
    }));
  };

  const selectSession = (id) => setState((s) => ({ ...s, activeId: id }));

  const deleteSession = (id) => {
    setState((s) => {
      const ns = { ...s.sessions };
      delete ns[id];
      const first = Object.keys(ns)[0] || null;
      return { activeId: first, sessions: ns };
    });
  };

  const pushMsg = (role, content, payload = null) => {
    setState((s) => {
      const cur = s.sessions[s.activeId];
      const nm = {
        ...cur,
        messages: [...cur.messages, { role, content, payload }],
      };
      return { ...s, sessions: { ...s.sessions, [s.activeId]: nm } };
    });
  };

  const updateLastAssistant = (content) => {
    setState((s) => {
      const cur = s.sessions[s.activeId];
      const msgs = [...cur.messages];
      const idx = msgs.length - 1;
      if (idx >= 0 && msgs[idx].role === "assistant") {
        msgs[idx] = { ...msgs[idx], content };
      }
      const nm = { ...cur, messages: msgs };
      return { ...s, sessions: { ...s.sessions, [s.activeId]: nm } };
    });
  };

  const send = async () => {
    const q = query.trim();
    if (!q || loading) return;

    setQuery("");
    pushMsg("user", q);
    setLoading(true);

    try {
      const data = await analyze(q); // backend call
      pushMsg("assistant", "", data.payload || []);
      setStreaming(true);

      const text = data.answer_markdown || "";
      let i = 0;

      // Typewriter effect
      const step = () => {
        i += Math.max(1, Math.floor(text.length / 120));
        if (i >= text.length) {
          updateLastAssistant(text);
          setStreaming(false);
        } else {
          updateLastAssistant(text.slice(0, i));
          requestAnimationFrame(step);
        }
      };
      requestAnimationFrame(step);
    } catch (e) {
      pushMsg("assistant", "❌ Error: could not connect to backend.");
    } finally {
      setLoading(false);
    }
  };

  const handleKey = (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      send();
    }
  };

  return (
    <div className="h-screen w-screen bg-gray-50 text-gray-900 flex overflow-hidden">
      {/* Sidebar */}
      <Sidebar
        sessions={state.sessions}
        activeId={state.activeId}
        onNew={newSession}
        onSelect={selectSession}
        onDelete={deleteSession}
      />

      {/* Chat Section */}
      <div className="flex-1 flex flex-col">
        {/* Header */}
        <header className="bg-white border-b border-gray-200 p-4 sticky top-0 z-20">
          <div className="max-w-5xl mx-auto flex items-center justify-between">
            <div className="font-semibold text-lg">Per4mance Guru — Ads RAG Analyst</div>
            <div className="text-xs text-gray-500">{active.name}</div>
          </div>
        </header>

        {/* Chat Messages */}
        <main
          ref={chatContainerRef}
          className="flex-1 overflow-y-auto px-4 sm:px-6 py-6 scroll-smooth bg-gray-50"
        >
          <div className="max-w-4xl mx-auto space-y-6">
            {active.messages.map((m, i) => (
              <motion.div
                key={i}
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.2 }}
                className={`flex ${
                  m.role === "user" ? "justify-end" : "justify-start"
                }`}
              >
                {streaming && i === active.messages.length - 1 && m.role === "assistant" ? (
                  <div className="max-w-3xl px-5 py-4 rounded-2xl shadow-sm bg-white border border-gray-200 text-gray-800">
                    <Typewriter text={m.content} speed={120} />
                  </div>
                ) : (
                  <ChatMessage role={m.role} content={m.content} payload={m.payload} />
                )}
              </motion.div>
            ))}

            {(loading || streaming) && (
              <div className="flex justify-center text-gray-400">
                <Loader2 className="animate-spin w-5 h-5" />
              </div>
            )}
          </div>
        </main>

        {/* Message Input */}
        <footer className="bg-white border-t border-gray-200 p-4 sticky bottom-0">
          <div className="max-w-4xl mx-auto flex gap-3">
            <textarea
              className="flex-1 border rounded-xl p-3 text-sm resize-none focus:ring-2 focus:ring-blue-500 focus:outline-none shadow-sm"
              rows={1}
              placeholder="Ask me something like 'Compare last week vs this week across devices...'"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              onKeyDown={handleKey}
            />
            <button
              onClick={send}
              disabled={loading}
              className={`rounded-xl px-4 py-2 flex items-center justify-center transition-colors duration-150 ${
                loading
                  ? "bg-blue-400 cursor-not-allowed"
                  : "bg-blue-600 hover:bg-blue-700"
              } text-white shadow-sm`}
            >
              {loading ? (
                <Loader2 className="w-4 h-4 animate-spin" />
              ) : (
                <Send className="w-4 h-4" />
              )}
            </button>
          </div>
        </footer>
      </div>
    </div>
  );
}
