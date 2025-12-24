import React, { useState, useRef, useEffect } from "react";
import {
  NewChatIcon,
  ChatBubbleIcon,
  DotsIcon,
  TrashIcon,
  EditIcon,
  CheckIcon,
  CloseIcon,
  LogoIcon,
  MenuIcon,
  SidebarOpenIcon,
  SidebarCloseIcon,
} from "./Icons";

export default function Sidebar({
  sessions,
  activeId,
  onNew,
  onSelect,
  onDelete,
  onRename,
  isOpen,
  isCollapsed,
  onToggle,
  onCollapse,
  darkMode = true,
}) {
  const items = Object.entries(sessions);
  const [menuOpen, setMenuOpen] = useState(null);
  const [editingId, setEditingId] = useState(null);
  const [editName, setEditName] = useState("");
  const menuRef = useRef(null);
  const inputRef = useRef(null);

  // Close menu when clicking outside
  useEffect(() => {
    const handleClickOutside = (e) => {
      if (menuRef.current && !menuRef.current.contains(e.target)) {
        setMenuOpen(null);
      }
    };
    document.addEventListener("mousedown", handleClickOutside);
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }, []);

  // Focus input when editing
  useEffect(() => {
    if (editingId && inputRef.current) {
      inputRef.current.focus();
      inputRef.current.select();
    }
  }, [editingId]);

  const handleRename = (id) => {
    const session = sessions[id];
    setEditingId(id);
    setEditName(session?.name || "");
    setMenuOpen(null);
  };

  const saveRename = (id) => {
    if (editName.trim() && onRename) {
      onRename(id, editName.trim());
    }
    setEditingId(null);
    setEditName("");
  };

  const cancelRename = () => {
    setEditingId(null);
    setEditName("");
  };

  const handleKeyDown = (e, id) => {
    if (e.key === "Enter") {
      saveRename(id);
    } else if (e.key === "Escape") {
      cancelRename();
    }
  };

  // Group sessions by date
  const groupedSessions = () => {
    const today = new Date();
    const yesterday = new Date(today);
    yesterday.setDate(yesterday.getDate() - 1);
    const lastWeek = new Date(today);
    lastWeek.setDate(lastWeek.getDate() - 7);

    const groups = {
      today: [],
      yesterday: [],
      lastWeek: [],
      older: [],
    };

    items.forEach(([id, session]) => {
      const dateMatch = session.name?.match(/Session (\d{4}-\d{2}-\d{2})/);
      const sessionDate = dateMatch ? new Date(dateMatch[1]) : new Date();
      
      if (sessionDate.toDateString() === today.toDateString()) {
        groups.today.push([id, session]);
      } else if (sessionDate.toDateString() === yesterday.toDateString()) {
        groups.yesterday.push([id, session]);
      } else if (sessionDate > lastWeek) {
        groups.lastWeek.push([id, session]);
      } else {
        groups.older.push([id, session]);
      }
    });

    return groups;
  };

  const groups = groupedSessions();

  const renderSession = ([id, s]) => (
    <div
      key={id}
      className={`group relative flex items-center gap-2 ${isCollapsed ? 'px-2 py-2.5 justify-center' : 'px-3 py-2.5'} rounded-lg cursor-pointer transition-all duration-150 ${
        id === activeId
          ? darkMode ? "bg-[#343541] text-white" : "bg-indigo-100 text-indigo-900"
          : darkMode ? "text-gray-300 hover:bg-[#2a2b32]" : "text-gray-700 hover:bg-gray-100"
      }`}
      onClick={() => !editingId && onSelect(id)}
      title={isCollapsed ? s.name : undefined}
    >
      <ChatBubbleIcon className={`w-4 h-4 flex-shrink-0 ${darkMode ? 'opacity-70' : 'opacity-60'}`} />
      
      {!isCollapsed && (editingId === id ? (
        <div className="flex-1 flex items-center gap-1">
          <input
            ref={inputRef}
            type="text"
            value={editName}
            onChange={(e) => setEditName(e.target.value)}
            onKeyDown={(e) => handleKeyDown(e, id)}
            className={`flex-1 text-sm px-2 py-1 rounded border focus:outline-none ${
              darkMode 
                ? 'bg-[#40414f] text-white border-[#565869] focus:border-[#8e8ea0]' 
                : 'bg-white text-gray-900 border-gray-300 focus:border-indigo-500'
            }`}
            onClick={(e) => e.stopPropagation()}
          />
          <button
            onClick={(e) => {
              e.stopPropagation();
              saveRename(id);
            }}
            className={`p-1 rounded text-green-500 ${darkMode ? 'hover:bg-[#565869]' : 'hover:bg-gray-200'}`}
          >
            <CheckIcon className="w-4 h-4" />
          </button>
          <button
            onClick={(e) => {
              e.stopPropagation();
              cancelRename();
            }}
            className={`p-1 rounded ${darkMode ? 'text-gray-400 hover:bg-[#565869]' : 'text-gray-500 hover:bg-gray-200'}`}
          >
            <CloseIcon className="w-4 h-4" />
          </button>
        </div>
      ) : (
        <>
          <span className="flex-1 text-sm truncate pr-6">
            {s.name || "New chat"}
          </span>
          
          <div className={`absolute right-0 top-0 bottom-0 w-16 bg-gradient-to-l pointer-events-none ${
            id === activeId 
              ? darkMode ? "from-[#343541]" : "from-indigo-100"
              : darkMode ? "from-[#202123] group-hover:from-[#2a2b32]" : "from-white group-hover:from-gray-100"
          }`} />
          
          <div
            className={`absolute right-2 opacity-0 group-hover:opacity-100 transition-opacity ${
              menuOpen === id ? "opacity-100" : ""
            }`}
          >
            <button
              onClick={(e) => {
                e.stopPropagation();
                setMenuOpen(menuOpen === id ? null : id);
              }}
              className={`p-1 rounded ${darkMode ? 'text-gray-400 hover:text-white hover:bg-[#565869]' : 'text-gray-500 hover:text-gray-900 hover:bg-gray-200'}`}
            >
              <DotsIcon className="w-4 h-4" />
            </button>
          </div>

          {menuOpen === id && (
            <div
              ref={menuRef}
              className={`absolute right-0 top-full mt-1 z-50 rounded-lg shadow-xl py-1 min-w-[140px] ${
                darkMode ? 'bg-[#2a2b32] border border-[#565869]' : 'bg-white border border-gray-200'
              }`}
              onClick={(e) => e.stopPropagation()}
            >
              <button
                onClick={() => handleRename(id)}
                className={`w-full flex items-center gap-2 px-3 py-2 text-sm transition-colors ${
                  darkMode ? 'text-gray-200 hover:bg-[#343541]' : 'text-gray-700 hover:bg-gray-100'
                }`}
              >
                <EditIcon className="w-4 h-4" />
                Rename
              </button>
              <button
                onClick={() => {
                  setMenuOpen(null);
                  onDelete(id);
                }}
                className={`w-full flex items-center gap-2 px-3 py-2 text-sm text-red-500 transition-colors ${
                  darkMode ? 'hover:bg-[#343541]' : 'hover:bg-gray-100'
                }`}
              >
                <TrashIcon className="w-4 h-4" />
                Delete
              </button>
            </div>
          )}
        </>
      ))}
    </div>
  );

  const renderGroup = (title, groupItems) => {
    if (groupItems.length === 0) return null;
    return (
      <div className="mb-4">
        {!isCollapsed && <div className={`text-xs font-medium px-3 py-2 ${darkMode ? 'text-gray-500' : 'text-gray-400'}`}>{title}</div>}
        <div className="space-y-0.5">{groupItems.map(renderSession)}</div>
      </div>
    );
  };

  return (
    <>
      {isOpen && !isCollapsed && (
        <div
          className="fixed inset-0 bg-black/50 z-30 lg:hidden"
          onClick={onToggle}
        />
      )}

      <aside
        className={`fixed lg:relative z-40 h-full flex flex-col transition-all duration-300 ease-in-out ${
          darkMode ? 'bg-[#202123]' : 'bg-white border-r border-gray-200'
        } ${
          isOpen 
            ? isCollapsed 
              ? "w-16" 
              : "w-64" 
            : "w-0 -translate-x-full lg:translate-x-0 lg:w-0"
        } overflow-hidden`}
      >
        <div className={`flex flex-col h-full ${isCollapsed ? 'min-w-[64px]' : 'min-w-[256px]'}`}>
          {/* Header */}
          <div className={`flex items-center ${isCollapsed ? 'justify-center' : 'justify-between'} p-3 border-b ${darkMode ? 'border-[#565869]/30' : 'border-gray-200'}`}>
            {isCollapsed ? (
              <LogoIcon className="w-8 h-8" />
            ) : (
              <>
                <div className="flex items-center gap-2">
                  <LogoIcon className="w-8 h-8" />
                  <span className={`font-semibold text-sm ${darkMode ? 'text-white' : 'text-gray-900'}`}>Per4mance Guru</span>
                </div>
                <button
                  onClick={onToggle}
                  className={`p-2 rounded-lg transition-colors lg:hidden ${darkMode ? 'hover:bg-[#2a2b32] text-gray-400 hover:text-white' : 'hover:bg-gray-100 text-gray-500 hover:text-gray-900'}`}
                >
                  <CloseIcon className="w-5 h-5" />
                </button>
              </>
            )}
          </div>

          {/* New Chat Button */}
          <div className={`${isCollapsed ? 'p-2' : 'p-3'}`}>
            <button
              onClick={onNew}
              className={`w-full flex items-center ${isCollapsed ? 'justify-center p-3' : 'gap-2 px-3 py-3'} border rounded-lg transition-colors text-sm ${
                darkMode 
                  ? 'border-[#565869]/50 text-white hover:bg-[#2a2b32]' 
                  : 'border-gray-300 text-gray-700 hover:bg-gray-100'
              }`}
              title={isCollapsed ? "New chat" : undefined}
            >
              <NewChatIcon className="w-5 h-5" />
              {!isCollapsed && <span>New chat</span>}
            </button>
          </div>

          {/* Sessions List */}
          <div className={`flex-1 overflow-y-auto ${isCollapsed ? 'px-1' : 'px-2'} pb-4 scrollbar-thin ${darkMode ? 'scrollbar-thumb-[#565869]' : 'scrollbar-thumb-gray-300'} scrollbar-track-transparent`}>
            {items.length === 0 ? (
              !isCollapsed && (
                <div className={`text-sm text-center py-8 ${darkMode ? 'text-gray-500' : 'text-gray-400'}`}>
                  No conversations yet
                </div>
              )
            ) : (
              <>
                {renderGroup("Today", groups.today)}
                {renderGroup("Yesterday", groups.yesterday)}
                {renderGroup("Previous 7 Days", groups.lastWeek)}
                {renderGroup("Older", groups.older)}
              </>
            )}
          </div>

          {/* Collapse Toggle Button at bottom */}
          <div className={`p-3 border-t ${darkMode ? 'border-[#565869]/30' : 'border-gray-200'} ${isCollapsed ? 'flex justify-center' : ''}`}>
            <button
              onClick={onCollapse}
              className={`flex items-center ${isCollapsed ? 'justify-center p-2' : 'gap-2 px-3 py-2 w-full'} rounded-lg transition-colors text-sm ${
                darkMode 
                  ? 'text-gray-400 hover:text-white hover:bg-[#2a2b32]' 
                  : 'text-gray-500 hover:text-gray-900 hover:bg-gray-100'
              }`}
              title={isCollapsed ? "Expand sidebar" : "Collapse sidebar"}
            >
              {isCollapsed ? (
                <SidebarOpenIcon className="w-5 h-5" />
              ) : (
                <>
                  <SidebarCloseIcon className="w-5 h-5" />
                  <span>Collapse</span>
                </>
              )}
            </button>
          </div>
        </div>
      </aside>

      {!isOpen && (
        <button
          onClick={onToggle}
          className={`fixed top-4 left-4 z-20 p-2 rounded-lg transition-colors shadow-lg ${
            darkMode 
              ? 'bg-[#202123] hover:bg-[#2a2b32] text-gray-400 hover:text-white' 
              : 'bg-white hover:bg-gray-100 text-gray-500 hover:text-gray-900 border border-gray-200'
          }`}
        >
          <MenuIcon className="w-5 h-5" />
        </button>
      )}
    </>
  );
}
