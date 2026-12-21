"""Pure cricket scoring, over formatting, and prediction bucket utilities."""

BUCKETS = ("0-5", "6-10", "11+")


def format_overs(legal_balls: int) -> str:
    """Convert legal deliveries count to cricket overs notation (e.g. 13 -> '2.1')."""
    overs = legal_balls // 6
    balls = legal_balls % 6
    return f"{overs}.{balls}"


def calc_run_rate(runs: int, legal_balls: int) -> float:
    """Calculate current run rate (runs per over)."""
    if legal_balls <= 0:
        return 0.0
    return round((runs * 6) / legal_balls, 2)


def bucket_for_runs(runs: int) -> str:
    """Map an over's total runs to its prediction bucket."""
    if runs <= 5:
        return "0-5"
    if runs <= 10:
        return "6-10"
    return "11+"


def score_prediction(predicted_bucket: str, actual_bucket: str) -> int:
    """Score a prediction: 10 for exact, 3 for adjacent, 0 otherwise."""
    if predicted_bucket == actual_bucket:
        return 10
    try:
        idx_p = BUCKETS.index(predicted_bucket)
        idx_a = BUCKETS.index(actual_bucket)
    except ValueError:
        return 0
    return 3 if abs(idx_p - idx_a) == 1 else 0
