"""Scikit-learn ML prediction engine for win probability, next-over runs, and innings total."""

from typing import Any

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression, Ridge

from app.services.score_engine import bucket_for_runs, calc_run_rate


class CricketMLEngine:
    """Trains lightweight Scikit-learn models on cricket state features and serves predictions."""

    def __init__(self) -> None:
        self._win_model = LogisticRegression(max_iter=300)
        self._over_model = Ridge(alpha=1.0)
        self._trained = False
        self._train_models()

    def _train_models(self) -> None:
        """Train models on deterministic, realistic T20 match-state feature vectors."""
        rng = np.random.default_rng(42)
        n_samples = 1200

        overs_done = rng.uniform(0.5, 19.5, n_samples)
        wickets_lost = rng.integers(0, 10, n_samples)
        crr = rng.uniform(4.5, 13.5, n_samples)
        rrr = rng.uniform(5.0, 15.0, n_samples)
        recent_12_runs = rng.integers(4, 34, n_samples)
        is_chasing = rng.integers(0, 2, n_samples)

        # Win probability target: higher CRR, fewer wickets, lower RRR, strong recent momentum
        logit = (
            0.55 * (crr - 7.8)
            - 0.42 * wickets_lost
            + 0.08 * (recent_12_runs - 14)
            - 0.48 * is_chasing * (rrr - crr)
            + 0.15 * (overs_done / 20.0)
        )
        probs = 1.0 / (1.0 + np.exp(-logit))
        y_win = (rng.uniform(0, 1, n_samples) < probs).astype(int)

        X = pd.DataFrame(
            {
                "overs_done": overs_done,
                "wickets_lost": wickets_lost,
                "crr": crr,
                "rrr": rrr,
                "recent_12_runs": recent_12_runs,
                "is_chasing": is_chasing,
            }
        )
        self._win_model.fit(X, y_win)

        # Next-over runs target
        y_over = np.clip(
            0.52 * crr
            + 0.18 * recent_12_runs
            - 0.35 * wickets_lost
            + 0.12 * overs_done
            + rng.normal(0, 1.4, n_samples),
            2.0,
            22.0,
        )
        self._over_model.fit(X, y_over)
        self._trained = True

    def predict(
        self,
        *,
        batting_team: str,
        bowling_team: str,
        runs: int,
        wickets: int,
        legal_balls: int,
        overs_limit: int,
        target_runs: int | None,
        recent_12_runs: int,
        recent_12_wickets: int,
    ) -> dict[str, Any]:
        """Compute explainable ML predictions from live match state."""
        overs_done = max(legal_balls / 6.0, 0.1)
        crr = calc_run_rate(runs, max(legal_balls, 1))
        balls_remaining = max(overs_limit * 6 - legal_balls, 1)
        is_chasing = 1 if target_runs is not None else 0
        rrr = (
            round(((target_runs - runs) * 6) / balls_remaining, 2)
            if target_runs is not None
            else crr
        )

        features = pd.DataFrame(
            [
                {
                    "overs_done": min(overs_done, float(overs_limit)),
                    "wickets_lost": wickets,
                    "crr": crr,
                    "rrr": rrr,
                    "recent_12_runs": recent_12_runs,
                    "is_chasing": is_chasing,
                }
            ]
        )

        win_prob = float(self._win_model.predict_proba(features)[0][1])
        win_pct = round(win_prob * 100.0, 1)
        bowl_pct = round(100.0 - win_pct, 1)

        next_over_est = float(np.clip(self._over_model.predict(features)[0], 2.0, 20.0))
        next_over_rounded = round(next_over_est, 1)

        remaining_overs = balls_remaining / 6.0
        wicket_factor = max(0.55, 1.0 - (wickets * 0.045))
        projected_total = int(round(runs + remaining_overs * max(crr, 6.2) * wicket_factor))
        if target_runs is not None:
            projected_total = min(projected_total, target_runs + 12)

        # Momentum score (-100 to +100)
        momentum = int(np.clip((recent_12_runs - 12) * 5 - recent_12_wickets * 22, -100, 100))
        confidence = round(float(np.clip(0.55 + (overs_done / overs_limit) * 0.35, 0.55, 0.92)), 2)

        factors = [
            {"label": "Current Run Rate", "value": f"{crr:.2f} RPO", "impact": "positive" if crr >= 8.0 else "neutral"},
            {"label": "Wickets in Hand", "value": f"{10 - wickets} remaining", "impact": "positive" if wickets <= 3 else "negative"},
            {"label": "Last 12 Balls", "value": f"{recent_12_runs} runs, {recent_12_wickets} wkts", "impact": "positive" if momentum >= 0 else "negative"},
        ]
        if target_runs is not None:
            factors.append(
                {
                    "label": "Required Run Rate",
                    "value": f"{rrr:.2f} RPO",
                    "impact": "positive" if rrr <= crr else "negative",
                }
            )

        return {
            "batting_team": batting_team,
            "bowling_team": bowling_team,
            "win_probability": {
                batting_team: win_pct,
                bowling_team: bowl_pct,
            },
            "next_over_predicted_runs": next_over_rounded,
            "next_over_predicted_bucket": bucket_for_runs(int(round(next_over_est))),
            "predicted_innings_total": projected_total,
            "momentum_score": momentum,
            "confidence": confidence,
            "factors": factors,
            "disclaimer": "ML statistical estimate from live match features — not a guaranteed outcome.",
        }


ml_engine = CricketMLEngine()
