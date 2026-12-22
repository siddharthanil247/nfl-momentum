# NFL Momentum Project

## Goal
Quantify in-game momentum in the NFL, and test whether it predicts future
performance or only describes the past. This is a portfolio project, so
clear code and honest results matter more than a positive finding.

**Definition:** momentum is recent success that predicts future performance
beyond what team quality and game situation already explain.

## Setup
- Python packages: `nflreadpy pandas pyarrow statsmodels matplotlib`
- `momentum.py` is the working baseline. Run it with `python momentum.py`.
- `nflreadpy` returns Polars DataFrames. Convert with `.to_pandas()`.
- Do not use `nfl_data_py`. It is deprecated.

## Data conventions
- `epa` is from the perspective of `posteam`. Flip the sign when the away team
  has the ball to get the home team's perspective.
- `spread_line` is positive when the home team is favored.
- `yardline_100` is the distance to the opponent's end zone.
- `fixed_drive` is the drive ID. Sort by `game_id`, then `play_id`.

## Baseline to reproduce
2018-2025 regular season, half-life of 8 plays, 38,539 drives, 2,127 games.
Small changes are expected if the source data is revised.

| Test | Result |
|---|---|
| Momentum alone, +1 SD | +0.0071 EPA/play (95% CI 0.0020 to 0.0122) |
| Momentum with controls, +1 SD | -0.0012 EPA/play (95% CI -0.0072 to 0.0048) |
| Drive-to-drive correlation | 0.0259 actual, 0.0232 shuffled mean, one-sided p = 0.278 |

Controls: spread, home field, starting field position, score, time remaining.

## Rules for the analysis
1. No leakage. A momentum value used to predict a drive may only use plays
   from before that drive.
2. Always report results with and without controls.
3. Cluster standard errors by `game_id`.
4. Shuffle drives within a team and game, never across games. This keeps
   that day's team quality fixed and tests only the order.
5. The prespecified 2010-2017 holdout was completed once after the 2018-2025
   analysis. See `results/holdout_2010_2017.txt`. These seasons are no longer
   unseen; do not describe a rerun as a new holdout test.
6. Report every specification tried, including null results. Do not tune
   settings until something becomes significant.
7. Report effect sizes and confidence intervals, not only p-values.
8. Call an effect causal only if the design supports it.

## Working style
- Make targeted changes. Do not rewrite working code unless asked.
- Keep `momentum.py` producing the baseline. Put new work in new files.
- After a change, run the code and show the actual output.

## Roadmap
All roadmap steps are complete.

1. **Game chart — complete.** `chart.py` plots Minnesota's momentum index and
   win probability for the 2022 Week 15 comeback, with scoring and turnover
   markers and the halftime reset.
2. **Fourth-down test — complete.** `fourth_down.py` reports next-drive and
   exploratory net-EPA analyses for 2018-2025.
3. **Holdout run — complete.** The single prespecified 2010-2017 test is
   recorded in `results/holdout_2010_2017.txt`.
4. **README — complete.** `README.md` contains the chart, conclusion and
   reproduction commands.
