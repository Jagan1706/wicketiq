"use client";

import { useState } from "react";
import { Bell, Sparkles, Zap } from "lucide-react";
import type { MomentsData } from "@/types/wicketiq";

interface Props {
  data: MomentsData | null;
}

export function MomentFinderPanel({ data }: Props) {
  const [filter, setFilter] = useState<string>("all");
  const [pushEnabled, setPushEnabled] = useState(false);

  const enablePush = async () => {
    if (typeof window === "undefined" || !("Notification" in window)) return;
    const perm = await Notification.requestPermission();
    setPushEnabled(perm === "granted");
  };

  const events = (data?.events ?? []).filter(
    (e) => filter === "all" || e.event_type === filter
  );

  return (
    <div className="space-y-6">
      <div className="glass-card rounded-2xl p-5">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Zap className="h-5 w-5 text-[#00FF87]" />
            <h3 className="text-base font-bold text-white">Moment Finder Timeline</h3>
          </div>
          <button
            type="button"
            onClick={enablePush}
            className={`flex items-center gap-1.5 rounded-xl px-3 py-1.5 text-xs font-semibold transition ${
              pushEnabled
                ? "bg-[#00FF87]/20 text-[#00FF87]"
                : "border border-white/10 bg-slate-900/70 text-slate-300 hover:text-white"
            }`}
          >
            <Bell className="h-3.5 w-3.5" />
            {pushEnabled ? "Wicket Alerts On" : "Enable Wicket Alerts"}
          </button>
        </div>

        <div className="mb-4 flex gap-2">
          {["all", "wicket", "six", "four"].map((t) => (
            <button
              key={t}
              type="button"
              onClick={() => setFilter(t)}
              className={`rounded-lg px-3 py-1 text-xs font-semibold capitalize transition ${
                filter === t
                  ? "bg-[#00FF87] text-slate-950"
                  : "bg-slate-900/70 text-slate-300 hover:text-white"
              }`}
            >
              {t}
            </button>
          ))}
        </div>

        {events.length === 0 ? (
          <p className="py-8 text-center text-xs text-slate-400">
            No key moments recorded yet for this filter.
          </p>
        ) : (
          <div className="max-h-64 space-y-2 overflow-y-auto">
            {events.map((ev) => (
              <div
                key={ev.id}
                className="flex items-start justify-between rounded-xl border border-white/5 bg-slate-900/70 p-3 text-xs"
              >
                <div>
                  <span
                    className={`mr-2 inline-block rounded px-1.5 py-0.5 text-[10px] font-bold uppercase ${
                      ev.event_type === "wicket"
                        ? "bg-rose-500/20 text-rose-300"
                        : ev.event_type === "six"
                        ? "bg-[#00FF87]/20 text-[#00FF87]"
                        : "bg-[#00E5FF]/20 text-[#00E5FF]"
                    }`}
                  >
                    {ev.event_type}
                  </span>
                  <strong className="text-white">{ev.title}</strong>
                  <p className="mt-1 text-slate-400">{ev.description}</p>
                </div>
                <span className="font-mono text-[10px] text-slate-500">#{ev.seq}</span>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* AI Innings Highlights */}
      <div className="glass-card rounded-2xl p-5">
        <div className="mb-3 flex items-center gap-2">
          <Sparkles className="h-5 w-5 text-[#00E5FF]" />
          <h3 className="text-base font-bold text-white">AI Innings Summary & Highlights</h3>
        </div>
        {(data?.highlights ?? []).length === 0 ? (
          <p className="text-xs text-slate-400">
            3 key AI highlights will appear automatically when an innings concludes.
          </p>
        ) : (
          <div className="grid gap-3 md:grid-cols-3">
            {data?.highlights.map((h) => (
              <div key={h.id} className="rounded-xl bg-slate-900/70 p-3 text-xs">
                <p className="mb-1 font-bold text-[#00FF87]">{h.headline}</p>
                <p className="text-slate-300">{h.summary}</p>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
