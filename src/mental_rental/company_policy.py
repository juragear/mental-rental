"""An invitation is an offer to play a specific card, never a room reservation."""

from dataclasses import dataclass, replace

from .bedroom_access import History, Profile, best, outside, terms
from .bedroom_cards import COMPANY, FLEX_EDITIONS, get_card, social_effect
from .bedroom_play import Choice, choices
from .bedrooms import COMMON, SEATS, TARGET, Home, replacements, install_price
from .model import Data


@dataclass(frozen=True)
class Social:
    style: Profile
    skip: str = ""
    honour: str = ""
    independent: str = ""

    def eligible(self, p: str) -> bool:
        return self.style.access and p not in (
            self.style.solo,
            self.style.skip_access,
            self.skip,
        )

    def faithful(self, p: str) -> bool:
        return not self.style.bluff or p in (self.honour, self.style.honest)


def visit(c: Choice) -> Data:
    return c.move["visits"][c.visit] if c.visit is not None else {}


def code(c: Choice) -> str:
    return str(visit(c).get("effect", ""))[:3]


def value(bonus: Data) -> int:
    return 100 * int(bonus["vp"]) + 12 * int(bonus["cash"]) + 18 * int(bonus["draws"])


def interests(s: Home, options: list[Choice]) -> dict[str, int]:
    """The active player can signal openness to another room and a kind of payment."""
    first = best(options)
    willing = {}
    for room in COMMON:
        if s.doors.get(room) or room == first.move["room"]:
            continue
        here = best([c for c in options if c.move["room"] == room])
        loss = first.score - here.score
        if loss < 180:  # Even House party cannot justify a larger sacrifice.
            willing[room] = 2 if loss >= 90 else 1 if loss >= 43 else 0
    return willing


def _installable_effects(s: Home) -> list[str]:
    """The host can fit one bedroom recipe while visiting an existing source."""
    p = s.active
    return [
        k
        for k in s.hands[p]
        if k[:3] in COMPANY
        and "home" in get_card(k).places
        and any(
            install_price(s, p, k, group) <= s.cash[p]
            for group in replacements(s.rooms[p], k)
        )
    ]


def possible_room(s: Home, guest: str, willing: dict[str, int]) -> str:
    """Host's shortlist. Prefer an existing source and a visible fit for the guest."""
    host = s.active
    effects = [k for k in s.rooms[host] if k[:3] in COMPANY]
    effects.extend(k for k in s.hands[host] if k.startswith("O"))
    new = _installable_effects(s) if s.edition in FLEX_EDITIONS else []
    effects.extend(new)
    if not effects:
        return ""
    open_rooms = list(willing)
    visible = {get_card(k, s.edition).needs for k in s.rooms[guest]}
    supply = {
        r: {get_card(k, s.edition).supplies for k in s.rooms[r]} for r in open_rooms
    }
    can_add: dict[str, set[str]] = {r: set() for r in open_rooms}
    for k in s.hands[host]:
        card = get_card(k, s.edition)
        if card.price <= s.cash[host]:
            for r in card.places:
                if r in can_add:
                    can_add[r].add(card.supplies)
    highest, room = 0, ""
    for key in effects:
        c = get_card(key, s.edition)
        effect = social_effect(key, s.edition)
        if effect is None:
            continue
        vp, cash, draws = effect.bonus
        benefit = 100 * (vp + c.vp) + 12 * (cash + c.cash) + 18 * (draws + c.draws)
        for r in open_rooms:
            if effect.partner[0] < willing[r]:
                continue
            supplied = c.needs in supply[r]
            if not supplied and (key in new or c.needs not in can_add[r]):
                continue
            score = benefit + 24 * supplied + 12 * bool(visible & supply[r])
            if score > highest:
                highest, room = score, r
    return room


def project_offer(s: Home, guest: str, room: str, policy: Social, h: History) -> Data:
    """Host privately tests the move if the other player enters first."""
    host = s.active
    forecast = replace(s, doors={**s.doors, room: [guest]})
    options = choices(forecast, policy.style.shared, commitment=terms(h.deals, host))
    fallback = outside(options, room)
    possible = [
        c
        for c in options
        if c.move["room"] == room
        and visit(c).get("partner")
        and value(visit(c)["partner"])
    ]
    if not possible or best(possible).score <= fallback.score:
        return {}
    # A tempting promise can sell an invitation that the host may later regret.
    offer = max(possible, key=lambda c: c.score + value(visit(c)["partner"]) // 2)
    if offer.score <= fallback.score:
        offer = best(possible)
    v = visit(offer)
    return dict(
        host=host,
        guest=guest,
        due=s.turn,
        room=room,
        promised=code(offer),
        bonus=v["partner"].copy(),
        host_vp=v["vp"],
    )


def pending(invites: list[Data], s: Home, p: str) -> Data | None:
    for d in reversed(invites):
        if d["month"] != s.month or d["turn"] // 4 != s.turn // 4:
            break
        if d["host"] == p and d["status"] == "pending":
            return d
    return None


def request(
    s: Home, policy: Social, h: History, willing: dict[str, int], invites: list[Data]
) -> Data:
    """Approach in turn order. The first willing host names a room and a payoff."""
    if not willing or not policy.eligible(s.active):
        return {}
    for t in range(s.turn + 1, (s.turn // 4 + 1) * 4):
        p = SEATS[(t + s.month - 1) % 4]
        if not policy.eligible(p) or pending(invites, s, p):
            continue
        future = replace(
            s,
            turn=t,
            hands={p: s.hands[p]},
            seed=0,
            reserve=[],
            deck=["?"] * len(s.deck),
        )
        room = possible_room(future, s.active, willing)
        if room and (offer := project_offer(future, s.active, room, policy, h)):
            if offer["bonus"]["vp"] >= willing[room]:
                return offer
    return {}


def respond(s: Home, options: list[Choice], h: History, d: Data) -> Choice | None:
    """Guest sees only the spoken terms and public scores, plus their own options."""
    room, host, p = d["room"], d["host"], s.active
    here = [c for c in options if c.move["room"] == room]
    choice, original = best(here), best(options)
    loss = original.score - choice.score
    bonus = d["bonus"]
    # Later visitors can be blocked. Past defections reduce trust between these two.
    gap = d["due"] - s.turn - 1
    trust = max(0, 90 - 15 * gap - 35 * h.distrust.get((p, host), 0))
    risk = s.points[host] + d["host_vp"]
    if risk >= TARGET and risk >= s.points[p] + choice.vp + bonus["vp"]:
        return None
    if risk > s.points[p] + choice.vp:
        loss += 12 * d["host_vp"]
    gain = value(bonus) * trust // 100
    return choice if gain > loss else None


def invite(
    s: Home, options: list[Choice], policy: Social, h: History, invites: list[Data]
) -> Choice | None:
    if s.turn % 4 == 3 or not policy.eligible(s.active):
        return None
    first = best(options)
    d = request(s, policy, h, interests(s, options), invites)
    if not d:
        return None
    c = respond(s, options, h, d)
    d.update(
        month=s.month,
        turn=s.turn,
        accepted=c is not None,
        original_room=first.move["room"],
        actual="",
        status="pending" if c else "declined",
    )
    invites.append(d)
    return c


def honour(
    s: Home,
    options: list[Choice],
    policy: Social,
    h: History,
    d: Data,
    insist: bool = False,
) -> Choice | None:
    """Distinguish a deliberate change of plan from an impossible promise."""
    if d["due"] != s.turn or d["host"] != s.active:
        raise ValueError("Invitation settled on the wrong turn")
    room, guest = d["room"], d["guest"]
    if len(s.doors.get(room, [])) >= s.capacity:
        d["status"] = "blocked"
        return None
    legal = [
        c
        for c in options
        if c.move["room"] == room
        and code(c) == d["promised"]
        and visit(c).get("partner", {}).get("player") == guest
    ]
    if not legal:
        d["status"] = "unavailable"
        return None
    promised, selfish = best(legal), best(options)
    # Treat future credibility as an asset. Its value dwindles towards the last inspection.
    months = min(12 - s.month, max(0, TARGET - max(s.points.values())))
    reputation = 5 * min(6, months) + 4 * int(s.turn < 4)
    if selfish.score - promised.score > reputation and not (
        policy.faithful(s.active) or insist
    ):
        d["status"] = "betrayed"
        h.distrust[guest, s.active] = h.distrust.get((guest, s.active), 0) + 1
        return selfish
    d["status"] = "kept"
    return promised
