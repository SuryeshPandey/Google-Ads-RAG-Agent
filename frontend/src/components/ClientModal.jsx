import React, { useState } from "react";
import { CloseIcon, SearchIcon, UsersIcon, PlusCircleIcon, MinusCircleIcon, TrashIcon } from "./Icons";

export default function ClientModal({ isOpen, onClose, mode }) {
  const [searchQuery, setSearchQuery] = useState("");
  const [clientId, setClientId] = useState("");
  const [clients, setClients] = useState([
    { id: "client-001", name: "Acme Corp", status: "active" },
    { id: "client-002", name: "Global Industries", status: "active" },
    { id: "client-003", name: "Tech Startups Inc", status: "inactive" },
  ]);

  if (!isOpen) return null;

  const filteredClients = clients.filter(
    (client) =>
      client.name.toLowerCase().includes(searchQuery.toLowerCase()) ||
      client.id.toLowerCase().includes(searchQuery.toLowerCase())
  );

  const handleAddClient = () => {
    if (clientId.trim()) {
      const newClient = {
        id: clientId.trim(),
        name: `Client ${clientId.trim()}`,
        status: "active",
      };
      setClients([...clients, newClient]);
      setClientId("");
    }
  };

  const handleRemoveClient = (id) => {
    setClients(clients.filter((c) => c.id !== id));
  };

  const getTitle = () => {
    switch (mode) {
      case "add":
        return "Add Clients";
      case "remove":
        return "Remove Clients";
      case "view":
        return "View Clients";
      default:
        return "Clients";
    }
  };

  const getIcon = () => {
    switch (mode) {
      case "add":
        return <PlusCircleIcon className="w-5 h-5" />;
      case "remove":
        return <MinusCircleIcon className="w-5 h-5" />;
      case "view":
        return <UsersIcon className="w-5 h-5" />;
      default:
        return <UsersIcon className="w-5 h-5" />;
    }
  };

  return (
    <div className="fixed inset-0 bg-black/60 backdrop-blur-sm flex items-center justify-center z-50 animate-fadeIn">
      <div className="bg-[#2a2b32] rounded-2xl w-full max-w-lg mx-4 shadow-2xl border border-[#565869]/50 animate-scaleIn">
        {/* Header */}
        <div className="flex items-center justify-between p-5 border-b border-[#565869]/30">
          <div className="flex items-center gap-3">
            <div className="p-2 bg-[#343541] rounded-lg text-indigo-400">
              {getIcon()}
            </div>
            <h2 className="text-lg font-semibold text-white">{getTitle()}</h2>
          </div>
          <button
            onClick={onClose}
            className="p-2 hover:bg-[#343541] rounded-lg text-gray-400 hover:text-white transition-colors"
          >
            <CloseIcon className="w-5 h-5" />
          </button>
        </div>

        {/* Content */}
        <div className="p-5 space-y-4">
          {/* Search Field */}
          <div className="relative">
            <SearchIcon className="absolute left-3 top-1/2 -translate-y-1/2 w-5 h-5 text-gray-500" />
            <input
              type="text"
              placeholder="Search clients by name or ID..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="w-full bg-[#40414f] text-white placeholder-gray-500 rounded-xl py-3 pl-11 pr-4 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500 border border-[#565869]/50"
            />
          </div>

          {/* Add Client Field (only in add mode) */}
          {mode === "add" && (
            <div className="flex gap-2">
              <input
                type="text"
                placeholder="Enter Client ID to add..."
                value={clientId}
                onChange={(e) => setClientId(e.target.value)}
                className="flex-1 bg-[#40414f] text-white placeholder-gray-500 rounded-xl py-3 px-4 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500 border border-[#565869]/50"
              />
              <button
                onClick={handleAddClient}
                className="px-4 py-3 bg-indigo-600 hover:bg-indigo-700 text-white rounded-xl text-sm font-medium transition-colors"
              >
                Add
              </button>
            </div>
          )}

          {/* Client List */}
          <div className="max-h-64 overflow-y-auto space-y-2 scrollbar-thin scrollbar-thumb-[#565869] scrollbar-track-transparent">
            {filteredClients.length === 0 ? (
              <div className="text-center py-8 text-gray-500">
                No clients found
              </div>
            ) : (
              filteredClients.map((client) => (
                <div
                  key={client.id}
                  className="flex items-center justify-between p-3 bg-[#343541] rounded-xl hover:bg-[#40414f] transition-colors"
                >
                  <div className="flex items-center gap-3">
                    <div className="w-10 h-10 bg-gradient-to-br from-indigo-500 to-purple-500 rounded-full flex items-center justify-center text-white font-medium text-sm">
                      {client.name.charAt(0).toUpperCase()}
                    </div>
                    <div>
                      <div className="text-white text-sm font-medium">{client.name}</div>
                      <div className="text-gray-500 text-xs">{client.id}</div>
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    <span
                      className={`px-2 py-1 rounded-full text-xs ${
                        client.status === "active"
                          ? "bg-green-500/20 text-green-400"
                          : "bg-gray-500/20 text-gray-400"
                      }`}
                    >
                      {client.status}
                    </span>
                    {mode === "remove" && (
                      <button
                        onClick={() => handleRemoveClient(client.id)}
                        className="p-2 hover:bg-red-500/20 rounded-lg text-gray-400 hover:text-red-400 transition-colors"
                      >
                        <TrashIcon className="w-4 h-4" />
                      </button>
                    )}
                  </div>
                </div>
              ))
            )}
          </div>
        </div>

        {/* Footer */}
        <div className="flex justify-end gap-3 p-5 border-t border-[#565869]/30">
          <button
            onClick={onClose}
            className="px-4 py-2 bg-[#40414f] hover:bg-[#565869] text-gray-200 rounded-xl text-sm transition-colors"
          >
            Close
          </button>
        </div>
      </div>
    </div>
  );
}
