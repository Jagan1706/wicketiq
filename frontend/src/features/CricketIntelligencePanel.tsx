"use client";

import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { MatchIntelligence } from "@/types/wicketiq";

interface Props {
  data: MatchIntelligence | null;
  loading: boolean;
}

export function CricketIntelligencePanel({ data, loading }: Props) {
  if (loading) {
    return (
      <div className="grid gap-4 md:grid-cols-2">
        {[1, 2, 3, 4].map((i) => (
          <div key={i} className="glass-card h-56 animate-pulse rounded-2xl p-4" />
        ))}
      </div>
    );
  }

  if (!data || (data.batting.length === 0 && data.bowling.length === 0)) {
    return (
      <div className="glass-card rounded-2xl p-8 text-center text-slate-400">
        Waiting for deliveries to populate Cricket Intelligence analytics...
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Wagon Wheel & Pitch Map */}
      <div className="grid gap-4 md:grid-cols-2">
        <div className="glass-card rounded-2xl p-4">
          <h3 className="mb-3 text-sm font-semibold uppercase tracking-wider text-[#00FF87]">
            Wagon Wheel (Shot Dispersion)
          </h3>
          <div className="flex justify-center">
            <svg viewBox="0 0 200 200" className="h-52 w-52" aria-label="Wagon wheel chart">
              <circle cx="100" cy="100" r="92" fill="rgba(0,255,135,0.05)" stroke="rgba(0,255,135,0.25)" />
              <circle cx="100" cy="100" r="46" fill="none" stroke="rgba(255,255,255,0.12)" strokeDasharray="3 3" />
              <rect x="96" y="88" width="8" height="24" rx="2" fill="#cbd5e1" opacity="0.5" />
              {data.wagon_wheel.map((shot) => {
                const rad = (shot.angle * Math.PI) / 180;
                const r = shot.distance * 88;
                const x2 = 100 + r * Math.cos(rad);
                const y2 = 100 + r * Math.sin(rad);
                const color =
                  shot.runs === 6
                    ? "#00FF87"
                    : shot.runs === 4
                    ? "#00E5FF"
                    : "#94a3b8";
                return (
                  <line
                    key={shot.seq}
                    x1="100"
                    y1="100"
                    x2={x2}
                    y2={y2}
                    stroke={color}
                    strokeWidth={shot.runs >= 4 ? 2.2 : 1.2}
                    opacity={0.85}
                  />
                );
              })}
            </svg>
          </div>
          <div className="mt-2 flex justify-center gap-4 text-xs text-slate-400">
            <span className="flex items-center gap-1">
              <span className="h-2 w-2 rounded-full bg-[#00FF87]" /> Sixes
            </span>
            <span className="flex items-center gap-1">
              <span className="h-2 w-2 rounded-full bg-[#00E5FF]" /> Fours
            </span>
            <span className="flex items-center gap-1">
              <span className="h-2 w-2 rounded-full bg-slate-400" /> Singles/Twos
            </span>
          </div>
        </div>

        <div className="glass-card rounded-2xl p-4">
          <h3 className="mb-3 text-sm font-semibold uppercase tracking-wider text-[#00E5FF]">
            Pitch Map (Delivery Lengths)
          </h3>
          <div className="flex justify-center">
            <svg viewBox="0 0 200 200" className="h-52 w-52" aria-label="Pitch map chart">
              <rect x="55" y="10" width="90" height="180" rx="8" fill="rgba(255,255,255,0.04)" stroke="rgba(255,255,255,0.15)" />
              <line x1="55" y1="50" x2="145" y2="50" stroke="rgba(255,255,255,0.12)" strokeDasharray="3 3" />
              <line x1="55" y1="115" x2="145" y2="115" stroke="rgba(255,255,255,0.12)" strokeDasharray="3 3" />
              <line x1="55" y1="160" x2="145" y2="160" stroke="rgba(255,255,255,0.2)" />
              {data.pitch_map.map((p) => {
                const cx = 100 + p.x * 35;
                const cy = 20 + p.y * 155;
                const fill = p.is_wicket
                  ? "#fb7185"
                  : p.runs >= 4
                  ? "#00FF87"
                  : "#00E5FF";
                return <circle key={p.seq} cx={cx} cy={cy} r={p.is_wicket ? 4.5 : 3} fill={fill} opacity={0.85} />;
              })}
            </svg>
          </div>
          <div className="mt-2 flex justify-center gap-4 text-xs text-slate-400">
            <span className="flex items-center gap-1">
              <span className="h-2 w-2 rounded-full bg-rose-400" /> Wicket
            </span>
            <span className="flex items-center gap-1">
              <span className="h-2 w-2 rounded-full bg-[#00FF87]" /> Boundary
            </span>
            <span className="flex items-center gap-1">
              <span className="h-2 w-2 rounded-full bg-[#00E5FF]" /> Normal
            </span>
          </div>
        </div>
      </div>

      {/* Over-by-over Run Progression */}
      <div className="glass-card rounded-2xl p-4">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-sm font-semibold uppercase tracking-wider text-slate-200">
            Runs Per Over Progression
          </h3>
          {data.over_progression.length > 0 && (
            <div className="flex items-center gap-2 text-[11px] font-mono">
              <span className="rounded-lg bg-[#00E5FF]/15 px-2.5 py-0.5 text-[#00E5FF]">
                Avg:{" "}
                {(
                  data.over_progression.reduce((s, o) => s + o.runs, 0) /
                  data.over_progression.length
                ).toFixed(1)}{" "}
                RPO
              </span>
              <span className="rounded-lg bg-[#00FF87]/15 px-2.5 py-0.5 text-[#00FF87]">
                Peak: {Math.max(...data.over_progression.map((o) => o.runs))} runs
              </span>
            </div>
          )}
        </div>
        <div className="h-56 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={data.over_progression} margin={{ top: 8, right: 8, left: -18, bottom: 0 }}>
              <defs>
                <linearGradient id="overGreenGrad" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor="#00FF87" stopOpacity={0.95} />
                  <stop offset="100%" stopColor="#059669" stopOpacity={0.45} />
                </linearGradient>
                <linearGradient id="overCyanGrad" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor="#00E5FF" stopOpacity={0.9} />
                  <stop offset="100%" stopColor="#0284c7" stopOpacity={0.4} />
                </linearGradient>
              </defs>
              <CartesianGrid stroke="rgba(255,255,255,0.06)" strokeDasharray="3 3" vertical={false} />
              <XAxis dataKey="over" stroke="#64748b" fontSize={11} tickLine={false} />
              <YAxis stroke="#64748b" fontSize={11} tickLine={false} axisLine={false} />
              <Tooltip
                cursor={{ fill: "rgba(255,255,255,0.04)" }}
                contentStyle={{
                  backgroundColor: "#0b1222",
                  borderColor: "rgba(0,255,135,0.35)",
                  borderRadius: "12px",
                  color: "#fff",
                  fontSize: "12px",
                }}
              />
              {data.over_progression.length > 0 && (
                <ReferenceLine
                  y={
                    data.over_progression.reduce((s, o) => s + o.runs, 0) /
                    data.over_progression.length
                  }
                  stroke="#00E5FF"
                  strokeDasharray="4 4"
                  strokeOpacity={0.6}
                />
              )}
              <Bar dataKey="runs" radius={[8, 8, 2, 2]}>
                {data.over_progression.map((entry, idx) => (
                  <Cell
                    key={`cell-${idx}`}
                    fill={
                      entry.runs >= 11
                        ? "url(#overGreenGrad)"
                        : entry.runs >= 6
                        ? "url(#overCyanGrad)"
                        : "#475569"
                    }
                  />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Batting & Bowling Tables */}
      <div className="grid gap-4 lg:grid-cols-2">
        <div className="glass-card overflow-x-auto rounded-2xl p-4">
          <h3 className="mb-3 text-sm font-semibold uppercase tracking-wider text-[#00FF87]">
            Batting Scorecard
          </h3>
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-white/10 text-slate-400">
                <th className="py-2">Batter</th>
                <th className="py-2 text-right">R</th>
                <th className="py-2 text-right">B</th>
                <th className="py-2 text-right">4s</th>
                <th className="py-2 text-right">6s</th>
                <th className="py-2 text-right">SR</th>
              </tr>
            </thead>
            <tbody>
              {data.batting.map((b) => (
                <tr key={b.name} className="border-b border-white/5">
                  <td className="py-2 font-medium text-white">
                    {b.name} {!b.is_out && <span className="text-[#00FF87]">*</span>}
                  </td>
                  <td className="py-2 text-right font-mono font-bold text-white">{b.runs}</td>
                  <td className="py-2 text-right font-mono text-slate-300">{b.balls}</td>
                  <td className="py-2 text-right font-mono text-slate-300">{b.fours}</td>
                  <td className="py-2 text-right font-mono text-slate-300">{b.sixes}</td>
                  <td className="py-2 text-right font-mono text-[#00E5FF]">{b.strike_rate}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <div className="glass-card overflow-x-auto rounded-2xl p-4">
          <h3 className="mb-3 text-sm font-semibold uppercase tracking-wider text-[#00E5FF]">
            Bowling Figures
          </h3>
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-white/10 text-slate-400">
                <th className="py-2">Bowler</th>
                <th className="py-2 text-right">O</th>
                <th className="py-2 text-right">R</th>
                <th className="py-2 text-right">W</th>
                <th className="py-2 text-right">Econ</th>
              </tr>
            </thead>
            <tbody>
              {data.bowling.map((bw) => (
                <tr key={bw.name} className="border-b border-white/5">
                  <td className="py-2 font-medium text-white">{bw.name}</td>
                  <td className="py-2 text-right font-mono text-slate-300">{bw.overs}</td>
                  <td className="py-2 text-right font-mono text-slate-300">{bw.runs}</td>
                  <td className="py-2 text-right font-mono font-bold text-[#00FF87]">{bw.wickets}</td>
                  <td className="py-2 text-right font-mono text-[#00E5FF]">{bw.economy}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
