"""Generate an offline research replay from a verified, private ledger."""

import json
from html import escape
from pathlib import Path
from mental_rental.table import GOAL_TITLES
from mental_rental.territory import extra
from mental_rental.household import balances
from mental_rental.ledger import History, INITIAL, RENT, TURN, DISCUSSION
from mental_rental.negotiation import EVENTS
from mental_rental.model import Rules, Data, State, Streams, digest, manifest
from mental_rental.simulation import simulate, replay
from replay_view import household

ROOT = Path(__file__).resolve().parents[1]


def record(r: Rules, seed: int) -> History:
    path = ROOT / "outputs" / (digest(manifest(r, seed)) + ".jsonl")
    if not path.exists():
        simulate(seed, r, ledger=path)
    return replay(path, r)


def default_coverage(r: Rules, s: State) -> int | None:
    """Preview public cash plus income, without negotiated transfers or votes."""
    cfg = r.scenario.get("household", {})
    if not cfg.get("default_split"):
        return None
    share = cfg["rent"] // len(s.players)
    return sum(min(n, share) for n in balances(r, s).values())


def bot_history(r: Rules, prior: State, facts: Data) -> Data:
    """Expose completed bills and the last displacement only, never pending votes."""
    if not r.scenario.get("planner", {}).get("adaptive"):
        return facts
    if facts.get("kind") in ("sealed", "reveal") or facts.get("action"):
        room = facts.get("room")
        last = prior.memory.get("returns", {}).get(room)
        return dict(facts, past_bills=prior.memory.get("record", {}), last_swap=last)
    return facts


def frames(r: Rules, h: History) -> list[Data]:
    steps = []
    for e, s in zip(h.events, h.states, strict=True):
        kind = e["type"]
        if kind not in (INITIAL, TURN, RENT, *EVENTS, *DISCUSSION):
            continue
        seq = e["sequence"]
        prior = h.states[max(0, seq - 2)]
        players = household(r, s, prior)
        for row in players:
            row["actions"] = s.actions.get(
                row["player"],
                (
                    0
                    if not s.active
                    else r.config["rounds_per_month"]
                    - s.round
                    + int(
                        (s.order.index(row["player"]) - s.month + 1) % len(s.order)
                        >= s.seat
                    )
                ),
            )
            row["bedroom"] = s.players[row["player"]].room
        items = [
            dict(
                key=k,
                bonus=extra(r, s, k),
                name=r.cards[k].name,
                room=room,
                owner=owner,
                slots=r.cards[k].slots,
            )
            for k, (owner, room) in sorted(s.installed.items())
        ]
        facts = e["payload"].get("facts", {})
        steps.append(
            dict(
                seq=seq,
                spent_keys=s.spent_keys,
                kind=kind,
                month=e["month"],
                round=e["round"],
                actor=e["actor_id"],
                deal=facts.get("offer", {}).get("negotiation_id"),
                facts=bot_history(r, prior, facts),
                players=sorted(players, key=lambda x: x["player"]),
                items=items,
                effects=s.active_events,
                arrivals=s.memory.get("arrivals", []),
                decks={d: len(pile) for d, pile in s.decks.items()},
                discards={d: len(pile) for d, pile in s.discards.items()},
                strikes=s.strikes,
                coverage=default_coverage(r, s) if kind != RENT else None,
                status=s.status,
                winner=s.winner,
            )
        )
    return steps


def decisions(steps: list[Data]) -> list[Data]:
    rows = []
    for step in steps:
        if not step["deal"]:
            continue
        f = step["facts"]
        offer = f["offer"]
        card, payment = offer["terms"]
        ev = f.get("evaluation", {})
        rows.append(
            dict(
                event=step["seq"],
                month=step["month"],
                deal=step["deal"],
                actor=step["actor"],
                action=step["kind"],
                seller=card["source"],
                buyer=card["target"],
                card=card["value"],
                price=payment["value"],
                gain=ev.get("delta"),
                revised_gain=f.get("counter", {}).get("delta"),
                threshold=ev.get("threshold"),
                reason=f["reason"],
            )
        )
    return rows


def describe_pool(steps: list[Data], i: int) -> Data:
    """Use the committed public targets to caption a simulated request for help."""
    step = steps[i]
    f = step["facts"]
    if step["kind"] != "TOKEN_TALK" or f["helper"] == step["actor"]:
        return step
    if i + 2 >= len(steps) or steps[i + 1]["kind"] != "TOKEN_TALK":
        return step
    action = steps[i + 2]
    intent = action["facts"].get("intent", {})
    if (
        action["kind"] != TURN
        or action["actor"] != step["actor"]
        or intent.get("card") != f["card"]
        or intent.get("approvals") != [f["helper"]]
    ):
        return step
    return dict(step, recipients=intent.get("targets", []))


def group_votes(steps: list[Data]) -> list[Data]:
    """Compress only a unanimous, trade-free equal split in the viewer."""
    out = []
    for i in range(len(steps)):
        step = describe_pool(steps, i)
        if step["kind"] == RENT and len(out) >= 4:
            votes = out[-4:]
            first = votes[0]["facts"]
            if (
                all(
                    x["kind"] == "RENT_TALK" and x["month"] == step["month"]
                    for x in votes
                )
                and [x["facts"]["kind"] for x in votes]
                == ["proposal", "accept", "accept", "accept"]
                and all(
                    not x["facts"]["trades"] and x["facts"]["shares"] == first["shares"]
                    for x in votes
                )
                and len(set(first["shares"].values())) == 1
                and 4 * next(iter(first["shares"].values())) == first["bill"]
                and len(set(votes[-1]["facts"]["signed"])) == 4
            ):
                line = f"All four agreed to ${first['bill'] // 4} each."
                grouped = dict(votes[-1]["facts"], line=line, kind="equal")
                out[-4:] = [
                    dict(
                        votes[-1],
                        actor=None,
                        facts=grouped,
                        votes=[x["seq"] for x in votes],
                    )
                ]
        out.append(step)
    return out


def template_text(table: bool) -> str:
    template = Path(__file__).with_name("tabletop.html").read_text()
    art = Path(__file__).with_name("tabletop_art.js").read_text() if table else ""
    template = template.replace("__ART__", art)
    if template.count("</script>") != 1 or not template.rstrip().endswith(
        "</script></html>"
    ):
        raise ValueError("Malformed tabletop template")
    return template


def render(r: Rules, steps: list[Data], seed: int) -> str:
    layout = sorted(r.rooms)
    Streams(seed).shuffle("room-tiles-v1", layout)
    data = dict(
        layout=layout,
        table=r.scenario.get("table"),
        goal_titles=GOAL_TITLES if "table" in r.scenario else {},
        challenge=r.config.get("challenge_surcharge"),
        tactics=r.scenario.get("tactics", {}),
        jobs=r.scenario.get("jobs"),
        elegant=r.scenario.get("elegant"),
        combo=r.scenario.get("combo"),
        market=r.scenario.get("open_trading"),
        firm=r.scenario.get("no_counter_seat"),
        target=r.config.get("victory_target"),
        lease_trial=r.scenario.get("lease_trial"),
        risk_spare=r.scenario.get("risk_spare", False),
        pricing=r.scenario.get("pricing"),
        wage=r.config["work_wage"],
        powers=r.scenario.get("powers"),
        planner=r.scenario.get("planner"),
        territory=r.scenario.get("territory", {}),
        default_split=r.scenario.get("household", {}).get("default_split", False),
        agents=r.scenario.get("agents", {}),
        limit_extra=r.scenario.get("extra_limit"),
        rent=r.scenario.get("household", {}).get("rent"),
        tokens=r.config["ownership_tokens_per_player"],
        steps=group_votes(steps) if "table" in r.scenario else steps,
        seed=seed,
        rooms={k: dict(name=v.name, slots=v.slots) for k, v in r.rooms.items()},
        cards={
            k: dict(
                decor=r.scenario.get("territory", {}).get("decor", {}).get(v.id),
                name=v.name,
                vp=v.vp,
                price=v.price,
                cost=r.scenario.get("household", {}).get("event_tokens", {}).get(v.id),
                slots=v.slots,
                category=v.category,
                rooms=v.rooms,
                goal=v.goal,
                op=v.effect["op"],
                effect=v.effect,
            )
            for k, v in r.cards.items()
        },
        months=r.config["lease_months"],
        limit=r.config["eviction_strikes"],
    )
    return template_text("table" in r.scenario).replace(
        "__GAME__", json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")
    )


def embed(page: str) -> str:
    return f'<div><iframe title="Mental Rental tabletop" sandbox="allow-scripts" style="width:100%;height:980px;border:0" srcdoc="{escape(page)}"></iframe></div>'
