from .jobs import contract
from .social import rent_history, favour, payment_record
from .powers import apply_bonuses, bonuses, draw, drawable, utility_ops
from .territory import (
    Action as Action,
    control as control,
    slots as slots,
    Key,
    use_key,
    extra,
    remember,
)
from copy import deepcopy
from dataclasses import dataclass, replace
from itertools import combinations
from .lease import balance, carries, lost, paid as fully_paid
from .household import Split, pay, default_rent
from .model import Rules, State, Data, integer


def owned(s: State, p: str) -> list[str]:
    return sorted(k for k, (owner, _) in s.installed.items() if owner == p)


def score(r: Rules, s: State, p: str) -> int:
    return sum(r.cards[k].vp for k in s.players[p].banked + owned(s, p)) + sum(
        extra(r, s, k) for k in owned(s, p)
    )


def ranking(r: Rules, s: State, p: str) -> tuple[int, ...]:
    return (
        score(r, s, p),
        s.players[p].cash,
        sum(r.cards[k].slots for k in owned(s, p)),
        -s.order.index(p),
    )


def check(r: Rules, s: State) -> None:
    if (carries(r) and s.strikes) or (balance(s) and not carries(r)):
        raise ValueError("Inconsistent lease state")
    if "territory" in r.scenario and (
        sorted(s.layout) != sorted(r.rooms)
        or len(set(s.spent_keys)) != len(s.spent_keys)
        or not set(s.spent_keys) <= r.rooms.keys()
        or not s.distrust.keys() <= s.players.keys()
    ):
        raise ValueError("Invalid territory state")
    zones = list(s.installed) + s.active_events
    if set(s.order) != set(s.players) or len(s.order) != r.config["player_count"]:
        raise ValueError("Seats")
    for deck, pile in s.decks.items():
        cards = pile + s.discards[deck]
        if any(r.cards[k].deck != deck for k in cards):
            raise ValueError("Wrong pile")
        zones.extend(cards)
    for p, player in s.players.items():
        integer(player.cash)
        integer(player.rent)
        if (
            player.room not in r.rooms
            or len(owned(s, p)) > r.config["ownership_tokens_per_player"]
        ):
            raise ValueError("Room or tokens")
        if any(not r.cards[k].goal for k in player.banked):
            raise ValueError("Invalid goal")
        zones.extend(player.hand + player.banked)
    if sorted(zones) != sorted(r.cards):
        raise ValueError("Missing or duplicated instance")
    if "household" in r.scenario:
        if set(s.actions) != set(s.players) or any(
            integer(n) > r.config["rounds_per_month"] for n in s.actions.values()
        ):
            raise ValueError("Invalid action pool")
    elif sum(v.rent for v in s.players.values()) != sum(
        room.rent for room in r.rooms.values()
    ):
        raise ValueError("Rent total")
    for k, (owner, room) in s.installed.items():
        if room not in r.cards[k].rooms or owner not in s.players:
            raise ValueError("Invalid installation")
    for room, definition in r.rooms.items():
        beds = definition.beds
        for k, (_, place) in s.installed.items():
            effect = r.cards[k].effect
            if room == place and effect["op"] == "add_beds":
                beds += effect["count"]
        if sum(v.room == room for v in s.players.values()) > beds:
            raise ValueError("Displaced sleeper")
        if sum(slots(r, s, room).values()) > definition.slots:
            raise ValueError("Overfilled room")
    if any(not r.cards[k].temporary for k in s.active_events):
        raise ValueError("Non-temporary event")


def bonus(r: Rules, s: State, op: str) -> int:
    return sum(
        r.cards[k].effect["amount"]
        for k in s.active_events
        if r.cards[k].effect["op"] == op
    )


def price(r: Rules, s: State, a: Action) -> int:
    if a.kind == "Event" and s.actions:
        return 0
    cost = r.cards[a.card].price
    if a.kind == "Play":
        cost = max(0, cost - bonus(r, s, "discount"))
        if a.mode == "challenge":
            cost += r.config["challenge_surcharge"]
    return cost


def return_options(
    r: Rules, s: State, room: str, size: int
) -> list[tuple[str, tuple[str, ...], set[str]]]:
    items = sorted(k for k, (_, place) in s.installed.items() if place == room)
    free = r.rooms[room].slots - sum(r.cards[k].slots for k in items)
    if free >= size:
        return [("", (), set())]
    options: list[tuple[str, tuple[str, ...], set[str]]] = []
    for n in range(1, min(size - free, len(items)) + 1):
        for group in combinations(items, n):
            spare = free + sum(r.cards[k].slots for k in group) - size
            if spare < 0 or any(spare >= r.cards[k].slots for k in group):
                continue
            owners = {s.installed[k][0] for k in group}
            options.append(("agreed", group, owners))
            leader = control(r, s, room)
            if free == 0 and n == 1 and leader:
                if leader not in owners and "elegant" not in r.scenario:
                    options.append(("controller", group, {leader}))
                elif (
                    (
                        owners == {leader}
                        if r.scenario.get("table", {}).get("challenge_key")
                        else len(slots(r, s, room)) == 1
                    )
                    and r.rooms[room].tag != "Bedroom"
                    and leader != s.active
                ):
                    options.append(("challenge", group, set()))
    return options


def placements(r: Rules, s: State, p: str, k: str) -> list[Action]:
    result: list[Action] = []
    for room in sorted(r.cards[k].rooms):
        residents = {q for q, v in s.players.items() if v.room == room}
        for mode, group, consent in return_options(r, s, room, r.cards[k].slots):
            required = tuple(sorted((residents | consent) - {p}))
            a = Action("Play", k, room, returns=group, mode=mode, approvals=required)
            remaining = len(owned(s, p)) - sum(s.installed[i][0] == p for i in group)
            if price(r, s, a) > s.players[p].cash:
                continue
            if remaining >= r.config["ownership_tokens_per_player"]:
                if "elegant" in r.scenario:
                    result.extend(
                        replace(a, returns=group + (old,)) for old in owned(s, p)
                    )
                continue
            if any(r.cards[i].effect["op"] == "add_beds" for i in group):
                trial = deepcopy(s)
                install(r, trial, p, a)
                try:
                    check(r, trial)
                except ValueError:
                    continue
            result.append(a)
    return result


def communal(r: Rules, s: State, p: str) -> set[str]:
    return {
        room
        for owner, room in s.installed.values()
        if owner == p and r.rooms[room].tag != "Bedroom"
    }


def free_event(r: Rules, a: Action) -> bool:
    return (
        "combo" in r.scenario
        and a.kind == "Event"
        and a.card in r.cards
        and r.scenario["household"]["event_tokens"].get(r.cards[a.card].id) == 0
    )


def events(r: Rules, s: State, p: str, k: str) -> list[Action]:
    card = r.cards[k]
    effect = card.effect
    if (not s.actions and card.price > s.players[p].cash) or any(
        (
            r.cards[i].effect["op"] == effect["op"]
            if "table" in r.scenario and card.temporary
            else r.cards[i].name == card.name
        )
        for i in s.active_events
    ):
        return []
    if (
        effect["op"] == "income_by_rooms"
        and len(communal(r, s, p)) < effect["min_qualifying_rooms"]
    ):
        return []
    if room := contract(r, "Event", k):
        if room in s.spent_keys or not control(r, s, room):
            return []
    options = [Action("Event", k)]
    if effect.get("recipient") in ("selected_others", "selected_players"):
        people = (
            s.order
            if effect["recipient"] == "selected_players"
            else [q for q in s.order if q != p]
        )
        options = [
            Action("Event", k, targets=t)
            for t in combinations(people, effect["recipients"])
        ]
    if not s.actions:
        return options
    cost = r.scenario["household"]["event_tokens"][card.id]
    if cost == 0 and "combo" in r.scenario:
        return options
    helpers = sorted(q for q in s.order if q != p and s.actions[q])
    return [
        Action("Event", k, targets=a.targets, approvals=team)
        for a in options
        for n in range(min(len(helpers), cost - 1) + 1)
        if 1 <= cost - n <= s.actions[p]
        for team in combinations(helpers, n)
    ]


def legal_actions(r: Rules, s: State, p: str) -> list[Action]:
    if s.active != p or p not in s.players or s.talk.get("pending"):
        return []
    if s.actions and not s.actions[p] and not s.used:
        choices = [Action("End")]
        if "combo" in r.scenario:
            for k in sorted(s.players[p].hand):
                if r.cards[k].goal and free_event(r, Action("Event", k)):
                    choices.extend(events(r, s, p, k))
        return choices
    actions = []
    if not s.used:
        actions.append(Action("Work"))
        actions.extend(
            Action("Work", k)
            for k in sorted(
                set(owned(s, p))
                | {i for i, guest in s.permissions.items() if guest == p}
            )
            if r.cards[k].effect["op"] == "work_bonus"
        )
        actions.extend(
            Action("Draw", mode=d) for d in sorted(s.decks) if drawable(r, s, d)
        )
        for k in sorted(s.players[p].hand):
            actions.extend(
                events(r, s, p, k) if r.cards[k].goal else placements(r, s, p, k)
            )
    if not s.reclaimed and "elegant" not in r.scenario:
        for k in owned(s, p):
            if r.cards[k].effect["op"] == "add_beds":
                trial = deepcopy(s)
                remove(trial, k)
                try:
                    check(r, trial)
                except ValueError:
                    continue
            actions.append(Action("Reclaim", k))
    if s.used:
        actions.append(Action("End"))
    return actions


def remove(s: State, k: str) -> None:
    s.permissions.pop(k, None)
    owner, _ = s.installed.pop(k)
    s.players[owner].hand.append(k)


def install(r: Rules, s: State, p: str, a: Action) -> None:
    for k in a.returns:
        remove(s, k)
    s.players[p].cash -= price(r, s, a)
    s.players[p].hand.remove(a.card)
    s.installed[a.card] = (p, a.room)


def activate(r: Rules, s: State, p: str, a: Action) -> None:
    card = r.cards[a.card]
    effect = card.effect
    player = s.players[p]
    player.cash -= price(r, s, a)
    player.hand.remove(a.card)
    if card.temporary:
        s.active_events.append(a.card)
        return
    if effect["op"] == "income_by_rooms":
        player.cash += min(
            effect["cap"],
            len(communal(r, s, p)) * effect["per_distinct_communal_with_owned_item"],
        )
    elif a.targets:
        for target in a.targets:
            s.players[target].cash += effect["amount_each"]
    elif effect["op"] in ("income", "contract"):
        player.cash += effect["amount"]
    else:
        raise ValueError(f"Unsupported event {a.card}")
    s.discards["opportunities"].insert(0, a.card)


def _apply(r: Rules, s: State, p: str, a: Action) -> None:
    player = s.players[p]
    if a.kind == "End":
        s.talk.clear()
        s.permissions.clear()
        s.seat += 1
        if s.seat == len(s.order) and s.round < r.config["rounds_per_month"]:
            s.round += 1
            s.seat = 0
        s.used = s.reclaimed = False
        return
    if a.kind == "Reclaim":
        remove(s, a.card)
        s.reclaimed = True
        return
    if a.kind == "Work":
        player.cash += r.config["work_wage"] + bonus(r, s, "work_bonus")
        if a.card:
            player.cash += r.cards[a.card].effect["amount"]
    elif a.kind == "Draw":
        draw(r, s, p, a.mode, utility_ops(r, s, p) if "powers" in r.scenario else set())
    elif a.kind == "Play":
        install(r, s, p, a)
    elif a.kind == "Event":
        activate(r, s, p, a)
    else:
        raise ValueError("Unsupported action")
    if s.actions:
        cost = 1
        if a.kind == "Event":
            cost = r.scenario["household"]["event_tokens"][r.cards[a.card].id]
            for helper in a.approvals:
                s.actions[helper] -= 1
            cost -= len(a.approvals)
        s.actions[p] -= cost
    if free_event(r, a):
        if r.scenario.get("open_trading"):
            s.talk.clear()
        s.talk["combo"] = True
        return
    s.used = True


def resolve(
    r: Rules,
    s: State,
    p: str,
    a: Action,
    consent: tuple[str, ...] = (),
    *,
    key: Key | None = None,
    signature: str = "",
) -> State:
    if a not in legal_actions(r, s, p) or a.approvals != tuple(sorted(consent)):
        raise ValueError(f"Illegal action or missing consent: {a}")
    trial = deepcopy(s)
    _apply(r, trial, p, a)
    if "powers" in r.scenario:
        effects = bonuses(r, s, p, a.kind, a.card, a.mode, bool(a.approvals))
        apply_bonuses(
            r, trial, p, effects, price(r, s, a) if a.kind == "Play" else None
        )
    if contract(r, a.kind, a.card) and not key:
        raise ValueError("Contract requires room access")
    if key:
        use_key(r, s, trial, p, a, key, signature)
    check(r, trial)
    trial.sequence += 1
    return trial


@dataclass(frozen=True)
class Commit:
    player: str
    actions: tuple[Action, ...]
    before: str
    after: str
    key: Key | None = None
    payment: int = 0


def pay_for_space(
    r: Rules, before: State, after: State, p: str, a: Action, payment: int
) -> None:
    """Transfer the agreed amount on the staged board, before publishing the turn."""
    if (
        not r.scenario.get("table", {}).get("ask_first")
        or a.kind != "Play"
        or a.mode != "agreed"
        or len(a.approvals) != 1
        or after.players[p].cash < payment
    ):
        raise ValueError("Invalid payment for space")
    owner = a.approvals[0]
    if not any(before.installed[k] == (owner, a.room) for k in a.returns):
        raise ValueError("Payment requires the displaced owner's consent")
    after.players[p].cash -= payment
    after.players[owner].cash += payment


def remember_turn(
    r: Rules,
    s: State,
    candidate: State,
    p: str,
    actions: tuple[Action, ...],
    payment: int,
) -> None:
    for a in actions:
        if a.kind == "Event":
            for q in a.approvals:
                favour(candidate, p, q, 1)
        for item in a.returns:
            if item not in s.installed:
                continue
            owner, room = s.installed[item]
            favour(candidate, owner, p, 1 if payment else -1)
            if owner != p and r.scenario["planner"].get("adaptive"):
                candidate.memory.setdefault("returns", {})[room] = [
                    s.month,
                    owner,
                    p,
                    item,
                    a.card,
                ]


def submit_turn(
    r: Rules,
    s: State,
    commits: dict[str, Commit],
    transaction: str,
    p: str,
    actions: tuple[Action, ...],
    consent: tuple[str, ...] = (),
    key: Key | None = None,
    signature: str = "",
    *,
    payment: int = 0,
) -> State:
    """Stage a complete single-seat turn and publish one receipt on success."""
    integer(payment)
    if transaction in commits:
        previous = commits[transaction]
        if (previous.player, previous.actions, previous.key, previous.payment) != (
            p,
            actions,
            key,
            payment,
        ):
            raise ValueError("Changed transaction")
        return s
    instant = len(actions) == 1 and free_event(r, actions[0])
    if not instant and (
        not actions
        or actions[-1].kind != "End"
        or any(a.kind == "End" for a in actions[:-1])
    ):
        raise ValueError("Expected one turn ending")
    if not instant and key and len(actions) != 2:
        raise ValueError("Key needs one primary")
    candidate = s
    for action in actions:
        candidate = resolve(
            r,
            candidate,
            p,
            action,
            consent if action.kind in ("Play", "Event") else (),
            key=key if action.kind != "End" else None,
            signature=signature,
        )
    if payment:
        pay_for_space(r, s, candidate, p, actions[0], payment)
    if "planner" in r.scenario:
        remember_turn(r, s, candidate, p, actions, payment)
    commits[transaction] = Commit(p, actions, s.hash(), candidate.hash(), key, payment)
    return candidate


def eligible(r: Rules, s: State, p: str, k: str) -> bool:
    g = r.cards[k].goal
    op = g["op"]
    items = owned(s, p)
    room = g.get("room", "")
    if op == "control_room":
        return control(r, s, room) == p
    if op == "own_item_in_room":
        return any(
            s.installed[i][1] == room and r.cards[i].category == g["type"]
            for i in items
        )
    if op == "own_alongside_other":
        owners = slots(r, s, room)
        return p in owners and len(owners) > 1
    if op == "control_communal_rooms":
        return sum(control(r, s, t) == p for t in communal(r, s, p)) >= g["count"]
    if op == "own_items":
        return sum(r.cards[i].slots == g["slots_each"] for i in items) >= g["count"]
    if op == "cash_and_amenities":
        count = sum(r.cards[i].category == "Amenity" for i in items)
        return s.players[p].cash >= g["min_cash"] and count >= g["installed_amenities"]
    raise ValueError(f"Unsupported goal {k}")


def collect(
    r: Rules, s: State, agreement: Split | None = None
) -> tuple[State, dict[str, Data]]:
    if s.status != "running" or s.active is not None or s.talk.get("pending"):
        raise ValueError("Settlement unavailable")
    if s.actions:
        if agreement is None:
            agreement = default_rent(r, s)
        return pay(r, s, agreement)
    trial = deepcopy(s)
    ledger = {}
    for p, v in trial.players.items():
        income = sum(
            r.cards[k].effect["amount"]
            for k in owned(s, p)
            if r.cards[k].effect["op"] == "income"
        )
        paid = min(v.cash + income, v.rent)
        v.cash += income - paid
        ledger[p] = dict(
            month=s.month,
            player=p,
            income=income,
            due=v.rent,
            paid=paid,
            short=v.rent - paid,
            cash=v.cash,
        )
    if any(row["short"] for row in ledger.values()):
        trial.strikes += 1
    return trial, ledger


def goal_options(r: Rules, paid: State, p: str) -> list[str]:
    arrivals = paid.memory.get("arrivals", ())
    return sorted(
        k
        for k in paid.players[p].hand
        if k not in arrivals and r.cards[k].goal and eligible(r, paid, p, k)
    )


def settle_month(
    r: Rules,
    s: State,
    claims: dict[str, str],
    agreement: Split | None = None,
    broken: tuple[str, ...] = (),
) -> tuple[State, dict[str, Data]]:
    trial, ledger = collect(r, s, agreement)
    if r.scenario.get("open_trading"):
        trial.talk.clear()
    if "territory" in r.scenario:
        remember(r, trial, broken)
        for item in ledger.values():
            item["broken"] = list(broken)
    if "planner" in r.scenario:
        rent_history(trial, ledger, broken)
        if r.scenario["planner"].get("adaptive"):
            payment_record(trial, ledger, broken)
    if claims and (
        not fully_paid(s, trial) or not claims.keys() <= trial.players.keys()
    ):
        raise ValueError("Invalid claim window")
    for p, k in claims.items():
        if k not in goal_options(r, trial, p):
            raise ValueError(f"Ineligible claim {k}")
        trial.players[p].hand.remove(k)
        trial.players[p].banked.append(k)
    trial.memory.pop("arrivals", None)
    if lost(r, trial):
        trial.status = "evicted"
    else:
        trial.discards["opportunities"][:0] = reversed(trial.active_events)
        trial.active_events.clear()
        target = r.config.get("victory_target")
        reached = (
            target is not None
            and fully_paid(s, trial)
            and any(score(r, trial, p) >= integer(target, 1) for p in trial.order)
        )
        if s.month == r.config["lease_months"] or reached:
            trial.status = "survived"
            trial.winner = max(s.order, key=lambda p: ranking(r, trial, p))
        else:
            trial.month += 1
            trial.round = 1
            trial.seat = 0
            if s.actions:
                trial.actions = {p: r.config["rounds_per_month"] for p in s.order}
    for p, row in ledger.items():
        row.update(
            goal=claims.get(p, ""), points=score(r, trial, p), strikes=trial.strikes
        )
    check(r, trial)
    trial.sequence += 1
    return trial, ledger
