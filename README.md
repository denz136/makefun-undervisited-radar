# Undervisited Radar

A compact forecaster for the make.fun bounty
[u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4).
It reads Roblox visit histories and flags the quiet games that look most likely
to cross the 100,000-visit breakout line next.

![make.fun](https://img.shields.io/badge/make.fun-entry-8B5CF6)
![bounty](https://img.shields.io/badge/bounty-undervisited--radar-blue)
![python](https://img.shields.io/badge/python-3.13--stdlib-success)

## What it does

Given one daily snapshot of Roblox games, the program predicts which of the
low-traffic titles are about to break out. It reads a single JSON object from
`/input/<id>.in` — a `snapshot_date` plus a `games` array — and writes the
ordered candidate ids to `/output/<id>.out` as `{"ranked": [...]}`. When
`/input` is missing or empty it exits quietly and writes nothing.

## How it ranks

Only games under 25,000 total visits are eligible. Each eligible game earns a
score assembled from three ingredients:

1. **Robust level** — the mean of the last five daily-visit values. When the
   final day is a spike (over 4x the median of the whole 14-day window), the
   mean of days n-6..n-2 is used instead, so a single viral day cannot inflate
   the baseline. The level is the larger of that window mean and an anchor
   (the median on a spike day, the latest day otherwise).
2. **Growth rate** — the mean of the newer half of the last up-to-eight nonzero
   days divided by the mean of the older half, clamped to [0.8, 2.0]. A spike
   day forces the rate down to 0.75, since one-off explosions rarely repeat.
3. **Projection** — the level is compounded forward 30 days at the growth rate,
   with each projected day capped at 30x the level. Dividing that total by the
   remaining headroom to 100,000 visits yields the *margin*: how close the
   forecast puts the game to breaking out.

The margin is then multiplied by a **quality factor** — 1 plus 4x the
favorites-to-visits ratio, plus 0.5 for games released five days ago or newer —
so beloved and brand-new games rise above raw traffic alone.

## Platform gate

Ranking is only meaningful while the whole platform is heating up. The script
computes **drift**: the mean per-game visit total of the last week divided by
the same figure for the first week (with +1 on both sides to stay stable on
near-zero weeks). The consequences:

- Games with fewer than 14 days of history (the tiny 7-day public example)
  carry no drift signal, so the script simply names the single best-scoring
  prospect.
- If drift is below 1.07 — a quiet week — the output is an empty list.
- Otherwise the number of picks scales from 3 up to 7 as drift climbs from
  1.07 toward 1.65, and the top-scoring eligible ids are returned in order.

## Implementation

- Python 3.13, standard library only: `main.py` is the whole entry.
- `sanity_test.py` runs a synthetic 300-game 14-day snapshot and a 20-game
  7-day variant through the entry and checks the grader's invariants — valid
  JSON, at most 10 unique eligible ids, and a total runtime well under the
  2-second cap.
- Work is linear in games x days, so a 300-game snapshot finishes in
  milliseconds — well under the 2-second budget.

## License

MIT
