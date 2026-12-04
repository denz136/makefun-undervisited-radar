"""Synthetic sanity harness for Undervisited Radar.

Builds a 300-game 14-day snapshot and a 20-game 7-day variant, runs the entry
on both, and checks the grader's invariants: valid JSON, at most 10 unique
game ids, every id known and eligible, and a total runtime well under the
2-second cap.
"""

import json
import os
import random
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
random.seed(7)


def build_games(count):
    """Return `count` synthetic games mixing quiet, flat and viral trajectories."""
    games = []
    for i in range(count):
        base = random.choice([20, 60, 200, 900])
        viral = random.random() < 0.2
        daily = []
        level = base
        for day in range(14):
            if viral and day > 6:
                level = max(1, int(level * 1.3))
            else:
                level = max(1, int(level * random.uniform(0.7, 1.25)))
            daily.append(level if random.random() > 0.05 else 0)
        visits = sum(daily)
        games.append({
            "id": f"g{i:03d}",
            "visits": visits if random.random() > 0.1 else 30_000 + visits,
            "favorites": int(visits * random.uniform(0.01, 0.15)),
            "days_since_release": random.randint(1, 40),
            "daily_visits": daily,
        })
    return games


def load_main():
    """Compile main.py into a fresh namespace (no auto-run, no stale bytecode)."""
    with open(os.path.join(HERE, "main.py"), encoding="utf-8") as fh:
        source = fh.read()
    namespace = {"__name__": "radar_main"}
    exec(compile(source, "main.py", "exec"), namespace)
    return namespace


def run_case(games, prefix):
    """Run the entry on `games` from a scratch input dir; return (seconds, ranked)."""
    root = tempfile.mkdtemp(prefix=prefix)
    input_dir = os.path.join(root, "input")
    output_dir = os.path.join(root, "output")
    os.makedirs(input_dir)
    os.makedirs(output_dir)
    with open(os.path.join(input_dir, "case.in"), "w", encoding="utf-8") as fh:
        json.dump({"snapshot_date": "2026-01-01", "games": games}, fh)

    module = load_main()
    module["INPUT_DIR"], module["OUTPUT_DIR"] = input_dir, output_dir
    start = time.time()
    module["main"]()
    elapsed = time.time() - start

    with open(os.path.join(output_dir, "case.out"), encoding="utf-8") as fh:
        answer = json.load(fh)  # raises on invalid JSON
    return elapsed, answer["ranked"]


def assert_valid(games, ranked):
    """Assert the grader's invariants on one ranked list."""
    assert isinstance(ranked, list) and len(ranked) <= 10, f"at most 10 ids: {ranked}"
    assert len(set(ranked)) == len(ranked), f"duplicate ids: {ranked}"
    known = {g["id"]: g["visits"] for g in games}
    assert all(pid in known for pid in ranked), f"unknown id: {ranked}"
    assert all(known[pid] < 25_000 for pid in ranked), f"ineligible id: {ranked}"


games = build_games(300)
elapsed, ranked = run_case(games, "radar_14day_")
assert elapsed < 2.0, f"{elapsed:.3f}s exceeds the 2s cap"
assert_valid(games, ranked)

tiny = [dict(g, daily_visits=g["daily_visits"][:7]) for g in games[:20]]
elapsed_tiny, tiny_ranked = run_case(tiny, "radar_7day_")
assert elapsed_tiny < 2.0, f"{elapsed_tiny:.3f}s exceeds the 2s cap"
assert isinstance(tiny_ranked, list) and len(tiny_ranked) <= 1, tiny_ranked
assert_valid(tiny, tiny_ranked)

print(f"300-game 14-day: {elapsed * 1000:.1f} ms, ranked {len(ranked)}: {ranked}")
print(f"20-game 7-day:   {elapsed_tiny * 1000:.1f} ms, ranked: {tiny_ranked}")
print("OK")
