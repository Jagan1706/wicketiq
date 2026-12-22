"use client";

import { useCallback, useEffect, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import {
  Activity,
  BarChart3,
  Bot,
  Brain,
  Flame,
  LogOut,
  MessageSquare,
  Play,
  Radio,
  User as UserIcon,
  WifiOff,
  X,
  Zap,
} from "lucide-react";
import { AuthModal } from "@/features/AuthModal";
import { CricketGPTPanel } from "@/features/CricketGPTPanel";
import { CricketIntelligencePanel } from "@/features/CricketIntelligencePanel";
import { FanVersePanel } from "@/features/FanVersePanel";
import { MomentFinderPanel } from "@/features/MomentFinderPanel";
import { PredictionLabPanel } from "@/features/PredictionLabPanel";
import { type TelemetryPayload, useMatchSocket } from "@/hooks/useMatchSocket";
import { api } from "@/services/api";
import type {
  BallEvent,
  ChatMessage,
  LeaderboardEntry,
  MLPrediction,
  MatchIntelligence,
  MatchSummary,
  MomentsData,
  PredictionRecord,
  User,
} from "@/types/wicketiq";

type TabId = "live" | "intelligence" | "predict" | "chat" | "ask" | "moments";

interface FlashEvent {
  id: number;
  label: string;
  sub: string;
  kind: "wicket" | "six" | "four";
}

export default function WicketIQPage() {
  const [matches, setMatches] = useState<MatchSummary[]>([]);
  const [activeMatchId, setActiveMatchId] = useState<string>("demo");
  const [balls, setBalls] = useState<BallEvent[]>([]);
  const [chatMessages, setChatMessages] = useState<ChatMessage[]>([]);
  const [intelligence, setIntelligence] = useState<MatchIntelligence | null>(null);
  const [mlPred, setMlPred] = useState<MLPrediction | null>(null);
  const [leaderboard, setLeaderboard] = useState<LeaderboardEntry[]>([]);
  const [myPredictions, setMyPredictions] = useState<PredictionRecord[]>([]);
  const [moments, setMoments] = useState<MomentsData | null>(null);
  const [flashEvent, setFlashEvent] = useState<FlashEvent | null>(null);

  const [activeTab, setActiveTab] = useState<TabId>("live");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [offlineScorecard, setOfflineScorecard] = useState<MatchSummary | null>(null);

  const [token, setToken] = useState<string | null>(null);
  const [user, setUser] = useState<User | null>(null);
  const [authOpen, setAuthOpen] = useState(false);
  const [showCreasePopup, setShowCreasePopup] = useState(true);

  // Register PWA service worker & restore auth/offline cache
  useEffect(() => {
    if (typeof window === "undefined") return;
    if ("serviceWorker" in navigator) {
      navigator.serviceWorker.register("/sw.js").catch(() => {});
    }
    const savedToken = localStorage.getItem("wicketiq_token");
    const savedUser = localStorage.getItem("wicketiq_user");
    if (savedToken && savedUser) {
      setToken(savedToken);
      try {
        setUser(JSON.parse(savedUser));
      } catch {
        // ignore
      }
    }
    const cachedMatch = localStorage.getItem(`wicketiq_offline_${activeMatchId}`);
    if (cachedMatch) {
      try {
        setOfflineScorecard(JSON.parse(cachedMatch));
      } catch {
        // ignore
      }
    }

    const onUnauthorized = () => {
      setToken(null);
      setUser(null);
      setMyPredictions([]);
      localStorage.removeItem("wicketiq_token");
      localStorage.removeItem("wicketiq_user");
      setAuthOpen(true);
    };
    window.addEventListener("wicketiq:unauthorized", onUnauthorized);
    return () => window.removeEventListener("wicketiq:unauthorized", onUnauthorized);
  }, [activeMatchId]);

  const loadMatchData = useCallback(
    async (matchId: string) => {
      setLoading(true);
      setError(null);
      try {
        const [allMatches, ballsRes, chatRes, intelRes, mlRes, lbRes, momRes] =
          await Promise.all([
            api.getMatches(),
            api.getBallsSince(matchId, 0),
            api.getChat(matchId),
            api.getIntelligence(matchId),
            api.getMLPredictions(matchId),
            api.getLeaderboard(matchId),
            api.getMoments(matchId),
          ]);
        setMatches(allMatches);
        setBalls(ballsRes.balls.slice(-40).reverse());
        setChatMessages(chatRes);
        setIntelligence(intelRes);
        setMlPred(mlRes);
        setLeaderboard(lbRes);
        setMoments(momRes);

        const active = allMatches.find((m) => m.id === matchId);
        if (active && typeof window !== "undefined") {
          localStorage.setItem(`wicketiq_offline_${matchId}`, JSON.stringify(active));
        }

        if (token) {
          const mine = await api.getMyPredictions(matchId, token);
          setMyPredictions(mine);
        }
      } catch (err) {
        setError(
          err instanceof Error
            ? err.message
            : "Unable to reach WicketIQ server. Showing cached offline scorecard if available."
        );
      } finally {
        setLoading(false);
      }
    },
    [token]
  );

  useEffect(() => {
    void loadMatchData(activeMatchId);
  }, [activeMatchId, loadMatchData]);

  const triggerFlash = useCallback((ev: FlashEvent) => {
    setFlashEvent(ev);
    setTimeout(() => {
      setFlashEvent((cur) => (cur?.id === ev.id ? null : cur));
    }, 2400);
  }, []);

  const handleLiveBall = useCallback(
    (ball: BallEvent) => {
      setBalls((prev) => {
        if (prev.some((b) => b.seq === ball.seq)) return prev;
        return [ball, ...prev].slice(0, 50);
      });

      if (ball.is_wicket) {
        triggerFlash({
          id: ball.seq,
          label: "WICKET!",
          sub: `${ball.batter} (${ball.wicket_type ?? "out"}) — ${ball.bowler} strikes!`,
          kind: "wicket",
        });
      } else if (ball.batter_runs === 6) {
        triggerFlash({
          id: ball.seq,
          label: "MAXIMUM SIX!",
          sub: `${ball.batter} launches ${ball.bowler} over the ropes!`,
          kind: "six",
        });
      } else if (ball.batter_runs === 4) {
        triggerFlash({
          id: ball.seq,
          label: "CRISP FOUR!",
          sub: `${ball.batter} finds the boundary off ${ball.bowler}!`,
          kind: "four",
        });
      }

      if (ball.scoreboard) {
        const sb = ball.scoreboard;
        setMatches((prev) =>
          prev.map((m) => {
            if (m.id !== ball.match_id) return m;
            const updatedInnings = m.innings.map((inn) =>
              inn.innings_number === sb.innings_number
                ? {
                    ...inn,
                    runs: sb.runs,
                    wickets: sb.wickets,
                    legal_balls: sb.legal_balls,
                    overs: sb.overs,
                    run_rate: sb.run_rate,
                  }
                : inn
            );
            const updated: MatchSummary = {
              ...m,
              latest_seq: ball.seq,
              current_innings: sb.innings_number,
              batting_team: sb.batting_team,
              bowling_team: sb.bowling_team,
              target_runs: sb.target_runs,
              innings: updatedInnings,
            };
            if (typeof window !== "undefined") {
              localStorage.setItem(
                `wicketiq_offline_${m.id}`,
                JSON.stringify(updated)
              );
            }
            return updated;
          })
        );
      }

      if (
        ball.is_wicket &&
        typeof window !== "undefined" &&
        "Notification" in window &&
        Notification.permission === "granted"
      ) {
        new Notification(`WICKET! ${ball.batter}`, {
          body: `${ball.bowler} strikes (${ball.wicket_type ?? "out"})`,
        });
      }
    },
    [triggerFlash]
  );

  const handleLiveChat = useCallback((msg: ChatMessage) => {
    setChatMessages((prev) => {
      if (prev.some((m) => m.id === msg.id)) return prev;
      return [...prev, msg];
    });
  }, []);

  const handleTelemetry = useCallback((telemetry: TelemetryPayload) => {
    setMlPred(telemetry.ml);
    setLeaderboard(telemetry.leaderboard);
    setMoments(telemetry.moments);
  }, []);

  const currentMatch =
    matches.find((m) => m.id === activeMatchId) ?? offlineScorecard;
  const initialSeq = currentMatch?.latest_seq ?? 0;

  const { connectionState } = useMatchSocket(
    activeMatchId,
    initialSeq,
    handleLiveBall,
    handleLiveChat,
    handleTelemetry
  );

  const activeInnings = currentMatch?.innings.find(
    (i) => i.innings_number === currentMatch.current_innings
  );

  const latestBall = balls[0] ?? null;
  const strikerStat = latestBall
    ? intelligence?.batting.find((b) => b.name === latestBall.batter)
    : undefined;
  const nonStrikerStat = latestBall
    ? intelligence?.batting.find((b) => b.name === latestBall.non_striker)
    : undefined;
  const bowlerStat = latestBall
    ? intelligence?.bowling.find((bw) => bw.name === latestBall.bowler)
    : undefined;

  const handleAuthSuccess = (newToken: string, newUser: User) => {
    setToken(newToken);
    setUser(newUser);
    localStorage.setItem("wicketiq_token", newToken);
    localStorage.setItem("wicketiq_user", JSON.stringify(newUser));
  };

  const handleLogout = () => {
    setToken(null);
    setUser(null);
    setMyPredictions([]);
    localStorage.removeItem("wicketiq_token");
    localStorage.removeItem("wicketiq_user");
  };

  const handleAdminSimulate = async () => {
    if (!token) return;
    try {
      await api.simulateBall(activeMatchId, token, 1);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Simulation failed");
    }
  };

  const tabs: Array<{ id: TabId; label: string; icon: React.ReactNode }> = [
    { id: "live", label: "Live Feed", icon: <Activity className="h-4 w-4" /> },
    { id: "intelligence", label: "Intelligence", icon: <BarChart3 className="h-4 w-4" /> },
    { id: "predict", label: "Predict & ML", icon: <Brain className="h-4 w-4" /> },
    { id: "chat", label: "FanVerse", icon: <MessageSquare className="h-4 w-4" /> },
    { id: "ask", label: "CricketGPT", icon: <Bot className="h-4 w-4" /> },
    { id: "moments", label: "Moments", icon: <Zap className="h-4 w-4" /> },
  ];

  const handleTabChange = (tabId: TabId) => {
    setActiveTab(tabId);
    if (tabId === "intelligence") {
      void api.getIntelligence(activeMatchId).then(setIntelligence).catch(() => {});
    }
  };

  return (
    <div className="min-h-screen pb-14">
      {/* Top Navbar */}
      <header className="sticky top-0 z-30 border-b border-white/10 bg-[#050911]/85 backdrop-blur-md">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-4 py-3">
          <div className="flex items-center gap-3">
            <motion.div
              animate={{ rotate: [0, 6, -6, 0] }}
              transition={{ repeat: Infinity, duration: 4, ease: "easeInOut" }}
              className="flex h-9 w-9 items-center justify-center rounded-xl bg-[#00FF87]/15 text-[#00FF87] neon-border"
            >
              <Zap className="h-5 w-5" />
            </motion.div>
            <div>
              <h1 className="text-lg font-extrabold tracking-tight text-white">
                WICKET<span className="text-[#00FF87]">IQ</span>
              </h1>
              <p className="hidden text-[11px] text-slate-400 sm:block">
                Every ball tells a story. Every decision changes the game.
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {/* Connection Badge */}
            <span
              className={`flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-semibold ${
                connectionState === "live"
                  ? "bg-[#00FF87]/15 text-[#00FF87] shadow-[0_0_12px_rgba(0,255,135,0.25)]"
                  : connectionState === "offline"
                  ? "bg-rose-500/20 text-rose-300"
                  : "bg-amber-500/20 text-amber-300"
              }`}
            >
              {connectionState === "offline" ? (
                <WifiOff className="h-3.5 w-3.5" />
              ) : (
                <Radio className="h-3.5 w-3.5 animate-pulse" />
              )}
              {connectionState.toUpperCase()}
            </span>

            {/* Match Switcher */}
            {matches.length > 0 && (
              <select
                aria-label="Select live match"
                value={activeMatchId}
                onChange={(e) => setActiveMatchId(e.target.value)}
                className="rounded-xl border border-white/10 bg-slate-900/90 px-3 py-1.5 text-xs font-medium text-white focus:border-[#00FF87] focus:outline-none"
              >
                {matches.map((m) => (
                  <option key={m.id} value={m.id}>
                    {m.team_a_short} vs {m.team_b_short} ({m.id})
                  </option>
                ))}
              </select>
            )}

            {/* Admin Simulate Button */}
            {user?.role === "admin" && (
              <motion.button
                whileTap={{ scale: 0.94 }}
                type="button"
                onClick={handleAdminSimulate}
                className="flex items-center gap-1 rounded-xl bg-[#00E5FF] px-3 py-1.5 text-xs font-bold text-slate-950 transition hover:bg-cyan-300"
              >
                <Play className="h-3.5 w-3.5" /> Simulate Ball
              </motion.button>
            )}

            {/* Auth Button */}
            {user ? (
              <div className="flex items-center gap-2 rounded-xl border border-white/10 bg-slate-900/80 px-3 py-1.5 text-xs">
                <UserIcon className="h-3.5 w-3.5 text-[#00FF87]" />
                <span className="font-semibold text-white">{user.name}</span>
                <span className="rounded bg-white/10 px-1.5 py-0.5 text-[10px] uppercase text-slate-300">
                  {user.role}
                </span>
                <button
                  type="button"
                  onClick={handleLogout}
                  aria-label="Log out"
                  className="ml-1 text-slate-400 hover:text-white"
                >
                  <LogOut className="h-3.5 w-3.5" />
                </button>
              </div>
            ) : (
              <motion.button
                whileHover={{ scale: 1.03 }}
                whileTap={{ scale: 0.95 }}
                type="button"
                onClick={() => setAuthOpen(true)}
                className="rounded-xl bg-[#00FF87] px-3.5 py-1.5 text-xs font-bold text-slate-950 transition hover:bg-[#00e67a]"
              >
                Sign In / Join
              </motion.button>
            )}
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-6xl space-y-6 px-4 pt-6">
        {error && (
          <div
            className="rounded-xl border border-amber-500/30 bg-amber-500/10 px-4 py-3 text-xs text-amber-200"
            role="alert"
          >
            {error}
          </div>
        )}

        {/* Broadcast Event Flash Banner (WICKET / SIX / FOUR) */}
        <AnimatePresence>
          {flashEvent && (
            <motion.div
              key={flashEvent.id}
              initial={{ opacity: 0, scale: 0.92, y: -12 }}
              animate={{ opacity: 1, scale: 1, y: 0 }}
              exit={{ opacity: 0, scale: 0.95, y: -8 }}
              transition={{ type: "spring", stiffness: 380, damping: 24 }}
              className={`flex items-center justify-between rounded-2xl border px-5 py-3 shadow-2xl ${
                flashEvent.kind === "wicket"
                  ? "border-rose-400/60 bg-gradient-to-r from-rose-600/30 to-rose-900/30 text-rose-100"
                  : flashEvent.kind === "six"
                  ? "border-[#00FF87]/70 bg-gradient-to-r from-[#00FF87]/25 to-emerald-900/30 text-white"
                  : "border-[#00E5FF]/60 bg-gradient-to-r from-[#00E5FF]/20 to-cyan-900/30 text-white"
              }`}
            >
              <div className="flex items-center gap-3">
                <Flame className="h-5 w-5 animate-bounce text-[#00FF87]" />
                <div>
                  <span className="mr-2 font-mono text-sm font-black tracking-wider">
                    {flashEvent.label}
                  </span>
                  <span className="text-xs opacity-90">{flashEvent.sub}</span>
                </div>
              </div>
              <div className="flex items-center gap-3">
                <svg viewBox="0 0 80 28" className="hidden h-7 w-20 sm:block" aria-hidden="true">
                  <motion.path
                    d="M 4 24 Q 40 -4 76 24"
                    fill="none"
                    stroke={flashEvent.kind === "wicket" ? "#fb7185" : "#00FF87"}
                    strokeWidth="2.5"
                    strokeLinecap="round"
                    initial={{ pathLength: 0, opacity: 0.4 }}
                    animate={{ pathLength: 1, opacity: 1 }}
                    transition={{ duration: 0.65, ease: "easeOut" }}
                  />
                </svg>
                <span className="font-mono text-[11px] opacity-70">LIVE HUD</span>
              </div>
            </motion.div>
          )}
        </AnimatePresence>

        {/* Hero Live Scoreboard */}
        {loading && !currentMatch ? (
          <div className="glass-card h-44 animate-pulse rounded-3xl p-6" />
        ) : currentMatch ? (
          <motion.section
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            aria-label="Live match scoreboard"
            className="glass-card neon-border shimmer-sweep relative overflow-hidden rounded-3xl p-5 sm:p-6"
          >
            <div className="flex flex-col justify-between gap-4 md:flex-row md:items-center">
              <div>
                <div className="mb-1.5 flex items-center gap-2 text-xs text-slate-400">
                  <span className="flex items-center gap-1.5 rounded-full bg-[#00FF87]/15 px-2.5 py-0.5 font-semibold text-[#00FF87]">
                    <span className="h-1.5 w-1.5 animate-ping rounded-full bg-[#00FF87]" />
                    INNINGS {currentMatch.current_innings}
                  </span>
                  <span>{currentMatch.venue}</span>
                </div>
                <h2 className="text-xl font-bold text-white sm:text-2xl">
                  {currentMatch.title}
                </h2>
                <p className="mt-1 text-xs text-slate-300">
                  Batting: <strong className="text-white">{currentMatch.batting_team}</strong>{" "}
                  • Bowling: <strong className="text-slate-200">{currentMatch.bowling_team}</strong>
                  {currentMatch.target_runs && (
                    <span className="ml-2 text-[#00E5FF]">
                      • Target: {currentMatch.target_runs}
                    </span>
                  )}
                </p>
              </div>

              <div className="flex items-baseline gap-4">
                <div className="text-right">
                  <motion.div
                    key={`${activeInnings?.runs}-${activeInnings?.wickets}`}
                    initial={{ scale: 1.12, color: "#00FF87" }}
                    animate={{ scale: 1, color: "#ffffff" }}
                    transition={{ type: "spring", stiffness: 300, damping: 20 }}
                    className="font-mono text-4xl font-black tracking-tight sm:text-5xl"
                  >
                    {activeInnings ? `${activeInnings.runs}/${activeInnings.wickets}` : "0/0"}
                  </motion.div>
                  <div className="mt-1 flex items-center justify-end gap-3 font-mono text-xs text-slate-300">
                    <span>Overs: {activeInnings?.overs ?? "0.0"}</span>
                    <span className="text-[#00FF87]">
                      CRR: {activeInnings?.run_rate?.toFixed(2) ?? "0.00"}
                    </span>
                  </div>
                </div>
              </div>
            </div>

            {/* Live AI Win-Probability HUD Bar */}
            {mlPred && (
              <div className="mt-4 border-t border-white/10 pt-3">
                <div className="mb-1 flex items-center justify-between text-[11px] font-semibold">
                  <span className="text-[#00FF87]">
                    {mlPred.batting_team} {mlPred.win_probability[mlPred.batting_team] ?? 50}%
                  </span>
                  <span className="font-mono text-[10px] uppercase tracking-wider text-slate-400">
                    Live AI Win Probability
                  </span>
                  <span className="text-[#00E5FF]">
                    {mlPred.bowling_team} {mlPred.win_probability[mlPred.bowling_team] ?? 50}%
                  </span>
                </div>
                <div className="relative flex h-2 w-full overflow-hidden rounded-full bg-slate-800/90">
                  <motion.div
                    initial={false}
                    animate={{
                      width: `${mlPred.win_probability[mlPred.batting_team] ?? 50}%`,
                    }}
                    transition={{ type: "spring", stiffness: 120, damping: 20 }}
                    className="h-full bg-gradient-to-r from-[#00FF87] to-emerald-400 shadow-[0_0_12px_rgba(0,255,135,0.6)]"
                  />
                  <motion.div
                    initial={false}
                    animate={{
                      width: `${mlPred.win_probability[mlPred.bowling_team] ?? 50}%`,
                    }}
                    transition={{ type: "spring", stiffness: 120, damping: 20 }}
                    className="h-full bg-gradient-to-r from-cyan-400 to-[#00E5FF]"
                  />
                </div>
              </div>
            )}

            {/* Recent Balls Strip */}
            <div className="mt-5 flex flex-wrap items-center gap-2 border-t border-white/10 pt-4">
              <span className="mr-1 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                Recent Balls:
              </span>
              <AnimatePresence initial={false}>
                {balls.slice(0, 8).map((b) => (
                  <motion.span
                    key={b.seq}
                    layout
                    initial={{ scale: 0.4, opacity: 0 }}
                    animate={{ scale: 1, opacity: 1 }}
                    transition={{ type: "spring", stiffness: 400, damping: 22 }}
                    className={`flex h-7 min-w-7 items-center justify-center rounded-full px-2 font-mono text-xs font-bold ${
                      b.is_wicket
                        ? "bg-rose-500 text-white shadow-[0_0_10px_rgba(244,63,94,0.5)]"
                        : b.batter_runs === 6
                        ? "bg-[#00FF87] text-slate-950 shadow-[0_0_10px_rgba(0,255,135,0.5)]"
                        : b.batter_runs === 4
                        ? "bg-[#00E5FF] text-slate-950 shadow-[0_0_10px_rgba(0,229,255,0.4)]"
                        : "bg-slate-800 text-slate-200"
                    }`}
                  >
                    {b.is_wicket
                      ? "W"
                      : b.extra_type
                      ? `${b.total_runs}${b.extra_type[0].toUpperCase()}`
                      : b.total_runs}
                  </motion.span>
                ))}
              </AnimatePresence>
            </div>
          </motion.section>
        ) : null}

        {/* Gliding Module Navigation Tabs */}
        <nav
          role="tablist"
          aria-label="WicketIQ Modules"
          className="flex gap-2 overflow-x-auto pb-1"
        >
          {tabs.map((tab) => {
            const isActive = activeTab === tab.id;
            return (
              <button
                key={tab.id}
                role="tab"
                aria-selected={isActive}
                type="button"
                onClick={() => handleTabChange(tab.id)}
                className={`relative flex shrink-0 items-center gap-2 rounded-xl px-4 py-2.5 text-xs font-bold transition ${
                  isActive ? "text-slate-950" : "glass-card text-slate-300 hover:text-white"
                }`}
              >
                {isActive && (
                  <motion.span
                    layoutId="activeTabPill"
                    transition={{ type: "spring", stiffness: 380, damping: 28 }}
                    className="absolute inset-0 rounded-xl bg-[#00FF87] shadow-[0_0_18px_rgba(0,255,135,0.35)]"
                  />
                )}
                <span className="relative z-10 flex items-center gap-2">
                  {tab.icon}
                  {tab.label}
                </span>
              </button>
            );
          })}
        </nav>

        {/* Active Module Content */}
        {activeTab === "live" && (
          <section aria-label="Ball by ball live feed" className="space-y-3">
            {balls.length === 0 ? (
              <div className="glass-card rounded-2xl p-8 text-center text-sm text-slate-400">
                Waiting for the first delivery of this match...
              </div>
            ) : (
              <AnimatePresence initial={false}>
                {balls.map((b) => (
                  <motion.div
                    key={b.seq}
                    layout
                    initial={{ opacity: 0, y: -14, scale: 0.98 }}
                    animate={{ opacity: 1, y: 0, scale: 1 }}
                    transition={{ type: "spring", stiffness: 340, damping: 26 }}
                    className="glass-card flex items-start justify-between gap-4 rounded-2xl p-4 hover:border-white/20"
                  >
                    <div className="flex items-start gap-3">
                      <span
                        className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-xl font-mono text-sm font-black ${
                          b.is_wicket
                            ? "bg-rose-500 text-white"
                            : b.batter_runs === 6
                            ? "bg-[#00FF87] text-slate-950"
                            : b.batter_runs === 4
                            ? "bg-[#00E5FF] text-slate-950"
                            : "bg-slate-800 text-slate-200"
                        }`}
                      >
                        {b.is_wicket ? "W" : b.total_runs}
                      </span>
                      <div>
                        <div className="flex flex-wrap items-center gap-2 text-xs">
                          <span className="font-mono font-bold text-[#00FF87]">
                            Ov {b.over_number}.{b.ball_number}
                          </span>
                          <span className="font-semibold text-white">
                            {b.bowler} to {b.batter}
                          </span>
                          <span className="font-mono text-[10px] text-slate-500">
                            seq #{b.seq}
                          </span>
                        </div>
                        <p className="mt-1 text-sm text-slate-200">{b.commentary}</p>
                      </div>
                    </div>
                  </motion.div>
                ))}
              </AnimatePresence>
            )}
          </section>
        )}

        {activeTab === "intelligence" && (
          <CricketIntelligencePanel data={intelligence} loading={loading} />
        )}

        {activeTab === "predict" && currentMatch && (
          <PredictionLabPanel
            match={currentMatch}
            ml={mlPred}
            leaderboard={leaderboard}
            myPredictions={myPredictions}
            token={token}
            onRequireAuth={() => setAuthOpen(true)}
            onPredictionSubmitted={() => {
              if (token) {
                void api
                  .getMyPredictions(currentMatch.id, token)
                  .then(setMyPredictions)
                  .catch(() => {});
              }
            }}
          />
        )}

        {activeTab === "chat" && (
          <FanVersePanel
            matchId={activeMatchId}
            messages={chatMessages}
            token={token}
            onRequireAuth={() => setAuthOpen(true)}
            onMessageUpdated={(updated) =>
              setChatMessages((prev) =>
                prev.map((m) => (m.id === updated.id ? updated : m))
              )
            }
          />
        )}

        {activeTab === "ask" && <CricketGPTPanel matchId={activeMatchId} />}

        {activeTab === "moments" && <MomentFinderPanel data={moments} />}
      </main>

      <AuthModal
        open={authOpen}
        onClose={() => setAuthOpen(false)}
        onSuccess={handleAuthSuccess}
      />

      {/* Dismissible Live Batting & Bowling Pop-up */}
      <AnimatePresence>
        {showCreasePopup && latestBall && (
          <motion.aside
            initial={{ opacity: 0, y: 24, scale: 0.95 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: 20, scale: 0.95 }}
            transition={{ type: "spring", stiffness: 340, damping: 26 }}
            aria-label="Live batting and bowling details"
            className="glass-card neon-border fixed bottom-4 right-4 z-20 w-[calc(100vw-2rem)] max-w-xs rounded-2xl p-4 shadow-2xl"
          >
            <div className="mb-2.5 flex items-center justify-between border-b border-white/10 pb-2">
              <div className="flex items-center gap-2">
                <span className="h-2 w-2 animate-pulse rounded-full bg-[#00FF87]" />
                <span className="text-[11px] font-bold uppercase tracking-wider text-[#00FF87]">
                  On The Crease
                </span>
              </div>
              <button
                type="button"
                onClick={() => setShowCreasePopup(false)}
                aria-label="Close batting and bowling popup"
                className="rounded-lg p-1 text-slate-400 transition hover:bg-white/10 hover:text-white"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <div className="space-y-2 text-xs">
              <div className="flex items-center justify-between rounded-xl bg-slate-900/75 px-3 py-2">
                <div>
                  <p className="text-[10px] uppercase text-slate-400">Batting</p>
                  <p className="font-semibold text-white">
                    {latestBall.batter} <span className="text-[#00FF87]">*</span>
                  </p>
                  <p className="text-[11px] text-slate-400">{latestBall.non_striker}</p>
                </div>
                <div className="text-right font-mono">
                  <p className="font-bold text-[#00FF87]">
                    {strikerStat ? `${strikerStat.runs} (${strikerStat.balls})` : "—"}
                  </p>
                  <p className="text-[11px] text-slate-400">
                    {nonStrikerStat ? `${nonStrikerStat.runs} (${nonStrikerStat.balls})` : ""}
                  </p>
                </div>
              </div>

              <div className="flex items-center justify-between rounded-xl bg-slate-900/75 px-3 py-2">
                <div>
                  <p className="text-[10px] uppercase text-slate-400">Bowling</p>
                  <p className="font-semibold text-white">{latestBall.bowler}</p>
                </div>
                <div className="text-right font-mono">
                  <p className="font-bold text-[#00E5FF]">
                    {bowlerStat
                      ? `${bowlerStat.wickets}-${bowlerStat.runs} (${bowlerStat.overs})`
                      : `Ov ${latestBall.over_number}.${latestBall.ball_number}`}
                  </p>
                </div>
              </div>
            </div>
          </motion.aside>
        )}
      </AnimatePresence>
    </div>
  );
}
