"use client";
import { useState } from "react";
import { useRouter } from "next/navigation";
import { login, register } from "@/lib/api";

export default function LoginPage() {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [isRegister, setIsRegister] = useState(false);
  const [error, setError] = useState("");
  const router = useRouter();

  const submit = async () => {
    setError("");
    try {
      if (isRegister) {
        await register(email, password);
        await login(email, password);
      } else {
        await login(email, password);
      }
      router.push("/");
    } catch (e: any) {
      setError(e.message);
    }
  };

  return (
    <div className="flex items-center justify-center h-full">
      <div className="w-80 bg-gray-900 rounded-xl border border-gray-800 p-6">
        <h1 className="text-xl font-bold text-white mb-6 text-center">
          {isRegister ? "Create Account" : "Sign In"}
        </h1>
        <div className="space-y-3">
          <input
            type="email"
            className="w-full bg-gray-800 border border-gray-700 rounded-lg px-3 py-2 text-white text-sm focus:outline-none focus:border-brand-500"
            placeholder="Email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
          />
          <input
            type="password"
            className="w-full bg-gray-800 border border-gray-700 rounded-lg px-3 py-2 text-white text-sm focus:outline-none focus:border-brand-500"
            placeholder="Password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && submit()}
          />
          {error && <p className="text-red-400 text-xs">{error}</p>}
          <button
            onClick={submit}
            className="w-full bg-brand-600 hover:bg-brand-700 text-white rounded-lg py-2 text-sm font-medium transition-colors"
          >
            {isRegister ? "Register" : "Sign In"}
          </button>
          <button
            onClick={() => setIsRegister(!isRegister)}
            className="w-full text-gray-500 hover:text-gray-300 text-xs text-center"
          >
            {isRegister ? "Already have an account? Sign in" : "No account? Register"}
          </button>
        </div>
      </div>
    </div>
  );
}
