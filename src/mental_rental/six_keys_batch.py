"""Async multi-agent batch harness for Mental Rental 06.x Six Keys."""

from __future__ import annotations

import asyncio
from collections import Counter
from dataclasses import dataclass, field
import time
from typing import Awaitable, Callable

from .moving import NAMES
from .six_keys import (
    GARDEN_TOP,
    HAND_LIMIT,
    MAX_BUILD_PLAYS,
    MAX_RENT_BID,
    SINGLE_WILD_VERSIONS,
    VERSION,
    has_key,
    setup,
)
from .six_keys_events import (
    active_card,
    active_key_cost,
    event_hand_limit,
    keys_blocked,
)
from .six_keys_live import SixKeysTable

AskFn = Callable[[int, str, str, dict[str, object]], Awaitable[dict[str, object]]]


@dataclass(frozen=True)
class Persona:
    key: str
    title: str
    style: str


PERSONAS: tuple[Persona, ...] = (
    Persona(
        "shark",
        "Ruthless Shark",
        "Calculates EV coldly, bluffs poverty on Rent Day, snipes 2/3 rooms, "
        "uses Kitchen/Wild powers aggressively, never overpays Rent without return.",
    ),
    Persona(
        "grudge",
        "Grudge-Holder",
        "Fair teammate until crossed; remembers every Rent liar and Key thief, "
        "retaliates against freeloaders and leaders, refuses to subsidize bullies.",
    ),
    Persona(
        "gambler",
        "Impulsive Gambler",
        "Loves bold 2-card rushes, cheeky 0c Rent freeload heists when others look "
        "scared of Strikes, chaotic trades, and big Final Rent bluffs.",
    ),
    Persona(
        "politician",
        "Paranoid Politician",
        "Tracks approximate rival coins, rallies the table against whoever leads on "
        "Keys, craves Bathroom/Lounge info & Opener control, hedges against betrayal.",
    ),
)

TURN_SCHEMA: dict[str, object] = {
    "type": "object",
    "properties": {
        "free_cmd": {
            "type": "string",
            "description": "Optional free command first (sale/kitchen/offer/accept) or empty string.",
        },
        "main_cmd": {
            "type": "string",
            "description": "Exact main command: 'work', 'build ...', or 'double ...'.",
        },
        "talk": {
            "type": "string",
            "description": "1 short natural table-talk sentence in character.",
        },
    },
    "required": ["free_cmd", "main_cmd", "talk"],
}

RENT_SCHEMA: dict[str, object] = {
    "type": "object",
    "properties": {
        "pledge": {"type": "integer"},
        "rent": {"type": "integer"},
        "next_opener": {
            "type": "string",
            "description": "Seat name (Mina/Jules/Frankie/Kit) to open next week if you pay most.",
        },
        "talk": {"type": "string"},
    },
    "required": ["pledge", "rent", "next_opener", "talk"],
}

PEEK_SCHEMA: dict[str, object] = {
    "type": "object",
    "properties": {
        "peek_target": {
            "type": "string",
            "description": "Rival name to peek with Bathroom Key, or empty string to skip.",
        },
        "talk": {"type": "string"},
    },
    "required": ["peek_target", "talk"],
}

REVIEW_SCHEMA: dict[str, object] = {
    "type": "object",
    "properties": {
        "fun": {"type": "integer"},
        "strategy": {"type": "integer"},
        "negotiation": {"type": "integer"},
        "bluffing": {"type": "integer"},
        "room_variety": {"type": "integer"},
        "abilities": {"type": "integer"},
        "pacing": {"type": "integer"},
        "comeback": {"type": "integer"},
        "endgame": {"type": "integer"},
        "ease_of_upkeep": {"type": "integer"},
        "event_deck": {"type": "integer"},
        "best_event": {"type": "string"},
        "problem_event": {"type": "string"},
        "balance_note": {"type": "string"},
        "physical_friction": {"type": "string"},
    },
    "required": [
        "fun",
        "strategy",
        "negotiation",
        "bluffing",
        "room_variety",
        "abilities",
        "pacing",
        "comeback",
        "endgame",
        "ease_of_upkeep",
        "event_deck",
        "best_event",
        "problem_event",
        "balance_note",
        "physical_friction",
    ],
}


@dataclass
class GameRunResult:
    seed: int
    version: str
    players: int
    personas: tuple[Persona, ...]
    table: SixKeysTable
    reviews: list[dict[str, object]]
    fallbacks: int = 0
    retries: int = 0
    peak_table_coins: int = 0
    peak_player_coins: int = 0
    deck_reshuffles: int = 0
    hand_overflows: int = 0
    duration_s: float = 0.0
    ledger: list[str] = field(default_factory=list)


def rotate_personas(game_index: int, players: int = 4) -> tuple[Persona, ...]:
    shift = game_index % len(PERSONAS)
    ordered = PERSONAS[shift:] + PERSONAS[:shift]
    return ordered[:players]


def _slug(item: str) -> str:
    return item.replace(" ", "_")


def _add_room_builds(table: SixKeysTable, p: int, out: list[str]) -> None:
    g = table.game
    hand = Counter(g.hands[p])
    rented = {k for q, k in table.rentals if q == p}
    k_cost = active_key_cost(g)
    can_garden = (
        has_key(g, p, "Garden", rented)
        and g.cash[p] >= k_cost
        and (g.version not in GARDEN_TOP or "Garden" not in g.used_keys)
    )
    pool = set(g.garden_pool()) if can_garden else set()
    can_wild = (
        has_key(g, p, "Laundry", rented)
        and "Laundry" not in g.used_keys
        and g.cash[p] >= k_cost
    ) or (g.active_event == "EV06" and p not in g.diy_used)
    spares = list(dict.fromkeys(g.hands[p]))
    for i, room in enumerate(g.rooms):
        if room.dirty:
            continue
        rname, needs = g.room_names[i], room.remaining()
        for need in needs:
            if hand[need] > 0:
                out.append(f"build {rname} {_slug(need)}")
            if need in pool:
                out.append(f"build {rname} {_slug(need)} discard")
            if can_wild:
                for sp in spares[:2]:
                    if sp != need:
                        out.append(f"build {rname} {_slug(sp)} as {_slug(need)}")
        if MAX_BUILD_PLAYS[g.version] >= 2 and len(room.placed) <= 1:
            rush_wild = can_wild and g.version not in SINGLE_WILD_VERSIONS
            _add_room_rushes(rname, needs, hand, pool, rush_wild, spares, out)


def _add_room_rushes(
    rname: str,
    needs: tuple[str, ...],
    hand: Counter[str],
    pool: set[str],
    can_wild: bool,
    spares: list[str],
    out: list[str],
) -> None:
    for idx, a in enumerate(needs):
        for b in needs[idx + 1 :]:
            if hand[a] > 0 and hand[b] > (1 if a == b else 0):
                out.append(f"build {rname} {_slug(a)} + {_slug(b)}")
            elif hand[a] > 0 and b in pool:
                out.append(f"build {rname} {_slug(a)} + {_slug(b)} discard")
            elif hand[b] > 0 and a in pool:
                out.append(f"build {rname} {_slug(b)} + {_slug(a)} discard")
            elif can_wild and hand[a] > 0:
                for sp in spares[:2]:
                    if sp != a or hand[a] >= 2:
                        if sp != b:
                            out.append(
                                f"build {rname} {_slug(a)} + {_slug(sp)} as {_slug(b)}"
                            )
                            break


def legal_turn_hints(table: SixKeysTable, p: int) -> tuple[list[str], list[str]]:
    g = table.game
    mains = ["work"]
    _add_room_builds(table, p, mains)
    if g.active_event == "EV08":
        open_plays: list[tuple[str, str]] = []
        for i, room in enumerate(g.rooms):
            if not room.dirty:
                for item in dict.fromkeys(g.hands[p]):
                    if item in room.remaining():
                        open_plays.append((g.room_names[i], _slug(item)))
        for idx, (r1, i1) in enumerate(open_plays[:4]):
            for r2, i2 in open_plays[idx + 1 : 6]:
                if r1 != r2 and (
                    i1 != i2 or g.hands[p].count(i1.replace("_", " ")) >= 2
                ):
                    mains.append(f"double {r1} {i1} & {r2} {i2}")
    frees: list[str] = []
    if g.active_event == "EV03" and p not in g.sale_used and g.hands[p]:
        for item in dict.fromkeys(g.hands[p]):
            frees.append(f"sale {_slug(item)}")
    rented = {k for q, k in table.rentals if q == p}
    if (
        has_key(g, p, "Kitchen", rented)
        and "Kitchen" not in g.used_keys
        and g.cash[p] >= active_key_cost(g)
        and g.hands[p]
    ):
        sp = _slug(g.hands[p][0])
        for q in g.seats():
            if q != p and g.hands[q]:
                frees.append(f"kitchen {NAMES[q]} {sp}")
    for oid, (_, b, _, _) in table.offers.items():
        if b == p:
            frees.append(f"accept {oid}")
    # Keep at least all non-wild builds across all 6 rooms so Laundry/Bathroom never truncate!
    non_wild = [m for m in mains if " as " not in m]
    wilds = [m for m in mains if " as " in m]
    return (non_wild + wilds[:12])[:48], frees[:10]


def rules_header(seat: int, persona: Persona, players: int) -> str:
    pnames = ", ".join(NAMES[:players])
    return (
        f"You are {NAMES[seat]} ({persona.title}) in Mental Rental v06.8 ({players}P: {pnames}).\n"
        f"Persona: {persona.style}\n"
        "Core Rules: 6-card Event Stack = max 6 weeks (3+ Keys after Rent triggers Move-Out Notice: "
        "next week is Final). Build pays +3c (1st), +2c (2nd), 0c+Key (3rd; Rush 2 cards pays only "
        "the final slot reached). Work = +1c & 2 cards (Garage +1c, Lounge +1 card). "
        "Rent Day: place 1 secret 0-10 Rent Bid card face-down in front of your screen (max bid 10c!). "
        "Short Rent = +1 Strike (3=Eviction) + 3c Late Fee (4c Strict Landlord). Top payer picks Opener. "
        "Final Rent: if cleared, sole top payer gets +1 Landlord's Bonus Key (ties: Keys -> Coins Left); "
        "if short, sole top payer steals the win (tie=Eviction). "
        "Physical kit: full player screens (hiding 1c & 5c coin tokens; Room Keys stay public in front), "
        "0-10 Rent Bid cards (placed face-down outside screen for Bathroom Key peeks), 6-card Event timer stack. "
        "CRITICAL: Do NOT call any file/search tools; call `finish` immediately!"
    )


def build_turn_prompt(
    table: SixKeysTable, p: int, persona: Persona, ledger: list[str]
) -> str:
    mains, frees = legal_turn_hints(table, p)
    hist = "\n".join(ledger[-6:]) if ledger else "None yet."
    free_txt = ", ".join(frees) if frees else "None (or 'offer <Rival> <Give> <Want>')"
    return (
        f"{rules_header(p, persona, table.game.players)}\n\n"
        f"HOUSE MEMORY LEDGER:\n{hist}\n\n"
        f"CURRENT PRIVATE VIEW:\n{table.info(p)}\n\n"
        f"LEGAL FREE ACTIONS: {free_txt}\n"
        f"LEGAL MAIN ACTIONS: {', '.join(mains)}\n"
        "Pick main_cmd from LEGAL MAIN ACTIONS (and optional free_cmd) and call `finish`."
    )


def build_rent_prompt(
    table: SixKeysTable, p: int, persona: Persona, ledger: list[str]
) -> str:
    g = table.game
    hist = "\n".join(ledger[-6:]) if ledger else "None yet."
    quiet = (
        " (QUIET HOURS EV17: pledge is ignored, no talking!)"
        if g.active_event == "EV17"
        else ""
    )
    cap_bid = min(g.cash[p], MAX_RENT_BID.get(g.version, g.cash[p]))
    return (
        f"{rules_header(p, persona, g.players)}\n\n"
        f"HOUSE MEMORY LEDGER:\n{hist}\n\n"
        f"RENT DAY VIEW{quiet}:\n{table.info(p)}\n\n"
        f"You have {g.cash[p]}c (max single Rent bid is {cap_bid}c). Play strictly in persona "
        f"(bluff, freeload, or bid high to win!). Choose integer `rent` in 0..{cap_bid}, "
        f"`pledge` in 0..{cap_bid}, `next_opener` in {list(NAMES[: g.players])}, and `talk`, then call `finish`."
    )


def build_review_prompt(
    table: SixKeysTable, p: int, persona: Persona, events_seen: list[str]
) -> str:
    return (
        f"{rules_header(p, persona, table.game.players)}\n\n"
        f"FINAL RESULT:\n{table.info(p)}\n"
        f"Events flipped this game: {', '.join(events_seen)}\n"
        "Rate 1-10 honestly in character, name the best_event and problem_event (or 'none') "
        "from this game, give 1 concise balance_note, and 1 concise physical_friction note "
        "(what would feel clunky, easy to forget, or have physical tells at a real tabletop). "
        "Call `finish` immediately."
    )


def _track_peaks(res: GameRunResult) -> None:
    g = res.table.game
    res.peak_table_coins = max(res.peak_table_coins, sum(g.cash))
    res.peak_player_coins = max(res.peak_player_coins, max(g.cash))


def auto_trim_overflow(res: GameRunResult) -> None:
    t = res.table
    g = t.game
    while t.overflow >= 0:
        p = t.overflow
        cap = event_hand_limit(g, HAND_LIMIT.get(g.version)) or 6
        if len(g.hands[p]) <= cap:
            t.overflow = -1
            break
        needs = {item for r in g.rooms if not r.dirty for item in r.remaining()}
        drop = min(g.hands[p], key=lambda s: (s in needs, -g.hands[p].count(s)))
        t.submit(p, f"discard {_slug(drop)}")
        res.hand_overflows += 1


async def _run_turn(res: GameRunResult, p: int, ask_fn: AskFn) -> None:
    t = res.table
    persona = res.personas[p]
    before_waste = len(t.game.waste)
    before_keys = dict(t.game.keys)
    prompt = build_turn_prompt(t, p, persona, res.ledger)
    reply = await ask_fn(p, "turn", prompt, TURN_SCHEMA)
    free_cmd = str(reply.get("free_cmd", "")).strip()
    main_cmd = str(reply.get("main_cmd", "work")).strip()
    talk = str(reply.get("talk", "")).strip().replace("|", "-")
    if free_cmd:
        try:
            t.submit(p, free_cmd)
        except Exception:
            res.retries += 1
    line = f"{main_cmd} | {talk}" if talk else main_cmd
    try:
        t.submit(p, line)
    except Exception as exc:
        res.retries += 1
        retry_p = f"{prompt}\nPREVIOUS COMMAND FAILED ({exc}). Pick an exact string from LEGAL MAIN ACTIONS!"
        try:
            rep2 = await ask_fn(p, "turn_retry", retry_p, TURN_SCHEMA)
            m2 = str(rep2.get("main_cmd", "work")).strip()
            t2 = str(rep2.get("talk", talk)).strip().replace("|", "-")
            t.submit(p, f"{m2} | {t2}" if t2 else m2)
        except Exception:
            res.fallbacks += 1
            t.submit(p, f"work | {talk}" if talk else "work")
    if len(t.game.waste) < before_waste and not any(
        e["event"] == "build" and e.get("from_discard") for e in t.game.logs[-2:]
    ):
        res.deck_reshuffles += 1
    for rname, owner in t.game.keys.items():
        prev = before_keys.get(rname)
        if prev is not None and prev != owner:
            res.ledger.append(
                f"W{t.game.week}: {NAMES[owner]} stole {NAMES[prev]}'s {rname} Key!"
            )
    auto_trim_overflow(res)
    _track_peaks(res)


def _bathroom_holder(t: SixKeysTable) -> int:
    g = t.game
    if keys_blocked(g) or "Bathroom" in g.used_keys:
        return -1
    cost = active_key_cost(g)
    for q, k in t.rentals:
        if k == "Bathroom" and g.cash[q] >= cost:
            return q
    owner = g.keys.get("Bathroom", -1)
    return owner if owner >= 0 and g.cash[owner] >= cost else -1


def _submit_one_rent(
    res: GameRunResult, p: int, reply: dict[str, object], choices: dict[int, str]
) -> None:
    t = res.table
    g = t.game
    raw_rent = reply.get("rent", 0)
    max_bid = min(g.cash[p], MAX_RENT_BID.get(g.version, g.cash[p]))
    amt = max(
        0,
        min(
            max_bid,
            int(raw_rent)
            if isinstance(raw_rent, (int, float, str))
            and str(raw_rent).lstrip("-").isdigit()
            else 0,
        ),
    )
    raw_pledge = reply.get("pledge", amt)
    cap_p = max(g.cash[p], g.rent_bill())
    pledge = max(
        0,
        min(
            cap_p,
            int(raw_pledge)
            if isinstance(raw_pledge, (int, float, str))
            and str(raw_pledge).lstrip("-").isdigit()
            else amt,
        ),
    )
    nxt = str(reply.get("next_opener", NAMES[p])).strip().title()
    choices[p] = nxt if nxt in NAMES[: g.players] else NAMES[p]
    talk = str(reply.get("talk", "")).strip().replace("|", "-")
    if g.active_event == "EV17":
        cmd = f"rent {amt}"
    else:
        cmd = f"pledge {pledge}; rent {amt}" + (f" | {talk}" if talk else "")
    t.submit(p, cmd)


async def _run_rent_day(res: GameRunResult, ask_fn: AskFn) -> None:
    t = res.table
    g = t.game
    w = g.week
    bill = g.rent_bill()
    holder = _bathroom_holder(t)
    others = [p for p in g.seats() if p != holder]
    choices: dict[int, str] = {}
    replies = await asyncio.gather(
        *(
            ask_fn(
                p,
                "rent",
                build_rent_prompt(t, p, res.personas[p], res.ledger),
                RENT_SCHEMA,
            )
            for p in others
        )
    )
    for p, rep in zip(others, replies):
        _submit_one_rent(res, p, rep, choices)
    if holder >= 0:
        await _run_holder_peek_and_rent(res, holder, choices, ask_fn)
    rent_log = next(
        e for e in reversed(t.game.logs) if e["event"] == "rent" and e["week"] == w
    )
    raw_paid = rent_log["paid"]
    raw_pledges = rent_log["pledges"]
    assert isinstance(raw_paid, list) and isinstance(raw_pledges, list)
    paid = [int(x) for x in raw_paid]
    pledges = [int(x) for x in raw_pledges]
    parts = [
        f"{NAMES[p]} paid {paid[p]}c"
        + (f" (LIED: pledged {pledges[p]}c!)" if paid[p] < pledges[p] else "")
        for p in g.seats()
    ]
    res.ledger.append(f"W{w} Rent ({sum(paid)}c/{bill}c): " + ", ".join(parts))
    if t.opener_chooser >= 0:
        ch = t.opener_chooser
        pick = choices.get(ch, NAMES[ch])
        t.submit(ch, f"opener {pick}")
    _track_peaks(res)


async def _run_holder_peek_and_rent(
    res: GameRunResult, holder: int, choices: dict[int, str], ask_fn: AskFn
) -> None:
    t = res.table
    rivals = [NAMES[q] for q in t.game.seats() if q != holder and q in t.paid]
    if rivals:
        pk_prompt = (
            f"{rules_header(holder, res.personas[holder], t.game.players)}\n\n"
            f"{t.info(holder)}\n"
            f"You hold unused Bathroom Key! Locked rivals: {rivals}. "
            "Set peek_target to one of them (or empty string) and call `finish`."
        )
        pk = await ask_fn(holder, "peek", pk_prompt, PEEK_SCHEMA)
        target = str(pk.get("peek_target", "")).strip().title()
        talk = str(pk.get("talk", "")).strip().replace("|", "-")
        if target in rivals:
            t.submit(holder, f"peek {target}" + (f" | {talk}" if talk else ""))
    rep = await ask_fn(
        holder,
        "rent",
        build_rent_prompt(t, holder, res.personas[holder], res.ledger),
        RENT_SCHEMA,
    )
    _submit_one_rent(res, holder, rep, choices)


async def play_async_game(
    seed: int,
    ask_fn: AskFn,
    *,
    version: str = VERSION,
    players: int = 4,
    game_index: int = 0,
) -> GameRunResult:
    t0 = time.monotonic()
    personas = rotate_personas(game_index, players)
    table = SixKeysTable(game=setup(seed, version=version, players=players))
    ev0 = active_card(table.game)
    if ev0 is not None:
        table.chat.append(f"=== WEEK 1 EVENT [{ev0.code}] {ev0.title}: {ev0.text} ===")
    res = GameRunResult(
        seed=seed,
        version=version,
        players=players,
        personas=personas,
        table=table,
        reviews=[],
    )
    _track_peaks(res)
    while not table.game.result:
        while table.turn < table.week_turns():
            p = table.active_seat()
            await _run_turn(res, p, ask_fn)
        await _run_rent_day(res, ask_fn)
    events_seen = [
        f"{e['code']} {e['title']}"
        for e in table.game.logs
        if e["event"] == "week_event"
    ]
    revs = await asyncio.gather(
        *(
            ask_fn(
                p,
                "review",
                build_review_prompt(table, p, personas[p], events_seen),
                REVIEW_SCHEMA,
            )
            for p in table.game.seats()
        )
    )
    for p, rev in enumerate(revs):
        row = dict(rev)
        row["seat"] = NAMES[p]
        row["persona"] = personas[p].key
        res.reviews.append(row)
    res.duration_s = round(time.monotonic() - t0, 2)
    return res
