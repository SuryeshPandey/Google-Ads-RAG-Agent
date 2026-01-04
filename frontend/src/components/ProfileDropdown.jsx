import React, { useState, useRef, useEffect } from "react";
import { UserIcon, ChevronDownIcon, SettingsIcon, CloseIcon } from "./Icons";

export default function ProfileDropdown({ user, onLogout, darkMode = true }) {
  const [isOpen, setIsOpen] = useState(false);
  const dropdownRef = useRef(null);

  if (!user) return null; // 🔑 HARD GUARD

  useEffect(() => {
    const handleClickOutside = (e) => {
      if (dropdownRef.current && !dropdownRef.current.contains(e.target)) {
        setIsOpen(false);
      }
    };
    document.addEventListener("mousedown", handleClickOutside);
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }, []);

  return (
    <div className="relative" ref={dropdownRef}>
      <button
        onClick={() => setIsOpen(!isOpen)}
        className={`flex items-center gap-2 p-1.5 rounded-full ${
          darkMode ? "hover:bg-[#40414f]" : "hover:bg-gray-100"
        }`}
      >
        <div className="w-8 h-8 bg-indigo-600 rounded-full flex items-center justify-center text-white">
          {user.name?.[0]?.toUpperCase() || "U"}
        </div>
      </button>

      {isOpen && (
        <div className={`absolute right-0 top-full mt-2 w-72 rounded-xl shadow-xl ${
          darkMode ? "bg-[#2a2b32]" : "bg-white"
        }`}>
          <div className="p-4 border-b border-gray-700">
            <div className="font-semibold">{user.name}</div>
            <div className="text-sm text-gray-400">{user.email}</div>
          </div>

          <button
            onClick={onLogout}
            className="w-full px-4 py-3 text-red-500 hover:bg-red-500/10 flex gap-2"
          >
            <CloseIcon className="w-4 h-4" />
            Sign out
          </button>
        </div>
      )}
    </div>
  );
}
