"use client";

import { useState } from "react";
import { Brain, Trophy } from "lucide-react";
import { api } from "@/services/api";
import type {
  LeaderboardEntry,
  MLPrediction,
  MatchSummary,
  PredictionRecord,
} from "@/types/wicketiq";

interface Props {
  match: MatchSummary;
  ml: MLPrediction | null;
  leaderboard: LeaderboardEntry[];
  myPredictions: PredictionRecord[];
  token: string | null;
  onRequireAuth: () => void;
  onPredictionSubmitted: () => void;
}

export function PredictionLabPanel({
  match,
  ml,
  leaderboard,
  myPredictions,
  token,
  onRequireAuth,
  onPredictionSubmitted,
}: Props) {
  const activeInnings = match.innings.find(
    (i) => i.innings_number === match.current_innings
  );
  const currentOver = activeInnings ? Math.floor(activeInnings.legal_balls / 6) + 1 : 1;
  const targetOver = Math.min(currentOver + 1, match.overs_limit);

  const [selectedBucket, setSelectedBucket] = useState<"0-5" | "6-10" | "11+">("6-10");
  const [submitting, setSubmitting] = useState(false);
  const [feedback, setFeedback] = useState<{ type: "ok" | "err"; text: string } | null>(
    null
  );

  const handlePredict = async () => {
    if (!token) {
      onRequireAuth();
      return;
    }
    setSubmitting(true);
    setFeedback(null);
    try {
      await api.submitPrediction(
        match.id,
        match.current_innings,
        targetOver,
        selectedBucket,
        token
      );
      setFeedback({
        type: "ok",
        text: `Locked in "${selectedBucket}" for Innings ${match.current_innings}, Over ${targetOver}!`,
      });
      onPredictionSubmitted();
    } catch (err) {
      setFeedback({
        type: "err",
        text: err instanceof Error ? err.message : "Prediction failed",
      });
    } finally {
      setSubmitting(false);
    }
  };

  const batProb = ml ? ml.win_probability[ml.batting_team] ?? 50 : 50;
  const bowlProb = ml ? ml.win_probability[ml.bowling_team] ?? 50 : 50;

  return (
    <div className="space-y-6">
      {/* AI Prediction Lab (Scikit-learn) */}
      <div className="glass-card neon-border rounded-2xl p-5">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Brain className="h-5 w-5 text-[#00FF87]" />
            <h3 className="text-base font-bold text-white">AI Prediction Lab (Scikit-learn)</h3>
          </div>
          {ml && (
            <span className="rounded-full bg-[#00FF87]/15 px-3 py-1 text-xs font-semibold text-[#00FF87]">
              Confidence: {Math.round(ml.confidence * 100)}%
            </span>
          )}
        </div>

        {ml ? (
          <div className="space-y-4">
            <div>
              <div className="mb-1.5 flex justify-between text-xs font-semibold">
                <span className="text-[#00FF87]">
                  {ml.batting_team} {batProb}%
                </span>
                <span className="text-[#00E5FF]">
                  {ml.bowling_team} {bowlProb}%
                </span>
              </div>
              <div className="flex h-3 w-full overflow-hidden rounded-full bg-slate-800">
                <div
                  className="bg-gradient-to-r from-[#00FF87] to-emerald-400 transition-all duration-500"
                  style={{ width: `${batProb}%` }}
                />
                <div
                  className="bg-gradient-to-r from-cyan-400 to-[#00E5FF] transition-all duration-500"
                  style={{ width: `${bowlProb}%` }}
                />
              </div>
            </div>

            <div className="grid grid-cols-3 gap-3">
              <div className="rounded-xl bg-slate-900/70 p-3">
                <p className="text-[11px] text-slate-400">Next Over Est.</p>
                <p className="font-mono text-lg font-bold text-[#00FF87]">
                  {ml.next_over_predicted_runs} runs
                </p>
                <p className="text-[11px] text-slate-400">
                  Bucket: {ml.next_over_predicted_bucket}
                </p>
              </div>
              <div className="rounded-xl bg-slate-900/70 p-3">
                <p className="text-[11px] text-slate-400">Projected Total</p>
                <p className="font-mono text-lg font-bold text-white">
                  {ml.predicted_innings_total}
                </p>
                <p className="text-[11px] text-slate-400">Innings {match.current_innings}</p>
              </div>
              <div className="rounded-xl bg-slate-900/70 p-3">
                <p className="text-[11px] text-slate-400">Momentum</p>
                <p
                  className={`font-mono text-lg font-bold ${
                    ml.momentum_score >= 0 ? "text-[#00FF87]" : "text-rose-400"
                  }`}
                >
                  {ml.momentum_score >= 0 ? `+${ml.momentum_score}` : ml.momentum_score}
                </p>
                <p className="text-[11px] text-slate-400">Last 12 balls</p>
              </div>
            </div>

            <div className="flex flex-wrap gap-2">
              {ml.factors.map((f) => (
                <span
                  key={f.label}
                  className="rounded-lg border border-white/10 bg-slate-900/60 px-2.5 py-1 text-xs text-slate-300"
                >
                  <strong className="text-white">{f.label}:</strong> {f.value}
                </span>
              ))}
            </div>

            <p className="text-[11px] italic text-slate-400">{ml.disclaimer}</p>
          </div>
        ) : (
          <p className="text-sm text-slate-400">Loading ML model telemetry...</p>
        )}
      </div>

      {/* Predict & Win + Leaderboard */}
      <div className="grid gap-4 lg:grid-cols-2">
        <div className="glass-card rounded-2xl p-5">
          <h3 className="mb-1 text-base font-bold text-white">Predict & Win</h3>
          <p className="mb-4 text-xs text-slate-400">
            Predict runs for <strong>Innings {match.current_innings}, Over {targetOver}</strong>.
            Exact = 10 pts, Adjacent = 3 pts. Locks when over begins!
          </p>

          <div className="mb-4 grid grid-cols-3 gap-2">
            {(["0-5", "6-10", "11+"] as const).map((bucket) => (
              <button
                key={bucket}
                type="button"
                onClick={() => setSelectedBucket(bucket)}
                className={`rounded-xl border py-3 font-mono text-sm font-bold transition ${
                  selectedBucket === bucket
                    ? "border-[#00FF87] bg-[#00FF87]/20 text-[#00FF87]"
                    : "border-white/10 bg-slate-900/70 text-slate-300 hover:border-white/30"
                }`}
              >
                {bucket} runs
              </button>
            ))}
          </div>

          <button
            type="button"
            disabled={submitting}
            onClick={handlePredict}
            className="w-full rounded-xl bg-[#00FF87] py-2.5 text-sm font-bold text-slate-950 transition hover:bg-[#00e67a] disabled:opacity-60"
          >
            {submitting ? "Submitting..." : token ? "Lock In Prediction" : "Sign In to Predict"}
          </button>

          {feedback && (
            <p
              className={`mt-3 rounded-lg px-3 py-2 text-xs ${
                feedback.type === "ok"
                  ? "bg-emerald-500/15 text-emerald-300"
                  : "bg-rose-500/15 text-rose-300"
              }`}
              role="status"
            >
              {feedback.text}
            </p>
          )}

          {myPredictions.length > 0 && (
            <div className="mt-4">
              <h4 className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-400">
                Your Recent Predictions
              </h4>
              <div className="max-h-36 space-y-1.5 overflow-y-auto">
                {myPredictions.slice(0, 6).map((p) => (
                  <div
                    key={p.id}
                    className="flex items-center justify-between rounded-lg bg-slate-900/60 px-3 py-1.5 text-xs"
                  >
                    <span className="text-slate-300">
                      I{p.innings_number} Ov {p.over_number}:{" "}
                      <strong className="text-white">{p.bucket}</strong>
                    </span>
                    <span
                      className={`font-mono font-bold ${
                        p.is_scored ? "text-[#00FF87]" : "text-slate-400"
                      }`}
                    >
                      {p.is_scored ? `+${p.points_awarded ?? 0} pts` : "Pending"}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>

        <div className="glass-card rounded-2xl p-5">
          <div className="mb-3 flex items-center gap-2">
            <Trophy className="h-5 w-5 text-amber-400" />
            <h3 className="text-base font-bold text-white">Live Leaderboard</h3>
          </div>
          {leaderboard.length === 0 ? (
            <p className="py-8 text-center text-xs text-slate-400">
              No scored predictions yet. Be the first to top the leaderboard!
            </p>
          ) : (
            <div className="space-y-2">
              {leaderboard.map((entry) => (
                <div
                  key={entry.user_id}
                  className="flex items-center justify-between rounded-xl bg-slate-900/70 px-3 py-2 text-xs"
                >
                  <div className="flex items-center gap-2.5">
                    <span className="flex h-6 w-6 items-center justify-center rounded-full bg-[#00FF87]/15 font-mono font-bold text-[#00FF87]">
                      #{entry.rank}
                    </span>
                    <div>
                      <p className="font-semibold text-white">{entry.name}</p>
                      <p className="text-[11px] text-slate-400">
                        {entry.exact_hits} exact • {entry.adjacent_hits} close
                      </p>
                    </div>
                  </div>
                  <span className="font-mono text-sm font-bold text-[#00FF87]">
                    {entry.total_points} pts
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
