import React from "react";
import { GoogleLogin } from "@react-oauth/google";
import { useAuth } from "../auth/AuthContext";

export default function Login() {
  const { login } = useAuth();

  const handleSuccess = async (credentialResponse) => {
    const res = await fetch("/api/auth/me", {
      headers: {
        Authorization: `Bearer ${credentialResponse.credential}`,
      },
    });

    const data = await res.json();
    if (!data.authenticated) {
      alert("Authentication failed");
      return;
    }

    login({
      user: data.user,
      token: credentialResponse.credential,
    });
  };

  return (
    <div className="h-screen flex items-center justify-center bg-[#343541]">
      <div className="bg-[#2a2b32] p-8 rounded-xl shadow-xl text-center">
        <h1 className="text-xl font-semibold text-white mb-4">
          Sign in to Per4mance Guru
        </h1>
        <GoogleLogin onSuccess={handleSuccess} />
      </div>
    </div>
  );
}
