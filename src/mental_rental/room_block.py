"""A voluntary plan to occupy both seats before a rival can score there."""

from dataclasses import replace

from .bedroom_access import History, NAMES, Profile, best, terms
from .bedroom_cards import get_card, reward
from .bedroom_play import Choice, choices
from .bedrooms import COMMON, SEATS, TARGET, Home, open_rooms
from .model import Data


def _later(s: Home) -> list[str]:
    """Only people who still have a turn before the meeples return."""
    return [
        SEATS[(t + s.month - 1) % 4] for t in range(s.turn + 1, 4 * (s.turn // 4 + 1))
    ]


def _threat(s: Home, target: str) -> str:
    """A visible leader with a single scoring route on the current board."""
    score = s.points[target]
    if score < TARGET - 2 or score < max(s.points.values()):
        return ""
    paths = []
    for room in open_rooms(s, target):
        icons = {get_card(k, s.edition).supplies for k in s.rooms[room]}
        for key in s.rooms[target]:
            effect = get_card(key, s.edition)
            if effect.needs in icons and reward(effect, room in COMMON, s.edition)[0]:
                paths.append(room)
                break
    return paths[0] if len(paths) == 1 and paths[0] in COMMON else ""


def _willing(
    s: Home, options: list[Choice], room: str, target: str, h: History
) -> Choice | None:
    """A denied point is uncertain. Never sacrifice a scoring point or safe rent."""
    visits = [c for c in options if c.move["room"] == room]
    if not visits:
        return None
    visit, own = best(visits), best(options)
    # rank() uses 100 per point. Risk at most half that, less at two points out.
    risk = 100 // (1 + max(1, TARGET - s.points[target]))
    if visit.vp < own.vp or own.score - visit.score > risk:
        return None
    if s.turn >= 4:
        m = visit.move
        income = 0 if visit.visit is None else m["visits"][visit.visit]["cash"]
        reserve = (m["rent"] + 3) // 4 + terms(h.deals, s.active)
        if s.cash[s.active] - m["cost"] + income < reserve:
            return None
    return visit


def _project(s: Home, visit: Choice) -> Home:
    """Project announced play and public changes, including only the draw count."""
    m = visit.move
    p, room = s.active, m["room"]
    rooms = s.rooms.copy()
    if m["kind"] == "Play":
        dest = m["install"] if "install" in m else room
        rooms[dest] = [k for k in rooms[dest] if k not in m["returns"]] + [m["card"]]
    draws = int(m["kind"] == "Draw")
    if visit.visit is not None:
        draws += m["visits"][visit.visit]["draws"]
    return replace(
        s,
        seed=0,
        deck=["?"] * (len(s.deck) - draws),
        reserve=[],
        hands={},
        rooms=rooms,
        doors={**s.doors, room: [p]},
        points={**s.points, p: s.points[p] + visit.vp},
    )


def _agrees(
    s: Home,
    future: Home,
    style: Profile,
    h: History,
    room: str,
    target: str,
    changed: bool,
) -> bool:
    """The invited player's reply discloses no card or valuation."""
    future = replace(future, hands={future.active: s.hands[future.active]})
    options = choices(future, style.shared, commitment=terms(h.deals, future.active))
    if not changed and best(options).move["room"] == room:
        return False  # Two independent first choices need no agreement.
    return _willing(future, options, room, target, h) is not None


def propose_block(
    s: Home, style: Profile, h: History, options: list[Choice]
) -> tuple[Choice, Data] | None:
    """Invite another player to deny a public combo. Creates no reservation."""
    excluded = (style.skip_access, style.solo)
    if (
        not style.access
        or not s.active
        or s.active in excluded
        or s.capacity != 2
        or s.turn % 4 >= 2
    ):
        return None
    later = _later(s)
    for i, target in enumerate(later[1:], 1):
        room = _threat(s, target)
        if not room or s.doors.get(room):
            continue
        visit = _willing(s, options, room, target, h)
        if not visit:
            continue
        projected = _project(s, visit)
        if _threat(projected, target) != room:
            continue
        changed = best(options).move["room"] != room
        for j, partner in enumerate(later[:i], 1):
            if partner in excluded or h.distrust.get((s.active, partner)):
                continue
            future = replace(projected, turn=s.turn + j)
            if _agrees(s, future, style, h, room, target, changed):
                return visit, dict(
                    partner=partner,
                    room=room,
                    target=target,
                    leader=s.active,
                    turn=s.turn,
                    month=s.month,
                    reason=f"{target} has {s.points[target]} VP. Let's take both places "
                    f"in the {NAMES[room]} before they can use it.",
                )
    return None


def follow_block(
    s: Home, style: Profile, h: History, options: list[Choice], pact: Data
) -> Choice | None:
    """Reappraise the bargain after trading, third-party visits or changed scores."""
    if not style.access or not s.active or s.capacity != 2:
        return None
    if s.active != pact["partner"] or s.month != pact["month"]:
        return None
    if not 0 <= pact["turn"] < s.turn or pact["turn"] // 4 != s.turn // 4:
        return None
    if s.active in (style.skip_access, style.solo) or pact["leader"] in (
        style.skip_access,
        style.solo,
    ):
        return None
    room, target = pact["room"], pact["target"]
    if target not in _later(s) or s.doors.get(room) != [pact["leader"]]:
        return None
    if _threat(s, target) != room:
        return None
    return _willing(s, options, room, target, h)
