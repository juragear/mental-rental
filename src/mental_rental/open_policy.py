"""Open House strategies. Project only visible positions and the actor's own cards."""

from dataclasses import dataclass
from .model import Rules, State, Data
from .territory import Action
from .engine import install, price
from .card_trial import utility, reward
from .finished_rooms import Design, Board, board
from .open_house import Clearance, Visit, free, options, stage_home
from .room_policy import advantage
from .planner import visible, clone


@dataclass(frozen=True)
class Choice:
    score: float
    move: Action
    terms: tuple[Clearance, ...] = ()
    visit: Visit | None = None
    reason: str = ""


def view(s: State, p: str) -> State:
    projected = visible(s, p)
    projected.memory = {
        k: s.memory[k] for k in ("doors", "cover", "last_short") if k in s.memory
    }
    return projected


def access(
    r: Rules, s: State, d: Design, p: str, b: Board, tactics: dict[str, str]
) -> tuple[int, Visit | None]:
    if free(s, d, p) < 1:
        return 0, None
    value, best = 0, None
    for k, (q, t) in s.installed.items():
        if r.cards[k].category != "Amenity" or t in s.memory.get("doors", {}):
            continue
        if q != p and (r.rooms[t].beds or "solo" in (tactics.get(p), tactics.get(q))):
            continue
        gross = utility(r, s, p, k, d.uplift * int(t in b.full))
        bid = 0
        if q != p:
            benefit = reward(r, s, p, k, 0)
            side = benefit.host_cash + 3 * benefit.host_draws
            distrust = s.memory.get("last_short", {}).get(p, False)
            if distrust and tactics.get(q) == "grudge":
                continue
            ask = (
                1
                + int(b.points[p] > b.points[q])
                + int(distrust)
                + int(s.actions[q] > 0)
            )
            floor = max(0, ask - side - int(tactics.get(q) == "host"))
            bid = min(floor, s.players[p].cash, gross - 1)
            if bid < floor:
                continue
        if gross - bid > value:
            value = gross - bid
            best = Visit(k, q, bid, True)
    return value, best


def release(
    r: Rules,
    s: State,
    d: Design,
    p: str,
    a: Action,
    b: Board,
    after: Board,
    tactics: dict[str, str],
) -> tuple[Clearance, ...] | None:
    """Each owner has a veto. They appraise only the announced change and public cash."""
    quotes = []
    wallet = s.players[p].cash - price(r, s, a)
    for q in a.approvals:
        if "solo" in (tactics.get(p), tactics.get(q)):
            return None
        loss = max(0, b.points[q] - after.points[q])
        threat = after.points[p] >= d.target or (
            s.month == 12 and after.points[p] >= max(b.points.values())
        )
        broke = s.memory.get("last_short", {}).get(p, False)
        if threat or (broke and tactics.get(q) == "grudge"):
            return None
        comfortable = s.players[q].cash >= (after.rent + 3) // 4
        if (
            loss
            and comfortable
            and (r.scenario.get("defend_position", True) or tactics.get(q) == "grudge")
        ):
            return None
        lost = [k for k in a.returns if s.installed[k][0] == q]
        cost = sum(r.cards[k].price for k in lost)
        useful = any(r.cards[k].category == "Amenity" for k in lost)
        ask = (
            max(1, cost)
            + loss
            + int(useful)
            + int(broke)
            + int(after.points[p] > b.points[q])
        )
        if loss and (b.points[q] >= d.target - 2 or s.month == 12):
            return None
        cover = 0
        if (
            not broke
            and s.round == 1
            and s.month < 12
            and wallet < ask + after.rent // 4
        ):
            cover = min(ask - 1, after.rent // 4)
        wallet -= ask - cover
        if wallet < 0:
            return None
        quotes.append(Clearance(q, ask - cover, cover))
    return tuple(quotes)


def continuation(
    r: Rules, t: State, d: Design, p: str, w: dict[str, float], b: Board
) -> float:
    """One more installation from the remaining hand. Never forecast a hidden draw."""
    if t.month == 12 and t.round == 2:
        return 0
    now = advantage(r, t, d, p, w, b)
    best = 0.0
    for a in options(r, t, d):
        if a.kind != "Play" or a.approvals or a.returns:
            continue
        u = clone(t)
        install(r, u, p, a)
        after = board(r, u, d)
        gain = advantage(r, u, d, p, w, after) - now
        if u.players[p].cash < after.rent // 4:
            gain -= 0.7
        best = max(best, gain)
    return best


def placement(
    r: Rules,
    s: State,
    d: Design,
    p: str,
    a: Action,
    b: Board,
    tactics: dict[str, str],
    w: dict[str, float],
    now: float,
) -> Choice | None:
    t = clone(s)
    install(r, t, p, a)
    after = board(r, t, d)
    terms = release(r, s, d, p, a, b, after, tactics)
    if terms is None:
        return None
    for x in terms:
        t.players[p].cash -= x.cash
        t.players[x.owner].cash += x.cash
    income, v = access(r, t, d, p, after, tactics)
    policy = tactics.get(p)
    covered = sum(x.cover for x in terms)
    net = t.players[p].cash + income - s.players[p].cash - covered
    gain = advantage(r, t, d, p, w, after) - now + 0.14 * w["cash"] * net + 0.12
    if s.round == 2 and s.players[p].cash + net < (after.rent + 3) // 4:
        gain -= (0.35 + 0.55 * s.strikes) * w["safety"]
    if (
        policy == "host"
        and r.cards[a.card].category == "Amenity"
        and not r.rooms[a.room].beds
    ):
        gain += 1.05
    if policy == "anchor" and not r.rooms[a.room].beds:
        foothold = (p, a.room) not in s.installed.values()
        gain += 1.4 if r.cards[a.card].slots == 1 and foothold else -0.3
    if policy == "planner":
        gain += 0.62 * continuation(r, t, d, p, w, after)
    if policy == "spoiler":
        gain += max(b.points.values()) - max(after.points[q] for q in s.order if q != p)
    if after.points[p] >= d.target and after.points[p] > max(
        after.points[q] for q in s.order if q != p
    ):
        gain += 3
    delta = after.points[p] - b.points[p]
    reason = f"{delta:+} live VP" if delta else "Build toward a full room"
    if after.full - b.full:
        reason += " · completes the room"
    if covered:
        reason += " · offer rent cover"
    return Choice(gain, a, terms, v, reason)


def choose(r: Rules, state: State, d: Design, tactics: dict[str, str]) -> Choice:
    p = state.active
    if not p:
        raise ValueError("No active player")
    s = view(state, p)
    w = r.scenario["planner"]["profiles"][p]["weights"].copy()
    if tactics.get(p) == "spoiler":
        w["competition"] *= 1.6
    b = board(r, s, d)
    now = advantage(r, s, d, p, w, b)
    reserve = (b.rent + 3) // 4 + sum(
        n for who, _, n in s.memory.get("cover", []) if who == p
    )
    wallet = s.players[p].cash
    score = 0.12 + min(1, max(0, reserve + 3 - wallet) / 8) * w["cash"]
    if wallet < reserve and s.round == 2:
        score += w["safety"] * (0.6 + 0.55 * s.strikes)
    best = Choice(
        score,
        Action("Work"),
        reason="Keep cash for rent" if wallet < reserve else "Fund the next deal",
    )
    stock = sum(bool(r.cards[i].rooms) for i in s.players[p].hand)
    candidate: Choice | None
    for a in options(r, s, d)[1:]:
        if a.kind in ("Home", "Draw"):
            amount, v = access(r, s, d, p, b, tactics)
            last = s.round == 2 and s.month == 12
            draw = (
                0
                if last or a.kind == "Home"
                else (0.48 + 0.34 * w["options"] + 0.2 * w["trade"])
                / (1 + 0.45 * stock)
            )
            candidate = Choice(
                draw + 0.14 * amount * w["cash"],
                a,
                visit=v,
                reason="Look for a fit" if not v else "Use an open room",
            )
        else:
            candidate = placement(r, s, d, p, a, b, tactics, w, now)
        if candidate and candidate.score > best.score:
            best = candidate
    return best


def turn(r: Rules, s: State, d: Design, tactics: dict[str, str]) -> tuple[State, Data]:
    c = choose(r, s, d, tactics)
    t, info = stage_home(r, s, d, c.move, c.terms, c.visit)
    info["reason"] = c.reason
    return t, info
