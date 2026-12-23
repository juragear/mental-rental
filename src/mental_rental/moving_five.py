"""05.7. A claimed activity is a point. Abilities only change the table or resources."""

from __future__ import annotations
from collections import Counter
from dataclasses import dataclass
from .moving import (
    CARDS,
    CLAIMS,
    CLEAN_HOUSE,
    REHEARSAL,
    CARD_REVISIONS,
    ROOM_HOSTS_POWERS,
    needed_item,
    build_payment,
    Game,
    View,
    check,
    pay,
    clean,
    sell,
    place,
    replace_plan,
    view,
)

TEXT = {
    "1G": "Play Popcorn as any item in the Lounge.",
    "2G": "Play a Microphone as the last item in any room.",
    "3G": "Show Playing cards. Take any discarded item and play it immediately.",
    "3L": "Swap two unstarted activities between clean rooms.",
    "4G": "Play Pizza, Drinks or Popcorn in its matching slot and collect $2.",
    "5G": "Clean a room. You may play its first item.",
    "6G": "Pay $4 to play two consecutive matching items in one room.",
    "7G": "Play Pizza as any item in the Kitchen. Give a rival a draw.",
    "8G": "Give a rival an item. You may each play one matching item, you first.",
    "9G": "Play a DVD as a Guitar, Speakers or Microphone.",
    "10G": "Play a Microphone in its matching slot. Draw two extra items.",
    "11G": "Take Pizza, Drinks or Popcorn from the discard pile. You may play it now.",
    "12G": "Play Playing cards as any item in the Bathroom.",
    "13E": "Show Fairy lights. Take $6 and draw an item.",
    "13G": "Pay $3 to replace an unstarted activity. Play any item as its first item.",
    "14G": "Reveal three items. Play one that fits, if possible. Discard the rest.",
    "15G": "Play a Camera as a DVD or Projector, or vice versa.",
    "16G": "Play a Blanket as any first item. If the house is clean, draw two extra items.",
    "17G": "Show a Camera. Play any item as a Microphone.",
    "18G": "Clean a room. Collect $4 and take the top discarded item, if any.",
    "18L": "Discard Speakers. Replace an unstarted activity and draw two items.",
    "19G": "Discard two different items. Play a third distinct item as any required item.",
    "20G": "Pay a willing rival $4 to play one item. You may then play one item.",
}
REVISED_TEXT = {
    "1G": "Play Popcorn as any item in the Lounge, or as DVD or Projector anywhere.",
    "3L": "Swap two unstarted activities. Play the first matching item in one of them.",
    "5G": "Clean up to two dirty rooms.",
}
PARTNER_ACT_TEXT = (
    "Pay a willing rival $4 to open a room you choose. "
    "You may then place an item in that same room."
)
SPONSORED_ITEM_TEXT = (
    "Ask a rival for a missing item in a room. If they give it, the bank pays them $4 "
    "and you play it there. If they refuse, draw one item."
)
ENSEMBLE_TEXT = {
    "2L": "Play a Guitar, Speakers or Microphone as any of those items.",
    "3L": REVISED_TEXT["3L"],
    "16L": "Take the top discarded item. Play it as any first item, or in its matching slot.",
}
PARTNER_GIFT_TEXT = "Give another housemate an item. Then you both draw two items."
SOCIAL_POWER_TEXT = {
    "1G": "Play Popcorn as any opening item, DVD, Projector or any Lounge item.",
    "7G": "Play Pizza, Drinks or Popcorn as any item in the Kitchen. Give a rival a draw.",
    "13E": "Show Fairy lights. Take $8 and draw an item. Give a rival a draw.",
}
CLEAN_HOUSE_TEXT = {
    "1G": REVISED_TEXT["1G"],
    "3L": "Swap two unstarted activities, then play a matching item in one of them.",
    "4E": "Discard Pizza for $9 and draw one item.",
    "5G": "Clean a dirty room, then play a matching item there.",
    "6G": "Pay $4 to play two matching items in two different rooms.",
    "6L": "Clean up to two dirty rooms, then draw one item.",
    "7G": SOCIAL_POWER_TEXT["7G"],
    "8G": "Give a rival an item. You may each play one matching item in different rooms, you first.",
    "9L": "Play a DVD as any finishing item.",
    "10L": "Invite a rival to play one item. If they do, you may play one in another room.",
    "12G": "Play Playing cards as any item in the Bathroom, or as Camera or Blanket anywhere.",
    "13E": SOCIAL_POWER_TEXT["13E"],
    "13G": "Pay $3 to replace an unstarted activity, then play any item to open it.",
    "15L": "Put an unstarted activity under the deck and reveal its replacement. You may play a matching item there.",
    "16G": "Play a Blanket to open any room. If the house is clean, draw two extra items.",
    "16L": "Take the top discarded item. Play it to open any room, or in any matching room.",
    "18E": "Discard Speakers. Take $10, plus $2 if at least two rooms are messy.",
    "20G": SPONSORED_ITEM_TEXT,
}
DECK = {k: dict(c, Text=TEXT.get(k, c["Text"])) for k, c in CARDS.items()}
FOOD = ("Pizza", "Drinks", "Popcorn")
SOUND = ("Guitar", "Speakers", "Microphone")


def reworked(v: View, k: str) -> bool:
    return v.goal in (4, 5) and (
        k in TEXT
        or (v.ensemble_cards and k in ENSEMBLE_TEXT)
        or (v.partner_gift and k == "13L")
        or (v.clean_house and k == "6L")
    )


@dataclass(frozen=True)
class Move:
    room: int = -1
    item: str = ""
    other: int = -1
    as_item: str = ""


def substitutions(v: View, k: str, r: int, s: str) -> list[str]:
    slot = v.slots[r]
    hand = list(dict.fromkeys(v.hand))
    if k == "7G" and (v.social_powers or v.clean_house):
        return [x for x in hand if x in FOOD and r == 1]
    fixed = {
        "1G": (
            "Popcorn",
            r == 0
            or (v.social_powers and (slot == 0 or s in ("DVD", "Projector")))
            or ((v.revised_cards or v.clean_house) and s in ("DVD", "Projector")),
        ),
        "2G": ("Microphone", slot == 2),
        "7G": ("Pizza", r == 1),
        "9G": ("DVD", s in ("Guitar", "Speakers", "Microphone")),
        "12G": (
            "Playing cards",
            r == 5 or (v.clean_house and s in ("Camera", "Blanket")),
        ),
        "16G": ("Blanket", slot == 0),
    }
    if k in fixed:
        x, ok = fixed[k]
        return [x] if ok and x in hand else []
    if k == "2L" and v.ensemble_cards and s in SOUND:
        return [x for x in hand if x in SOUND]
    if k == "15G":
        return [
            x
            for x in hand
            if (x == "Camera" and s in ("DVD", "Projector"))
            or (s == "Camera" and x in ("DVD", "Projector"))
        ]
    if k == "17G" and s == "Microphone" and "Camera" in hand:
        return hand
    if k == "19G" and len(hand) >= 3:
        return hand
    return []


def options(v: View, k: str) -> list[Move]:
    if k in ("13G", "18L") and not v.activity_deck:
        return []
    fresh = [i for i, x in enumerate(v.needs) if x and not v.slots[i]]
    if k == "20G" and v.sponsored_item:
        return [
            Move(i, item) for i, items in enumerate(v.finish_items) for item in items
        ]
    if k == "20G" and v.partner_act:
        return [Move(i) for i in fresh] if v.funds >= v.build_payment else []
    if (k == "5G" and v.revised_cards) or (k == "6L" and v.clean_house):
        return [Move(r) for r in v.cleanable] + [
            Move(r, other=q) for r in v.cleanable for q in v.cleanable if r < q
        ]
    if k in ("5G", "18G"):
        return [Move(i) for i in v.cleanable]
    if k == "3L":
        return [
            Move(i, v.needs[j] if v.revised_cards or v.ensemble_cards else "", j)
            for i in fresh
            for j in fresh
            if i != j
            and (not (v.revised_cards or v.ensemble_cards) or v.needs[j] in v.hand)
        ]
    if k == "18L":
        return [Move(i) for i in fresh if "Speakers" in v.hand]
    if k == "13G":
        return [
            Move(i, x) for i in fresh for x in dict.fromkeys(v.hand) if v.funds >= 3
        ]
    if k in ("8G", "13L"):
        return [Move(item=x) for x in dict.fromkeys(v.hand)]
    if k == "11G":
        return [Move(item=x) for x in FOOD if x in v.discard]
    if k in ("14G", "13E", "20G"):
        ok = {"14G": True, "13E": "Fairy lights" in v.hand, "20G": v.funds >= 4}
        return [Move()] if ok[k] else []
    return [
        m for i, s in enumerate(v.needs) if s for m in placement_options(v, k, i, s)
    ]


def split_reference_moves(v: View, i: int, s: str) -> list[Move]:
    held = Counter(v.hand)
    moves = []
    for j, other_items in enumerate(v.finish_items):
        if j != i and any(held >= Counter((s, t)) for t in other_items):
            moves.append(Move(i, s, other=j))
    return moves


def placement_options(v: View, k: str, i: int, needed: str) -> list[Move]:
    out = []
    choices = v.finish_items[i] if v.finish_items else (needed,)
    for s in choices:
        if k == "3G" and "Playing cards" in v.hand and s in v.discard:
            out.append(Move(i, s))
        if k == "4G" and s in FOOD and s in v.hand:
            out.append(Move(i, s))
        if k == "10G" and s == "Microphone" and s in v.hand:
            out.append(Move(i, s))
        if k == "16L" and v.ensemble_cards and v.top and (not v.slots[i] or v.top == s):
            out.append(Move(i, v.top))
        if k == "6G" and v.funds >= 4 and s in v.hand:
            if v.clean_house:
                out.extend(split_reference_moves(v, i, s))
            elif v.slots[i] < 2:
                if v.any_order and any(
                    other != s and other in v.hand for other in choices
                ):
                    out.append(Move(i, s))
                if not v.any_order and v.recipes[i][v.slots[i] + 1] in v.hand:
                    out.append(Move(i, s))
        out.extend(
            Move(i, x, as_item=s if v.any_order else "")
            for x in substitutions(v, k, i, s)
        )
    return list(dict.fromkeys(out))


def value(v: View, k: str, m: Move) -> float:
    r = m.room
    if k == "13E":
        return 3.2 if v.social_powers or v.clean_house else 1.8
    if k == "20G":
        if v.sponsored_item:
            return 1.2 + 1.6 * int(v.slots[r] == 2) + 0.7 * int(m.item not in v.hand)
        if v.partner_act:
            held = set(v.hand).intersection(v.finish_items[m.room])
            return 1.9 + 1.2 * int(bool(held)) + 0.7 * int(len(held) > 1)
        return 1.9 if any(x in v.hand for x in v.needs) else 0.5
    if k == "13L":
        return 1.3 - 0.6 * int(m.item in v.needs and v.hand.count(m.item) == 1)
    if k == "8G":
        return max(
            (
                1.25 + 1.5 * v.slots[i]
                for i, x in enumerate(v.needs)
                if x in v.hand and (x != m.item or v.hand.count(x) > 1)
            ),
            default=0.15,
        )
    if (k == "5G" and v.revised_cards or k == "6L" and v.clean_house) and m.other >= 0:
        return 4.5 + 0.6 * v.strikes
    if k in ("18G", "5G", "6L"):
        return 3 + 0.3 * v.strikes
    if k == "11G":
        return max(
            (1.5 + 1.5 * v.slots[i] for i, x in enumerate(v.needs) if x == m.item),
            default=0.5,
        )
    if k == "14G":
        return 1.25 + 0.6 * sum(s == 2 for s in v.slots)
    if k == "3L" and (v.revised_cards or v.ensemble_cards):
        return 2.0 + 0.4 * int(r in (3, 4))
    if k in ("3L", "18L"):
        return 1.25 + int(k == "3L" and v.needs[m.other] in v.hand)
    if k == "6G":
        if v.clean_house:
            return 2.4 + 1.8 * int(v.slots[r] == 2) + 1.8 * int(v.slots[m.other] == 2)
        return 5.3 if v.slots[r] == 1 else 2.3
    return (
        1.2
        + 0.9 * v.slots[r]
        + 2.5 * int(v.slots[r] == 2)
        + 0.4 * int(k in ("4G", "10G"))
    )


def setup_effect(g: Game, p: int, k: str, m: Move, q: int) -> None:
    r = m.room
    if k == "3L":
        g.rooms[r], g.rooms[m.other] = g.rooms[m.other], g.rooms[r]
        if g.variant in (REHEARSAL, *CARD_REVISIONS):
            place(g, p, r, m.item)
    if k == "18L":
        g.discard(p, "Speakers")
        replace_plan(g, r)
        g.draw(p, 2)
    if k == "13E":
        boosted = g.variant in (ROOM_HOSTS_POWERS, CLEAN_HOUSE)
        g.earn(p, 8 if boosted else 6)
        g.draw(p)
        if boosted:
            g.draw(q)
    if k in ("5G", "6L", "18G"):
        clean(g, p, r)
        if (k == "5G" and g.variant == REHEARSAL or k == "6L") and m.other >= 0:
            clean(g, p, m.other)
        if k == "6L":
            g.draw(p)
        if k == "18G":
            g.earn(p, 4)
            if g.waste:
                g.hands[p].append(g.waste.pop())
    if k == "11G":
        g.waste.remove(m.item)
        g.hands[p].append(m.item)
    if k in ("8G", "13L"):
        sell(g, q, p, m.item, 0)
    if k == "13L":
        g.draw(p, 2)
        g.draw(q, 2)
    if k == "20G":
        if view(g, p).sponsored_item:
            sell(g, p, q, m.item, 0)
            g.earn(q, 4)
        else:
            pay(g, p, q, build_payment(g.variant))


def jackpot(g: Game, p: int, room: int = -1) -> None:
    cards = g.raw(3)
    v = view(g, p)
    targets = [i for i, x in enumerate(v.needs) if x in cards]
    g.record(p, "jackpot", items=cards.copy())
    if targets:
        r = room if room in targets else max(targets, key=lambda i: v.slots[i])
        s = v.needs[r]
        cards.remove(s)
        g.hands[p].append(s)
        place(g, p, r, s)
    g.waste.extend(cards)


def execute(
    g: Game,
    p: int,
    k: str,
    m: Move,
    q: int,
    *,
    redraw: tuple[str, ...] | None = None,
    downsizing_cost: tuple[str, ...] | None = None,
) -> None:
    check(g.variant in CLAIMS and p != q and q in range(4) and reworked(view(g, p), k))
    check(m in options(view(g, p), k))
    r = m.room
    if redraw is not None:
        check(k == "4G")
    if downsizing_cost is not None:
        check(
            k == "19G"
            and len(downsizing_cost) == 2
            and len(set((*downsizing_cost, m.item))) == 3
            and set(downsizing_cost) <= set(g.hands[p])
        )
    if k in ("3L", "18L", "13E", "13L", "5G", "6L", "18G", "8G", "20G", "11G"):
        setup_effect(g, p, k, m, q)
        return
    if k == "14G":
        jackpot(g, p)
        return
    if k == "16L":
        g.hands[p].append(g.waste.pop())
    if k == "3G":
        g.waste.remove(m.item)
        g.hands[p].append(m.item)
    if k == "19G":
        default = tuple(x for x in dict.fromkeys(g.hands[p]) if x != m.item)[:2]
        for s in default if downsizing_cost is None else downsizing_cost:
            g.discard(p, s)
    if k == "13G":
        g.earn(p, -3)
        replace_plan(g, r)
    if k == "6G":
        g.earn(p, -4)
    place(g, p, r, m.item, sub=True, redraw=redraw, as_item=m.as_item)
    if k == "6G":
        second_room = m.other if g.variant == CLEAN_HOUSE else r
        place(g, p, second_room, needed_item(g, p, second_room))
    if k == "4G":
        g.earn(p, 2)
    if k == "7G":
        g.draw(q)
    if k == "10G" or (k == "16G" and not g.dirty()):
        g.draw(p, 2)
