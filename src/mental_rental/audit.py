"""Audit opportunity use and communal control across saved experiment inputs."""

import argparse
from collections import Counter
from pathlib import Path
from .model import Rules, Data, SCENARIO, load_rules
from .simulation import Run, simulate
from .engine import control, slots
from .experiments import variant, export
from .forks import read_rows


def rooms(r: Rules, g: Run) -> list[Data]:
    from copy import deepcopy

    s = deepcopy(g.start)
    counters: dict[str, Counter[str]] = {
        k: Counter() for k, v in r.rooms.items() if v.tag != "Bedroom"
    }
    previous: dict[str, str] = {}
    for t in g.turns:
        if t["action"] != "Play":
            continue
        k = t["room"]
        for item in t["intent"]["returns"]:
            del s.installed[item]
        s.installed[t["card"]] = (t["player"], k)
        if k not in counters:
            continue
        leader = control(r, s, k)
        qty = slots(r, s, k)
        c = counters[k]
        c["placements"] += 1
        c["full"] = int(sum(qty.values()) == r.rooms[k].slots)
        c["shared"] = int(len(qty) > 1)
        c["tie"] = int(not leader)
        if leader:
            c["changes"] += int(k in previous and previous[k] != leader)
            previous[k] = leader
    if s.installed != g.final.installed:
        raise ValueError("Untracked installation")
    return [
        dict(
            room=r.rooms[k].name,
            changes=c["changes"],
            placements=c["placements"],
            shared=c["shared"],
            tie=c["tie"],
            full=c["full"],
            controller=control(r, s, k) or "",
        )
        for k, c in counters.items()
    ]


def effects(r: Rules, g: Run) -> list[Data]:
    out = []
    for k, c in r.cards.items():
        if not c.goal:
            continue
        use = [t for t in g.turns if t["action"] == "Event" and t["card"] == k]
        out.append(
            dict(
                card=k,
                name=c.name,
                events=len(use),
                pooled=sum(len(t["spent"]) > 1 for t in use),
                legal_turns=sum(k in t["legal_events"] for t in g.turns),
                banked=sum(k in p.banked for p in g.final.players.values()),
                held=sum(k in p.hand for p in g.final.players.values()),
            )
        )
    return out


def furniture(r: Rules, g: Run) -> list[Data]:
    plays = Counter(t["card"] for t in g.turns if t["action"] == "Play")
    solo = Counter(k for t in g.turns for k in t["solo_plays"])
    legal = Counter(k for t in g.turns for k in t["legal_plays"])
    return [
        dict(
            card=k,
            name=c.name,
            legal_turns=legal[k],
            solo_turns=solo[k],
            played=plays[k],
            installed=int(k in g.final.installed),
            held=sum(k in p.hand for p in g.final.players.values()),
        )
        for k, c in r.cards.items()
        if c.rooms
    ]


def payoff(r: Rules, g: Run) -> list[Data]:
    rows = []
    for i, t in enumerate(g.turns):
        if t["action"] != "Event":
            continue
        c = r.cards[t["card"]]
        later = [v for v in g.turns[i + 1 :] if v["month"] == t["month"]]
        tokens = sum(t["spent"].values())
        if c.effect["op"] == "discount":
            benefit = sum(
                min(c.effect["amount"], r.cards[v["card"]].price)
                for v in later
                if v["action"] == "Play"
            )
        elif c.effect["op"] == "work_bonus":
            benefit = sum(v["action"] == "Work" for v in later) * c.effect["amount"]
        else:
            benefit = (
                t["after"]
                - t["before"]
                + len(t["intent"]["targets"]) * c.effect.get("amount_each", 0)
            )
        rows.append(
            dict(
                card=t["card"],
                name=c.name,
                month=t["month"],
                player=t["player"],
                actions=tokens,
                benefit=benefit,
            )
        )
    return rows


def audit(folder: Path, probe: bool) -> None:
    base = load_rules(scenario=SCENARIO.with_name("secret.json"))
    games: list[Data] = []
    items: list[Data] = []
    cash: list[Data] = []
    tiles: list[Data] = []
    cards: list[Data] = []
    for row in read_rows(folder / "games.csv"):
        if probe and row["policy"] != "builder":
            continue
        r = variant(base, row["policy"], row["seat"])
        if probe:
            r.scenario["secret"]["policies"]["challenger"] = "keep"
            r.scenario["agents"] = {row["seat"]: "challenger"}
        g = simulate(int(row["seed"]), r)
        if not probe and g.final.hash() != row["final"]:
            raise ValueError("Divergence")
        key = dict(
            game=g.start.game_id,
            seed=row["seed"],
            policy="challenger" if probe else row["policy"],
            seat=row["seat"],
        )
        games.append(
            dict(
                **key,
                challenge_options=sum(t["challenge"] for t in g.turns),
                veto_options=sum(t["veto"] for t in g.turns),
                challenges=sum(t["intent"]["mode"] == "challenge" for t in g.turns),
                vetoes=sum(t["intent"]["mode"] == "controller" for t in g.turns),
                reclaim_options=sum(t["reclaim"] for t in g.turns),
                event_turns=sum(bool(t["legal_events"]) for t in g.turns),
                win=int(g.final.winner == row["seat"]),
                survived=int(g.final.status == "survived"),
            )
        )
        tiles.extend(dict(**key, **x) for x in rooms(r, g))
        items.extend(dict(**key, **x) for x in furniture(r, g))
        cash.extend(dict(**key, **x) for x in payoff(r, g))
        cards.extend(dict(**key, **x) for x in effects(r, g))
    prefix = "probe-" if probe else ""
    for name, rows in [
        ("usage", games),
        ("rooms", tiles),
        ("cards", cards),
        ("furniture", items),
        ("payoff", cash),
    ]:
        export(folder / (prefix + name + ".csv"), rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    parser.add_argument("--probe", action="store_true")
    args = parser.parse_args()
    audit(args.folder, args.probe)
