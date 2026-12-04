# Undervisited Radar — Roblox Breakout Forecaster

Entry for the make.fun bounty
[u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4).

`main.py` (Python 3.13, stdlib only) reads a snapshot from `/input/<id>.in`,
scores every eligible game (<25,000 visits) by a 30-day projected-visit margin
over the 100k breakout threshold, weighted by favorite-rate and youth bonus,
modulated by a platform-drift classifier (quiet / normal / viral week), and
writes up to 10 ranked ids to `/output/<id>.out`.

Dev score: 12/13 public cases passed (92/100 points).

![make.fun](https://img.shields.io/badge/make.fun-entry-purple)
![make.fun](https://img.shields.io/badge/bounty-500_USDC-green)
![make.fun](https://img.shields.io/badge/harness-program%2Fv1-blue)
