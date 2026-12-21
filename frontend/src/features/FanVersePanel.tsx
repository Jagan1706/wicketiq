"use client";

import { useState } from "react";
import { MessageSquare, Send } from "lucide-react";
import { api } from "@/services/api";
import type { ChatMessage } from "@/types/wicketiq";

interface Props {
  matchId: string;
  messages: ChatMessage[];
  token: string | null;
  onRequireAuth: () => void;
  onMessageUpdated: (msg: ChatMessage) => void;
}

const EMOJIS = ["🔥", "🏏", "👏", "😱", "💚"] as const;

export function FanVersePanel({
  matchId,
  messages,
  token,
  onRequireAuth,
  onMessageUpdated,
}: Props) {
  const [text, setText] = useState("");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSend = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!token) {
      onRequireAuth();
      return;
    }
    if (!text.trim()) return;
    setSending(true);
    setError(null);
    try {
      await api.postChat(matchId, text.trim(), token);
      setText("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to send message");
    } finally {
      setSending(false);
    }
  };

  const handleReact = async (msgId: number, emoji: string) => {
    if (!token) {
      onRequireAuth();
      return;
    }
    try {
      const updated = await api.reactChat(matchId, msgId, emoji, token);
      onMessageUpdated(updated);
    } catch {
      // ignore reaction error
    }
  };

  return (
    <div className="glass-card flex h-[480px] flex-col rounded-2xl p-4">
      <div className="mb-3 flex items-center justify-between border-b border-white/10 pb-3">
        <div className="flex items-center gap-2">
          <MessageSquare className="h-5 w-5 text-[#00FF87]" />
          <h3 className="text-base font-bold text-white">FanVerse Live Chat</h3>
        </div>
        <span className="text-[11px] text-slate-400">
          AI Moderated • Limit: 5 msgs / 10s
        </span>
      </div>

      <div className="flex-1 space-y-2.5 overflow-y-auto pr-1">
        {messages.length === 0 ? (
          <p className="py-12 text-center text-xs text-slate-400">
            No messages yet. Start the FanVerse roar!
          </p>
        ) : (
          messages.map((m) => (
            <div
              key={m.id}
              className="rounded-xl border border-white/5 bg-slate-900/70 p-3 text-xs"
            >
              <div className="mb-1 flex items-center gap-2">
                <span className="font-bold text-[#00FF87]">{m.user_name}</span>
                {m.team_flair && (
                  <span className="rounded bg-[#00E5FF]/15 px-1.5 py-0.5 font-mono text-[10px] text-[#00E5FF]">
                    {m.team_flair}
                  </span>
                )}
              </div>
              <p className="text-slate-100">{m.text}</p>
              <div className="mt-2 flex flex-wrap gap-1.5">
                {EMOJIS.map((emoji) => {
                  const count = m.reactions?.[emoji] ?? 0;
                  return (
                    <button
                      key={emoji}
                      type="button"
                      onClick={() => handleReact(m.id, emoji)}
                      className="rounded-full border border-white/10 bg-slate-800/70 px-2 py-0.5 text-[11px] transition hover:border-[#00FF87]/50"
                    >
                      {emoji} {count > 0 ? count : ""}
                    </button>
                  );
                })}
              </div>
            </div>
          ))
        )}
      </div>

      {error && (
        <p
          className="mt-2 rounded-lg bg-rose-500/15 px-3 py-1.5 text-xs text-rose-300"
          role="alert"
        >
          {error}
        </p>
      )}

      <form onSubmit={handleSend} className="mt-3 flex gap-2">
        <input
          type="text"
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder={
            token ? "Share your reaction with the stadium..." : "Sign in to chat in FanVerse..."
          }
          aria-label="FanVerse chat message"
          className="flex-1 rounded-xl border border-white/10 bg-slate-900/90 px-3 py-2 text-sm text-white focus:border-[#00FF87] focus:outline-none"
        />
        <button
          type="submit"
          disabled={sending}
          aria-label="Send chat message"
          className="flex items-center gap-1 rounded-xl bg-[#00FF87] px-4 py-2 text-sm font-bold text-slate-950 transition hover:bg-[#00e67a] disabled:opacity-60"
        >
          <Send className="h-4 w-4" />
        </button>
      </form>
    </div>
  );
}
