"""Mental Rental 06.6 — 24-card Sharehouse Event Deck."""

from __future__ import annotations

from dataclasses import dataclass
from random import Random
from typing import TYPE_CHECKING

from .moving import NAMES

if TYPE_CHECKING:
    from .six_keys import SixKeysGame


@dataclass(frozen=True)
class EventCard:
    code: str
    title: str
    category: str
    text: str


EVENT_CARDS: tuple[EventCard, ...] = (
    # A. Windfalls & Opportunities (8)
    EventCard(
        "EV01",
        "Bond Refund",
        "windfall",
        "Weekly Rent is -1 Coin per player this week, and everyone takes +1 Coin from the bank right now.",
    ),
    EventCard(
        "EV02",
        "Payday Weekend",
        "windfall",
        "Work pays +1 extra Coin and draws +1 extra card for everyone this week. Hand limit is 8 until Rent Day.",
    ),
    EventCard(
        "EV03",
        "Garage Sale",
        "windfall",
        "Once on your turn (free action), discard any 1 Item card from your hand to take 2 Coins from the bank.",
    ),
    EventCard(
        "EV04",
        "Housewarming",
        "windfall",
        "Everyone draws 2 Item cards right now. Finishing a room this week also pays +2 Coins from the bank.",
    ),
    EventCard(
        "EV05",
        "Good Neighbors",
        "windfall",
        "On Rent Day, if Rent is paid and nobody paid 0 Coins, every player takes +2 Coins back from the bank.",
    ),
    EventCard(
        "EV06",
        "DIY Weekend",
        "windfall",
        "Every player may treat 1 card as Wild once this week when setting up a room (even without Laundry Key).",
    ),
    EventCard(
        "EV07",
        "Fresh Paint",
        "windfall",
        "Discard all items on half-built rooms and deal new Room Cards to open rooms. Placing the 1st card on an empty room pays +4 Coins this week.",
    ),
    EventCard(
        "EV08",
        "Double Booking",
        "windfall",
        "When you Set Up a Room, you may play 1 card onto two different open rooms (taking the Coin reward for each).",
    ),
    # B. House Dilemmas & Shared Objectives (8)
    EventCard(
        "EV09",
        "Routine Inspection",
        "dilemma",
        "Finish at least 2 rooms before Rent Day, or weekly Rent is +1 Coin per player (+2 more if 0 rooms were finished).",
    ),
    EventCard(
        "EV10",
        "Strict Landlord",
        "dilemma",
        "If Rent is paid this week, remove 1 Strike. If Rent falls short, the Late Fee is 5 Coins instead of 3.",
    ),
    EventCard(
        "EV11",
        "Deep Clean",
        "dilemma",
        "Big Mess triggers at 1 fewer MESS! room this week. If Big Mess triggers, Rent is -1 Coin per player this week.",
    ),
    EventCard(
        "EV12",
        "Split the Bills",
        "dilemma",
        "Anyone who does not Work at least once this week pays 2 Coins to the bank on Rent Day.",
    ),
    EventCard(
        "EV13",
        "First Dibs",
        "dilemma",
        "Whoever finishes the first room this week takes +3 Coins from the bank and forces a rival to discard 1 random card.",
    ),
    EventCard(
        "EV14",
        "Power Bill",
        "dilemma",
        "Weekly Rent is +1 Coin per player this week, but the sole highest Rent payer takes +2 Coins back as a rebate.",
    ),
    EventCard(
        "EV15",
        "House Chores",
        "dilemma",
        "At Rent Day, if no rooms were finished this week, add 1 Strike even if Rent is paid. Otherwise, every finisher draws 2 cards.",
    ),
    EventCard(
        "EV16",
        "Backroom Deals",
        "dilemma",
        "Trades can be for up to 4 Coins this week, and players may trade during Rent Day before locking bids.",
    ),
    # C. Sharehouse Chaos & Roommate Drama (8)
    EventCard(
        "EV17",
        "Quiet Hours",
        "chaos",
        "No talking or pledges on Rent Day! Place secret Rent Bid cards in total silence.",
    ),
    EventCard(
        "EV18",
        "Open Ledger",
        "chaos",
        "Keep all Coins face-up until Rent Day. On Rent Day, pay openly one by one in turn order instead of secretly.",
    ),
    EventCard(
        "EV19",
        "Deadbeat Notice",
        "chaos",
        "On Rent Day (before final scoring), whoever paid the least returns 1 Room Key to the table (or pays 3 Coins if none). Ties all suffer.",
    ),
    EventCard(
        "EV20",
        "Short Lease",
        "chaos",
        "This week, the 2nd card placed on any empty or 1-card room finishes it immediately for the Key (0 Coins).",
    ),
    EventCard(
        "EV21",
        "Blackout",
        "chaos",
        "No Room Key powers work this week (until Rent Day). Every player gets +1 extra Coin on Work to compensate.",
    ),
    EventCard(
        "EV22",
        "Mixed-Up Laundry",
        "chaos",
        "Right now, every player passes 2 Item cards face-down to the player on their left.",
    ),
    EventCard(
        "EV23",
        "Spare Keys",
        "chaos",
        "Right now, every Room Key rotates 1 seat clockwise! (If nobody holds a Key yet, everyone draws 2 Item cards instead.)",
    ),
    EventCard(
        "EV24",
        "Group Chat Blowup",
        "chaos",
        "Right now, everyone votes on 1 rival. Whoever gets the most votes plays with hand and Coins face-up until Rent Day—but takes +2 Coins hush money!",
    ),
)

EVENT_BY_CODE: dict[str, EventCard] = {e.code: e for e in EVENT_CARDS}

EVENT_TEXT_067: dict[str, str] = {
    "EV10": "If Rent is paid this week, remove 1 Strike. If Rent falls short, the Late Fee is 4 Coins instead of 3.",
    "EV12": "On Rent Day, anyone holding 0 Room Keys takes +2 Coins from the bank; anyone holding 2+ Room Keys pays 1 Coin to the bank.",
    "EV14": "Weekly Rent is +2 Coins total this week, and the sole highest Rent payer takes +2 Coins back as a rebate.",
    "EV15": "At Rent Day, every player who finished a room this week draws 2 cards. If no rooms were finished, every player discards 1 card.",
    "EV19": "On Rent Day, if Rent is paid (before final scoring), whoever paid the least returns 1 Room Key (or pays 2 Coins if none). Ties all suffer.",
}


EVENT_TEXT_068: dict[str, str] = {
    **EVENT_TEXT_067,
    "EV06": "Every player may treat 1 card as Wild once this week on a single-card play (not a 2-card rush), even without Laundry Key.",
    "EV09": "Finish at least 2 rooms before Rent Day, or weekly Rent is +1 Coin total (+2 Coins total if 0 rooms were finished).",
    "EV14": "Weekly Rent is +2 Coins total this week, and the top Rent payer(s) draw 2 Item cards.",
    "EV19": "On Rent Day, if Rent is paid, whoever paid the least pays 2 Coins to the highest payer (1 Coin each if tied; min 0).",
    "EV21": "Active Room Key powers (Kitchen, Garden, Laundry, Bathroom) cost 1 Coin to use this week. Every Work action pays +1 extra Coin.",
}


def _is_tuned_events(g: SixKeysGame) -> bool:
    return g.version >= "six-keys-06.7"


def _is_v068_events(g: SixKeysGame) -> bool:
    return g.version >= "six-keys-06.8"


def deal_season(rng: Random, weeks: int = 6) -> list[str]:
    codes = [e.code for e in EVENT_CARDS]
    rng.shuffle(codes)
    return codes[:weeks]


def active_card(g: SixKeysGame) -> EventCard | None:
    if not g.active_event:
        return None
    base = EVENT_BY_CODE[g.active_event]
    if _is_v068_events(g) and base.code in EVENT_TEXT_068:
        return EventCard(
            base.code, base.title, base.category, EVENT_TEXT_068[base.code]
        )
    if _is_tuned_events(g) and base.code in EVENT_TEXT_067:
        return EventCard(
            base.code, base.title, base.category, EVENT_TEXT_067[base.code]
        )
    return base


def keys_blocked(g: SixKeysGame) -> bool:
    return g.active_event == "EV21" and not _is_v068_events(g)


def active_key_cost(g: SixKeysGame) -> int:
    return 1 if g.active_event == "EV21" and _is_v068_events(g) else 0


def event_rent_bill(g: SixKeysGame, base_bill: int) -> int:
    ev = g.active_event
    if ev == "EV01":
        return max(1, base_bill - g.players)
    if ev == "EV14":
        return base_bill + (2 if _is_tuned_events(g) else g.players)
    if ev == "EV09":
        done = len(g.finished_rooms_week)
        if done == 0:
            return base_bill + (2 if _is_tuned_events(g) else g.players + 2)
        if done < 2:
            return base_bill + (1 if _is_tuned_events(g) else g.players)
    if ev == "EV11" and len(g.dirty_rooms()) >= g.wipe_messes():
        return max(1, base_bill - g.players)
    return base_bill


def event_late_fee(g: SixKeysGame, base_fee: int) -> int:
    if g.active_event == "EV10":
        return 4 if _is_tuned_events(g) else 5
    return base_fee


def event_wipe_messes(g: SixKeysGame, base_wipes: int) -> int:
    return max(1, base_wipes - 1) if g.active_event == "EV11" else base_wipes


def event_hand_limit(g: SixKeysGame, base_limit: int | None) -> int | None:
    if base_limit is None:
        return None
    return 8 if g.active_event == "EV02" else base_limit


def event_trade_cap(g: SixKeysGame, base_cap: int) -> int:
    return 4 if g.active_event == "EV16" else base_cap


def event_work_mods(g: SixKeysGame) -> tuple[int, int]:
    if g.active_event == "EV02":
        return 1, 1
    if g.active_event == "EV21":
        return 1, 0
    return 0, 0


def start_week_event(g: SixKeysGame, *, auto_choices: bool = True) -> str:
    from .six_keys import KeyRoom

    if not g.event_deck:
        g.active_event = ""
        return ""
    code = g.event_deck.pop(0)
    g.active_event = code
    g.worked_week.clear()
    g.finished_rooms_week.clear()
    g.diy_used.clear()
    g.sale_used.clear()
    g.exposed_seats.clear()
    g.record(-1, "week_event", code=code, title=EVENT_BY_CODE[code].title)
    if code == "EV01":
        for p in g.seats():
            g.earn(p, 1)
    elif code == "EV04":
        for p in g.seats():
            g.draw(p, 2)
    elif code == "EV07":
        for i, room in enumerate(g.rooms):
            if not room.dirty and room.placed:
                g.waste.extend(room.placed)
                if room.card:
                    g.stack.insert(0, room.card)
                g.rooms[i] = KeyRoom(g.stack.pop())
    elif code == "EV23":
        if g.keys:
            g.keys = {r: (owner + 1) % g.players for r, owner in g.keys.items()}
        else:
            for p in g.seats():
                g.draw(p, 2)
    elif code == "EV22" and auto_choices:
        _auto_pass_laundry(g)
    elif code == "EV24" and auto_choices:
        _auto_group_chat_vote(g)
    return code


def _auto_pass_laundry(g: SixKeysGame) -> None:
    passes: list[list[str]] = []
    for p in g.seats():
        take = min(2, len(g.hands[p]))
        chosen = g.hands[p][:take]
        for item in chosen:
            g.hands[p].remove(item)
        passes.append(chosen)
    for p in g.seats():
        nxt = (p + 1) % g.players
        g.hands[nxt].extend(passes[p])


def _auto_group_chat_vote(g: SixKeysGame) -> None:
    counts = g.key_counts()
    target = max(g.seats(), key=lambda s: (counts[s], g.cash[s]))
    g.exposed_seats.add(target)
    g.earn(target, 2)


def on_finish_event(g: SixKeysGame, p: int, previous: int | None) -> None:
    first = not g.finished_rooms_week
    g.finished_rooms_week.append(p)
    ev = g.active_event
    if ev == "EV04":
        g.earn(p, 2)
    elif ev == "EV13" and first:
        g.earn(p, 3)
        rivals = [s for s in g.seats() if s != p and g.hands[s]]
        if rivals:
            target = max(rivals, key=lambda s: (len(g.hands[s]), g.cash[s]))
            drop = g.rng.choice(g.hands[target])
            g.discard(target, drop)
    elif ev == "EV21":
        return


def _resolve_split_bills(g: SixKeysGame, notes: list[str]) -> None:
    if _is_tuned_events(g):
        counts = g.key_counts()
        for p in g.seats():
            if counts[p] == 0:
                g.earn(p, 2)
                notes.append(f"Split the Bills: {NAMES[p]} (0 Keys) received +2c!")
            elif counts[p] >= 2 and g.cash[p] > 0:
                g.earn(p, -1)
                notes.append(f"Split the Bills: {NAMES[p]} (2+ Keys) paid 1c.")
        return
    for p in g.seats():
        if p not in g.worked_week:
            fee = min(2, g.cash[p])
            if fee:
                g.earn(p, -fee)
                notes.append(f"Split the Bills: {NAMES[p]} paid {fee}c (did not Work).")


def _resolve_deadbeat(
    g: SixKeysGame, paid: list[int], ok: bool, notes: list[str]
) -> None:
    if _is_tuned_events(g) and not ok:
        notes.append(
            "Deadbeat Notice skipped (Rent fell short; Late Fee applied instead)."
        )
        return
    low, high = min(paid), max(paid)
    if _is_v068_events(g):
        if low == high:
            notes.append("Deadbeat Notice: everyone paid equally — no transfer.")
            return
        highs = [s for s in g.seats() if paid[s] == high]
        lows = [s for s in g.seats() if paid[s] == low]
        per_low = 2 if len(lows) == 1 else 1
        target = highs[0]
        for p in lows:
            amt = min(per_low, g.cash[p])
            if amt:
                g.cash[p] -= amt
                g.cash[target] += amt
                notes.append(
                    f"Deadbeat Notice: {NAMES[p]} paid {amt}c to {NAMES[target]}!"
                )
        return
    penalty_cash = 2 if _is_tuned_events(g) else 3
    for p in g.seats():
        if paid[p] == low:
            owned = [r for r, o in g.keys.items() if o == p]
            if owned:
                lost = owned[0]
                del g.keys[lost]
                notes.append(f"Deadbeat Notice: {NAMES[p]} lost {lost} Key!")
            else:
                fee = min(penalty_cash, g.cash[p])
                if fee:
                    g.earn(p, -fee)
                notes.append(f"Deadbeat Notice: {NAMES[p]} paid {fee}c!")


def _resolve_power_bill(g: SixKeysGame, paid: list[int], notes: list[str]) -> None:
    top = max(paid)
    if top <= 0:
        return
    if _is_v068_events(g):
        winners = [s for s in g.seats() if paid[s] == top]
        for w_seat in winners:
            g.draw(w_seat, 2)
        who = ", ".join(NAMES[s] for s in winners)
        notes.append(f"Power Bill bonus: top payer(s) ({who}) drew 2 cards!")
    elif paid.count(top) == 1:
        winner = paid.index(top)
        g.earn(winner, 2)
        notes.append(f"Power Bill rebate: top payer ({NAMES[winner]}) receives +2c!")


def resolve_rent_events(g: SixKeysGame, paid: list[int], ok: bool) -> list[str]:
    ev = g.active_event
    notes: list[str] = []
    if ev == "EV12":
        _resolve_split_bills(g, notes)
    if ev == "EV05" and ok and all(x > 0 for x in paid):
        for p in g.seats():
            g.earn(p, 2)
        notes.append("Good Neighbors! Nobody paid 0c — everyone earns +2c!")
    if ev == "EV10" and ok and g.strikes > 0:
        g.strikes -= 1
        notes.append(
            f"Strict Landlord! Rent paid cleanly — 1 Strike removed ({g.strikes}/3)!"
        )
    if ev == "EV14":
        _resolve_power_bill(g, paid, notes)
    if ev == "EV15":
        if not g.finished_rooms_week:
            if _is_tuned_events(g):
                for p in g.seats():
                    if g.hands[p]:
                        g.discard(p, g.hands[p][-1])
                notes.append(
                    "House Chores: no rooms finished — everyone discarded 1 card!"
                )
            else:
                g.strikes += 1
                notes.append(
                    f"House Chores failed! No rooms finished — +1 Strike ({g.strikes}/3)!"
                )
        else:
            for p in sorted(set(g.finished_rooms_week)):
                g.draw(p, 2)
            notes.append("House Chores bonus: every room finisher drew 2 cards!")
    if ev == "EV19":
        _resolve_deadbeat(g, paid, ok, notes)
    return notes
