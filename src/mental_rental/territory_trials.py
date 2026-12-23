"""Paired territory trials, rotating one challenger against three cooperative seats."""

from collections import Counter
from dataclasses import replace
from pathlib import Path
from .audit import rooms
from .experiments import variant
from .model import Rules, SCENARIO, Data, load_rules, canonical
from .simulation import simulate
from .territory import extra

MODES = (
    "base",
    "rooms",
    "adjacent",
    "decor",
    "memory",
    "wage6",
    "raids",
    "local",
    "neighbours",
)


def trial(mode: str, policy: str, seat: str) -> Rules:
    if mode not in MODES:
        raise ValueError("Unknown territory trial")
    r = variant(load_rules(scenario=SCENARIO.with_name("territory.json")), policy, seat)
    cfg = r.scenario["territory"]
    if mode == "base":
        del r.scenario["territory"]
    if mode in ("rooms", "adjacent"):
        cfg["decor"] = {}
    if mode == "rooms":
        cfg["adjacent"] = 0
    if mode in ("local", "neighbours"):
        cfg.update(reward=1, raids=True)
    if mode == "raids":
        cfg["raids"] = True
    if mode not in ("memory", "wage6", "raids", "neighbours"):
        cfg["memory"] = 0
    if mode == "wage6":
        r = replace(r, config=dict(r.config, work_wage=6))
    return r


def measure(mode: str, policy: str, seat: str, seed: int) -> Data:
    r = trial(mode, policy, seat)
    g = simulate(seed, r)
    keys = [t["key"] for t in g.turns if t.get("key")]
    lines = [line for t in g.turns for line in t.get("room_talk", [])]
    cfg = r.scenario.get("territory", {})
    decor = cfg.get("decor", {})
    items = [k for k in g.final.installed if r.cards[k].id in decor]
    return dict(
        mode=mode,
        policy=policy,
        seat=seat,
        seed=seed,
        game=g.start.game_id,
        survived=int(g.final.status == "survived"),
        won=int(g.final.winner == seat),
        cash=sum(v.cash for v in g.final.players.values()),
        months=g.final.month,
        votes=len(g.reveals),
        pledges=sum(bool(v) for m in g.reveals for v in m["pledges"].values()),
        broken=sum(len(m["broken"]) for m in g.reveals),
        refused=sum("rent bluff" in line for line in lines),
        strikes=sum(m["avoidable"] for m in g.reveals),
        shifts=sum(x["changes"] for x in rooms(r, g)),
        challenges=sum(t["intent"]["mode"] == "challenge" for t in g.turns),
        events=sum(t["action"] == "Event" for t in g.turns),
        uses=len(keys),
        sales=sum(k["fee"] > 0 for k in keys),
        income=sum(k["reward"] for k in keys),
        nearby=sum(k["nearby"] for k in keys),
        by_room=Counter(k["room"] for k in keys),
        sold=Counter(k["room"] for k in keys if k["fee"]),
        installed=Counter(decor[r.cards[k].id] for k in items),
        scored=Counter(decor[r.cards[k].id] for k in items if extra(r, g.final, k)),
    )


def main() -> None:
    import sys

    folder = Path(sys.argv[1])
    folder.mkdir(parents=True, exist_ok=True)
    for mode in sys.argv[3:] or MODES:
        with (folder / f"{mode}.jsonl").open("x") as out:
            for seed in range(int(sys.argv[2])):
                for policy in ("minimum", "leech", "builder", "baseline"):
                    for seat in (
                        ("P1", "P2", "P3", "P4") if policy != "baseline" else ("P1",)
                    ):
                        out.write(canonical(measure(mode, policy, seat, seed)) + "\n")
        print(mode, flush=True)


if __name__ == "__main__":
    main()
