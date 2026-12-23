"""Replay each broken pledge with just that one commitment restored."""

import argparse
import csv
from pathlib import Path
from .model import SCENARIO, Data, load_rules
from .simulation import simulate
from .experiments import variant, export


def read_rows(path: Path) -> list[Data]:
    with path.open() as stream:
        return list(csv.DictReader(stream))


def compare(folder: Path) -> list[Data]:
    base = load_rules(scenario=SCENARIO.with_name("secret.json"))
    games = {x["game"]: x for x in read_rows(folder / "games.csv")}
    events = read_rows(folder / "ballots.csv")
    public = {(x["game"], x["month"], x["player"]): x for x in events}
    results = []
    for row in events:
        if row["broken"] != "1":
            continue
        g = games[row["game"]]
        p, month = row["player"], int(row["month"])
        r = variant(base, g["policy"], g["seat"])
        r.scenario["secret"]["restore"] = dict(month=month, player=p)
        run = simulate(int(g["seed"]), r)
        reveal = next(x for x in run.reveals if x["month"] == month)
        for q in run.start.order:
            prior = public[g["game"], str(month), q]
            if any(
                int(prior[k]) != reveal[m][q]
                for k, m in [
                    ("spare", "spare"),
                    ("pledge", "pledges"),
                    ("pledge" if p == q else "vote", "votes"),
                ]
            ):
                raise ValueError("Unmatched decision")
        results.append(
            dict(
                game=g["game"],
                fork=run.final.game_id,
                policy=g["policy"],
                seed=g["seed"],
                player=p,
                month=month,
                saved=reveal["charged"][p] - int(row["charged"]),
                extra_strike=int(row["avoidable"]),
                actual_winner=g["winner"],
                honest_winner=run.final.winner or "",
                win_delta=int(g["winner"] == p) - int(run.final.winner == p),
                survival_delta=int(g["survived"]) - int(run.final.status == "survived"),
            )
        )
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    folder = parser.parse_args().folder
    export(folder / "forks.csv", compare(folder))
