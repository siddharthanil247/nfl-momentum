"""Plot a game's momentum and Minnesota win probability on a shared timeline."""

import argparse
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter
import nflreadpy as nfl
import numpy as np


HALF_LIFE = 8
TITLE = "The largest comeback in NFL history, play by play"
SUBTITLE = "Momentum index and win probability, Colts at Vikings, Week 15, 2022"


def index(values):
    """Use the same decayed-sum recurrence as momentum.py."""
    decay = 0.5 ** (1 / HALF_LIFE)
    out, momentum = np.empty(len(values)), 0.0
    for i, value in enumerate(values):
        momentum = decay * momentum + value
        out[i] = momentum
    return out


def turnover_mask(pbp):
    mask = np.zeros(len(pbp), dtype=bool)
    for column in ("interception", "fumble_lost", "fourth_down_failed"):
        if column in pbp:
            mask |= pbp[column].fillna(0).astype(bool).to_numpy()
    if "fourth_down_converted" in pbp:
        mask |= (
            pbp.play_type.isin(["run", "pass"]).to_numpy()
            & pbp.down.eq(4).to_numpy()
            & pbp.fourth_down_converted.eq(0).to_numpy()
        )
    return mask


def team_win_probability(pbp, team, home):
    """Return win probability for `team`, using home/away WP when available."""
    home_col, away_col = "home_wp", "away_wp"
    if home_col in pbp and away_col in pbp:
        chosen = pbp[home_col] if team == home else pbp[away_col]
        wp = chosen.copy()
    else:
        wp = pbp.wp.where(pbp.posteam == team, 1 - pbp.wp)

    # Fill uncommon missing entries from the offense-perspective wp field.
    if "wp" in pbp:
        fallback = pbp.wp.where(pbp.posteam == team, 1 - pbp.wp)
        wp = wp.fillna(fallback)
    return wp.clip(0, 1)


def elapsed_game_time(pbp):
    qtr = pbp.qtr.astype(int)
    period_length = np.where(qtr <= 4, 900, 600)
    return (qtr - 1).clip(lower=0) * 900 + period_length - pbp.quarter_seconds_remaining


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game_id", help="nflverse game ID, for example 2022_15_IND_MIN")
    parser.add_argument("-o", "--output", help="PNG path (default: results/momentum_<game_id>.png)")
    args = parser.parse_args()

    pbp = nfl.load_pbp([int(args.game_id[:4])]).to_pandas()
    pbp = pbp[pbp.game_id == args.game_id].sort_values("play_id").copy()
    if pbp.empty:
        parser.error(f"No play-by-play rows found for {args.game_id}")
    pbp = pbp[pbp.epa.notna() & pbp.posteam.notna()].copy()

    home, away = pbp.home_team.iloc[0], pbp.away_team.iloc[0]
    team = "MIN"
    if team not in {home, away}:
        parser.error(f"{args.game_id} is not a Minnesota game")

    team_epa = np.where(pbp.posteam == team, pbp.epa, -pbp.epa).clip(-4.5, 4.5)
    pbp["momentum"] = pd_group_index(pbp, team_epa)
    pbp["team_wp"] = team_win_probability(pbp, team, home)
    pbp["elapsed"] = elapsed_game_time(pbp)

    touchdown = pbp.touchdown.fillna(0).astype(bool) if "touchdown" in pbp else False
    if "play_type" in pbp:
        touchdown &= ~pbp.play_type.isin(["extra_point", "two_point_attempt"])
    made_field_goal = (
        pbp.play_type.eq("field_goal")
        & pbp.field_goal_result.astype("string").str.lower().eq("made")
        if "field_goal_result" in pbp else False
    )
    scores = pbp[touchdown | made_field_goal]
    turnovers = pbp[turnover_mask(pbp)]

    final = pbp.iloc[-1]
    home_score = int(final.total_home_score)
    away_score = int(final.total_away_score)
    team_score = home_score if team == home else away_score
    opponent_score = away_score if team == home else home_score
    half_rows = pbp[pbp.qtr.eq(2)]
    halftime = half_rows.iloc[-1] if not half_rows.empty else None
    if halftime is not None:
        half_home = int(halftime.total_home_score)
        half_away = int(halftime.total_away_score)
        half_team = half_home if team == home else half_away
        half_opponent = half_away if team == home else half_home

    fig, (momentum_ax, wp_ax) = plt.subplots(
        2, 1, figsize=(13, 8), sharex=True,
        gridspec_kw={"height_ratios": [2.2, 1]},
    )
    fig.suptitle(TITLE, fontsize=17, fontweight="semibold", y=0.985)
    fig.text(0.5, 0.952, SUBTITLE, ha="center", va="top", fontsize=11, color="#444444")

    # Momentum starts from zero again in the second half, so draw each half separately.
    for i, (_, half) in enumerate(pbp.groupby("game_half", sort=False)):
        momentum_ax.plot(
            half.elapsed, half.momentum, color="#1769aa", linewidth=1.7,
            label=f"{team} momentum" if i == 0 else None,
        )
    momentum_ax.axhline(0, color="#666666", linewidth=0.8)
    momentum_ax.scatter(
        scores.elapsed, scores.momentum, marker="*", s=85, color="#e0a000",
        edgecolor="black", linewidth=0.4, zorder=5, label="Touchdown / made field goal",
    )
    momentum_ax.scatter(
        turnovers.elapsed, turnovers.momentum, marker="X", s=55, color="#c62828",
        edgecolor="white", linewidth=0.5, zorder=5, label="Turnovers, including on downs",
    )
    momentum_ax.set_ylabel("Momentum index\nAbove zero favors Minnesota; below zero favors Indianapolis")
    momentum_ax.grid(axis="y", alpha=0.2)
    momentum_ax.legend(loc="upper left", frameon=False, ncol=2, fontsize=9)

    wp_x = pbp.elapsed.to_numpy()
    wp_y = pbp.team_wp.to_numpy()
    # The data's WP is pre-play. Append the known post-play result after MIN's
    # game-winning field goal so the line ends at 100%.
    if team_score > opponent_score:
        winning_field_goals = scores[
            scores.posteam.eq(team)
            & scores.play_type.eq("field_goal")
            & scores.field_goal_result.astype("string").str.lower().eq("made")
        ]
        if not winning_field_goals.empty:
            winning_fg = winning_field_goals.iloc[-1]
            fg_position = np.flatnonzero(pbp.play_id.to_numpy() == winning_fg.play_id)[0]
            wp_x = np.append(pbp.elapsed.to_numpy()[:fg_position + 1], winning_fg.elapsed + 0.01)
            wp_y = np.append(pbp.team_wp.to_numpy()[:fg_position + 1], 1.0)
    wp_ax.plot(wp_x, wp_y, color="#6a3d9a", linewidth=1.7)
    wp_ax.set_ylabel("Minnesota win probability")
    wp_ax.yaxis.set_major_formatter(PercentFormatter(1))
    wp_ax.set_ylim(0, 1)
    wp_ax.grid(axis="y", alpha=0.2)

    for ax in (momentum_ax, wp_ax):
        ax.axvline(1800, color="#444444", linestyle="--", linewidth=1.2)
    if halftime is not None:
        momentum_ax.text(
            1800, 0.82,
            f"HALFTIME\n{team} {half_team} – {away if team == home else home} {half_opponent}",
            transform=momentum_ax.get_xaxis_transform(), ha="center", va="top",
            fontsize=9, bbox={"facecolor": "white", "edgecolor": "none", "alpha": 0.9},
        )

    max_elapsed = max(3600.0, float(max(pbp.elapsed.max(), wp_x.max())))
    qtr_max = int(pbp.qtr.max())
    ticks = [0, 900, 1800, 2700, 3600]
    labels = ["Q1", "Q2", "HALFTIME", "Q4", "OT" if qtr_max > 4 else "FINAL"]
    if qtr_max > 4:
        ticks.append(max_elapsed)
        labels.append("FINAL")
    wp_ax.set_xticks(ticks, labels)
    wp_ax.set_xlim(0, max_elapsed)
    wp_ax.set_xlabel("Game time")
    momentum_ax.text(
        0.99, 0.96, f"FINAL  {team} {team_score} – {away if team == home else home} {opponent_score}",
        transform=momentum_ax.transAxes, ha="right", va="top", fontsize=10,
        bbox={"facecolor": "white", "edgecolor": "none", "alpha": 0.9},
    )
    fig.tight_layout(rect=[0, 0, 1, 0.93])

    output = Path(args.output or f"results/momentum_{args.game_id}.png")
    output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output, dpi=170, bbox_inches="tight")
    print(
        f"Saved {output.resolve()} ({len(pbp)} plays; {len(scores)} scoring plays; "
        f"{len(turnovers)} turnovers; final {team} {team_score}–{opponent_score})"
    )


def pd_group_index(pbp, values):
    result = np.empty(len(pbp))
    for _, positions in pbp.groupby("game_half", sort=False).indices.items():
        result[positions] = index(values[positions])
    return result


if __name__ == "__main__":
    main()
