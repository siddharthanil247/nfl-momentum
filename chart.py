"""Plot the home-perspective momentum index for one NFL game."""

import argparse
from pathlib import Path

import matplotlib.pyplot as plt
import nflreadpy as nfl
import numpy as np


HALF_LIFE = 8


def index(values):
    """Return the decayed sum used by momentum.py."""
    decay = 0.5 ** (1 / HALF_LIFE)
    out, momentum = np.empty(len(values)), 0.0
    for i, value in enumerate(values):
        momentum = decay * momentum + value
        out[i] = momentum
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game_id", help="nflverse game ID, for example 202212170IND")
    parser.add_argument("-o", "--output", help="PNG path (default: momentum_<game_id>.png)")
    args = parser.parse_args()

    pbp = nfl.load_pbp([int(args.game_id[:4])]).to_pandas()
    pbp = pbp[pbp.game_id == args.game_id].copy()
    if pbp.empty:
        parser.error(f"No play-by-play rows found for {args.game_id}")
    pbp = pbp.sort_values("play_id")
    pbp = pbp[pbp.epa.notna() & pbp.posteam.notna()].copy()
    pbp["home_epa"] = np.where(pbp.posteam == pbp.home_team, pbp.epa, -pbp.epa).clip(-4.5, 4.5)
    pbp["momentum"] = pbp.groupby("game_half").home_epa.transform(lambda values: index(values.to_numpy()))
    # Quarter clocks restart in overtime, so build a monotone x-axis from qtr.
    qtr = pbp.qtr.astype(int)
    period_length = np.where(qtr <= 4, 900, 600)
    pbp["elapsed"] = (qtr - 1).clip(lower=0) * 900 + period_length - pbp.quarter_seconds_remaining

    home, away = pbp.home_team.iloc[0], pbp.away_team.iloc[0]
    fig, ax = plt.subplots(figsize=(12, 6))
    ax.axhline(0, color="#666666", linewidth=0.8)
    ax.axvline(1800, color="#444444", linestyle="--", linewidth=1.2)
    ax.text(1800, 0.98, "HALFTIME · index resets", transform=ax.get_xaxis_transform(),
            ha="center", va="top", fontsize=9, color="#333333",
            bbox={"facecolor": "white", "edgecolor": "none", "alpha": 0.8})
    for i, (_, half) in enumerate(pbp.groupby("game_half", sort=False)):
        ax.plot(half.elapsed, half.momentum, color="#1769aa", linewidth=1.5,
                label=f"{home} perspective" if i == 0 else None)

    # Mark a score when the recorded score changes on a play.
    score_cols = [c for c in ("total_home_score", "total_away_score") if c in pbp]
    score_change = pbp[score_cols].ne(pbp[score_cols].shift()).any(axis=1) if score_cols else np.zeros(len(pbp), dtype=bool)
    scores = pbp[score_change]
    ax.scatter(scores.elapsed, scores.momentum, marker="*", s=90, color="#e0a000",
               edgecolor="black", linewidth=0.4, zorder=5, label="Score")

    turnover = pd_turnover_mask(pbp)
    turnovers = pbp[turnover]
    ax.scatter(turnovers.elapsed, turnovers.momentum, marker="X", s=55, color="#c62828",
               edgecolor="white", linewidth=0.5, zorder=5, label="Turnover")

    max_elapsed = max(3600, pbp.elapsed.max())
    ax.set_xlim(0, max_elapsed)
    ticks = [0, 900, 1800, 2700, 3600]
    labels = ["Q1", "Q2", "Q3", "Q4", "OT" if qtr.max() > 4 else "End"]
    if qtr.max() > 4:
        ticks.append(max_elapsed)
        labels.append("End")
    ax.set_xticks(ticks, labels)
    ax.set_xlabel("Game time")
    ax.set_ylabel(f"Momentum (home-team EPA, {HALF_LIFE}-play half-life)")
    ax.set_title(f"{away} at {home}: in-game momentum\n{args.game_id}")
    ax.grid(axis="y", alpha=0.2)
    ax.legend(loc="best", frameon=False, ncol=3)
    fig.tight_layout()

    output = Path(args.output or f"momentum_{args.game_id}.png")
    fig.savefig(output, dpi=160, bbox_inches="tight")
    print(f"Saved {output.resolve()} ({len(pbp)} plays; {len(scores)} scoring plays; {len(turnovers)} turnovers)")


def pd_turnover_mask(pbp):
    """Identify interceptions and lost fumbles, with turnovers on downs when available."""
    mask = np.zeros(len(pbp), dtype=bool)
    if "interception" in pbp:
        mask |= pbp.interception.fillna(0).astype(bool).to_numpy()
    if "fumble_lost" in pbp:
        mask |= pbp.fumble_lost.fillna(0).astype(bool).to_numpy()
    if "play_type" in pbp and "fourth_down_converted" in pbp:
        mask |= ((pbp.play_type == "run") | (pbp.play_type == "pass")).to_numpy() & \
                (pbp.down.eq(4) & pbp.fourth_down_converted.eq(0)).to_numpy()
    return mask


if __name__ == "__main__":
    main()
