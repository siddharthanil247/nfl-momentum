"""Run the single prespecified fourth-down net-EPA test for chosen seasons."""

import argparse

from fourth_down import fit_net_epa, load_data, make_attempt_table, make_drive_table


def parse_seasons(values):
    seasons = []
    for value in values:
        if "-" in value:
            first, last = (int(part) for part in value.split("-", maxsplit=1))
            if last < first:
                raise argparse.ArgumentTypeError(f"invalid season range: {value}")
            seasons.extend(range(first, last + 1))
        else:
            seasons.append(int(value))
    if not seasons:
        raise argparse.ArgumentTypeError("provide at least one season")
    return sorted(set(seasons))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--seasons", nargs="+", required=True, metavar="YEAR[-YEAR]",
        help="season years or inclusive ranges, for example --seasons 2018-2025",
    )
    args = parser.parse_args()
    try:
        seasons = parse_seasons(args.seasons)
    except (ValueError, argparse.ArgumentTypeError) as exc:
        parser.error(str(exc))

    pbp = load_data(seasons)
    drives, next_drive = make_drive_table(pbp)
    attempts = make_attempt_table(pbp, next_drive)
    primary = attempts[attempts.margin.abs() <= 2].copy()
    complete = primary.dropna(subset=["net_epa", "net_n"])

    print(f"Requested seasons: {', '.join(map(str, seasons))}; regular season only.")
    print("Single primary test: adjusted net EPA/play in the ±2-yard window.")
    print(
        f"Qualifying attempts: {len(primary):,}; conversion-flag/yardage-margin disagreements: "
        f"{int(primary.flag_margin_disagree.sum()):,}; attempts with future same-half plays: "
        f"{len(complete):,}."
    )
    fit_net_epa(primary, adjusted_only=True, label="PRIMARY HOLDOUT TEST")


if __name__ == "__main__":
    main()
