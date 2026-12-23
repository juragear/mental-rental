"""Barter a new public facility for an earlier player's next visit elsewhere."""

from dataclasses import replace

from .bedroom_access import NAMES, History, Profile, best, outside, terms
from .bedroom_cards import get_card
from .bedroom_play import Choice, choices
from .bedrooms import COMMON, TARGET, Home
from .model import Data


def _project(s: Home, play: Choice) -> Home:
    """Public consequences of an installation. Future draws stay unknown."""
    m = play.move
    p, room = s.active, m["room"]
    board = s.rooms.copy()
    board[room] = [k for k in board[room] if k not in m["returns"]] + [m["card"]]
    visit = m["visits"][play.visit] if play.visit is not None else {}
    available = s.cash[p] - m["cost"] + visit.get("cash", 0)
    return replace(
        s,
        rooms=board,
        seed=0,
        reserve=[],
        hands={},
        points={**s.points, p: s.points[p] + play.vp},
        cash={**s.cash, p: available},
        deck=["?"] * (len(s.deck) - visit.get("draws", 0)),
        doors={room: [p]},
    )


def _next_gain(s: Home, after: Home, play: Choice, shared: bool, pledge: int) -> int:
    """Value of a visit next month using only the installer's remaining cards."""
    m = play.move
    p = s.active
    due = max(0, (after.rent + 3) // 4 + pledge)
    if after.cash[p] < due or after.points[p] >= TARGET:
        return 0
    used = m["visits"][play.visit]["effect"] if play.visit is not None else ""
    held = [k for k in s.hands[p] if k not in (used, m["card"])]
    next_turn = replace(
        after,
        turn=3,
        month=s.month + 1,
        doors={},
        hands={p: held},
        cash={**after.cash, p: after.cash[p] - due},
    )
    options = choices(next_turn, shared)
    intended = best(options)
    if intended.move["room"] != m["room"] or intended.visit is None:
        return 0
    return intended.score - outside(options, m["room"]).score


def _accepts(s: Home, after: Home, item: str, style: Profile, h: History) -> bool:
    """Each invited player privately compares playing now with and without the offer."""
    q = s.active
    pledge = terms(h.deals, q)
    view = replace(after, turn=s.turn, hands={q: s.hands[q]})
    want = best(choices(view, style.shared, commitment=pledge))
    if want.visit is None or want.move["visits"][want.visit]["item"] != item:
        return False
    previous = best(choices(s, style.shared, commitment=pledge))
    return want.score > previous.score


def _invite(s: Home, after: Home, item: str, style: Profile, h: History) -> str:
    """Invite in turn order. A reply discloses interest, no private recipe or price."""
    for turn in range(5, 8):
        now = replace(s, turn=turn)
        q = now.active
        if q in (style.solo, style.skip_access) or h.distrust.get((s.active, q)):
            continue
        if s.points[q] >= TARGET - 2:
            continue
        if _accepts(now, after, item, style, h):
            return q
    return ""


def propose_install(
    s: Home, style: Profile, h: History, options: list[Choice]
) -> tuple[Choice, Data] | None:
    """Only the second circuit's starter acts after a later player next circuit."""
    if (
        not style.access
        or not s.active
        or s.active in (style.solo, style.skip_access)
        or s.turn != 4
        or s.month == 12
        or s.capacity != 2
        or max(s.points.values()) >= TARGET
    ):
        return None
    preferred = best(options)
    default = preferred.move
    # Don't count swapping the location or discarding another furnishing
    # when the same symbol would already be available to the partner.
    default_icon = (
        get_card(default["card"], s.edition).supplies
        if default.get("install", default["room"]) in COMMON
        and default["kind"] == "Play"
        else ""
    )
    pledge = terms(h.deals, s.active)
    for play in sorted(options, key=lambda c: -c.score):
        m = play.move
        room, item = m["room"], m["card"]
        loss = preferred.score - play.score
        if loss >= 100:
            break
        if (
            m["kind"] != "Play"
            or m.get("install", room) not in COMMON
            or get_card(item, s.edition).supplies == default_icon
        ):
            continue
        if any(
            get_card(k, s.edition).supplies == get_card(item, s.edition).supplies
            for k in s.rooms[room]
        ):
            continue
        after = _project(s, play)
        # A nonbinding promise has only partial value. Another visitor can intervene.
        if _next_gain(s, after, play, style.shared, pledge) <= 2 * loss:
            continue
        if partner := _invite(s, after, item, style, h):
            return play, dict(
                room=room,
                partner=partner,
                installer=s.active,
                item=item,
                due_month=s.month + 1,
                reason=f"I’ll install {get_card(item).name} for you now. "
                f"Leave me the {NAMES[room]} next circuit.",
            )
    return None


def follow_install(
    s: Home, style: Profile, h: History, options: list[Choice], pact: Data
) -> Choice | None:
    """The promise is social. Reconsider if a rival is about to win or the cost rises."""
    p, room = s.active, pact["room"]
    if (
        not style.access
        or s.capacity != 2
        or p != pact["partner"]
        or s.month != pact["due_month"]
        or s.turn >= 3
        or pact["item"] not in s.rooms[room]
        or p in (style.solo, style.skip_access)
        or pact["installer"] in (style.solo, style.skip_access)
    ):
        return None
    wanted = best(options)
    if wanted.move["room"] != room:
        return None
    other = outside(options, room)
    if style.bluff and p != style.honest:
        danger = s.points[pact["installer"]] >= TARGET - 2
        if (
            danger
            or h.distrust.get((p, pact["installer"]))
            or wanted.score - other.score >= 100
        ):
            return None
    return other
