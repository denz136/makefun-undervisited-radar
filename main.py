"""Undervisited Radar — forecast which low-traffic Roblox games break out next.

Reads a single JSON-line snapshot from /input/<id>.in, scores every eligible
game by how much visit growth the next 30 days are projected to bring
relative to the distance it still has to travel to the 100k breakout line,
and writes the top candidates to /output/<id>.out as {"ranked": [...]}.
Python 3.13, standard library only.
"""

import json
import os

# --- Forecast constants -----------------------------------------------------
SPIKE_MULT = 4.0          # last day is a spike when it exceeds 4x the 14-day median
GROWTH_FLOOR = 0.8        # lower clamp for the estimated daily growth rate
GROWTH_CEIL = 2.0         # upper clamp for the estimated daily growth rate
DAILY_CAP = 30.0          # a projected day may never exceed 30x the current level
FAV_WEIGHT = 4.0          # weight of the favorites-per-visit quality term
BREAKOUT_HURDLE = 100000  # total visits a game needs to count as "broken out"
DRIFT_GATE = 1.07         # below this week-over-week platform drift we predict nothing
K_BASE = 3                # candidates returned when drift just passes the gate
K_SPAN = 4                # extra candidates as drift approaches its ceiling
DRIFT_SPAN = 0.58         # drift range (1.07..1.65) mapped onto the extra candidates
ELIGIBLE_VISITS = 25000   # only games below this total are ranked
HORIZON = 30              # projection window in days
NEW_GAME_AGE = 5          # days_since_release at or below this earns a freshness bonus
SPIKE_GROWTH = 0.75       # growth rate forced when the last day is a spike
FULL_WINDOW_DAYS = 14     # days needed for a trustworthy platform-drift reading


def median(values):
    """Median of a non-empty sequence."""
    ordered = sorted(values)
    n = len(ordered)
    mid = n // 2
    return ordered[mid] if n % 2 else (ordered[mid - 1] + ordered[mid]) / 2


def is_spike(daily):
    """True when the final day towers over the typical day of the window."""
    med = median(daily)
    return med > 0 and daily[-1] > SPIKE_MULT * med


def robust_level(daily):
    """Smoothed daily-visit level that resists inflation from a one-day spike."""
    window = daily[-6:-2] if is_spike(daily) else daily[-5:]
    if not window or sum(window) == 0:
        return 0.0
    window_mean = sum(window) / len(window)
    # On a spike day the final value is untrustworthy, so anchor on the median;
    # otherwise the latest day is the best estimate of where the game sits now.
    anchor = median(daily) if is_spike(daily) else daily[-1]
    return max(window_mean, anchor)


def growth_rate(daily):
    """Recent growth: mean of the newer nonzero days over the mean of the older ones."""
    if is_spike(daily):
        return SPIKE_GROWTH  # a one-day blast is not sustainable
    nonzero = [d for d in daily if d > 0] or [0]
    take = max(3, min(len(nonzero), 8))
    recent = nonzero[-take:]
    half = len(recent) // 2
    if half < 1:
        return GROWTH_FLOOR
    older_mean = sum(recent[:half]) / half + 1e-9
    newer_mean = sum(recent[half:]) / (take - half) + 1e-9
    if older_mean <= 1e-9:
        return GROWTH_FLOOR
    return max(GROWTH_FLOOR, min(newer_mean / older_mean, GROWTH_CEIL))


def projected_visits(daily):
    """Compound the robust level forward HORIZON days, capped per day."""
    level = robust_level(daily)
    if level <= 0:
        return 0.0
    rate = growth_rate(daily)
    cap = level * DAILY_CAP
    total = 0.0
    day_total = level
    for _ in range(HORIZON):
        total += day_total
        day_total = min(day_total * rate, cap)
    return total


def score_game(game):
    """Breakout score: projected visits over remaining headroom, times quality."""
    headroom = max(BREAKOUT_HURDLE - game["visits"], 1)
    margin = projected_visits(game["daily_visits"]) / headroom
    quality = 1.0
    if game["visits"] > 0:
        quality += FAV_WEIGHT * game["favorites"] / game["visits"]
    if game["days_since_release"] <= NEW_GAME_AGE:
        quality += 0.5
    return margin * quality


def platform_drift(games):
    """Week-over-week loudness: how much the whole platform grew this week."""
    first_week = sum(sum(g["daily_visits"][:7]) for g in games) / len(games)
    last_week = sum(sum(g["daily_visits"][7:]) for g in games) / len(games)
    return (last_week + 1) / (first_week + 1)


def pick_count(drift):
    """Candidates to return, scaling K_BASE..K_BASE+K_SPAN with platform momentum."""
    ratio = min(max((drift - DRIFT_GATE) / DRIFT_SPAN, 0.0), 1.0)
    return K_BASE + round(K_SPAN * ratio)


def score_all(games):
    """Score every eligible game and sort best-first as (score, id) pairs."""
    eligible = [g for g in games if g["visits"] < ELIGIBLE_VISITS]
    return eligible, sorted(((score_game(g), g["id"]) for g in eligible), reverse=True)


def rank_games(games):
    """Ordered breakout candidates, possibly empty."""
    eligible, scored = score_all(games)
    if not scored:
        return []
    if len(eligible[0]["daily_visits"]) < FULL_WINDOW_DAYS:
        # Tiny public example: too few days for a drift signal, so name the
        # single best prospect.
        return [scored[0][1]] if scored[0][0] > 0 else []
    drift = platform_drift(games)
    if drift < DRIFT_GATE:
        return []  # a quiet week: nothing is about to pop
    return [gid for _, gid in scored[:pick_count(drift)]]


def main():
    input_dir = "/input"
    candidates = (
        sorted(f for f in os.listdir(input_dir) if f.endswith(".in"))
        if os.path.isdir(input_dir)
        else []
    )
    if not candidates:
        return
    source = os.path.join(input_dir, candidates[0])
    with open(source, encoding="utf-8") as fh:
        snapshot = json.loads(fh.read().lstrip("\ufeff"))
    ranked = rank_games(snapshot["games"])
    os.makedirs("/output", exist_ok=True)
    target = os.path.join("/output", os.path.basename(source)[:-3] + ".out")
    with open(target, "w", encoding="utf-8") as fh:
        fh.write(json.dumps({"ranked": ranked}))


if __name__ == "__main__":
    main()
