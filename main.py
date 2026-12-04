"""Undervisited Radar — rank the quiet Roblox games most likely to break out next.

Entry for the make.fun bounty:
https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4

Reads a single JSON snapshot from /input/<id>.in, scores every game still
under 25,000 total visits on how likely it is to reach 100,000 visits within
the next 30 days, and writes the top candidates to /output/<id>.out as
{"ranked": [...]}. Standard library only; run with no arguments.
"""

import json
import os

# --- Forecast constants ------------------------------------------------------
# Values tuned against the public practice snapshots. They stay grouped here so
# the scoring model reads as one block.

SPIKE_MULT = 4.0          # a day over this multiple of the window median is a one-off spike
GROWTH_FLOOR = 0.8        # lower clamp on the estimated daily growth rate
GROWTH_CEIL = 2.0         # upper clamp on the estimated daily growth rate
DAILY_CAP = 30.0          # a projected day never exceeds this multiple of the level
FAV_WEIGHT = 4.0          # weight of the favorites-per-visit quality term
NEW_GAME_BONUS = 0.5      # quality boost for a game released within the last few days
BREAKOUT_HURDLE = 100000  # total visits a game needs to count as "broken out"
DRIFT_GATE = 1.07         # week-over-week platform drift below this predicts nothing
K_BASE = 3                # candidates returned when drift just crosses the gate
K_SPAN = 4                # extra candidates added as drift climbs toward its ceiling
DRIFT_SPAN = 0.58         # drift range (1.07..1.65) the extra candidates ramp across
ELIGIBLE_VISITS = 25000   # only games below this total may be ranked
HORIZON = 30              # forward-projection window in days
NEW_GAME_AGE = 5          # days_since_release at or below this earns the new-game bonus
SPIKE_GROWTH = 0.75       # growth rate forced on a spike day (one-off blasts don't repeat)
FULL_WINDOW_DAYS = 14     # days of history needed for a trustworthy drift reading

INPUT_DIR = "/input"      # snapshot directory the harness mounts
OUTPUT_DIR = "/output"    # answer directory the harness reads


def median(values: list[int]) -> float:
    """Middle value of a non-empty list (mean of the two middles for even length)."""
    ordered = sorted(values)
    n = len(ordered)
    mid = n // 2
    return ordered[mid] if n % 2 else (ordered[mid - 1] + ordered[mid]) / 2


def is_spike(daily: list[int]) -> bool:
    """True when the newest day towers over the window's typical day."""
    med = median(daily)
    return med > 0 and daily[-1] > SPIKE_MULT * med


def robust_level(daily: list[int]) -> float:
    """A spike-resistant daily-visit level for one game.

    Normally the mean of the last five days. On a spike day the level comes
    from the four days just before it instead, and is anchored to the median,
    so a single viral day cannot inflate the baseline.
    """
    window = daily[-6:-2] if is_spike(daily) else daily[-5:]
    if not window or sum(window) == 0:
        return 0.0
    window_mean = sum(window) / len(window)
    anchor = median(daily) if is_spike(daily) else daily[-1]
    return max(window_mean, anchor)


def growth_rate(daily: list[int]) -> float:
    """Estimated daily growth: the newer half of the recent nonzero days over the older half.

    A spike day forces the rate down to SPIKE_GROWTH, since a one-off blast
    rarely repeats. Otherwise the ratio is clamped to [GROWTH_FLOOR,
    GROWTH_CEIL]; the 1e-9 keeps it finite on near-zero days.
    """
    if is_spike(daily):
        return SPIKE_GROWTH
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


def projected_total(daily: list[int]) -> float:
    """Total visits projected over the next HORIZON days, compounding daily.

    Each day starts from the robust level and grows at the estimated rate,
    never exceeding DAILY_CAP times the level.
    """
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


def score_game(game: dict) -> float:
    """Breakout score: projected visits over the remaining headroom, times quality.

    The margin is the projected 30-day volume divided by the visits still
    needed to reach BREAKOUT_HURDLE. Quality rewards favorite density and very
    young games, so beloved and brand-new titles outrank raw traffic alone.
    """
    headroom = max(BREAKOUT_HURDLE - game["visits"], 1)
    margin = projected_total(game["daily_visits"]) / headroom
    quality = 1.0
    if game["visits"] > 0:
        quality += FAV_WEIGHT * game["favorites"] / game["visits"]
    if game["days_since_release"] <= NEW_GAME_AGE:
        quality += NEW_GAME_BONUS
    return margin * quality


def platform_drift(games: list[dict]) -> float:
    """Week-over-week platform momentum: last week's mean per-game visits over the first's.

    +1 on both sides keeps the ratio finite when a week is empty.
    """
    first_week_mean = sum(sum(g["daily_visits"][:7]) for g in games) / len(games)
    last_week_mean = sum(sum(g["daily_visits"][7:]) for g in games) / len(games)
    return (last_week_mean + 1) / (first_week_mean + 1)


def candidate_count(drift: float) -> int:
    """Candidates to return: K_BASE up to K_BASE + K_SPAN as drift climbs."""
    ratio = min(max((drift - DRIFT_GATE) / DRIFT_SPAN, 0.0), 1.0)
    return K_BASE + round(K_SPAN * ratio)


def score_eligible_games(games: list[dict]) -> tuple[list[dict], list[tuple[float, str]]]:
    """Eligible games and their (score, id) pairs, sorted best-first."""
    eligible = [g for g in games if g["visits"] < ELIGIBLE_VISITS]
    scored = sorted(((score_game(g), g["id"]) for g in eligible), reverse=True)
    return eligible, scored


def rank_games(games: list[dict]) -> list[str]:
    """Ordered breakout candidates for one snapshot, possibly empty."""
    eligible, scored = score_eligible_games(games)
    if not scored:
        return []
    if len(eligible[0]["daily_visits"]) < FULL_WINDOW_DAYS:
        # Too few days for a drift signal (the brief's 7-day example): name the
        # single best prospect, and only when it actually scores.
        return [scored[0][1]] if scored[0][0] > 0 else []
    drift = platform_drift(games)
    if drift < DRIFT_GATE:
        return []  # a quiet week: nothing is about to pop
    return [gid for _, gid in scored[:candidate_count(drift)]]


def main() -> None:
    """Read the first /input/*.in snapshot, rank it, and write /output/<id>.out."""
    input_files = (
        sorted(f for f in os.listdir(INPUT_DIR) if f.endswith(".in"))
        if os.path.isdir(INPUT_DIR)
        else []
    )
    if not input_files:
        return
    input_path = os.path.join(INPUT_DIR, input_files[0])
    with open(input_path, encoding="utf-8") as fh:
        snapshot = json.loads(fh.read().lstrip("\ufeff"))
    ranked = rank_games(snapshot["games"])
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    output_path = os.path.join(OUTPUT_DIR, os.path.basename(input_path)[:-3] + ".out")
    with open(output_path, "w", encoding="utf-8") as fh:
        fh.write(json.dumps({"ranked": ranked}))


if __name__ == "__main__":
    main()
