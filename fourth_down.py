"""Estimate whether close fourth-down conversions are associated with later drives."""

import nflreadpy as nfl
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf


SEASONS = list(range(2018, 2026))
WINDOWS = (2, 1)  # Primary ±2 yards; prespecified narrow-window sensitivity check.


def load_data(seasons=SEASONS):
    pbp = nfl.load_pbp(seasons).to_pandas()
    pbp = pbp[
        (pbp.season_type == "REG")
        & pbp.game_id.notna()
        & pbp.posteam.notna()
        & pbp.fixed_drive.notna()
    ].copy()
    return pbp.sort_values(["game_id", "play_id"]).reset_index(drop=True)


def make_drive_table(pbp):
    """Build drive outcomes and controls from each drive's first run/pass play."""
    rows = []
    keys = ["game_id", "posteam", "fixed_drive"]
    for key, drive in pbp.groupby(keys, sort=False, observed=True):
        plays = drive[drive.play_type.isin(["run", "pass"]) & drive.epa.notna()]
        if plays.empty:
            continue
        start = plays.iloc[0]
        sign = 1 if start.posteam == start.home_team else -1
        rows.append({
            "drive_key": key,
            "game_id": start.game_id,
            "posteam": start.posteam,
            "start_play_id": start.play_id,
            "next_epa": plays.epa.mean(),
            "next_n": len(plays),
            "next_y100": start.yardline_100,
            "next_sec": start.game_seconds_remaining,
            "next_off_diff": start.score_differential * sign,
            "next_off_spread": start.spread_line * sign,
            "next_is_home": int(sign == 1),
            "season": start.season,
        })
    drives = pd.DataFrame(rows).sort_values(["game_id", "posteam", "start_play_id"])

    # Each qualifying attempt maps to the next distinct drive by that offense.
    next_drive = {}
    for _, team_drives in drives.groupby(["game_id", "posteam"], sort=False, observed=True):
        records = team_drives.to_dict("records")
        for current, following in zip(records, records[1:]):
            next_drive[current["drive_key"]] = following
    return drives, next_drive


def make_attempt_table(pbp, next_drive):
    attempts = pbp[
        (pbp.down == 4)
        & pbp.play_type.isin(["run", "pass"])
        & pbp.fourth_down_converted.isin([0, 1])
        & pbp.yards_gained.notna()
        & pbp.ydstogo.notna()
    ].copy()
    attempts["margin"] = attempts.yards_gained - attempts.ydstogo
    attempts["converted"] = attempts.fourth_down_converted.astype(int)
    attempts["drive_key"] = list(zip(attempts.game_id, attempts.posteam, attempts.fixed_drive))

    drive_end = pbp.groupby(["game_id", "posteam", "fixed_drive"], observed=True).play_id.max().to_dict()
    later_plays = pbp[
        pbp.play_type.isin(["run", "pass"]) & pbp.epa.notna() & pbp.posteam.notna()
    ]
    half_plays = {
        key: part.sort_values("play_id").reset_index(drop=True)
        for key, part in later_plays.groupby(["game_id", "game_half"], sort=False, observed=True)
    }

    rows = []
    for attempt in attempts.itertuples(index=False):
        following = next_drive.get(attempt.drive_key)
        sign = 1 if attempt.posteam == attempt.home_team else -1
        end_play_id = drive_end[attempt.drive_key]
        half = half_plays.get((attempt.game_id, attempt.game_half))
        future = half.iloc[np.searchsorted(half.play_id.to_numpy(), end_play_id, side="right"):] if half is not None else half
        if future is not None and not future.empty:
            perspective = np.where(future.posteam.to_numpy() == attempt.posteam, 1, -1)
            net_epa = float(np.mean(future.epa.to_numpy() * perspective))
            net_n = len(future)
        else:
            net_epa, net_n = np.nan, np.nan
        row = {
            "game_id": attempt.game_id,
            "season": attempt.season,
            "posteam": attempt.posteam,
            "converted": attempt.converted,
            "margin": attempt.margin,
            "ydstogo": attempt.ydstogo,
            "attempt_type": attempt.play_type,
            "attempt_drive": attempt.fixed_drive,
            "attempt_play_id": attempt.play_id,
            "attempt_off_diff": attempt.score_differential * sign,
            "attempt_sec": attempt.game_seconds_remaining,
            "attempt_y100": attempt.yardline_100,
            "attempt_off_spread": attempt.spread_line * sign,
            "attempt_is_home": int(sign == 1),
            "attempt_wp": attempt.wp,
            "net_epa": net_epa,
            "net_n": net_n,
        }
        if following is not None:
            row.update({k: v for k, v in following.items() if k not in {"drive_key", "game_id", "posteam"}})
        else:
            row.update({
                "next_epa": np.nan, "next_n": np.nan, "next_y100": np.nan,
                "next_sec": np.nan, "next_off_diff": np.nan, "next_off_spread": np.nan,
                "next_is_home": np.nan, "next_season": np.nan,
            })
        rows.append(row)
    result = pd.DataFrame(rows)
    result["flag_margin_disagree"] = (result.margin >= 0) != (result.converted == 1)
    return result


def report_sample(label, sample):
    success = int(sample.converted.sum())
    failure = len(sample) - success
    matched = sample.next_epa.notna()
    print(
        f"{label}: {len(sample):,} qualifying attempts "
        f"({success:,} converted, {failure:,} not converted; "
        f"{sample.game_id.nunique():,} games)"
    )
    print(
        f"  with a later drive: {int(matched.sum()):,} "
        f"({int(sample.loc[matched, 'converted'].sum()):,} converted, "
        f"{int((1 - sample.loc[matched, 'converted']).sum()):,} not converted)"
    )


def fit_models(label, sample, weighted=False):
    # Rows without a later drive cannot contribute to the defined outcome.
    outcome = sample.dropna(subset=[
        "next_epa", "next_y100", "next_sec", "next_off_diff", "next_off_spread",
        "next_is_home", "ydstogo", "attempt_type", "posteam", "season",
    ]).copy()
    if outcome.empty:
        print(f"{label}: no complete follow-up outcomes")
        return

    # The adjusted model includes the approved game-state controls at the start
    # of the later drive, plus attempt distance/type and team/season fixed effects.
    formulas = {
        "unadjusted": "next_epa ~ converted",
        "adjusted": (
            "next_epa ~ converted + next_off_spread + next_is_home + next_y100 "
            "+ next_off_diff + next_sec + ydstogo + C(attempt_type) + C(posteam) + C(season)"
        ),
    }
    cluster_codes = outcome.game_id.astype("category").cat.codes
    for spec, formula in formulas.items():
        model = smf.wls(formula, data=outcome, weights=outcome.next_n).fit(
            cov_type="cluster", cov_kwds={"groups": cluster_codes}
        ) if weighted else smf.ols(formula, data=outcome).fit(
            cov_type="cluster", cov_kwds={"groups": cluster_codes}
        )
        report_fit(f"{label} {spec}{' play-weighted' if weighted else ''}", model, outcome)


def report_fit(label, model, data):
    ci = model.conf_int().loc["converted"]
    se = model.bse["converted"]
    estimate = model.params["converted"]
    mde = 2.8 * se
    if ci.iloc[0] <= 0 <= ci.iloc[1]:
        interpretation = (
            f"inconclusive; 95% CI allows effects from {ci.iloc[0]:+.4f} to "
            f"{ci.iloc[1]:+.4f} EPA/play"
        )
    elif estimate > 0:
        interpretation = f"positive association; 95% CI excludes effects below {ci.iloc[0]:+.4f}"
    else:
        interpretation = f"negative association; 95% CI excludes effects above {ci.iloc[1]:+.4f}"
    print(
        f"  {label}: {estimate:+.4f} EPA/play "
        f"(SE {se:.4f}; 95% CI {ci.iloc[0]:+.4f} to {ci.iloc[1]:+.4f}; "
        f"MDE=2.8×SE {mde:.4f}; p={model.pvalues['converted']:.3f}; "
        f"N={int(model.nobs):,} attempt windows; {data.game_id.nunique():,} games) — {interpretation}"
    )


def report_net_fit(label, model, data, apply_decision_rule=False):
    ci = model.conf_int().loc["converted"]
    estimate = model.params["converted"]
    se = model.bse["converted"]
    upper = ci.iloc[1]
    if ci.iloc[0] > 0:
        interpretation = f"evidence of positive carryover; estimated lift {estimate:+.4f} EPA/play"
    elif ci.iloc[1] < 0:
        interpretation = "unexpected negative effect; the 95% CI is entirely below zero"
    elif apply_decision_rule and upper < 0.037:
        interpretation = (
            f"no meaningful carryover; the 95% CI rules out a lift above +{upper:.4f} EPA/play"
        )
    elif apply_decision_rule:
        interpretation = (
            f"inconclusive; the 95% CI upper limit (+{upper:.4f}) is at or above +0.0370 EPA/play"
        )
    else:
        interpretation = f"95% CI rules out a lift above +{upper:.4f} EPA/play"
    print(
        f"  {label}: {estimate:+.4f} EPA/play "
        f"(SE {se:.4f}; 95% CI {ci.iloc[0]:+.4f} to {upper:+.4f}; "
        f"MDE=2.8×SE {2.8 * se:.4f}; p={model.pvalues['converted']:.3f}; "
        f"N={int(model.nobs):,} attempt windows; {data.game_id.nunique():,} games) — {interpretation}"
    )


def fit_net_epa(sample, adjusted_only=False, label="EXPLORATORY"):
    outcome = sample.dropna(subset=[
        "net_epa", "net_n", "attempt_off_spread", "attempt_is_home", "attempt_y100",
        "attempt_off_diff", "attempt_sec", "attempt_wp", "ydstogo", "attempt_type",
        "posteam", "season",
    ]).copy()
    print(
        f"  Net-EPA follow-up: {len(outcome):,} attempt windows with future plays; "
        f"{int(outcome.net_n.sum()):,} future run/pass plays across {outcome.game_id.nunique():,} games"
    )
    if outcome.empty:
        return
    controls = (
        "attempt_off_spread + attempt_is_home + attempt_y100 + attempt_off_diff "
        "+ attempt_sec + attempt_wp + ydstogo + C(attempt_type) + C(posteam) + C(season)"
    )
    formulas = {
        "unadjusted": "net_epa ~ converted",
        "adjusted pre-snap controls": f"net_epa ~ converted + {controls}",
    }
    groups = outcome.game_id.astype("category").cat.codes
    for spec, formula in formulas.items():
        if adjusted_only and spec == "unadjusted":
            continue
        model = smf.wls(formula, data=outcome, weights=outcome.net_n).fit(
            cov_type="cluster", cov_kwds={"groups": groups}
        )
        report_net_fit(
            f"±2-yard net-EPA {spec} ({label})", model, outcome,
            apply_decision_rule=(spec == "adjusted pre-snap controls"),
        )


def main():
    pbp = load_data()
    drives, next_drive = make_drive_table(pbp)
    attempts = make_attempt_table(pbp, next_drive)

    eligible = attempts[attempts.margin.abs() <= 2]
    print("NFL regular season, 2018–2025; next-drive outcome is EPA/play on the attempting team's next distinct drive.")
    print("Conversion success uses fourth_down_converted; yardage margin is used only to select the close window.")
    print(
        f"Close-window flag/margin disagreements: {int(eligible.flag_margin_disagree.sum()):,} "
        f"of {len(eligible):,}; retained using the recorded conversion flag."
    )
    primary = attempts[attempts.margin.abs() <= 2].copy()
    print("\nORIGINAL PRIMARY SPECIFICATION — next-drive EPA/play, unweighted")
    report_sample("±2-yard window", primary)
    fit_models("ORIGINAL PRIMARY ±2-yard", primary, weighted=False)

    print("\nEXPLORATORY ANALYSES — not replacements for the original primary specification")
    print("Exploratory A: next-drive EPA/play weighted by plays in the follow-up drive")
    fit_models("EXPLORATORY weighted ±2-yard", primary, weighted=True)

    for window in WINDOWS:
        runs = attempts[(attempts.margin.abs() <= window) & (attempts.attempt_type == "run")].copy()
        report_sample(f"EXPLORATORY runs-only ±{window}-yard window", runs)
        fit_models(f"EXPLORATORY runs-only ±{window}-yard", runs, weighted=False)

    print("Exploratory B: net EPA/play from the attempting team's perspective through the end of that half")
    fit_net_epa(primary)


if __name__ == "__main__":
    main()
