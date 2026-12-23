"""Matched reduced-deck policy trials. All variants use one set of tabletop rules."""

import argparse
import csv
from collections import Counter
from copy import deepcopy
from dataclasses import replace
from pathlib import Path
from .model import Data, Rules, SCENARIO, load_rules, canonical, digest
from .engine import score
from .simulation import Run, simulate

CHALLENGERS = (
    "resistance",
    "minimum",
    "freeloader",
    "leech",
    "builder",
    "hoarder",
    "random",
)
CONTROLS = ("baseline", "no_sales", "no_counters", "no_pooling")


def variant(base: Rules, policy: str, seat: str) -> Rules:
    scenario = deepcopy(base.scenario)
    if policy in CHALLENGERS and seat in scenario["seats"]:
        scenario["agents"] = {seat: policy}
        if policy == "resistance":
            scenario.update(agents={seat: "minimum"}, extra_limit=1)
    elif policy == "no_sales":
        scenario["negotiation"]["attempts"] = 0
    elif policy == "no_counters":
        scenario["negotiation"]["counters"] = 0
    elif policy == "no_pooling":
        scenario["agents"] = {q: "solo" for q in scenario["seats"]}
    elif policy != "baseline":
        raise ValueError("Unknown trial")
    return replace(base, scenario=scenario)


def game_row(r: Rules, g: Run, policy: str, seat: str) -> Data:
    final = g.final
    talks = Counter(t["type"] for t in g.negotiations)
    mix = Counter(t["action"] for t in g.turns)
    months = g.settlements[:: len(final.order)]
    scores = [score(r, final, p) for p in final.order]
    return dict(
        game=final.game_id,
        defaults=sum(x["agreement"]["proposer"] == "landlord" for x in months),
        topups=sum(
            x["agreement"]["proposer"] == "landlord" and bool(x["agreement"]["signed"])
            for x in months
        ),
        seed=g.start.streams.seed,
        policy=policy,
        seat=seat,
        opening=digest(
            [g.start.order, {p: [x.room, x.hand] for p, x in g.start.players.items()}]
        ),
        final=final.hash(),
        survived=int(final.status == "survived"),
        months=final.month,
        strikes=final.strikes,
        winner=final.winner or "",
        win=int(seat == final.winner),
        work=mix["Work"],
        draw=mix["Draw"],
        install=mix["Play"],
        events=mix["Event"],
        pooled=sum(len(x["spent"]) > 1 for x in g.turns),
        passes=mix["End"],
        offers=talks["OFFER_CREATED"],
        counters=talks["COUNTEROFFER_CREATED"],
        sales=talks["TRADE_COMMITTED"],
        via_counter=sum(
            t["type"] == "TRADE_COMMITTED" and t["offer"]["revision"] > 1
            for t in g.negotiations
        ),
        rent_swaps=sum(bool(x["agreement"]["trades"]) for x in months),
        uneven=sum(len({n for _, n in x["agreement"]["shares"]}) > 1 for x in months),
        cash=sum(v.cash for v in final.players.values()),
        points=sum(scores),
        top_tie=int(scores.count(max(scores)) > 1),
        banked=sum(len(v.banked) for v in final.players.values()),
    )


def player_rows(r: Rules, g: Run, policy: str, seat: str) -> list[Data]:
    rows = []
    for p, v in g.final.players.items():
        rows.append(
            dict(
                game=g.final.game_id,
                seed=g.start.streams.seed,
                policy=policy,
                seat=seat,
                player=p,
                agent=r.scenario.get("agents", {}).get(p, "cooperative"),
                start=g.start.order.index(p) + 1,
                room=g.start.players[p].room,
                win=int(p == g.final.winner),
                points=score(r, g.final, p),
                cash=v.cash,
                rent=sum(x["paid"] for x in g.settlements if x["player"] == p),
                helped=sum(t["spent"].get(p, 0) for t in g.turns if t["player"] != p),
                received=sum(
                    len(t["spent"]) - 1
                    for t in g.turns
                    if t["player"] == p and t["action"] == "Event"
                ),
                banked=len(v.banked),
                held=len(v.hand),
                draws=sum(t["player"] == p and t["action"] == "Draw" for t in g.turns),
            )
        )
    return rows


def export(path: Path, rows: list[Data]) -> None:
    with path.open("x", newline="") as stream:
        output = csv.DictWriter(stream, fieldnames=list(rows[0]))
        output.writeheader()
        output.writerows(rows)


def ballot_rows(g: Run, policy: str, seat: str) -> list[Data]:
    return [
        dict(
            game=g.final.game_id,
            seed=g.start.streams.seed,
            policy=policy,
            seat=seat,
            month=m["month"],
            player=p,
            gap=m["gap"],
            remaining=m["short"],
            capacity=sum(n > 0 for n in m["spare"].values()),
            available=sum(m["spare"].values()),
            avoidable=int(m["avoidable"]),
            spare=m["spare"][p],
            pledge=n,
            vote=m["votes"][p],
            charged=m["charged"][p],
            honest=m["honest"][p],
            broken=int(p in m["broken"]),
            reason=m["reasons"][p],
        )
        for m in g.reveals
        for p, n in m["pledges"].items()
    ]


def diagnostics(g: Run) -> Data:
    offers = [
        t["offer"]["terms"] for t in g.negotiations if t["type"] == "OFFER_CREATED"
    ]
    unique = {(a["source"], a["target"], a["value"], b["value"]) for a, b in offers}
    return dict(
        ballots=len(g.reveals),
        broken=sum(len(m["broken"]) for m in g.reveals),
        repeats=len(offers) - len(unique),
        opportunity_draws=sum(
            t["action"] == "Draw" and t["card"].startswith("O") for t in g.turns
        ),
        empty_hands=sum(not p.hand for p in g.final.players.values()),
        unused_rooms=len(
            set(["R01", "R02", "R03", "R04", "R05", "R06", "R07", "R08", "R09"])
            - {room for _, room in g.final.installed.values()}
        ),
    )


def batch(dest: Path, n: int, mode: str = "default") -> None:
    if n < 1:
        raise ValueError("Need seeds")
    base = load_rules(
        scenario=SCENARIO.with_name(
            "household.json" if mode == "legacy" else "default_rent.json"
        )
    )
    if mode == "default":
        base.scenario["use_fallback"] = True
    if mode in ("secret", "honour", "flex", "rotating"):
        base = load_rules(scenario=SCENARIO.with_name("secret.json"))
        base.scenario["secret"]["honour"] = mode == "honour"
        if mode == "rotating":
            base.scenario["helper_order"] = "rotating-v1"
        if mode == "flex":
            base.scenario["secret"]["cap"] = base.scenario["household"]["rent"]
    ballots = []
    dest.mkdir(parents=True, exist_ok=False)
    games, players = [], []
    trials = [(k, "") for k in CONTROLS] + [
        (k, p) for k in CHALLENGERS for p in base.scenario["seats"]
    ]
    with (dest / "manifests.jsonl").open("x") as stream:
        for seed in range(n):
            starts = set()
            for policy, seat in trials:
                r = variant(base, policy, seat)
                g = simulate(seed, r)
                row = game_row(r, g, policy, seat)
                starts.add(row["opening"])
                row.update(diagnostics(g))
                ballots.extend(ballot_rows(g, policy, seat))
                games.append(row)
                players.extend(player_rows(r, g, policy, seat))
                stream.write(
                    canonical(dict(game=g.final.game_id, inputs=g.inputs)) + "\n"
                )
            if len(starts) != 1:
                raise ValueError("Unmatched initial setup")
            print(seed, len(games), flush=True)
    export(dest / "games.csv", games)
    export(dest / "players.csv", players)
    if ballots:
        export(dest / "ballots.csv", ballots)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("destination", type=Path)
    parser.add_argument("--seeds", type=int, default=32)
    parser.add_argument(
        "--mode",
        choices=[
            "legacy",
            "unchanged",
            "default",
            "secret",
            "honour",
            "flex",
            "rotating",
        ],
        default="default",
    )
    args = parser.parse_args()
    batch(args.destination, args.seeds, args.mode)
