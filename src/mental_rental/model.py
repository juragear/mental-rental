from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field, replace
from hashlib import sha256
from pathlib import Path
from typing import Any
from . import __version__

ROOT = Path(__file__).resolve().parents[2]
RULES = ROOT / "data/rulesets/mental_rental_ruleset.json"
SCENARIO = ROOT / "data/scenarios/phase1.json"
Data = dict[str, Any]


def canonical(value: object) -> str:
    return json.dumps(
        value,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
        allow_nan=False,
    )


def digest(value: object) -> str:
    return sha256(canonical(value).encode()).hexdigest()


def unique(pairs: list[tuple[str, Any]]) -> Data:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate JSON key")
    return result


def read(path: Path) -> Data:
    return json.loads(path.read_text(encoding="utf8"), object_pairs_hook=unique)


def indexed(rows: list[Data], key: str = "id") -> dict[str, Data]:
    return unique([(row[key], row) for row in rows])


def integer(n: int, minimum: int = 0) -> int:
    if type(n) is not int or n < minimum:
        raise ValueError(f"Expected integer >= {minimum}, got {n!r}")
    return n


@dataclass(frozen=True)
class Room:
    tag: str
    slots: int
    beds: int
    rent: int
    name: str


@dataclass(frozen=True)
class Card:
    id: str
    deck: str
    name: str
    price: int
    vp: int
    effect: Data
    slots: int = 0
    rooms: tuple[str, ...] = ()
    category: str = ""
    goal: Data = field(default_factory=dict)
    temporary: bool = False


@dataclass(frozen=True)
class Rules:
    config: dict[str, int]
    rooms: dict[str, Room]
    cards: dict[str, Card]
    excluded: tuple[str, ...]
    version: str
    hash: str
    scenario: Data


def definition(
    row: Data, deck: str, events: dict[str, Data], rooms: dict[str, Room]
) -> Card:
    key = row["id"]
    if deck == "opportunities":
        goal = row["goal"]
        event = events[row["event_key"]]
        predicate = goal["predicate"]
        if predicate.get("room") and predicate["room"] not in rooms:
            raise ValueError(key)
        return Card(
            key,
            deck,
            event["name"],
            integer(event["cost"]),
            integer(goal["vp"]),
            event["effect"],
            goal=predicate,
            temporary=event["expires"] == "Month end",
        )
    targets = tuple(row["allowed_rooms"])
    if not targets or any(t not in rooms for t in targets):
        raise ValueError(key)
    return Card(
        key,
        deck,
        row["name"],
        integer(row["cost"]),
        integer(row["vp"]),
        row["effect"],
        integer(row["slots"], 1),
        targets,
        row["type"],
    )


def supported(card: Card) -> bool:
    if card.deck == "furnishings":
        return (
            card.category == "Décor" and card.effect["op"] == "score_installed_decor"
        ) or (
            card.category == "Amenity"
            and card.effect["op"] in ("income", "work_bonus", "add_beds")
        )
    return card.effect["op"] in (
        "work_bonus",
        "discount",
        "income",
        "income_by_rooms",
    ) and card.goal["op"] in (
        "control_room",
        "own_item_in_room",
        "own_alongside_other",
        "control_communal_rooms",
        "own_items",
        "cash_and_amenities",
    )


def validate_territory(
    cfg: Data, rooms: dict[str, Room], cards: dict[str, Card]
) -> None:
    triggers = {
        "Play",
        "Work",
        "Event",
        "Draw",
        "Last action",
        "Early shift",
        "Late shift",
        "Low cash",
        "Costly install",
    }
    if (
        len(rooms) != 9
        or not cfg["keys"].keys() <= rooms.keys()
        or not set(cfg["keys"].values()) <= triggers
    ):
        raise ValueError("Invalid room triggers")
    if not cfg["decor"].keys() <= {c.id for c in cards.values() if c.rooms} or not set(
        cfg["decor"].values()
    ) <= {"Shared", "Pair", "Neighbour", "Control", "Full"}:
        raise ValueError("Invalid decor")
    integer(cfg["reward"], 1)
    for name in ("fee", "adjacent", "memory"):
        integer(cfg[name])


UTILITY_OPS = {
    "F06": "income",
    "F07": "study",
    "F09": "freelance",
    "F10": "safe",
    "F16": "catering",
    "F17": "work_bonus",
    "F18": "pantry",
    "F19": "recipe",
    "F20": "freezer",
    "F27": "projector",
    "F28": "console",
    "F29": "notice",
    "F30": "sound",
    "F36": "bench",
    "F38": "storage",
    "F39": "repair",
    "F47": "iron",
    "F48": "rack",
    "F49": "cabinet",
    "F50": "barber",
}
DECOR_IDS = {f"F{10 * i + j:02}" for i in range(5) for j in range(1, 6)}


def validate_powers(run: Data, rooms: dict[str, Room]) -> None:
    cfg = run["powers"]
    if (
        set(cfg["decor"]) != DECOR_IDS
        or {k: v["op"] for k, v in cfg["utility"].items()} != UTILITY_OPS
    ):
        raise ValueError("Unknown furnishing powers")
    if (
        set(run["furnishings"]) != DECOR_IDS | UTILITY_OPS.keys()
        or set(cfg["rooms"]) != rooms.keys()
        or set(run["territory"]["keys"]) != rooms.keys()
    ):
        raise ValueError("Incomplete house powers")
    for texts in (
        cfg["decor"].values(),
        [v["text"] for v in cfg["utility"].values()],
        [v["text"] for v in cfg["rooms"].values()],
    ):
        if not all(texts) or len(set(texts)) != len(texts):
            raise ValueError("Missing or duplicate power")


def edition(card: Card, run: Data, copies: int) -> tuple[Card, int]:
    if "powers" in run and card.deck == "furnishings":
        if card.id in DECOR_IDS:
            return replace(card, effect=dict(op="decor", condition=card.id)), 2
        op = UTILITY_OPS[card.id]
        return replace(
            card,
            effect=dict(op=op, amount=1)
            if op in ("income", "work_bonus")
            else dict(op=op),
        ), 1
    if not supported(card):
        raise ValueError(f"Unsupported card or side {card.id}")
    return card, copies


def load_rules(
    path: Path = RULES, scenario: Path = SCENARIO, wage: int | None = None
) -> Rules:
    raw, run = read(path), read(scenario)
    if raw["format_version"] != 1 or raw["version"] != "0.1.1-experiment.1":
        raise ValueError("Unsupported ruleset edition")
    if wage is not None:
        raw["config"]["work_wage"] = integer(wage, 1)
    config = {k: integer(v) for k, v in raw["config"].items()}
    for name in (
        "work_wage",
        "lease_months",
        "rounds_per_month",
        "player_count",
        "eviction_strikes",
    ):
        integer(config[name], 1)
    rooms = {
        k: Room(
            v["tag"],
            integer(v["slots"], 1),
            integer(v["beds"]),
            integer(v["rent"]),
            v["name"],
        )
        for k, v in indexed(raw["rooms"]).items()
    }
    if "powers" in run:
        validate_powers(run, rooms)
    seats = run["seats"]
    if len(set(seats)) != len(seats) or len(seats) != config["player_count"]:
        raise ValueError("Invalid seating")
    events = indexed(raw["events"], "key")
    cards: dict[str, Card] = {}
    excluded = []
    for deck in ("furnishings", "opportunities"):
        rows = indexed(raw[deck])
        if len(set(run[deck])) != len(run[deck]) or set(run[deck]) - rows.keys():
            raise ValueError(f"Invalid selection for {deck}")
        for key, row in rows.items():
            card = definition(row, deck, events, rooms)
            copies = integer(row["copies"], 1)
            if key not in run[deck]:
                excluded.append(key)
                continue
            card, copies = edition(card, run, copies)
            for i in range(1, copies + 1):
                cards[f"{key}#{i}"] = card
        if (
            sum(c.deck == deck for c in cards.values())
            < len(seats) * config["starting_" + deck]
        ):
            raise ValueError(f"Short opening deck {deck}")
    if "territory" in run:
        validate_territory(run["territory"], rooms, cards)
    return Rules(
        config, rooms, cards, tuple(excluded), raw["version"], digest(raw), run
    )


@dataclass
class Streams:
    seed: int
    counters: dict[str, int] = field(default_factory=dict)

    def pick(self, label: str, n: int) -> int:
        integer(n, 1)
        while True:
            index = self.counters.get(label, 0)
            self.counters[label] = index + 1
            value = int(digest(["mr-stream-v1", self.seed, 0, label, index]), 16)
            if value < (2**256 // n) * n:
                return value % n

    def shuffle(self, label: str, items: list[str]) -> None:
        for i in range(len(items) - 1, 0, -1):
            j = self.pick(label, i + 1)
            items[i], items[j] = items[j], items[i]


@dataclass
class Player:
    room: str
    cash: int
    rent: int
    hand: list[str] = field(default_factory=list)
    banked: list[str] = field(default_factory=list)


@dataclass
class State:
    game_id: str
    streams: Streams
    order: list[str]
    players: dict[str, Player]
    decks: dict[str, list[str]]
    discards: dict[str, list[str]]
    installed: dict[str, tuple[str, str]] = field(default_factory=dict)
    active_events: list[str] = field(default_factory=list)
    month: int = 1
    round: int = 1
    seat: int = 0
    used: bool = False
    reclaimed: bool = False
    strikes: int = 0
    status: str = "running"
    winner: str | None = None
    sequence: int = 0
    talk: Data = field(default_factory=dict)
    actions: dict[str, int] = field(default_factory=dict)
    layout: list[str] = field(default_factory=list)
    spent_keys: list[str] = field(default_factory=list)
    distrust: dict[str, int] = field(default_factory=dict)
    memory: Data = field(default_factory=dict)
    permissions: dict[str, str] = field(default_factory=dict)

    @property
    def active(self) -> str | None:
        if self.status != "running" or self.seat == len(self.order):
            return None
        return self.order[(self.month - 1 + self.seat) % len(self.order)]

    def hash(self) -> str:
        values = asdict(self)
        # Preserve hashes for Phase 2 recordings.
        return digest(
            {
                k: v
                for k, v in values.items()
                if v
                or k
                not in (
                    "talk",
                    "permissions",
                    "actions",
                    "layout",
                    "spent_keys",
                    "distrust",
                    "memory",
                )
            }
        )


def manifest(r: Rules, seed: int) -> Data:
    return dict(
        engine=__version__,
        ruleset=r.version,
        ruleset_hash=r.hash,
        seed=seed,
        config=r.config,
        scenario=r.scenario,
        excluded=r.excluded,
        streams="mr-stream-v1",
    )


def setup(r: Rules, seed: int) -> State:
    rng = Streams(integer(seed))
    seats = r.scenario["seats"]
    first = rng.pick("starter", len(seats))
    order = seats[first:] + seats[:first]
    bedrooms = sorted(k for k, v in r.rooms.items() if v.tag == "Bedroom")
    rng.shuffle("rooms", bedrooms)
    players = {
        p: Player(room, r.config["starting_cash"], r.rooms[room].rent)
        for p, room in zip(order, bedrooms, strict=True)
    }
    decks = {}
    for deck in ("furnishings", "opportunities"):
        reserve = (
            r.scenario.get("combo", {}).get("reserve", [])
            if deck == "opportunities"
            else []
        )
        pile = sorted(
            i for i, c in r.cards.items() if c.deck == deck and i not in reserve
        )
        rng.shuffle(deck, pile)
        for _ in range(r.config["starting_" + deck]):
            for p in order:
                players[p].hand.append(pile.pop(0))
        if reserve:
            tail = list(reserve)
            Streams(seed).shuffle("reserve", tail)
            pile.extend(tail)
        decks[deck] = pile
    actions = {}
    if "household" in r.scenario:
        cfg = r.scenario["household"]
        bill = integer(cfg["rent"], 1)
        for p, v in players.items():
            v.rent = bill // len(players)  # bot budgeting estimate only
            actions[p] = r.config["rounds_per_month"]
        for card in r.cards.values():
            if card.goal:
                integer(cfg["event_tokens"][card.id], 0 if "combo" in r.scenario else 1)
    layout = []
    if "territory" in r.scenario:
        layout = sorted(r.rooms)
        Streams(seed).shuffle("room-tiles-v1", layout)
    return State(
        digest(manifest(r, seed)),
        rng,
        order,
        players,
        decks,
        {d: [] for d in decks},
        actions=actions,
        layout=layout,
    )
