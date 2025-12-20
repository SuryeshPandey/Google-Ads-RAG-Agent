import React from "react";
import { Plus, Trash2 } from "lucide-react";

export default function Sidebar({ sessions, activeId, onNew, onSelect, onDelete }) {
  const items = Object.entries(sessions); // [id, {name, messages}]
  return (
    <aside className="w-64 bg-white border-r border-gray-200 p-3 flex flex-col">
      <div className="flex items-center justify-between mb-3">
        <div className="font-semibold">Per4mance Guru</div>
        <button
          onClick={onNew}
          className="p-2 rounded-lg bg-blue-600 text-white hover:bg-blue-700"
          title="New session"
        >
          <Plus size={16} />
        </button>
      </div>
      <div className="flex-1 overflow-y-auto space-y-1">
        {items.length === 0 && (
          <div className="text-xs text-gray-500">No sessions yet</div>
        )}
        {items.map(([id, s]) => (
          <div
            key={id}
            className={`group px-2 py-2 rounded-lg cursor-pointer border ${
              id === activeId ? "bg-blue-50 border-blue-300" : "bg-white border-transparent hover:bg-gray-50"
            }`}
            onClick={() => onSelect(id)}
          >
            <div className="flex items-center justify-between">
              <div className="text-sm truncate">{s.name}</div>
              <button
                title="Delete session"
                className="opacity-0 group-hover:opacity-100 text-gray-500 hover:text-red-600"
                onClick={(e) => { e.stopPropagation(); onDelete(id); }}
              >
                <Trash2 size={16} />
              </button>
            </div>
            <div className="text-[10px] text-gray-400">
              {s.messages?.length || 0} messages
            </div>
          </div>
        ))}
      </div>
    </aside>
  );
}
