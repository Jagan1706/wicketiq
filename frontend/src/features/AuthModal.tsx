"use client";

import { useState } from "react";
import { Shield, X } from "lucide-react";
import { api } from "@/services/api";
import type { User } from "@/types/wicketiq";

interface AuthModalProps {
  open: boolean;
  onClose: () => void;
  onSuccess: (token: string, user: User) => void;
}

export function AuthModal({ open, onClose, onSuccess }: AuthModalProps) {
  const [mode, setMode] = useState<"login" | "signup">("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [name, setName] = useState("");
  const [team, setTeam] = useState("IND");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!open) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const res =
        mode === "login"
          ? await api.login(email, password)
          : await api.signup(email, password, name, team);
      onSuccess(res.token, res.user);
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Authentication failed");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-sm"
      role="dialog"
      aria-modal="true"
      aria-labelledby="auth-modal-title"
    >
      <div className="glass-card neon-border relative w-full max-w-md rounded-2xl p-6">
        <button
          type="button"
          onClick={onClose}
          aria-label="Close authentication modal"
          className="absolute right-4 top-4 rounded-lg p-1 text-slate-400 hover:bg-white/10 hover:text-white"
        >
          <X className="h-5 w-5" />
        </button>

        <div className="mb-5 flex items-center gap-2">
          <Shield className="h-6 w-6 text-[#00FF87]" />
          <h2 id="auth-modal-title" className="text-xl font-bold text-white">
            {mode === "login" ? "Sign In to WicketIQ" : "Join WicketIQ FanVerse"}
          </h2>
        </div>

        <div className="mb-4 flex rounded-xl bg-slate-900/80 p-1">
          <button
            type="button"
            onClick={() => setMode("login")}
            className={`flex-1 rounded-lg py-2 text-sm font-medium transition ${
              mode === "login"
                ? "bg-[#00FF87] text-slate-950"
                : "text-slate-300 hover:text-white"
            }`}
          >
            Login
          </button>
          <button
            type="button"
            onClick={() => setMode("signup")}
            className={`flex-1 rounded-lg py-2 text-sm font-medium transition ${
              mode === "signup"
                ? "bg-[#00FF87] text-slate-950"
                : "text-slate-300 hover:text-white"
            }`}
          >
            Sign Up
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-3">
          {mode === "signup" && (
            <div>
              <label htmlFor="auth-name" className="mb-1 block text-xs text-slate-300">
                Full Name
              </label>
              <input
                id="auth-name"
                type="text"
                required
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="Virat Fan"
                className="w-full rounded-xl border border-white/10 bg-slate-900/90 px-3 py-2 text-sm text-white focus:border-[#00FF87] focus:outline-none"
              />
            </div>
          )}

          <div>
            <label htmlFor="auth-email" className="mb-1 block text-xs text-slate-300">
              Email
            </label>
            <input
              id="auth-email"
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="fan@wicketiq.ai"
              className="w-full rounded-xl border border-white/10 bg-slate-900/90 px-3 py-2 text-sm text-white focus:border-[#00FF87] focus:outline-none"
            />
          </div>

          <div>
            <label htmlFor="auth-password" className="mb-1 block text-xs text-slate-300">
              Password
            </label>
            <input
              id="auth-password"
              type="password"
              required
              minLength={6}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="••••••"
              className="w-full rounded-xl border border-white/10 bg-slate-900/90 px-3 py-2 text-sm text-white focus:border-[#00FF87] focus:outline-none"
            />
          </div>

          {mode === "signup" && (
            <div>
              <label htmlFor="auth-team" className="mb-1 block text-xs text-slate-300">
                Favorite Team Community
              </label>
              <select
                id="auth-team"
                value={team}
                onChange={(e) => setTeam(e.target.value)}
                className="w-full rounded-xl border border-white/10 bg-slate-900/90 px-3 py-2 text-sm text-white focus:border-[#00FF87] focus:outline-none"
              >
                <option value="IND">India (IND)</option>
                <option value="AUS">Australia (AUS)</option>
                <option value="ENG">England (ENG)</option>
              </select>
            </div>
          )}

          {error && (
            <p className="rounded-lg bg-rose-500/15 px-3 py-2 text-xs text-rose-300" role="alert">
              {error}
            </p>
          )}

          <button
            type="submit"
            disabled={loading}
            className="w-full rounded-xl bg-[#00FF87] py-2.5 text-sm font-bold text-slate-950 transition hover:bg-[#00e67a] disabled:opacity-60"
          >
            {loading ? "Authenticating..." : mode === "login" ? "Sign In" : "Create Fan Account"}
          </button>
        </form>

        <p className="mt-4 text-center text-[11px] text-slate-400">
          Admin demo: <span className="font-mono text-slate-200">admin@wicketiq.ai</span> /{" "}
          <span className="font-mono text-slate-200">admin123</span>
        </p>
      </div>
    </div>
  );
}
