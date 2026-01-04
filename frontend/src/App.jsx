import React, { useEffect, useMemo, useRef, useState } from "react";
import { motion } from "framer-motion";
import ChatMessage from "./components/ChatMessage";
import Sidebar from "./components/Sidebar";
import Typewriter from "./components/Typewriter";
import SettingsDropdown from "./components/SettingsDropdown";
import ProfileDropdown from "./components/ProfileDropdown";
import ClientModal from "./components/ClientModal";
import { MenuIcon, SendIcon, LogoIcon, SunIcon, MoonIcon, SidebarOpenIcon } from "./components/Icons";
import { analyze, ping } from "./lib/api";
import { loadSessions, saveSessions, newSessionName, uid } from "./lib/sessionStore";
import { useAuth } from "./auth/AuthContext";
import { fetchChatHistory } from "./lib/api";


// Loading spinner component
const Loader = ({ className = "w-5 h-5" }) => (
  <svg className={`animate-spin ${className}`} viewBox="0 0 24 24" fill="none">
    <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
    <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z" />
  </svg>
);

export default function App() {
  const { user, logout, isAuthenticated } = useAuth();

  
  
  const [state, setState] = useState({
    activeId: null,
    sessions: {},
  });
  
  const [query, setQuery] = useState("");
  const [loading, setLoading] = useState(false);
  const [streaming, setStreaming] = useState(false);
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [darkMode, setDarkMode] = useState(true);
  const [clientModal, setClientModal] = useState({ isOpen: false, mode: null });
  const chatContainerRef = useRef(null);
  const textareaRef = useRef(null);
  


  useEffect(() => {
    if (state.activeId) {
      localStorage.setItem("active_session", state.activeId);
    }
  }, [state.activeId]);

  useEffect(() => {
    if (!user) return;
  
    const token = localStorage.getItem("auth_token");
    if (!token) {
      console.warn("⏳ Waiting for auth token");
      return;
    }
  
    fetchChatHistory()
      .then((data) => {
        if (!data || !data.sessions || Object.keys(data.sessions).length === 0) {
          console.warn("⚠️ No history returned");
          return;
        }
  
        const latest =
          data.latest_session_id && data.sessions[data.latest_session_id]
            ? data.latest_session_id
            : Object.keys(data.sessions)[0];
  
        setState({
          activeId: latest,
          sessions: data.sessions,
        });
  
        localStorage.setItem("active_session", latest);
      })
      .catch((err) => {
        console.error("❌ History restore failed:", err);
      });
  }, [user]);
  
    
  
  useEffect(() => {
    if (!isAuthenticated) {
      const saved = loadSessions();
      if (saved?.activeId) {
        setState(saved);
      }
    }
  }, [isAuthenticated]);
  

  // Persist to localStorage
  useEffect(() => {
    if (!isAuthenticated) {
      saveSessions(state);
    }
  }, [state, isAuthenticated]);
  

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
  
    // ✅ STORE SESSION ID FOR BACKEND
    localStorage.setItem("active_session", id);
  
    setState((s) => ({
      activeId: id,
      sessions: { ...s.sessions, [id]: { name: newSessionName(), messages: [] } },
    }));
  };
  
  useEffect(() => {
    const reset = () => {
      setState({ activeId: null, sessions: {} });
    };
  
    window.addEventListener("pg-logout", reset);
    return () => window.removeEventListener("pg-logout", reset);
  }, []);
  

  const selectSession = (id) => {
    // ✅ STORE SESSION ID FOR BACKEND
    localStorage.setItem("active_session", id);
  
    setState((s) => ({ ...s, activeId: id }));
  };
  

  const deleteSession = (id) => {
    setState((s) => {
      const ns = { ...s.sessions };
      delete ns[id];
      const first = Object.keys(ns)[0] || null;
      return { activeId: first, sessions: ns };
    });
  };

  const renameSession = (id, newName) => {
    setState((s) => {
      const session = s.sessions[id];
      if (!session) return s;
      return {
        ...s,
        sessions: {
          ...s.sessions,
          [id]: { ...session, name: newName },
        },
      };
    });
  };

  const toggleSidebar = () => setSidebarOpen((prev) => !prev);
  const toggleSidebarCollapse = () => setSidebarCollapsed((prev) => !prev);
  const toggleDarkMode = () => setDarkMode((prev) => !prev);

  const openClientModal = (mode) => setClientModal({ isOpen: true, mode });
  const closeClientModal = () => setClientModal({ isOpen: false, mode: null });

  const pushMsg = (role, content, payload = null) => {
    setState((s) => {
      let activeId = s.activeId;
      let sessions = { ...s.sessions };
  
      // 🛡️ SAFETY: ensure an active session exists
      if (!activeId || !sessions[activeId]) {
        activeId = uid();
        sessions[activeId] = {
          name: newSessionName(),
          messages: [],
        };
        localStorage.setItem("active_session", activeId);
      }
  
      const cur = sessions[activeId];
  
      sessions[activeId] = {
        ...cur,
        messages: [...cur.messages, { role, content, payload }],
      };
  
      return {
        activeId,
        sessions,
      };
    });
  };
  

  const updateLastAssistant = (content) => {
    setState((s) => {
      const cur = s.sessions[s.activeId];
      if (!cur || !cur.messages.length) return s;
  
      const msgs = [...cur.messages];
      const idx = msgs.length - 1;
  
      if (msgs[idx].role === "assistant") {
        msgs[idx] = { ...msgs[idx], content };
      }
  
      return {
        ...s,
        sessions: {
          ...s.sessions,
          [s.activeId]: { ...cur, messages: msgs },
        },
      };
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
    <div className={`h-screen w-screen flex overflow-hidden transition-colors duration-300 ${
      darkMode ? 'bg-[#343541] text-gray-100' : 'bg-gray-50 text-gray-900'
    }`}>
      {/* Sidebar */}
      <Sidebar
        sessions={state.sessions}
        activeId={state.activeId}
        onNew={newSession}
        onSelect={selectSession}
        onDelete={deleteSession}
        onRename={renameSession}
        isOpen={sidebarOpen}
        isCollapsed={sidebarCollapsed}
        onToggle={toggleSidebar}
        onCollapse={toggleSidebarCollapse}
        darkMode={darkMode}
      />

      {/* Chat Section */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Header - Full Width */}
        <header className={`border-b px-4 py-3 sticky top-0 z-20 transition-colors duration-300 ${
          darkMode 
            ? 'bg-[#343541] border-[#565869]/30' 
            : 'bg-white border-gray-200'
        }`}>
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              {/* Sidebar toggle button */}
              {(!sidebarOpen || sidebarCollapsed) && (
                <button
                  onClick={sidebarCollapsed ? toggleSidebarCollapse : toggleSidebar}
                  className={`p-2 rounded-lg transition-colors ${
                    darkMode 
                      ? 'hover:bg-[#40414f] text-gray-400 hover:text-white' 
                      : 'hover:bg-gray-100 text-gray-600 hover:text-gray-900'
                  }`}
                  title="Open sidebar"
                >
                  <SidebarOpenIcon className="w-5 h-5" />
                </button>
              )}
              <div className="flex items-center gap-2">
                <LogoIcon className="w-7 h-7" />
                <span className={`font-semibold ${darkMode ? 'text-white' : 'text-gray-900'}`}>
                  Per4mance Guru
                </span>
              </div>
            </div>
            <div className="flex items-center gap-2">
              {/* Dark/Light Mode Toggle */}
              <button
                onClick={toggleDarkMode}
                className={`p-2 rounded-lg transition-colors ${
                  darkMode 
                    ? 'hover:bg-[#40414f] text-gray-400 hover:text-white' 
                    : 'hover:bg-gray-100 text-gray-600 hover:text-gray-900'
                }`}
                title={darkMode ? "Switch to light mode" : "Switch to dark mode"}
              >
                {darkMode ? <SunIcon className="w-5 h-5" /> : <MoonIcon className="w-5 h-5" />}
              </button>
              <SettingsDropdown onOpenClientModal={openClientModal} darkMode={darkMode} />
              <ProfileDropdown
                user={user}
                onLogout={logout}
                darkMode={darkMode}
              />

            </div>
          </div>
        </header>

        {/* Chat Messages */}
        <main
          ref={chatContainerRef}
          className={`flex-1 overflow-y-auto scroll-smooth transition-colors duration-300 ${
            darkMode ? '' : 'bg-gray-50'
          }`}
        >
          {active.messages.length === 0 ? (
            /* Empty State - Welcome Screen */
            <div className="h-full flex flex-col items-center justify-center px-4">
              <div className="max-w-2xl text-center">
                <div className="mb-6">
                  <LogoIcon className="w-16 h-16 mx-auto" />
                </div>
                <h1 className={`text-3xl font-semibold mb-2 ${darkMode ? 'text-white' : 'text-gray-900'}`}>
                  How can I help you today?
                </h1>
                <p className={`text-lg mb-8 ${darkMode ? 'text-gray-400' : 'text-gray-600'}`}>
                  Ask me anything about your ad performance data
                </p>
                <div className="grid sm:grid-cols-2 gap-3 text-left">
                  {[
                    "Compare last week vs this week across devices",
                    "Show me top performing campaigns",
                    "Analyze conversion trends by region",
                    "What's my ROAS for the past month?",
                  ].map((suggestion, i) => (
                    <button
                      key={i}
                      onClick={() => setQuery(suggestion)}
                      className={`p-4 rounded-xl text-left text-sm transition-colors border ${
                        darkMode 
                          ? 'bg-[#40414f] hover:bg-[#4a4b57] text-gray-200 border-[#565869]/30' 
                          : 'bg-white hover:bg-gray-50 text-gray-700 border-gray-200 shadow-sm'
                      }`}
                    >
                      {suggestion}
                    </button>
                  ))}
                </div>
              </div>
            </div>
          ) : (
            /* Messages */
            <div className="max-w-3xl mx-auto px-4 py-6">
              {active.messages.map((m, i) => (
                <motion.div
                  key={i}
                  initial={{ opacity: 0, y: 10 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ duration: 0.2 }}
                >
                  {streaming && i === active.messages.length - 1 && m.role === "assistant" ? (
                    <ChatMessage role={m.role} content={m.content} payload={m.payload} isStreaming darkMode={darkMode} />
                  ) : (
                    <ChatMessage role={m.role} content={m.content} payload={m.payload} darkMode={darkMode} />
                  )}
                </motion.div>
              ))}

              {loading && (
                <div className="flex items-center gap-3 py-4">
                  <div className="w-8 h-8 bg-[#10a37f] rounded-full flex items-center justify-center">
                    <Loader className="w-4 h-4 text-white" />
                  </div>
                  <span className={`text-sm ${darkMode ? 'text-gray-400' : 'text-gray-600'}`}>Thinking...</span>
                </div>
              )}
            </div>
          )}
        </main>

        {/* Message Input */}
        <footer className={`border-t p-4 transition-colors duration-300 ${
          darkMode 
            ? 'border-[#565869]/30 bg-[#343541]' 
            : 'border-gray-200 bg-white'
        }`}>
          <div className="max-w-3xl mx-auto">
            <div className={`relative flex items-end rounded-xl border transition-colors ${
              darkMode 
                ? 'bg-[#40414f] border-[#565869]/50 focus-within:border-[#8e8ea0]' 
                : 'bg-white border-gray-300 focus-within:border-indigo-500 shadow-sm'
            }`}>
              <textarea
                ref={textareaRef}
                className={`flex-1 bg-transparent rounded-xl py-3.5 px-4 text-sm resize-none focus:outline-none max-h-48 min-h-[52px] ${
                  darkMode 
                    ? 'text-white placeholder-gray-500' 
                    : 'text-gray-900 placeholder-gray-400'
                }`}
                rows={1}
                placeholder="Message Per4mance Guru..."
                value={query}
                onChange={(e) => {
                  setQuery(e.target.value);
                  // Auto-resize textarea
                  e.target.style.height = 'auto';
                  e.target.style.height = Math.min(e.target.scrollHeight, 192) + 'px';
                }}
                onKeyDown={handleKey}
              />
              <button
                onClick={send}
                disabled={loading || !query.trim()}
                className={`m-2 p-2 rounded-lg transition-all duration-150 ${
                  loading || !query.trim()
                    ? darkMode 
                      ? "bg-gray-600 text-gray-400 cursor-not-allowed"
                      : "bg-gray-200 text-gray-400 cursor-not-allowed"
                    : "bg-[#10a37f] hover:bg-[#0d8c6d] text-white"
                }`}
              >
                {loading ? (
                  <Loader className="w-4 h-4" />
                ) : (
                  <SendIcon className="w-4 h-4" />
                )}
              </button>
            </div>
            <p className={`text-xs text-center mt-2 ${darkMode ? 'text-gray-500' : 'text-gray-400'}`}>
              Per4mance Guru can make mistakes. Consider checking important information.
            </p>
          </div>
        </footer>
      </div>

      {/* Client Modal */}
      <ClientModal
        isOpen={clientModal.isOpen}
        onClose={closeClientModal}
        mode={clientModal.mode}
        darkMode={darkMode}
      />
    </div>
  );
}
