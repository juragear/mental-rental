from .jobs import contract
from .planner import plan
from .social import smart, help_token, trust
from .powers import bonuses, utility_ops
from .room_bots import position, negotiate_key, raid, encore
from .lease import danger, paid as fully_paid
from .household import rent_talk
from .territory import Key
from .bargaining import negotiate
from pathlib import Path
from .ledger import Writer, History, TURN, RENT, END, replay
from .model import canonical, digest
from dataclasses import asdict, dataclass, replace
from .engine import (
    Action,
    Commit,
    bonus,
    check,
    collect,
    goal_options,
    free_event,
    legal_actions,
    price,
    submit_turn,
    settle_month,
    score,
)
from .model import Data, Rules, State, load_rules, manifest, setup


@dataclass
class Run:
    inputs: Data
    start: State
    final: State
    turns: list[Data]
    settlements: list[Data]
    commits: dict[str, Commit]
    negotiations: list[Data]
    reveals: list[Data]


def choose(
    options: list[Action], cash: int, rent: int, r: Rules, discount: int
) -> tuple[Action, str]:
    work = [a for a in options if a.kind == "Work"][-1]
    if cash < rent:
        return work, "Cover rent"
    installs = [
        a
        for a in options
        if a.kind == "Play"
        and not a.approvals
        and not a.returns
        and max(0, r.cards[a.card].price - discount) <= cash - rent
    ]
    if installs:
        best = max(installs, key=lambda a: (r.cards[a.card].vp, -r.cards[a.card].price))
        return best, "Install within spare cash"
    for a in options:
        if a.kind == "Event" and r.cards[a.card].effect.get("recipient") == "actor":
            return a, "Take immediate income"
    if any(a.kind == "Play" and not a.approvals and not a.returns for a in options):
        return work, "Save for an installation"
    draw = next((a for a in options if a.kind == "Draw"), None)
    if draw:
        return draw, "Look for another card"
    return work, "Build reserves"


def helper_order(r: Rules, s: State, p: str, options: list[Action]) -> list[Action]:
    if r.scenario.get("helper_order") != "rotating-v1":
        return options
    # Stable rotation by turn position, independent of printed player names.
    i = (s.order.index(p) + s.month + s.round - 1) % len(s.order)
    order = s.order[i:] + s.order[:i]
    return sorted(
        options,
        key=lambda a: order.index(a.approvals[0])
        if a.kind == "Event" and a.approvals
        else len(order),
    )


def ask_for_tokens(
    r: Rules, s: State, p: str, options: list[Action], writer: Writer | None
) -> tuple[Action, str] | None:
    for a in helper_order(r, s, p, options):
        if a.kind != "Event" or not a.approvals:
            continue
        helper = a.approvals[0]
        if len(a.approvals) > 1 or (a.targets and helper not in a.targets):
            continue
        c = r.cards[a.card]
        if c.effect["op"] != "work_bonus" and not a.targets:
            continue
        ok = s.actions[helper] > 1 or (
            helper in a.targets and s.players[helper].cash >= s.players[helper].rent
        )
        ok = ok and r.scenario.get("agents", {}).get(helper) not in (
            "solo",
            "leech",
            "hoarder",
            "random",
        )
        if smart(r, helper):
            ok = help_token(r, s, p, helper, a.targets, a.card)
        why = "I’ll chip in one action." if ok else "I’m keeping my actions. I’ll pass."
        if p in s.distrust and ok and not smart(r, helper):
            ok, why = False, "You broke your rent promise. No spare actions."
        if writer:
            for speaker, line in [
                (p, f"{helper}, spare one action for {c.name}?"),
                (helper, why),
            ]:
                writer.append(
                    "TOKEN_TALK",
                    s,
                    dict(
                        facts=dict(
                            actor=speaker,
                            line=line,
                            card=a.card,
                            helper=helper,
                            cost=r.scenario["household"]["event_tokens"][c.id],
                        )
                    ),
                    f"tokens/{s.sequence}",
                )
        if ok:
            return a, "Pool action tokens for a shared event"
        break

    return None


def random_primary(s: State, p: str, options: list[Action]) -> tuple[Action, str]:
    solo = [a for a in options if not a.approvals and a.kind not in ("End", "Reclaim")]
    roll = int(digest(["random-primary-v1", s.streams.seed, p, s.month, s.round]), 16)
    return solo[roll % len(solo)], "Seeded random solo primary"


def plan_action(
    r: Rules, s: State, p: str, options: list[Action], writer: Writer | None
) -> tuple[Action, str]:
    if s.actions and not s.actions[p]:
        return Action("End"), "No action tokens left"
    policy = r.scenario.get("agents", {}).get(p, "cooperative")
    if policy == "random":
        available = [
            a
            for a in options
            if not contract(r, a.kind, a.card) or negotiate_key(r, s, p, a)[0]
        ]
        return random_primary(s, p, available)
    if policy == "challenger":
        challenge = next(
            (x for x in options if x.mode == "challenge" and not x.approvals), None
        )
        if challenge:
            return challenge, "Challenge an exclusive room"
        policy = "cooperative"
    if policy == "hoarder":
        draw = next((a for a in options if a.kind == "Draw"), None)
        if draw:
            return draw, "Deny the next card to rivals"
    if policy == "builder":
        decor = [
            a
            for a in options
            if a.kind == "Play"
            and not a.returns
            and not a.approvals
            and r.cards[a.card].vp
        ]
        if decor:
            return max(
                decor, key=lambda a: r.cards[a.card].vp
            ), "Prioritise printed points"
    if policy not in (
        "cooperative",
        "solo",
        "builder",
        "leech",
        "freeloader",
        "minimum",
        "hoarder",
    ):
        raise ValueError("Unknown agent")
    return standard_action(r, s, p, options, writer, policy)


def standard_action(
    r: Rules,
    s: State,
    p: str,
    options: list[Action],
    writer: Writer | None,
    policy: str,
) -> tuple[Action, str]:
    if s.layout and (attack := raid(r, s, p, options)):
        return (
            attack,
            "Rent covered. Punish a bluff, displace a valuable item or take control.",
        )
    if "powers" in r.scenario and (event := encore(r, s, p, options)):
        return event, "Use Encore to keep my second action"
    if s.actions and policy != "solo":
        team = ask_for_tokens(r, s, p, options, writer)
        if team:
            return team
    if s.actions:
        for a in options:
            if (
                a.kind == "Event"
                and not a.approvals
                and r.cards[a.card].effect.get("recipient") == "actor"
            ):
                return a, "Spend my own actions for income"
    v = s.players[p]
    reserve = v.rent
    if s.actions:
        spare = sum(max(0, x.cash - x.rent) for q, x in s.players.items() if p != q)
        reserve = max(0, reserve - min(spare, 2))
    return choose(options, v.cash, reserve, r, bonus(r, s, "discount"))


def power_notes(r: Rules, s: State, p: str, a: Action) -> list[str]:
    effects = set(bonuses(r, s, p, a.kind, a.card, a.mode, bool(a.approvals)))
    if a.kind == "Draw":
        effects.update(
            utility_ops(r, s, p)
            & (
                {"study", "cabinet"}
                if a.mode == "opportunities"
                else {"pantry", "storage"}
            )
        )
    if a.kind == "Work" and a.card:
        effects.add("work_bonus")
    return sorted(
        k
        for k, c in r.cards.items()
        if c.category == "Amenity" and c.effect["op"] in effects
    )


def decide_turn(
    r: Rules, s: State, p: str, options: list[Action], writer: Writer | None
) -> tuple[Action, str, str]:
    if smart(r, p):
        a, why, drop = plan(r, s, p, options)
        if writer and a.kind == "Event" and a.approvals:
            q = a.approvals[0]
            for speaker, line in [
                (p, f"{q}, one action for {r.cards[a.card].name}?"),
                (q, "I’ll chip in one action."),
            ]:
                writer.append(
                    "TOKEN_TALK",
                    s,
                    dict(
                        facts=dict(
                            actor=speaker,
                            line=line,
                            card=a.card,
                            helper=q,
                            cost=r.scenario["household"]["event_tokens"][
                                r.cards[a.card].id
                            ],
                        )
                    ),
                    f"tokens/{s.sequence}",
                )
        return a, why, drop
    a, why = plan_action(r, s, p, options, writer)
    if s.layout:
        a, why = position(r, s, p, options, a, why)
    return a, why, ""


def ask_first(
    r: Rules, s: State, p: str, a: Action, options: list[Action]
) -> tuple[Action, int, list[str]]:
    """Offer the controller a dollar only when the forced alternative is legal."""
    if (
        a.mode != "challenge"
        or not r.scenario.get("table", {}).get("ask_first")
        or a not in options
    ):
        return a, 0, []
    item = next(k for k in a.returns if s.installed[k][0] != p)
    q = s.installed[item][0]
    agreed = replace(a, mode="agreed", approvals=(q,))
    if (
        agreed not in options
        or r.scenario.get("no_deal_seat") in (p, q)
        or r.config["challenge_surcharge"] <= 1
    ):
        return a, 0, []
    from .social import adaptive
    from .space_bots import bargain_space

    if adaptive(r, p) or adaptive(r, q):
        return bargain_space(r, s, p, a, agreed, item)
    leader = max(score(r, s, seat) for seat in s.order)
    if score(r, s, q) == leader and s.month == r.config["lease_months"]:
        return a, 0, []
    lines = [f"{q}, $1 to take back your {r.cards[item].name}?"]
    owner = s.players[q]
    actor = s.players[p]
    if trust(s, q, p) < 0 and owner.cash >= owner.rent:
        lines.append(f"{q} declined. I don't trust you.")
    elif (
        score(r, s, p) == leader
        and actor.cash - price(r, s, a) < actor.rent
        and owner.cash >= owner.rent
        and not danger(r, s)
    ):
        lines.append(f"{q} declined. You'd be short on rent if you pushed me out.")
    else:
        lines.append(f"{q} agreed. I pay {q} $1 for the space.")
        return agreed, 1, lines
    lines.append("I'll pay the bank to challenge.")
    return a, 0, lines


def apply_choice(
    r: Rules,
    s: State,
    p: str,
    commits: dict[str, Commit],
    transaction: str,
    a: Action,
    drop: str,
    key: Key | None,
    payment: int,
) -> State:
    actions: tuple[Action, ...] = (
        (a,) if a.kind == "End" or free_event(r, a) else (a, Action("End"))
    )
    if drop:
        actions = (Action("Reclaim", drop),) + actions
    sign = key.owner if key else ""
    return submit_turn(
        r, s, commits, transaction, p, actions, a.approvals, key, sign, payment=payment
    )


def turn(
    r: Rules, s: State, p: str, commits: dict[str, Commit], writer: Writer | None = None
) -> tuple[State, Data]:
    player = s.players[p]
    options = legal_actions(r, s, p)
    a, reason, drop = decide_turn(r, s, p, options, writer)
    key, lines = (None, []) if drop else negotiate_key(r, s, p, a)
    a, payment, reply = ask_first(r, s, p, a, options)
    lines.extend(reply)
    intent = asdict(a)
    if payment:
        intent["payment"] = payment
    if drop:
        intent["reclaim"] = drop
    transaction = f"{s.game_id}/{s.sequence}"
    parent = None
    if writer:
        parent = writer.decision(
            s, transaction, [asdict(option) for option in options], intent, reason
        )
    try:
        end = apply_choice(r, s, p, commits, transaction, a, drop, key, payment)
    except ValueError as error:
        if writer:
            rejected(writer, s, error, transaction, parent)
        raise
    card = end.players[p].hand[len(player.hand)] if a.kind == "Draw" else a.card
    row = dict(
        month=s.month,
        round=s.round,
        player=p,
        action=a.kind,
        card=card,
        item=r.cards[card].name if card else "",
        room=a.room,
        before=player.cash,
        after=end.players[p].cash,
        reason=reason,
        intent=intent,
        transaction=transaction,
        state_hash=commits[transaction].after,
    )
    if s.actions:
        row["spent"] = {
            q: n - end.actions[q] for q, n in s.actions.items() if n != end.actions[q]
        }
    if s.layout:
        row.update(key=asdict(key) if key else None, room_talk=lines)
    if "powers" in r.scenario or "elegant" in r.scenario:
        row["utilities"] = power_notes(r, s, p, a) if "powers" in r.scenario else []
    if writer:
        writer.commit(TURN, s, end, transaction, row, parent)
    if s.actions:
        record_options(row, options)
    return end, row


def rejected(
    writer: Writer, s: State, error: ValueError, transaction: str, parent: str | None
) -> None:
    writer.append(
        "ACTION_REJECTED", s, dict(reason=str(error)), transaction, parent=parent
    )


def record_options(row: Data, options: list[Action]) -> None:
    row["legal_events"] = sorted({x.card for x in options if x.kind == "Event"})
    row["challenge"] = any(x.mode == "challenge" for x in options)
    row["legal_plays"] = sorted({x.card for x in options if x.kind == "Play"})
    row["solo_plays"] = sorted(
        {
            x.card
            for x in options
            if x.kind == "Play" and not x.approvals and not x.returns
        }
    )
    row["reclaim"] = any(x.kind == "Reclaim" for x in options)
    row["veto"] = any(x.mode == "controller" for x in options)


def simulate(
    seed: int = 42, rules: Rules | None = None, *, ledger: Path | None = None
) -> Run:
    r = rules or load_rules()
    if r.scenario["policy"] != "rent-first-v1":
        raise ValueError("Unknown policy")
    start = setup(r, seed)
    if ledger is None:
        return play_from(r, start)
    ledger.parent.mkdir(parents=True, exist_ok=True)
    with ledger.open("x", encoding="utf8") as stream:
        writer = Writer(stream)
        writer.start(manifest(r, seed), start)
        return play_from(r, start, writer)


def play_from(
    r: Rules,
    start: State,
    writer: Writer | None = None,
    *,
    samples: list[tuple[State, State]] | None = None,
) -> Run:
    s = start
    check(r, s)
    turns = []
    talks: list[Data] = []
    reveals: list[Data] = []
    commits: dict[str, Commit] = {}
    settlements: list[Data] = []
    while s.status == "running":
        if r.scenario.get("open_trading"):
            s = negotiate(r, s, talks, writer, samples=samples)
        if s.active is not None:
            actor = s.active
            if (
                not r.scenario.get("open_trading")
                and "negotiation" in r.scenario
                and not s.talk.get("combo")
                and s.actions.get(actor, 1)
                and r.scenario.get("agents", {}).get(actor) != "hoarder"
            ):
                s = negotiate(r, s, talks, writer)
            s, row = turn(r, s, actor, commits, writer)
            turns.append(row)
            continue
        agreement = None
        discussion: list[Data] = []
        if s.actions:
            agreement, discussion = rent_talk(r, s)
            reveals.extend(m for m in discussion if m["kind"] == "reveal")
            if writer:
                for message in discussion:
                    writer.append(
                        "RENT_TALK", s, dict(facts=message), f"rent/{s.month}"
                    )
        preview, _ = collect(r, s, agreement)
        claims = {}
        if fully_paid(s, preview):
            for p in s.order:
                options = goal_options(r, preview, p)
                if options:
                    claims[p] = max(options, key=lambda k: r.cards[k].vp)
        broken = tuple(p for m in discussion for p in m.get("broken", []))
        settled, records = settle_month(r, s, claims, agreement, broken)
        if writer:
            writer.commit(RENT, s, settled, f"rent/{s.month}", records)
        s = settled
        settlements.extend(records.values())
    if writer and not writer.closed:
        writer.finish(s)
    inputs = manifest(r, start.streams.seed)
    return Run(inputs, start, s, turns, settlements, commits, talks, reveals)


def resume(r: Rules, source: Path, snapshot: Data, destination: Path) -> History:
    prefix = replay(source, r, through=snapshot["sequence"])
    state = prefix.restore_snapshot(snapshot)
    with destination.open("x", encoding="utf8") as stream:
        writer = Writer(stream)
        for row in prefix.events:
            stream.write(canonical(row) + "\n")
            if row["mutates_state"]:
                writer.transactions[row["transaction_id"]] = row["event_id"]
        writer.count = len(prefix.events)
        writer.previous = snapshot["event_digest"]
        writer.state_hash = state.hash()
        writer.closed = prefix.events[-1]["type"] == END
        play_from(r, state, writer)
    return replay(destination, r)


def results(r: Rules, run: Run) -> list[Data]:
    s = run.final
    return [
        dict(
            player=p,
            room=r.rooms[v.room].name,
            rent=v.rent,
            cash=v.cash,
            goals=len(v.banked),
            points=score(r, s, p),
            winner=p == s.winner,
        )
        for p, v in s.players.items()
    ]
