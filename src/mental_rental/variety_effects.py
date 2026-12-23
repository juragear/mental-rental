"""Resolve a single already-matched Variety 1 recipe on its staged state."""

from collections.abc import Callable
from typing import TYPE_CHECKING

from .model import Data
from .variety_cards import card, symbols
from .variety_events import EVENTS, choose, sale, split, swap, yes
from .variety_flow import Effect
from .variety_print import (
    ADAPTIVE_EDITIONS,
    ICON_EDITIONS,
    SOCIAL7_EDITIONS,
    SINGLE_POWER_EDITIONS,
    SUPPORT,
)

if TYPE_CHECKING:
    from .bedrooms import Home


def _slots(x: Effect, room: str) -> int:
    return sum(card(k).slots for k in x.s.rooms[room])


def _main(x: Effect, room: str) -> set[str]:
    return {card(k).supplies for k in x.s.rooms[room]}


def _second(x: Effect, symbol: str) -> bool:
    full = _slots(x, x.room) == 3
    return any(
        k not in (x.item, x.key) and symbol in symbols(k, bool(x.q), full)
        for k in x.s.rooms[x.room]
    )


def _first(x: Effect) -> bool:
    return not x.q and x.room != x.p


def _gift(x: Effect, k: str, recipient: str) -> None:
    x.move(k, x.p, recipient)
    x.note(f"{x.p} gave {recipient} {card(k).name}.")


def _discard(x: Effect, p: str, k: str) -> None:
    x.move(k, p, "discard")
    x.note(f"{p} discarded {card(k).name}.")


def _monstera(x: Effect) -> None:
    k = ""
    if x.q:
        fresh = [a for a in x.hand(x.p) if card(a).supplies == "Fresh"]
        k = choose(x, x.p, f"Give {x.q} a Fresh furnishing to add 1 VP?", fresh)
        if k:
            _gift(x, k, x.q)
    x.gain(x.p, cash=3, vp=int(bool(k)))


def _propagation(x: Effect) -> None:
    for k in x.draw(x.p):
        if card(k).supplies in _main(x, x.p):
            x.reveal(k)
            x.note(f"{card(k).name} matched {x.p}’s bedroom.")
            x.gain(x.p, vp=1)


def _draw_two(x: Effect, sell: bool) -> None:
    drawn = x.draw(x.p, 2)
    if len(drawn) < 2:
        return
    keep = x.ask(x.p, "Keep which furnishing?", drawn)
    other = next(k for k in drawn if k != keep)
    if (
        sell
        and x.q
        and x.s.cash[x.q]
        and yes(x, x.q, f"Buy {card(other).name} from {x.p} for $1?")
    ):
        x.move(other, x.p, x.q)
        x.pay(x.q, x.p, 1)
        x.note(f"{x.q} bought {card(other).name} from {x.p} for $1.")
    else:
        _discard(x, x.p, other)


def _reading(x: Effect) -> None:
    if x.s.edition in SOCIAL7_EDITIONS:
        x.gain(x.p, vp=1)
    _draw_two(x, True)


def _study(x: Effect) -> None:
    x.gain(x.p, cash=2, vp=int(_first(x)))


def _print(x: Effect) -> None:
    x.gain(x.p, vp=1)
    if x.q and "Fun" in _main(x, x.q) and x.s.cash[x.q] >= 2:
        if yes(x, x.q, f"Pay {x.p} $2 to score 1 VP?"):
            x.pay(x.q, x.p, 2)
            x.gain(x.q, vp=1)
            x.note(f"{x.q} paid {x.p} $2 for the print.")


def _portrait(x: Effect) -> None:
    if (
        x.q
        and x.s.cash[x.p] >= 2
        and yes(x, x.p, f"Pay {x.q} $2 for 2 VP instead of taking $4?")
    ):
        x.pay(x.p, x.q, 2)
        x.gain(x.p, vp=2)
        x.note(f"{x.p} paid {x.q} $2 to pose.")
    else:
        x.gain(x.p, cash=4)


def _rug(x: Effect) -> None:
    x.gain(x.p, cash=_slots(x, x.p), vp=int(bool(x.q)))


def _dance(x: Effect) -> None:
    x.gain(x.p, vp=1)
    if x.q and _slots(x, x.p) == _slots(x, x.q):
        x.draw(x.p)
        x.draw(x.q)


def _dresser(x: Effect) -> None:
    x.gain(x.p, vp=1)
    if x.s.discard and card(x.s.discard[-1]).slots:
        top = x.s.discard[-1]
        k = choose(
            x,
            x.p,
            f"Trade a furnishing for the discarded {card(top).name}?",
            x.hand(x.p),
        )
        if k:
            x.move(top, "discard", x.p)
            x.move(k, x.p, "discard")
            x.note(f"{x.p} recovered {card(top).name} for {card(k).name}.")


def _pc(x: Effect) -> None:
    if x.s.cash[x.p] and yes(
        x, x.p, "Pay $1 for 1 VP and a draw instead of taking $5?"
    ):
        x.pay(x.p, "bank", 1)
        x.gain(x.p, vp=1, draws=1)
    else:
        x.gain(x.p, cash=5)


def _books(x: Effect) -> None:
    x.draw(x.p)
    points = 2 if x.s.edition in SOCIAL7_EDITIONS else 1
    if swap(x, points):
        x.gain(x.p, vp=points)
        x.gain(x.q, vp=points)


def _desk(x: Effect) -> None:
    x.gain(x.p, vp=1, cash=3 if _second(x, "Coffee") else 0)


def _safe(x: Effect) -> None:
    if x.s.cash[x.p] >= 4 and yes(x, x.p, "Pay $4 for 2 VP instead of taking $4?"):
        x.pay(x.p, "bank", 4)
        x.gain(x.p, vp=2)
    else:
        x.gain(x.p, cash=4)


def _herbs(x: Effect) -> None:
    x.gain(x.p, vp=1)
    if x.q:
        split(x, 3)


def _brunch(x: Effect) -> None:
    x.gain(x.p, cash=2)
    if x.q and x.s.cash[x.q] and yes(x, x.q, f"Pay {x.p} $1 for 1 VP each?"):
        x.pay(x.q, x.p, 1)
        x.gain(x.p, vp=1)
        x.gain(x.q, vp=1)
        x.note(f"{x.q} paid {x.p} $1 for brunch.")


def _tile(x: Effect) -> None:
    x.gain(x.p, vp=1, draws=int(card(x.item).slots == 2))


def _spices(x: Effect) -> None:
    x.gain(x.p, cash=2 * len(_main(x, x.room)))


def _table(x: Effect) -> None:
    x.gain(x.p, vp=1)
    goods = [k for k in x.hand(x.p) if card(k).slots == 2]
    if sale(x, goods, bonus=2):
        x.gain(x.p, cash=2)
        x.gain(x.q, cash=2)


def _coffee(x: Effect) -> None:
    if not x.q:
        x.gain(x.p, cash=4)
        return
    pick = x.ask(x.q, f"Pick $4 or 1 VP. {x.p} receives the other.", ["cash", "point"])
    money, point = (x.q, x.p) if pick == "cash" else (x.p, x.q)
    x.gain(money, cash=4)
    x.gain(point, vp=1)
    x.note(f"{x.q} picked " + ("$4." if pick == "cash" else "1 VP."))


def _recipe(x: Effect) -> None:
    x.gain(x.p, vp=1)
    free = 3 - _slots(x, x.room)
    place = "home" if x.room == x.p else x.room
    fit = [k for k in x.hand(x.p) if place in card(k).places and card(k).slots <= free]
    if x.s.deck and (
        k := choose(x, x.p, "Reveal a furnishing that fits here for a draw?", fit)
    ):
        x.reveal(k)
        x.note(f"{x.p} showed {card(k).name}.")
        x.draw(x.p)


def _poster(x: Effect) -> None:
    goods = [k for k in x.hand(x.p) if card(k).supplies == "Fun"]
    k = choose(x, x.p, "Discard a Fun furnishing to add 1 VP?", goods)
    if k:
        _discard(x, x.p, k)
    x.gain(x.p, cash=2, vp=int(bool(k)))


def _tickets(x: Effect) -> None:
    goods = [k for k in x.hand(x.p) if card(k).supplies == "Fun"]
    if sale(x, goods):
        x.gain(x.p, vp=1)
    else:
        x.gain(x.p, cash=3)


def _floor(x: Effect) -> None:
    x.gain(x.p, vp=1)
    if x.q:
        for p in (x.p, x.q):
            if x.s.deck and (
                k := choose(x, p, "Discard a furnishing to draw one?", x.hand(p))
            ):
                _discard(x, p, k)
                x.draw(p)


def _shadow(x: Effect) -> None:
    x.gain(x.p, cash=3, vp=int(_second(x, "Focus")))


def _records(x: Effect) -> None:
    x.gain(x.p, vp=1)
    if x.q:
        for p in (x.p, x.q):
            x.gain(p, cash=sum(card(k).supplies == "Fun" for k in x.s.rooms[p]))


def _dj(x: Effect) -> None:
    match = _main(x, x.q) if x.q else set()
    goods = [k for k in x.hand(x.p) if card(k).supplies in match]
    k = choose(x, x.p, "Discard a match for 2 VP or pass for $4?", goods)
    if k:
        _discard(x, x.p, k)
        x.gain(x.p, vp=2)
    else:
        x.gain(x.p, cash=4)


def _tapestry(x: Effect) -> None:
    bonus = x.room != x.p and len(_main(x, x.p) | _main(x, x.room)) >= 3
    x.gain(x.p, vp=1, cash=3 if bonus else 0)


def _console(x: Effect) -> None:
    if x.q and min(x.s.cash[x.p], x.s.cash[x.q]) >= 1:
        if yes(x, x.p, "Offer $1 each for 2 VP each instead of 1 VP for you?"):
            if yes(x, x.q, f"{x.p} proposes $1 each to score 2 VP each. Accept?"):
                for p in (x.p, x.q):
                    x.pay(p, "bank", 1)
                    x.gain(p, vp=2)
                x.note("Both paid $1 to play.")
                return
            x.note(f"{x.q} declined to play.")
    x.gain(x.p, vp=1)


def _notice(x: Effect) -> None:
    if sale(x, x.hand(x.p), anyone=True):
        x.gain(x.p, vp=1)
    else:
        x.gain(x.p, cash=2)


def _sign(x: Effect) -> None:
    k = choose(
        x,
        x.p,
        "Discard a furnishing for its price plus $2 or pass for $3?",
        x.hand(x.p),
    )
    if k:
        _discard(x, x.p, k)
    x.gain(x.p, cash=card(k).price + 2 if k else 3)


def _chalk(x: Effect) -> None:
    x.gain(x.p, cash=2)
    if x.s.deck:
        pick = x.ask(
            x.p,
            "Guess the next furnishing’s symbol.",
            ["Coffee", "Focus", "Fresh", "Fun", "Gear"],
        )
        [k] = x.draw(x.p)
        x.reveal(k)
        x.note(f"{x.p} guessed {pick} and drew {card(k).name}.")
        if pick == card(k).supplies:
            x.gain(x.p, vp=1)


def _tools(x: Effect) -> None:
    x.gain(x.p, cash=2)
    if x.q and x.s.cash[x.q] >= 2 and yes(x, x.q, f"Pay {x.p} $2 for 1 VP and a draw?"):
        x.pay(x.q, x.p, 2)
        x.gain(x.q, vp=1, draws=1)
        x.note(f"{x.q} paid {x.p} $2 to use the tools.")


def _bench(x: Effect) -> None:
    ones = [k for k in x.hand(x.p) if card(k).slots == 1]
    twos = [k for k in x.hand(x.p) if card(k).slots == 2]
    if ones and twos:
        a = choose(
            x,
            x.p,
            "Discard one small and one large for 2 VP? Pick small or pass for $3.",
            ones,
        )
        if a:
            b = x.ask(x.p, "Which large furnishing?", twos)
            _discard(x, x.p, a)
            _discard(x, x.p, b)
            x.gain(x.p, vp=2)
            return
    x.gain(x.p, cash=3)


def _neon(x: Effect) -> None:
    count = sum(card(k).supplies == "Fun" for k in x.s.rooms[x.p])
    x.gain(x.p, vp=1, cash=2 if count == 1 else 0)


def _photo(x: Effect) -> None:
    shared = x.q and _main(x, x.p) & _main(x, x.q)
    both = x.s.edition in SOCIAL7_EDITIONS
    if shared and (both or yes(x, x.p, "Score 1 VP each instead of taking $3?")):
        x.gain(x.p, vp=1, cash=3 if both else 0)
        x.gain(x.q, vp=1)
    else:
        x.gain(x.p, cash=3)


def _bike(x: Effect) -> None:
    x.gain(x.p, vp=1)
    if _first(x):
        k = choose(
            x,
            x.p,
            "Send a furnishing to a housemate for $3 from the bank?",
            x.hand(x.p),
        )
        if k:
            q = x.ask(
                x.p,
                "Which housemate?",
                [p for p in x.s.seats if p != x.p],
            )
            _gift(x, k, q)
            x.gain(x.p, cash=3)


def _cargo(x: Effect) -> None:
    goods = [k for k in x.hand(x.p) if card(k).slots == 2]
    if x.q and (
        k := choose(
            x,
            x.p,
            f"Give {x.q} a large furnishing for 1 VP and $2 or pass for $4?",
            goods,
        )
    ):
        _gift(x, k, x.q)
        x.gain(x.p, vp=1, cash=2)
    else:
        x.gain(x.p, cash=4)


def _surf(x: Effect) -> None:
    x.gain(x.p, vp=1)
    if _slots(x, x.p) < 3:
        _draw_two(x, False)


def _storage(x: Effect) -> None:
    if (
        x.q
        and x.s.cash[x.p]
        and yes(x, x.p, f"Ask to buy a furnishing from {x.q} for 1 VP instead of $2?")
    ):
        k = choose(x, x.q, f"Offer a furnishing to {x.p}?", x.hand(x.q))
        if k:
            amount = x.amount(x.q, f"Price for {card(k).name}?", 1, x.s.cash[x.p])
            if yes(
                x, x.p, f"Buy {card(k).name} from {x.q} for ${amount} and score 1 VP?"
            ):
                x.pay(x.p, x.q, amount)
                x.move(k, x.q, x.p)
                x.gain(x.p, vp=1)
                x.note(f"{x.p} bought {card(k).name} from {x.q} for ${amount}.")
                return
        x.note("No sale.")
    x.gain(x.p, cash=2)


def _orchid(x: Effect) -> None:
    x.gain(x.p, vp=1, cash=2 if len(x.s.rooms[x.room]) == 1 else 0)


def _terrarium(x: Effect) -> None:
    x.gain(x.p, cash=3, vp=int(len(_main(x, x.p)) == 3))


def _linen(x: Effect) -> None:
    goods = [k for k in x.hand(x.p) if card(k).supplies == "Fresh"]
    if k := choose(x, x.p, "Discard Fresh for 1 VP and a draw or pass for $3?", goods):
        _discard(x, x.p, k)
        x.gain(x.p, vp=1, draws=1)
    else:
        x.gain(x.p, cash=3)


def _hamper(x: Effect) -> None:
    value = 2 * _slots(x, x.room)
    if yes(x, x.p, f"Take $1 and draw instead of taking ${value}?"):
        x.gain(x.p, cash=1, draws=1)
    else:
        x.gain(x.p, cash=value)


def _mirror(x: Effect) -> None:
    x.gain(x.p, vp=1)
    if x.q and "Focus" in _main(x, x.q):
        x.draw(x.p)
        x.gain(x.q, cash=1)


def _vanity(x: Effect) -> None:
    options = x.hand(x.p)
    shown = []
    if len({card(k).supplies for k in options}) >= 3:
        a = choose(
            x,
            x.p,
            "Show three distinct symbols for 1 VP and a draw or pass for $3?",
            options,
        )
        if a:
            shown.append(a)
            while len(shown) < 3:
                used = {card(k).supplies for k in shown}
                legal = [k for k in options if card(k).supplies not in used]
                shown.append(x.ask(x.p, "Reveal another symbol.", legal))
            for k in shown:
                x.reveal(k)
            x.note(f"{x.p} revealed " + ", ".join(card(k).name for k in shown) + ".")
            x.gain(x.p, vp=1, draws=1)
            return
    x.gain(x.p, cash=3)


def _mosaic(x: Effect) -> None:
    full = _slots(x, x.room) == 3
    varied = len(_main(x, x.room)) == len(x.s.rooms[x.room])
    x.gain(x.p, vp=1, cash=3 if full and varied else 0)


RECIPES: dict[str, Callable[[Effect], None]] = {
    "F01#1": _monstera,
    "F01#2": _propagation,
    "F02#1": _reading,
    "F02#2": _study,
    "F03#1": _print,
    "F03#2": _portrait,
    "F04#1": _rug,
    "F04#2": _dance,
    "F05#1": _dresser,
    "F06#1": _pc,
    "F07#1": _books,
    "F09#1": _desk,
    "F10#1": _safe,
    "F11#1": _herbs,
    "F11#2": _brunch,
    "F13#1": _tile,
    "F13#2": _spices,
    "F15#1": _table,
    "F17#1": _coffee,
    "F19#1": _recipe,
    "F21#1": _poster,
    "F21#2": _tickets,
    "F22#1": _floor,
    "F22#2": _shadow,
    "F23#1": _records,
    "F23#2": _dj,
    "F25#1": _tapestry,
    "F28#1": _console,
    "F29#1": _notice,
    "F31#1": _sign,
    "F31#2": _chalk,
    "F32#1": _tools,
    "F32#2": _bench,
    "F33#1": _neon,
    "F33#2": _photo,
    "F34#1": _bike,
    "F34#2": _cargo,
    "F35#1": _surf,
    "F38#1": _storage,
    "F41#1": _orchid,
    "F41#2": _terrarium,
    "F42#1": _linen,
    "F42#2": _hamper,
    "F43#1": _mirror,
    "F43#2": _vanity,
    "F45#1": _mosaic,
}


def _supplier(x: Effect) -> None:
    if x.q:
        needs = {card(k).needs for k in x.s.rooms[x.q]}
        useful = [k for k in x.hand(x.p) if card(k).supplies in needs]
        if k := choose(
            x, x.p, f"Give {x.q} a matching furnishing for 2 VP or pass for $3?", useful
        ):
            _gift(x, k, x.q)
            x.gain(x.p, vp=2)
            return
    x.gain(x.p, cash=3)


def _spotlight(x: Effect) -> None:
    fun = {p: sum(card(k).supplies == "Fun" for k in x.s.rooms[p]) for p in x.s.points}
    rival = max(n for p, n in fun.items() if p != x.p)
    x.gain(x.p, cash=2, vp=int(fun[x.p] > rival))
    x.note(f"Bedroom Fun · {x.p} {fun[x.p]}, best rival {rival}.")


def _reflection(x: Effect) -> None:
    shared = sorted(_main(x, x.p) & _main(x, x.q)) if x.q else []
    x.gain(x.p, draws=1, vp=len(shared))
    if x.q:
        x.note(f"Shared with {x.q} · {', '.join(shared) or 'no matches'}.")
    else:
        x.note("Alone · no match.")


ADAPTIVE: dict[str, Callable[[Effect], None]] = {
    "F32#2": _supplier,
    "F33#1": _spotlight,
    "F43#1": _reflection,
}


def resolve(x: Effect) -> None:
    if x.s.edition in ADAPTIVE_EDITIONS and x.key in ADAPTIVE:
        ADAPTIVE[x.key](x)
    elif x.key in EVENTS and x.q:
        EVENTS[x.key](x)
    elif x.key in RECIPES:
        RECIPES[x.key](x)
    else:
        raise ValueError("Expected a bedroom effect or an event with company")


def _responses(answers: object) -> list[tuple[str, str]]:
    if answers is None:
        return []
    if not isinstance(answers, list):
        raise ValueError("Expected a list of responses")
    result = []
    for pair in answers:
        if (
            not isinstance(pair, (list, tuple))
            or len(pair) != 2
            or not all(isinstance(v, str) for v in pair)
        ):
            raise ValueError("Expected a seat and a choice")
        result.append((pair[0], pair[1]))
    return result


def _single(
    s: "Home", p: str, visit: Data, entries: list[tuple[str, str]], printed: bool
) -> tuple[Data, int]:
    q, k = visit["guest"], visit["effect"]
    x = Effect(s, p, q, visit["room"], visit["item"], k, entries)
    cash, vp = s.cash.copy(), s.points.copy()
    if printed:
        resolve(x)
    elif s.edition in ICON_EDITIONS and k in SUPPORT:
        icon = SUPPORT[k]
        x.gain(p, vp=icon.vp, cash=icon.cash, draws=icon.draws)
        visit = dict(visit, support=icon.label)
        if icon.draws and not x.flows:
            x.note("No furnishings left to draw.")
    elif s.edition == "bonus" and card(k).slots:
        x.gain(p, vp=1)
    else:
        raise ValueError("Unsupported secondary furnishing")
    if not card(k).slots:
        s.hands[p].remove(k)
        s.discard.append(k)
    v = dict(
        visit,
        **x.outcome(p, cash[p], vp[p]),
        flows=x.flows,
        reveals=x.reveals,
        note=" ".join(x.notes),
    )
    if q:
        v["partner"] = dict(player=q, **x.outcome(q, cash[q], vp[q]))
    return v, x.used


def _total(parts: list[Data]) -> Data:
    return {k: sum(v[k] for v in parts) for k in ("cash", "vp", "draws")}


def activate(s: "Home", p: str, visit: Data, answers: object) -> Data:
    """Apply the chosen order on the staged state using one ordered answer stream."""
    entries = _responses(answers)
    if not visit:
        if entries:
            raise ValueError("No card to answer")
        return {}
    parts = []
    for i, pair in enumerate(visit.get("pairs", [visit])):
        printed = i == 0 or s.edition not in SINGLE_POWER_EDITIONS
        v, used = _single(s, p, pair, entries, printed)
        parts.append((v, printed))
        entries = entries[used:]
    if entries:
        raise ValueError("Excess responses")
    if len(parts) == 1:
        return parts[0][0]
    resolved = [dict(v, printed=printed) for v, printed in parts]
    result = dict(
        visit,
        **_total(resolved),
        pairs=resolved,
        bonus=sum(not printed for _, printed in parts) if s.edition == "bonus" else 0,
        flows=[f for v in resolved for f in v["flows"]],
        reveals=[k for v in resolved for k in v["reveals"]],
        note=" ".join(v["note"] for v in resolved if v["note"]),
    )
    if q := visit["guest"]:
        result["partner"] = dict(player=q, **_total([v["partner"] for v in resolved]))
    return result
