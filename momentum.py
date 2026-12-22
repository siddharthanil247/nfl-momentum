import nflreadpy as nfl, numpy as np, pandas as pd
import statsmodels.formula.api as smf

pbp = nfl.load_pbp(list(range(2018, 2026))).to_pandas()
pbp = pbp[pbp.epa.notna() & pbp.posteam.notna() & (pbp.season_type == "REG")]
pbp = pbp.sort_values(["game_id", "play_id"])

# 1. Every play from the home team's point of view
pbp["home_epa"] = np.where(pbp.posteam == pbp.home_team, pbp.epa, -pbp.epa).clip(-4.5, 4.5)

# 2. Momentum = decayed sum of past plays, reset each half
HALF_LIFE = 8
decay = 0.5 ** (1 / HALF_LIFE)
def index(x):
    out, m = np.empty(len(x)), 0.0
    for i, v in enumerate(x):
        m = decay * m + v
        out[i] = m
    return out
pbp["mom_after"] = pbp.groupby(["game_id", "game_half"]).home_epa.transform(lambda s: index(s.values))
pbp["mom_before"] = pbp.groupby(["game_id", "game_half"]).mom_after.shift(1).fillna(0)

# 3. One row per drive, using only run/pass plays for the outcome
s = pbp[pbp.play_type.isin(["run", "pass"]) & pbp.wp.between(.05, .95)]
d = s.groupby(["game_id", "game_half", "fixed_drive"]).agg(
    posteam=("posteam", "first"), home=("home_team", "first"), spread=("spread_line", "first"),
    y100=("yardline_100", "first"), sec=("game_seconds_remaining", "first"),
    diff=("score_differential", "first"), mom=("mom_before", "first"),
    epa=("epa", "mean"), n=("epa", "size")).reset_index()
sign = np.where(d.posteam == d.home, 1, -1)
d["off_mom"] = d.mom * sign / d.mom.std()       # momentum for the offense, in SDs
d["off_spread"] = d.spread * sign               # points the offense is favored by
d["is_home"] = (sign == 1).astype(int)

# 4. Does momentum entering a drive predict that drive?
base = "epa ~ off_spread + is_home + y100 + diff + sec"
for f in ["epa ~ off_mom", base + " + off_mom", "epa ~ off_spread + off_mom"]:
    m = smf.wls(f, d, weights=d.n).fit(cov_type="cluster", cov_kwds={"groups": d.game_id.astype("category").cat.codes})
    print(f"{f}\n  coef {m.params['off_mom']:.4f}  95% CI {m.conf_int().loc['off_mom'].round(4).tolist()}  p={m.pvalues['off_mom']:.3f}")
print(len(d), "drives", d.game_id.nunique(), "games")

# 5. Shuffle test: does the ORDER of a team's drives matter?
d["resid"] = smf.wls(base, d, weights=d.n).fit().resid
d = d.sort_values(["game_id", "posteam", "fixed_drive"]).reset_index(drop=True)
key = d.groupby(["game_id", "posteam"]).ngroup().values
same = key[1:] == key[:-1]
lag = lambda r: np.corrcoef(r[1:][same], r[:-1][same])[0, 1]
rng, r = np.random.default_rng(0), d.resid.values
null = np.array([lag(r[np.lexsort((rng.random(len(r)), key))]) for _ in range(2000)])
print(f"drive-to-drive corr {lag(r):.4f}; shuffled mean {null.mean():.4f}, 95% range {np.quantile(null,[.025,.975]).round(4)}; one-sided p={(null>=lag(r)).mean():.3f}")
