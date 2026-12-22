# Does momentum exist in the NFL?

**Momentum describes NFL games well, but I found no evidence that it predicts what happens next.**

![Minnesota's momentum and win probability in the 2022 Week 15 comeback](results/momentum_2022_15_IND_MIN.png)

*Momentum swung to Minnesota well before their win probability recovered. It is tempting to read that as a signal, but one game picked for its comeback can't show that. Across 38,539 drives, momentum did not predict the next drive after accounting for team strength and game situation.*

## Results

| Test | Data | Result |
|---|---|---|
| Does a momentum index predict the next drive? | 2018-2025, 38,539 drives | Not after controls: -0.001 EPA/play per SD (95% CI -0.007 to 0.005) |
| Does the order of a team's drives matter? | Same | No more streaky than shuffled drives (p = 0.28) |
| Do close fourth-down conversions lift later drives? | 2018-2025, 2,292 attempts with future plays | -0.003 EPA/play (95% CI -0.023 to 0.018) |
| Same test, plan committed in advance | 2010-2017, 1,279 attempts with future plays | -0.022 EPA/play (95% CI -0.051 to 0.007) |

EPA is expected points added. The holdout rules out an average lift above about 0.2 points over the rest of the half.

## Why momentum looks real

Before any controls, teams with more momentum do play better on their next drive (+0.007 EPA/play per SD, 95% CI 0.002 to 0.012). Adding only the point spread cuts that by about 75%, to +0.002 (95% CI -0.003 to 0.007). This suggests that much of what looks like momentum is team strength: good teams string together good drives because they are good.

## Method

I defined momentum as recent success that predicts future performance beyond what team quality and game situation already explain.

1. **Index.** A running total of EPA that fades over time, with a half-life of 8 plays, reset each half.
2. **Prediction test.** Momentum before a drive is used to predict EPA per play on that drive, controlling for spread, home field, field position, score and time.
3. **Shuffle test.** Each team's drives are reordered within a game 2,000 times to see whether the real order is unusually streaky.
4. **Fourth-down test.** Converted and failed attempts that finished within 2 yards of the line to gain are compared on net EPA per play, from the end of that drive through the end of the half.

I developed the methods on 2018-2025, then committed the fourth-down test and its decision rule before loading 2010-2017. The plan is in [HOLDOUT_PLAN.md](HOLDOUT_PLAN.md) (`cd133f8`), and the results were committed separately (`c2020dc`).

## Limitations

- The fourth-down tests start after the attempt's drive ends, so they cannot detect a boost later in that same drive.
- The fourth-down outcome counts only run and pass plays, not special teams.
- "Close" is based on yardage, so some incompletions on short attempts count as near misses.
- These are adjusted associations, not proof of cause.
- My original fourth-down test, which looked only at the next drive, was inconclusive (+0.048 EPA/play, 95% CI -0.040 to 0.135). I switched to net EPA after seeing that result, then confirmed it on the holdout.

## Reproduce

```bash
pip install -r requirements.txt
python momentum.py                  # about 1 minute
python fourth_down.py               # about 35 seconds
python chart.py 2022_15_IND_MIN     # about 10 seconds with data cached
python holdout.py --seasons 2010-2017
```

The recorded holdout output is in `results/holdout_2010_2017.txt`. Running the holdout command reproduces that recorded result; it is not a new holdout test.

Play-by-play data comes from [nflverse](https://github.com/nflverse), loaded with `nflreadpy`.
