"""Behind Closed Doors, isolated four-player experiment."""

from collections import Counter
from copy import deepcopy
from dataclasses import dataclass, field
from random import Random

from .bedroom_deck import Rules, alternative

VERSION = "bedroom-1"
NAMES = ("Mina", "Jules", "Frankie", "Kit")
ROOMS = ("Lounge", "Kitchen", "Garden", "Garage")
PLANS = (
    (("Movie Night", "DVD popcorn projector"), ("Karaoke", "mic speakers projector")),
    (
        ("Pizza Night", "pizza drinks speakers"),
        ("Midnight Snacks", "popcorn drinks DVD"),
    ),
    (
        ("Garden Party", "lights speakers drinks"),
        ("Outdoor Cinema", "lights DVD projector"),
    ),
    (("Band Practice", "mic speakers guitar"), ("Garage Gig", "guitar lights pizza")),
)
ITEMS = sorted({s for pair in PLANS for _, recipe in pair for s in recipe.split()})


ORIGINAL = Rules(VERSION, PLANS, 8)


@dataclass
class Game:
    deck: list[str]
    hands: list[list[str]]
    plans: list[int]
    marker: int
    cash: list[int] = field(default_factory=lambda: [14] * 4)
    vp: list[int] = field(default_factory=lambda: [0] * 4)
    boards: list[dict[str, int]] = field(default_factory=lambda: [{} for _ in ROOMS])
    strikes: int = 0
    week: int = 0
    promises: dict[tuple[int, str], int] = field(default_factory=dict)
    trust: list[list[int]] = field(default_factory=lambda: [[0] * 4 for _ in NAMES])
    log: list[dict] = field(default_factory=list)
    rules: Rules = ORIGINAL


def setup(seed: int, rules: Rules = ORIGINAL) -> Game:
    rng = Random(seed)
    deck = rules.items() * rules.copies
    rng.shuffle(deck)
    return Game(
        deck,
        [[deck.pop() for _ in range(rules.hand)] for _ in NAMES],
        [rng.randrange(len(room)) for room in rules.rooms],
        seed % 4,
        rules=rules,
    )


def event(g: Game, p: int, k: str, msg: str, **facts: object) -> None:
    g.log.append(dict(week=g.week, seat=p, kind=k, text=msg, **facts))


def plan(g: Game, r: int) -> tuple[str, str]:
    return g.rules.rooms[r][g.plans[r]]


def check(ok: bool) -> None:
    if not ok:
        raise ValueError("Illegal bedroom action")


def stage(g: Game) -> Game:
    return deepcopy(g, {id(g.log): g.log.copy(), id(g.rules): g.rules})


def order(m: int) -> list[int]:
    return [(m + i) % 4 for i in range(4)]


def rent(g: Game, pay: list[int], pledge: list[int]) -> Game:
    check(
        len(pay) == len(pledge) == 4
        and all(type(v) is int and 0 <= v <= g.cash[i] for i, v in enumerate(pay))
    )
    t = stage(g)
    t.marker = max(order(g.marker + 1), key=pay.__getitem__)
    t.strikes += int(sum(pay) < 32)
    for i, v in enumerate(pay):
        t.cash[i] -= v
        for q in range(4):
            if v < pledge[i]:
                t.trust[q][i] -= 1
    event(
        t,
        -1,
        "rent",
        f"Paid {pay} = ${sum(pay)}. Strikes {t.strikes}.",
        paid=pay,
        pledge=pledge,
        available=sum(g.cash),
    )
    if t.strikes > g.strikes and t.rules.rent_loss:
        lost = [int(v < 8 and g.vp[i] > 0) for i, v in enumerate(pay)]
        t.vp = [v - loss for v, loss in zip(g.vp, lost)]
        event(t, -1, "penalty", f"Short on rent. Points lost {lost}.", lost=lost)
    return t


def transfer(g: Game, p: int, q: int, item: str, price: int) -> Game:
    check(
        p in range(4)
        and q in range(4)
        and p != q
        and item in g.hands[q]
        and type(price) is int
        and 0 <= price <= g.cash[p]
    )
    t = stage(g)
    t.hands[q].remove(item)
    t.hands[p].append(item)
    t.cash[q] += price
    t.cash[p] -= price
    event(
        t,
        p,
        "sale",
        f"Paid {NAMES[q]} ${price} for {item}.",
        price=price,
        seller=q,
        item=item,
    )
    return t


def place(g: Game, p: int, r: int, item: str, src: int = -1) -> Game:
    check(
        p in range(4)
        and r in range(4)
        and item in plan(g, r)[1].split()
        and item not in g.boards[r]
    )
    t = stage(g)
    if src == -1:
        check(item in g.hands[p])
        t.hands[p].remove(item)
    else:
        check(src in range(4) and g.boards[src].get(item) == p)
        del t.boards[src][item]
        t.promises.pop((src, item), None)
    t.boards[r][item] = p
    event(
        t,
        p,
        "move" if src >= 0 else "place",
        f"{item} → {plan(g, r)[0]}",
        room=r,
        item=item,
        source=src,
    )
    return t


def steal(g: Game, r: int, victim: int, money: list[int]) -> Game:
    check(g.rules.twists and type(r) is int and r in range(4) and len(g.boards[r]) == 3)
    p = list(g.boards[r].values())[-1]
    check(
        type(victim) is int and victim in range(4) and victim != p and g.vp[victim] > 0
    )
    title, value, cash = alternative(g.rules, plan(g, r)[0])
    check(value < 0)
    amount = -value
    check(len(money) == 4 and sum(money) == cash)
    check(
        all(
            type(v) is int and v >= 0 and (not v or q in g.boards[r].values())
            for q, v in enumerate(money)
        )
    )
    delta = [0] * 4
    delta[p] = min(amount, g.vp[victim])
    delta[victim] = -delta[p]
    t = stage(g)
    for i in range(4):
        t.vp[i] += delta[i]
        t.cash[i] += money[i]
    t.trust[victim][p] -= 2
    return _close(t, r, p, delta, money, victim, title)


def settle(
    g: Game, r: int, points: list[int], money: list[int], *, alternate: bool = False
) -> Game:
    check(r in range(4) and len(g.boards[r]) == 3)
    label, vp, cash = alternative(g.rules, plan(g, r)[0]) if alternate else ("", 5, 8)
    check(vp > 0)
    board = g.boards[r]
    p = list(board.values())[-1]
    t = stage(g)
    for values, total, target in [(points, vp, t.vp), (money, cash, t.cash)]:
        check(len(values) == 4 and sum(values) == total)
        for q, v in enumerate(values):
            check(type(v) is int and v >= 0 and (not v or q in board.values()))
            target[q] += v
    return _close(t, r, p, points, money, title=label)


def _close(
    t: Game,
    r: int,
    p: int,
    points: list[int],
    money: list[int],
    victim: int | None = None,
    title: str = "",
) -> Game:
    board = t.boards[r]
    name = plan(t, r)[0]
    msg = f"{title or name}! Points {points}, cash {money}."
    if victim is not None:
        msg = f"{name} / {title}! I took {points[p]} points from {NAMES[victim]}. Cash {money}."
    owed = Counter(board[s] for s in board if t.promises.get((r, s)) == p)
    broken = [q for q in owed if points[q] < owed[q]]
    for q in broken:
        t.trust[q][p] -= 3
    for s in board:
        t.promises.pop((r, s), None)
        t.deck.insert(0, s)
    t.boards[r] = {}
    t.plans[r] = (t.plans[r] + 1) % len(t.rules.rooms[r])
    event(
        t,
        p,
        "finish",
        msg,
        **({"victim": victim} if victim is not None else {}),
        **({"twist": title} if title else {}),
        owed=dict(owed),
        broken=broken,
        points=points,
        money=money,
        owners=list(board.values()),
        **(
            {"activity": name, "items": list(board), "room": r}
            if t.rules != ORIGINAL
            else {}
        ),
    )
    return t


@dataclass(frozen=True)
class Agent:
    p: int
    bluff: float
    cheat: float
    price: int
    caution: int

    def bid(self, cash: int, strikes: int, week: int, rng: Random) -> tuple[int, int]:
        want = min(cash, 8 + rng.choice([0, 0, 0, 1, 2]))
        actual = want
        if strikes < 2 and rng.random() < self.cheat / 3:
            actual = max(0, want - 3)
        if strikes == 2:
            actual = min(cash, 9)
        return want, actual

    def quote(self, owns: bool, completes: bool, trust: int, rng: Random) -> int:
        if not owns:
            return -1
        if rng.random() < self.bluff:
            return -1
        return self.price + int(completes) * 2 + min(3, max(0, -trust))

    def split(
        self,
        owners: list[int],
        scores: list[int],
        trust: list[int],
        rng: Random,
        target: int = 20,
    ) -> tuple[list[int], list[int]]:
        vp = [0] * 4
        cash = [0] * 4
        vp[self.p] = 5
        cash[self.p] = 8
        for q in owners[:-1]:
            if q == self.p:
                continue
            if (
                scores[self.p] + vp[self.p] == target
                or scores[q] >= target - 2
                or trust[q] < -1
                or rng.random() < self.cheat
            ):
                continue
            vp[q] += 1
            vp[self.p] -= 1
            cash[q] += 2
            cash[self.p] -= 2
        return vp, cash


def seats(seed: int) -> list[Agent]:
    profiles = [
        (0.08, 0.05, 2, 3),
        (0.32, 0.5, 4, 1),
        (0.55, 0.65, 3, 0),
        (0.15, 0.2, 3, 2),
    ]
    return [Agent(p, *profiles[p]) for p in range(4)]


def bills(g: Game, agents: list[Agent], rng: Random) -> Game:
    g = stage(g)
    g.week += 1
    bids = []
    for a in agents:
        p = a.p
        g.cash[p] += 6
        pledge, pay = a.bid(g.cash[p], g.strikes, g.week, rng)
        bids.append((pledge, pay))
        line = rng.choice(["I'm in for", "Put me down for", "I can cover", "I'll do"])
        event(g, p, "pledge", f"{line} ${pledge}.")
    g = rent(g, [b[1] for b in bids], [b[0] for b in bids])
    for q, (v, w) in enumerate(bids):
        if w < v:
            event(
                g,
                (q + 1) % 4,
                "reaction",
                f"{NAMES[q]}, you said {v}. Where's the other {v - w}?",
                target=q,
            )
    return g


def shop(g: Game, r: int, s: str, a: Agent, agents: list[Agent], rng: Random) -> Game:
    p = a.p
    last = len(g.boards[r]) == 2
    event(g, p, "ask", f"Who's got {s} for {plan(g, r)[0]}? I'm buying.")
    quotes = []
    for q in order(p)[1:]:
        owns = s in g.hands[q]
        price = agents[q].quote(owns, last, g.trust[q][p], rng)
        if price < 0:
            msg = rng.choice(["Nope. No", "Sorry, no", "Fresh out of"]) + f" {s} here."
            event(g, q, "denial", msg, item=s, held=owns, buyer=p)
        else:
            event(g, q, "offer", f"I've got {s}. ${price} and it's yours.")
            quotes.append((price, q))
    if not quotes:
        return g
    price, q = min(quotes)
    limit = min(g.cash[p], (7 if last else 3) + int(g.vp[p] >= g.rules.target - 5))
    if price > limit:
        event(g, p, "counter", f"{NAMES[q]}, best I can do is ${limit}.")
        if limit < price - 1 or g.trust[q][p] < 0:
            event(g, q, "refusal", "Then I'm keeping it.")
            return g
        event(g, q, "accept", "Fine. Deal.")
        price = limit
    return transfer(g, p, q, s, price)


def choose(g: Game, a: Agent, rng: Random) -> list[tuple[float, int, str, int]]:
    p = a.p
    choices = []
    for r, b in enumerate(g.boards):
        missing = set(plan(g, r)[1].split()) - b.keys()
        ready = missing.intersection(g.hands[p])
        for s in plan(g, r)[1].split():
            if s in b:
                continue
            src = next((i for i, v in enumerate(g.boards) if v.get(s) == p), -1)
            if s in g.hands[p]:
                src = -1
            elif src == -1:
                src = -2
            base = [3, 5, 15][len(b)]
            if g.rules.placements > 1:
                if len(missing) <= g.rules.placements and missing == ready:
                    base = 21 + len(ready)
                elif len(missing) <= g.rules.placements and len(missing - ready) == 1:
                    base = 13
                else:
                    base = len(ready) * 2
            if src == -2:
                base -= 4
            if src >= 0:
                base -= 2
            if len(b) == 1 and p not in b.values():
                base -= a.caution
            if len(b) == 2:
                base += sum(g.vp[q] >= g.rules.target - 5 for q in b.values())
            choices.append((base + rng.random() * 3, r, s, src))
    return sorted(choices, reverse=True)


def target_for(g: Game, r: int, a: Agent, keep: int) -> int | None:
    if not g.rules.twists:
        return None
    _, value, cash = alternative(g.rules, plan(g, r)[0])
    if value > 0:
        return None
    take = -value
    p = a.p
    rivals = [q for q in order(p)[1:] if g.vp[q] > 0]
    if not rivals:
        return None

    def threat(q: int) -> float:
        return g.vp[q] - min(0, g.trust[p][q]) * a.cheat

    q = max(rivals, key=threat)
    gain = min(take, g.vp[q])
    if g.vp[p] + keep >= g.rules.target and g.vp[p] + gain < g.rules.target:
        return None
    pressure = max(0, min(1, (g.vp[q] - g.vp[p] + 4) / 8))
    utility = (
        gain * (1 + pressure * 0.7)
        + a.cheat
        + (cash - 8) * (0.35 if g.cash[p] < 8 else 0.2)
    )
    return q if utility > keep else None


def finish(g: Game, r: int, a: Agent, rng: Random) -> Game:
    owners = list(g.boards[r].values())
    points, money = a.split(owners, g.vp, g.trust[a.p], rng, g.rules.target)
    victim = target_for(g, r, a, points[a.p])
    if victim is None:
        alt = False
        if g.rules.twists:
            _, vp, cash = alternative(g.rules, plan(g, r)[0])
            alt = vp > 0 and (
                (
                    cash == 0
                    and (
                        g.cash[a.p] >= 12
                        or g.vp[a.p] + points[a.p] == g.rules.target - 1
                    )
                )
                or (
                    cash == 12
                    and g.cash[a.p] < 9
                    and g.vp[a.p] + points[a.p] < g.rules.target
                )
            )
            if alt:
                points[a.p] += vp - 5
                money = [0] * 4 if not cash else money
                if cash:
                    money[a.p] += cash - 8
        t = settle(g, r, points, money, alternate=alt)
    else:
        money = [0] * 4
        money[a.p] = alternative(g.rules, plan(g, r)[0])[2]
        t = steal(g, r, victim, money)
        points = t.log[-1]["points"]
    broken = t.log[-1]["broken"]
    if victim is not None:
        line = (
            "I brought half the gear and you picked ME?"
            if victim in owners
            else "I wasn’t even in that room!"
        )
        event(t, victim, "reaction", line)
    for q in sorted(set(owners) - {a.p, victim}):
        if q in broken or points[q] == 0:
            line = rng.choice(
                [
                    "Seriously? I put my stuff in for that?",
                    "Great. Next time bring your own gear.",
                    "You can forget borrowing anything next week.",
                ]
            )
        else:
            line = f"I'll take {points[q]} points and ${money[q]}. Cheers."
        event(t, q, "reaction", line)
    return t


def negotiate(g: Game, r: int, p: int, rng: Random) -> Game:
    for item, q in list(g.boards[r].items()):
        if q == p:
            continue
        event(
            g,
            p,
            "promise",
            rng.choice(
                [
                    f"{NAMES[q]}, one point for your {item}. Deal?",
                    f"I'll save you a point if you leave the {item} there, {NAMES[q]}.",
                    f"One point for the {item}. Trust me on this.",
                ]
            ),
            target=q,
        )
        risk = g.vp[p] >= g.rules.target - 5 and g.vp[q] < g.rules.target - 1
        distrust = g.trust[q][p] < 0
        if (risk or distrust) and rng.random() < (0.68 if risk else 0.42):
            event(
                g,
                q,
                "pull",
                f"You're on {g.vp[p]}. I'm taking back my {item}."
                if risk
                else f"After your last promise? Give me my {item} back.",
                target=p,
                item=item,
                room=r,
            )
            g.hands[q].append(item)
            del g.boards[r][item]
            g.promises.clear()
            break
        event(
            g,
            q,
            "agree",
            rng.choice(
                [
                    "Alright. You owe me.",
                    "I'll risk it.",
                    "Okay, but don't make me regret it.",
                    "You remember who's paying rent here, yeah?",
                ]
            ),
        )
        g.promises[r, item] = p
    return g


def draw_count(g: Game, p: int) -> int:
    check(p in range(4))
    due = 1 if g.rules.placements == 1 else max(0, g.rules.hand - len(g.hands[p]))
    return min(due, len(g.deck))


def turn(g: Game, a: Agent, agents: list[Agent], rng: Random) -> Game:
    p = a.p
    g = stage(g)
    if g.rules != ORIGINAL:
        event(g, p, "turn", f"{NAMES[p]} to play.")
    draw = draw_count(g, p)
    for _ in range(draw):
        g.hands[p].append(g.deck.pop())
        event(g, p, "draw", "Drew behind the screen.", item=g.hands[p][-1])
    room = -1
    tried = False
    for _ in range(g.rules.placements):
        choices = choose(g, a, rng)
        selected = select_item(g, a, agents, rng, choices, room, tried)
        g, r, s, src, tried = selected
        if r == -1:
            break
        room = r
        if len(g.boards[r]) == 2:
            g = negotiate(g, r, p, rng)
            if len(g.boards[r]) < 2:
                event(g, p, "blocked", "Fine. Let's see who else wants it.")
                return g
        if src >= 0:
            event(
                g,
                p,
                "withdraw",
                f"I'm taking my {s} out of {plan(g, src)[0]}. I need it elsewhere.",
            )
        g = place(g, p, r, s, src)
        if len(g.boards[r]) == 3:
            return finish(g, r, a, rng)
    if room >= 0:
        missing = [x for x in plan(g, room)[1].split() if x not in g.boards[room]]
        event(g, p, "invite", f"Anyone bringing {' or '.join(missing)}? I want a cut.")
    else:
        event(g, p, "pass", "Nothing useful. I'm out this turn.")
    return g


def select_item(
    g: Game,
    a: Agent,
    agents: list[Agent],
    rng: Random,
    choices: list[tuple[float, int, str, int]],
    room: int,
    tried: bool,
) -> tuple[Game, int, str, int, bool]:
    p = a.p
    for _, r, s, src in choices:
        if room >= 0 and room != r:
            continue
        if src == -2:
            if tried or (g.rules.placements > 1 and len(g.boards[r]) != 2):
                continue
            tried = True
            g = shop(g, r, s, a, agents, rng)
            if s not in g.hands[p]:
                continue
            src = -1
        return g, r, s, src, tried
    return g, -1, "", -1, tried


def play(seed: int, rules: Rules = ORIGINAL) -> Game:
    g = setup(seed, rules)
    agents = seats(seed)
    rng = Random(seed + 200)
    for _ in range(rules.weeks):
        g = bills(g, agents, rng)
        if g.strikes == 3:
            break
        for _ in range(rules.laps):
            for p in order(g.marker):
                g = turn(g, agents[p], agents, rng)
        if max(g.vp) >= g.rules.target:
            break
    return g


def winner(g: Game) -> int:
    if g.strikes >= 3:
        return -1
    check(g.week == g.rules.weeks or max(g.vp) >= g.rules.target)
    return max(order(g.marker + 1), key=lambda p: (g.vp[p], g.cash[p]))
