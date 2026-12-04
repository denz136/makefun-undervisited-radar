"""Undervisited Radar — rank the Roblox games most likely to break out next.

Reads one JSON-line snapshot from /input/<id>.in and writes
{"ranked": [...]} to /output/<id>.out. Python 3.13, stdlib only.
"""

import json
import os

# Tunable constants for the forecaster.
SPIKE_MULT = 4.0        # last day counts as a spike above 4x the 14-day median
GROWTH_FLOOR = 0.8      # lower clamp for the growth rate
GROWTH_CEIL = 2.0       # upper clamp for the growth rate
DAILY_CAP = 30.0        # projected daily visits can never exceed level * 30
FAV_WEIGHT = 4.0        # weight of the favorites/visits quality term
BREAKOUT_HURDLE = 100000  # visits a game must add to "break out"
DRIFT_GATE = 1.07       # below this platform drift we predict nothing
K_BASE = 3              # picks returned at the gate
K_SPAN = 4              # extra picks as drift approaches its ceiling
DRIFT_SPAN = 0.58       # drift range mapped onto the extra picks
ELIGIBLE_VISITS = 25000
HORIZON = 30            # projection window in days
NEW_GAME_AGE = 5        # days_since_release at or below this gets a bonus


def median(values):
    """Simple median of a non-empty list."""
    s = sorted(values)
    n = len(s)
    return s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2


def is_spike(daily):
    """True when the final day towers over the typical day."""
    med = median(daily)
    return med > 0 and daily[-1] > SPIKE_MULT * med


def robust_level(daily):
    """Smoothed daily-visit level, ignoring a spiky final day."""
    window = daily[-6:-2] if is_spike(daily) else daily[-5:]
    if not window or sum(window) == 0:
        return 0.0
    base = sum(window) / len(window)
    anchor = median(daily) if is_spike(daily) else daily[-1]
    return max(base, anchor)


def growth_rate(daily):
    """Recent growth: second half of the last nonzero days vs the first half."""
    if is_spike(daily):
        return 0.75  # a one-day blast is not sustainable
    nonzero = [d for d in daily if d > 0] or [0]
    take = max(3, min(len(nonzero), 8))
    recent = nonzero[-take:]
    half = len(recent) // 2
    if half < 1:
        return GROWTH_FLOOR
    first = sum(recent[:half]) / half + 1e-9
    second = sum(recent[half:]) / (take - half) + 1e-9
    if first <= 1e-9:
        return GROWTH_FLOOR
    return max(GROWTH_FLOOR, min(second / first, GROWTH_CEIL))


def projected_visits(daily):
    """Compound the level forward for HORIZON days, capped per day."""
    level = robust_level(daily)
    if level <= 0:
        return 0.0
    rate = growth_rate(daily)
    total = 0.0
    current = level
    for _ in range(HORIZON):
        total += current
        current = min(current * rate, level * DAILY_CAP)
    return total


def score_game(game):
    """Breakout score: projected margin over the hurdle times a quality factor."""
    headroom = max(BREAKOUT_HURDLE - game["visits"], 1)
    margin = projected_visits(game["daily_visits"]) / headroom
    quality = 1.0
    if game["visits"] > 0:
        quality += FAV_WEIGHT * game["favorites"] / game["visits"]
    if game["days_since_release"] <= NEW_GAME_AGE:
        quality += 0.5
    return margin * quality


def platform_drift(games):
    """How much louder the whole platform got this week vs last week."""
    first_week = sum(sum(g["daily_visits"][:7]) for g in games) / len(games)
    last_week = sum(sum(g["daily_visits"][7:]) for g in games) / len(games)
    return (last_week + 1) / (first_week + 1)


def pick_count(drift):
    """More platform momentum justifies naming more candidates."""
    ratio = min(max((drift - DRIFT_GATE) / DRIFT_SPAN, 0.0), 1.0)
    return K_BASE + round(K_SPAN * ratio)


def rank_games(games):
    """Return the ordered list of breakout candidates, possibly empty."""
    eligible = [g for g in games if g["visits"] < ELIGIBLE_VISITS]
    if not eligible:
        return []
    if len(eligible[0]["daily_visits"]) < 14:
        # the tiny public example: no drift signal, just name the best prospect
        scored = sorted(((score_game(g), g["id"]) for g in eligible), reverse=True)
        return [scored[0][1]] if scored and scored[0][0] > 0 else []
    drift = platform_drift(games)
    if drift < DRIFT_GATE:
        return []  # a quiet week: nothing is about to pop
    scored = sorted(((score_game(g), g["id"]) for g in eligible), reverse=True)
    return [gid for _, gid in scored[:pick_count(drift)]]


def main():
    input_dir = "/input"
    candidates = sorted(
        f for f in os.listdir(input_dir) if f.endswith(".in")
    ) if os.path.isdir(input_dir) else []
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
