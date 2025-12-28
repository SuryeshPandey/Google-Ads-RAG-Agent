import React, { useEffect, useState } from "react";
import { CloseIcon, TrashIcon } from "./Icons";

const CURRENCIES = [
  "INR",
  "USD",
  "AED",
  "GBP",
  "EUR",
  "AUD",
  "CAD",
  "SGD",
  "HKD",
  "SAR",
  "QAR",
];

export default function ClientModal({ isOpen, onClose, mode }) {
  const [clients, setClients] = useState([]);
  const [searchQuery, setSearchQuery] = useState("");

  const [clientName, setClientName] = useState("");
  const [clientId, setClientId] = useState("");
  const [currency, setCurrency] = useState("INR");

  const [confirmOpen, setConfirmOpen] = useState(false);
  const [confirmPayload, setConfirmPayload] = useState(null);
  const [confirmAction, setConfirmAction] = useState(null);

  useEffect(() => {
    if (isOpen) fetchClients();
  }, [isOpen]);

  const fetchClients = async () => {
    const res = await fetch("/api/clients");
    const data = await res.json();
    setClients(data);
  };

  const handleAddClient = () => {
    if (!clientName || !clientId) return;

    setConfirmPayload({
      type: "add",
      client_name: clientName,
      ads_account_id: clientId,
      currency,
    });

    setConfirmAction(() => async () => {
      await fetch("/api/clients/add", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          client_name: clientName,
          ads_account_id: clientId,
          currency,
        }),
      });
      fetchClients();
    });

    setConfirmOpen(true);
  };

  const handleRemoveClient = (id, name) => {
    setConfirmPayload({
      type: "remove",
      client_name: name,
      ads_account_id: id,
    });

    setConfirmAction(() => async () => {
      await fetch(`/api/clients/${id}`, { method: "DELETE" });
      fetchClients();
    });

    setConfirmOpen(true);
  };

  const filteredClients = clients.filter(
    (c) =>
      c.client_name.toLowerCase().includes(searchQuery.toLowerCase()) ||
      c.ads_account_id.includes(searchQuery)
  );

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 bg-black/60 backdrop-blur-sm flex items-center justify-center z-50">
      <div className="bg-[#2a2b32] rounded-2xl w-full max-w-lg mx-4 shadow-2xl">
        {/* Header */}
        <div className="flex items-center justify-between p-5 border-b border-[#565869]/30">
          <h2 className="text-lg font-semibold text-white">
            {mode === "add" && "Add Clients"}
            {mode === "remove" && "Remove Clients"}
            {mode === "view" && "View Clients"}
          </h2>
          <button onClick={onClose}>
            <CloseIcon className="w-5 h-5 text-gray-400" />
          </button>
        </div>

        {/* Content */}
        <div className="p-5 space-y-4">
          <input
            placeholder="Search clients by name or ID..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            className="w-full bg-[#40414f] text-white rounded-xl py-3 px-4"
          />

          {mode === "add" && (
            <div className="space-y-2">
              <input
                placeholder="Client Name"
                value={clientName}
                onChange={(e) => setClientName(e.target.value)}
                className="w-full bg-[#40414f] text-white rounded-xl py-3 px-4"
              />
              <input
                placeholder="Client ID"
                value={clientId}
                onChange={(e) => setClientId(e.target.value)}
                className="w-full bg-[#40414f] text-white rounded-xl py-3 px-4"
              />
              <select
                value={currency}
                onChange={(e) => setCurrency(e.target.value)}
                className="w-full bg-[#40414f] text-white rounded-xl py-3 px-4"
              >
                {CURRENCIES.map((c) => (
                  <option key={c}>{c}</option>
                ))}
              </select>
              <button
                onClick={handleAddClient}
                className="w-full bg-indigo-600 hover:bg-indigo-700 py-3 rounded-xl text-white"
              >
                Add Client
              </button>
            </div>
          )}

          <div className="max-h-64 overflow-y-auto space-y-2">
            {filteredClients.map((c) => (
              <div
                key={c.ads_account_id}
                className="flex justify-between items-center bg-[#343541] p-3 rounded-xl"
              >
                <div>
                  <div className="text-white">{c.client_name}</div>
                  <div className="text-xs text-gray-400">
                    {c.ads_account_id} • {c.currency}
                  </div>
                </div>
                {mode === "remove" && (
                  <button
                    onClick={() =>
                      handleRemoveClient(c.ads_account_id, c.client_name)
                    }
                  >
                    <TrashIcon className="w-4 h-4 text-red-400" />
                  </button>
                )}
              </div>
            ))}
          </div>
        </div>

        {/* Footer */}
        <div className="p-5 flex justify-end">
          <button
            onClick={onClose}
            className="px-4 py-2 bg-[#40414f] rounded-xl"
          >
            Close
          </button>
        </div>
      </div>

      {/* Confirmation Modal */}
      {confirmOpen && (
        <div className="fixed inset-0 bg-black/70 backdrop-blur-sm flex items-center justify-center z-[60]">
          <div className="bg-[#2a2b32] rounded-2xl w-full max-w-md mx-4 shadow-2xl border border-[#565869]/50">
            <div className="p-5 border-b border-[#565869]/30">
              <h3 className="text-lg font-semibold text-white">
                {confirmPayload.type === "add"
                  ? "Confirm Add Client"
                  : "Confirm Remove Client"}
              </h3>
            </div>

            <div className="p-5 space-y-3 text-sm">
              <div className="bg-[#343541] rounded-xl p-4 space-y-1">
                <div>
                  <span className="text-gray-400">Client Name:</span>{" "}
                  <span className="text-white">{confirmPayload.client_name}</span>
                </div>
                <div>
                  <span className="text-gray-400">Client ID:</span>{" "}
                  <span className="text-white">{confirmPayload.ads_account_id}</span>
                </div>
                {confirmPayload.type === "add" && (
                  <div>
                    <span className="text-gray-400">Currency:</span>{" "}
                    <span className="text-white">{confirmPayload.currency}</span>
                  </div>
                )}
              </div>
            </div>

            <div className="flex justify-end gap-3 p-5 border-t border-[#565869]/30">
              <button
                onClick={() => {
                  setConfirmOpen(false);
                  setConfirmPayload(null);
                  setConfirmAction(null);
                }}
                className="px-4 py-2 bg-[#40414f] rounded-xl text-gray-200"
              >
                Cancel
              </button>

              <button
                onClick={() => {
                  // 🔑 CLOSE UI FIRST
                  setConfirmOpen(false);
                  setConfirmPayload(null);
                  setConfirmAction(null);
                  onClose();

                  // 🔁 THEN run async side-effect
                  confirmAction();
                }}
                className={`px-4 py-2 rounded-xl text-white ${
                  confirmPayload.type === "add"
                    ? "bg-indigo-600 hover:bg-indigo-700"
                    : "bg-red-600 hover:bg-red-700"
                }`}
              >
                {confirmPayload.type === "add"
                  ? "Confirm Add"
                  : "Confirm Remove"}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
