# NFL Momentum

![Minnesota's momentum and win probability in the 2022 Week 15 comeback](results/momentum_2022_15_IND_MIN.png)

Momentum swung to Minnesota well before their win probability recovered. It is tempting to read that as a signal, but one game picked for its comeback can't show that. Across 38,539 drives, momentum did not predict the next drive after accounting for team strength and game situation.

## Reproduce

Use Python 3.13 and install the pinned packages:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

The first run downloads play-by-play data from nflverse; runtime depends on the connection and whether the data is already cached.

| Script | Command | Approximate runtime |
|---|---|---:|
| Baseline momentum analysis | `python momentum.py` | about 1 minute 12 seconds |
| Fourth-down exploratory analysis (2018–2025) | `python fourth_down.py` | about 35 seconds |
| Minnesota comeback chart | `python chart.py 2022_15_IND_MIN` | about 10 seconds with data cached |
| Recorded holdout reproduction | `python holdout.py --seasons 2010-2017` | about 1 minute |

The 2010–2017 holdout has already been run once. Its recorded output is [results/holdout_2010_2017.txt](results/holdout_2010_2017.txt); the command above reproduces that recorded result and is not a new holdout test.
