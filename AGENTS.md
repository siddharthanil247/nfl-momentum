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
5. 2018-2025 has already been explored. Choose methods on those seasons, then
   run the final version once on 2010-2017. Do not look at 2010-2017 earlier.
6. Report every specification tried, including null results. Do not tune
   settings until something becomes significant.
7. Report effect sizes and confidence intervals, not only p-values.
8. Call an effect causal only if the design supports it.

## Working style
- Make targeted changes. Do not rewrite working code unless asked.
- Keep `momentum.py` producing the baseline. Put new work in new files.
- After a change, run the code and show the actual output.

## Roadmap
1. **Game chart.** `chart.py` takes a `game_id` and plots the momentum index
   across the game from the home team's perspective, marking scores and
   turnovers.
2. **Fourth-down test.** Compare failed and successful fourth-down attempts,
   focusing on plays that ended within 1-2 yards of the line to gain.
   Measure each team's later drives, excluding the drive containing the
   attempt. Control for score, time, field position and spread.
3. **Holdout run.** Run the final specifications once on 2010-2017.
4. **README.** Question, method, chart, results and limitations.
