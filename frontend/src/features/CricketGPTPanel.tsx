"use client";

import { useState } from "react";
import { Bot, Mic, Send } from "lucide-react";
import { api } from "@/services/api";

interface Props {
  matchId: string;
}

interface QAItem {
  question: string;
  answer: string;
  sources: string[];
}

const SUGGESTED_QUESTIONS = [
  "Who is the top scorer?",
  "Who is the leading bowler?",
  "What is the current score and run rate?",
  "What happened on the last ball?",
];

export function CricketGPTPanel({ matchId }: Props) {
  const [question, setQuestion] = useState("");
  const [loading, setLoading] = useState(false);
  const [listening, setListening] = useState(false);
  const [history, setHistory] = useState<QAItem[]>([]);
  const [error, setError] = useState<string | null>(null);

  const ask = async (q: string) => {
    if (!q.trim()) return;
    setLoading(true);
    setError(null);
    try {
      const res = await api.askMatch(matchId, q.trim());
      setHistory((prev) => [
        { question: q.trim(), answer: res.answer, sources: res.sources },
        ...prev,
      ]);
      setQuestion("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to query CricketGPT");
    } finally {
      setLoading(false);
    }
  };

  const handleVoiceAsk = () => {
    const win = window as unknown as {
      SpeechRecognition?: new () => {
        lang: string;
        onresult: (e: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void;
        onerror: () => void;
        onend: () => void;
        start: () => void;
      };
      webkitSpeechRecognition?: new () => {
        lang: string;
        onresult: (e: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void;
        onerror: () => void;
        onend: () => void;
        start: () => void;
      };
    };
    const SpeechRec = win.SpeechRecognition || win.webkitSpeechRecognition;
    if (!SpeechRec) {
      setError("Voice recognition is not supported in this browser.");
      return;
    }
    const rec = new SpeechRec();
    rec.lang = "en-US";
    setListening(true);
    rec.onresult = (event) => {
      const transcript = event.results[0][0].transcript;
      setQuestion(transcript);
      void ask(transcript);
    };
    rec.onerror = () => setListening(false);
    rec.onend = () => setListening(false);
    rec.start();
  };

  return (
    <div className="glass-card neon-border rounded-2xl p-5">
      <div className="mb-4 flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Bot className="h-5 w-5 text-[#00FF87]" />
          <h3 className="text-base font-bold text-white">CricketGPT — Ask the Match</h3>
        </div>
        <span className="rounded-full bg-[#00E5FF]/15 px-2.5 py-0.5 text-[11px] font-medium text-[#00E5FF]">
          100% Grounded in Live DB
        </span>
      </div>

      <div className="mb-4 flex flex-wrap gap-2">
        {SUGGESTED_QUESTIONS.map((sq) => (
          <button
            key={sq}
            type="button"
            onClick={() => void ask(sq)}
            className="rounded-full border border-white/10 bg-slate-900/70 px-3 py-1 text-xs text-slate-300 transition hover:border-[#00FF87] hover:text-white"
          >
            {sq}
          </button>
        ))}
      </div>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          void ask(question);
        }}
        className="mb-4 flex gap-2"
      >
        <input
          type="text"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="Ask about top scorer, run rate, wickets, or match state..."
          aria-label="Ask CricketGPT a question"
          className="flex-1 rounded-xl border border-white/10 bg-slate-900/90 px-3 py-2 text-sm text-white focus:border-[#00FF87] focus:outline-none"
        />
        <button
          type="button"
          onClick={handleVoiceAsk}
          aria-label="Voice ask"
          title="Voice Ask"
          className={`rounded-xl border px-3 py-2 transition ${
            listening
              ? "border-rose-400 bg-rose-500/20 text-rose-300"
              : "border-white/10 bg-slate-900/80 text-slate-300 hover:text-white"
          }`}
        >
          <Mic className="h-4 w-4" />
        </button>
        <button
          type="submit"
          disabled={loading}
          aria-label="Submit question"
          className="flex items-center gap-1 rounded-xl bg-[#00FF87] px-4 py-2 text-sm font-bold text-slate-950 transition hover:bg-[#00e67a] disabled:opacity-60"
        >
          <Send className="h-4 w-4" />
        </button>
      </form>

      {error && (
        <p className="mb-3 rounded-lg bg-rose-500/15 px-3 py-2 text-xs text-rose-300" role="alert">
          {error}
        </p>
      )}

      <div className="max-h-72 space-y-3 overflow-y-auto">
        {history.length === 0 ? (
          <p className="py-6 text-center text-xs text-slate-400">
            Ask any question above. CricketGPT verifies every number against live match records and refuses unsupported claims.
          </p>
        ) : (
          history.map((item, idx) => (
            <div key={idx} className="rounded-xl bg-slate-900/70 p-3 text-xs">
              <p className="mb-1 font-semibold text-[#00E5FF]">Q: {item.question}</p>
              <p className="text-slate-100">{item.answer}</p>
              {item.sources.length > 0 && (
                <p className="mt-1.5 text-[10px] text-slate-500">
                  Sources: {item.sources.join(", ")}
                </p>
              )}
            </div>
          ))
        )}
      </div>
    </div>
  );
}
