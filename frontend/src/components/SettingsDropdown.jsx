import React, { useState, useRef, useEffect } from "react";
import {
  SettingsIcon,
  UsersIcon,
  PlusCircleIcon,
  MinusCircleIcon,
  ChevronDownIcon,
} from "./Icons";

export default function SettingsDropdown({ onOpenClientModal, darkMode = true }) {
  const [isOpen, setIsOpen] = useState(false);
  const dropdownRef = useRef(null);

  useEffect(() => {
    const handleClickOutside = (e) => {
      if (dropdownRef.current && !dropdownRef.current.contains(e.target)) {
        setIsOpen(false);
      }
    };
    document.addEventListener("mousedown", handleClickOutside);
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }, []);

  const menuItems = [
    {
      label: "Add Clients",
      icon: PlusCircleIcon,
      action: () => {
        onOpenClientModal("add");
        setIsOpen(false);
      },
    },
    {
      label: "Remove Clients",
      icon: MinusCircleIcon,
      action: () => {
        onOpenClientModal("remove");
        setIsOpen(false);
      },
    },
    {
      label: "View Clients",
      icon: UsersIcon,
      action: () => {
        onOpenClientModal("view");
        setIsOpen(false);
      },
    },
  ];

  return (
    <div className="relative" ref={dropdownRef}>
      <button
        onClick={() => setIsOpen(!isOpen)}
        className={`flex items-center gap-2 px-3 py-2 rounded-lg transition-colors text-sm ${
          darkMode 
            ? 'bg-[#40414f] hover:bg-[#565869] text-gray-200' 
            : 'bg-gray-100 hover:bg-gray-200 text-gray-700'
        }`}
      >
        <SettingsIcon className="w-4 h-4" />
        <span className="hidden sm:inline">Settings</span>
        <ChevronDownIcon className={`w-4 h-4 transition-transform ${isOpen ? "rotate-180" : ""}`} />
      </button>

      {isOpen && (
        <div className={`absolute right-0 top-full mt-2 w-48 rounded-xl shadow-2xl py-2 z-50 animate-fadeIn ${
          darkMode 
            ? 'bg-[#2a2b32] border border-[#565869]' 
            : 'bg-white border border-gray-200'
        }`}>
          {menuItems.map((item, index) => (
            <button
              key={index}
              onClick={item.action}
              className={`w-full flex items-center gap-3 px-4 py-2.5 text-sm transition-colors ${
                darkMode 
                  ? 'text-gray-200 hover:bg-[#343541]' 
                  : 'text-gray-700 hover:bg-gray-100'
              }`}
            >
              <item.icon className={`w-4 h-4 ${darkMode ? 'text-gray-400' : 'text-gray-500'}`} />
              {item.label}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
