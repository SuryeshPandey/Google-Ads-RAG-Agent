import React, { useState, useRef, useEffect } from "react";
import { UserIcon, ChevronDownIcon, SettingsIcon, CloseIcon } from "./Icons";

export default function ProfileDropdown({ darkMode = true }) {
  const [isOpen, setIsOpen] = useState(false);
  const dropdownRef = useRef(null);

  // Mock user data - replace with actual user data
  const user = {
    name: "Avinash Yadav",
    email: "avinash@example.com",
    role: "Administrator",
    avatar: null, // Can be a URL to user's avatar
  };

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
        className={`flex items-center gap-2 p-1.5 rounded-full transition-colors ${
          darkMode ? 'hover:bg-[#40414f]' : 'hover:bg-gray-100'
        }`}
      >
        {user.avatar ? (
          <img
            src={user.avatar}
            alt={user.name}
            className="w-8 h-8 rounded-full object-cover"
          />
        ) : (
          <div className="w-8 h-8 bg-gradient-to-br from-indigo-500 to-purple-600 rounded-full flex items-center justify-center text-white font-medium text-sm">
            {user.name.charAt(0).toUpperCase()}
          </div>
        )}
      </button>

      {isOpen && (
        <div className={`absolute right-0 top-full mt-2 w-72 rounded-xl shadow-2xl overflow-hidden z-50 animate-fadeIn ${
          darkMode 
            ? 'bg-[#2a2b32] border border-[#565869]' 
            : 'bg-white border border-gray-200'
        }`}>
          {/* User Info Header */}
          <div className={`p-4 bg-gradient-to-r from-indigo-600/20 to-purple-600/20 ${
            darkMode ? 'border-b border-[#565869]/30' : 'border-b border-gray-200'
          }`}>
            <div className="flex items-center gap-3">
              {user.avatar ? (
                <img
                  src={user.avatar}
                  alt={user.name}
                  className="w-12 h-12 rounded-full object-cover ring-2 ring-indigo-500"
                />
              ) : (
                <div className="w-12 h-12 bg-gradient-to-br from-indigo-500 to-purple-600 rounded-full flex items-center justify-center text-white font-semibold text-lg ring-2 ring-indigo-400">
                  {user.name.charAt(0).toUpperCase()}
                </div>
              )}
              <div className="flex-1 min-w-0">
                <div className={`font-medium truncate ${darkMode ? 'text-white' : 'text-gray-900'}`}>{user.name}</div>
                <div className={`text-sm truncate ${darkMode ? 'text-gray-400' : 'text-gray-600'}`}>{user.email}</div>
                <div className="inline-flex items-center px-2 py-0.5 mt-1 rounded-full bg-indigo-500/20 text-indigo-400 text-xs">
                  {user.role}
                </div>
              </div>
            </div>
          </div>

          {/* Menu Items */}
          <div className="py-2">
            <button className={`w-full flex items-center gap-3 px-4 py-2.5 text-sm transition-colors ${
              darkMode 
                ? 'text-gray-200 hover:bg-[#343541]' 
                : 'text-gray-700 hover:bg-gray-100'
            }`}>
              <UserIcon className={`w-4 h-4 ${darkMode ? 'text-gray-400' : 'text-gray-500'}`} />
              View Profile
            </button>
            <button className={`w-full flex items-center gap-3 px-4 py-2.5 text-sm transition-colors ${
              darkMode 
                ? 'text-gray-200 hover:bg-[#343541]' 
                : 'text-gray-700 hover:bg-gray-100'
            }`}>
              <SettingsIcon className={`w-4 h-4 ${darkMode ? 'text-gray-400' : 'text-gray-500'}`} />
              Account Settings
            </button>
          </div>

          {/* Logout */}
          <div className={`py-2 ${darkMode ? 'border-t border-[#565869]/30' : 'border-t border-gray-200'}`}>
            <button className={`w-full flex items-center gap-3 px-4 py-2.5 text-sm text-red-500 transition-colors ${
              darkMode ? 'hover:bg-[#343541]' : 'hover:bg-gray-100'
            }`}>
              <CloseIcon className="w-4 h-4" />
              Sign Out
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
