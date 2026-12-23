"""Finished rooms v1. Independent experiment over the physical v4 deck."""

from collections import Counter
from copy import deepcopy
from dataclasses import dataclass, replace
from .model import Rules, State, Data, setup
from .engine import check, eligible, owned, install, placements, price
from .territory import Action, control, slots
from .planner import clone
from .access import activate
from .card_trial import reduce_deck, thematic, delivery, reward
from .decor_trial import active_decor
from .room_rent import Bill, settle


@dataclass(frozen=True)
class Design:
    base: int = 24
    increase: int = 2
    target: int = 20
    tokens: int = 5
    share: int = 2
    majority: int = 1
    private: int = 0
    private_step: int = 0
    decor: int = 2
    amenity: int = 4
    uplift: int = 1
    challenge: int = 2
    version: str = "finished-rooms-v1"

    def __post_init__(self) -> None:
        if (
            self.version != "finished-rooms-v1"
            or min(self.tokens, self.target, self.base, self.share) < 1
        ):
            raise ValueError("Invalid room trial")
        if any(
            type(x) is not int or x < 0 for k, x in vars(self).items() if k != "version"
        ):
            raise ValueError("Whole nonnegative parameters required")

    def bedroom(self, size: int) -> int:
        return self.private + self.private_step * (size - 2)


def prepare(base: Rules, d: Design) -> Rules:
    if (
        base.scenario.get("table", {}).get("edition") != 4
        or "lease_trial" in base.scenario
    ):
        raise ValueError("Expected v4 with strikes")
    r = deepcopy(base)
    if "profiles" not in r.scenario["planner"]:
        from .profiles import assign

        r = assign(r, {p: "balanced" for p in r.scenario["seats"]})
    r.config.update(
        ownership_tokens_per_player=d.tokens,
        victory_target=d.target,
        challenge_surcharge=d.challenge,
        work_wage=8,
    )
    r.scenario["planner"]["offer_decks"] = ["furnishings"]
    r.scenario["finished_rooms"] = vars(d).copy()
    return r


def deal(r: Rules, seed: int) -> tuple[State, str]:
    s = reduce_deck(r, setup(r, seed))
    opening = replace(s, game_id="").hash()
    for p in s.order:
        s.players[p].hand.append(s.decks["opportunities"].pop(0))
    check(r, s)
    return s, opening


@dataclass(frozen=True)
class Board:
    points: dict[str, int]
    full: set[str]
    leaders: dict[str, str]
    rent: int


def board(r: Rules, s: State, d: Design) -> Board:
    points = {p: sum(r.cards[k].vp for k in pl.banked) for p, pl in s.players.items()}
    full: set[str] = set()
    leaders = {}
    for room, tile in r.rooms.items():
        counts = slots(r, s, room)
        complete = sum(counts.values()) == tile.slots
        if tile.beds:
            if complete:
                for p in counts:
                    points[p] += d.bedroom(tile.slots)
            continue
        if host := control(r, s, room):
            leaders[room] = host
        if complete:
            full.add(room)
            for p in counts:
                points[p] += d.share + d.majority * int(host == p)
    if thematic(r):
        for key in active_decor(r, s):
            points[s.installed[key][0]] += 1
    return Board(points, full, leaders, d.base + len(full) * d.increase)


def value(r: Rules, s: State, d: Design, b: Board, k: str) -> int:
    if thematic(r):
        raise ValueError("Thematic rewards require the user and the specific amenity")
    item = d.amenity if r.cards[k].category == "Amenity" else d.decor
    return item + d.uplift * int(s.installed[k][1] in b.full)


def available(d: Design, s: State, p: str, spent: Counter[str]) -> int:
    return d.tokens - len(owned(s, p)) - spent[p]


def legal(r: Rules, s: State, d: Design, spent: Counter[str]) -> list[Action]:
    p = s.active
    if s.status != "running" or not p:
        return []
    moves = [Action("Work")]
    if s.decks["furnishings"]:
        moves.append(Action("Draw", mode="furnishings"))
    free = available(d, s, p, spent)
    for k in sorted(s.players[p].hand):
        if not r.cards[k].rooms:
            continue
        for a in placements(r, s, p, k):
            if free > 0 or any(s.installed[i][0] == p for i in a.returns):
                moves.append(a)
    return moves


def stage(
    r: Rules,
    s: State,
    d: Design,
    a: Action,
    spent: Counter[str],
    consent: tuple[str, ...] = (),
    fee: int = 0,
) -> State:
    p = s.active
    if not p or a not in legal(r, s, d, spent) or a.approvals != consent:
        raise ValueError("Illegal turn or missing consent")
    t = clone(s)
    me = t.players[p]
    if (
        type(fee) is not int
        or fee < 0
        or (fee and (len(consent) != 1 or fee + price(r, s, a) > me.cash))
    ):
        raise ValueError("Invalid space payment")
    if fee:
        me.cash -= fee
        t.players[consent[0]].cash += fee
    if a.kind == "Work":
        me.cash += 8
    elif a.kind == "Draw":
        t.decks["furnishings"] = s.decks["furnishings"].copy()
        me.hand.append(t.decks["furnishings"].pop(0))
    else:
        install(r, t, p, a)
    return advance(t, p)


def advance(t: State, p: str) -> State:
    """Finish a staged seat turn."""
    t.actions[p] -= 1
    t.seat += 1
    if t.seat == 4 and t.round == 1:
        t.round, t.seat = 2, 0
    t.sequence += 1
    t.talk.clear()
    return t


def use(
    r: Rules,
    s: State,
    d: Design,
    p: str,
    k: str,
    fee: int | None,
    spent: Counter[str],
    used: set[str],
    receipt: Data | None = None,
) -> State:
    if p not in s.players or available(d, s, p, spent) < 1 or k not in s.installed:
        raise ValueError("Missing token or furnishing")
    if type(fee) is not int:
        raise ValueError("Missing agreement")
    t = clone(s)
    b = board(r, s, d)
    if thematic(r):
        effect = reward(r, s, p, k, d.uplift * int(s.installed[k][1] in b.full))
        activate(r, t, p, k, used, effect.cash, fee, False)
        delivery(t, p, k, effect, receipt)
        spent[p] += 1 - effect.refund
    else:
        activate(r, t, p, k, used, value(r, s, d, b, k), fee, False)
        spent[p] += 1
    return t


def use_turn(
    r: Rules,
    s: State,
    d: Design,
    k: str,
    fee: int | None,
    spent: Counter[str],
    used: set[str],
) -> State:
    """Standalone visit. Cash-only bots prefer the $8 wage to all tested payouts."""
    p = s.active
    if not p or s.status != "running":
        raise ValueError("Not a live player turn")
    return advance(use(r, s, d, p, k, fee, spent, used), p)


def rank(r: Rules, s: State, b: Board, p: str) -> tuple[int, int, int, int]:
    return (
        b.points[p],
        s.players[p].cash,
        sum(r.cards[k].slots for k in owned(s, p)),
        -s.order.index(p),
    )


def inspect_month(
    r: Rules, s: State, d: Design, history: list[Bill], tactics: dict[str, str]
) -> tuple[State, Bill, Data]:
    if s.status != "running" or s.active or len(history) != s.month - 1:
        raise ValueError("Not at inspection")
    t = clone(s)
    i = (s.month - 1) % 4
    cash = {p: v.cash for p, v in t.players.items()}
    styles = {p: cfg["name"] for p, cfg in r.scenario["planner"]["profiles"].items()}
    bill = settle(
        s.order[i:] + s.order[:i],
        cash,
        board(r, t, d).rent,
        s.strikes,
        s.month,
        styles,
        history,
        tactics,
        catch_up=r.scenario.get("catch_up", False),
    )
    t.strikes += int(bill.short > 0)
    for p, v in t.players.items():
        v.cash -= bill.paid[p]
        goals = [k for k in v.hand if r.cards[k].goal and eligible(r, t, p, k)]
        if goals and not bill.short:
            card = max(goals, key=lambda k: r.cards[k].vp)
            v.banked.append(card)
            v.hand.remove(card)
    b = board(r, t, d)
    if t.strikes >= 3:
        t.status = "evicted"
    elif t.month == 12 or (not bill.short and max(b.points.values()) >= d.target):
        t.status = "survived"
        t.winner = max(s.order, key=lambda p: rank(r, t, b, p))
    else:
        t.month += 1
        t.round, t.seat = 1, 0
        t.actions = dict.fromkeys(s.order, 2)
        t.talk.clear()
    check(r, t)
    return (
        t,
        bill,
        dict(cash=cash, points=b.points, leaders=b.leaders, full=sorted(b.full)),
    )
