"""Behind Closed Doors item catalogue. Each plan's word order prints left to right."""

from collections import Counter
from dataclasses import dataclass

Rooms = tuple[tuple[tuple[str, str], ...], ...]
ACTIVITIES: Rooms = (
    (
        ("Movie Night", "DVD popcorn projector"),
        ("Open Mic", "guitar speakers mic"),
        ("Photo Booth", "camera lights blanket"),
    ),
    (
        ("Pizza Night", "pizza drinks speakers"),
        ("Poker Night", "cards drinks popcorn"),
        ("Cooking Show", "mic camera pizza"),
    ),
    (
        ("Outdoor Cinema", "DVD projector blanket"),
        ("Picnic", "blanket cards pizza"),
        ("Open Air Gig", "guitar lights drinks"),
    ),
    (
        ("Home Movies", "projector camera popcorn"),
        ("Magic Show", "cards mic lights"),
        ("Guitar Class", "guitar speakers DVD"),
    ),
)
LABELS = {
    "DVD": "DVD",
    "blanket": "Blanket",
    "camera": "Camera",
    "cards": "Playing cards",
    "drinks": "Drinks",
    "guitar": "Guitar",
    "lights": "Fairy lights",
    "mic": "Microphone",
    "pizza": "Pizza",
    "popcorn": "Popcorn",
    "projector": "Projector",
    "speakers": "Speakers",
}


@dataclass(frozen=True)
class Rules:
    version: str
    rooms: Rooms
    copies: int
    target: int = 20
    weeks: int = 10
    placements: int = 1
    rent_loss: int = 0
    laps: int = 1
    hand: int = 5
    twists: bool = False
    all_theft: bool = False
    theft_cash: int = 8

    def __post_init__(self) -> None:
        if self.twists and self.rooms != CROSS_ROOMS:
            raise ValueError("Use the Double Cross deck")
        if len(self.rooms) != 4 or not all(self.rooms):
            raise ValueError("Each of four rooms needs an activity")
        recipes = [items.split() for room in self.rooms for _, items in room]
        for recipe in recipes:
            if len(recipe) != 3 or len(set(recipe)) != 3 or set(recipe) - LABELS.keys():
                raise ValueError("Each activity needs three distinct supported items")
        values = (
            self.target,
            self.weeks,
            self.placements,
            self.copies,
            self.laps,
            self.hand,
        )
        if not all(type(n) is int and n > 0 for n in values) or self.placements > 3:
            raise ValueError("Use positive whole counts and at most three placements")
        if self.rent_loss not in (0, 1) or type(self.rent_loss) is not int:
            raise ValueError("Only the single point loss is supported")
        if len(self.items()) * self.copies < 4 * self.hand:
            raise ValueError("Too few cards to deal four hands")

    def items(self) -> list[str]:
        return sorted(
            {s for room in self.rooms for _, items in room for s in items.split()}
        )


def item_uses(rooms: Rooms) -> Counter[str]:
    return Counter(s for room in rooms for _, recipe in room for s in recipe.split())


HOUSE = Rules("bedroom-2", ACTIVITIES, 6, target=30, placements=3, hand=6)


# Name, three physical cards, alternate outcome, theft, cash pot.
DOUBLE_CROSS = (
    (
        ("Movie Night", "DVD popcorn projector", "Leaked Footage", 3, 8),
        ("Open Mic", "guitar speakers mic", "Public Roast", 4, 0),
        ("Photo Booth", "camera lights popcorn", "Sell the Outtakes", 2, 12),
    ),
    (
        ("Pizza Night", "pizza drinks speakers", "Fake Delivery Fee", 2, 12),
        ("Poker Night", "cards drinks camera", "Rigged Game", 3, 8),
        ("Midnight Snacks", "popcorn pizza drinks", "Fridge Raid", 4, 0),
    ),
    (
        ("Outdoor Cinema", "DVD projector blanket", "Bootleg Tickets", 2, 12),
        ("Garden Games", "cards blanket lights", "Stack the Deck", 4, 0),
        ("Campout", "blanket lights guitar", "Steal the Spotlight", 3, 8),
    ),
    (
        ("Home Movies", "DVD camera projector", "Scandalous Edit", 4, 0),
        ("Talent Show", "guitar cards mic", "Bribe the Judges", 2, 12),
        ("Pizza Podcast", "mic speakers pizza", "Hot Gossip", 3, 8),
    ),
)
TWISTS = {
    name: (title, take, cash)
    for room in DOUBLE_CROSS
    for name, _, title, take, cash in room
}
CROSS_ROOMS: Rooms = tuple(
    tuple((name, items) for name, items, *_ in room) for room in DOUBLE_CROSS
)
CROSS = Rules(
    "bedroom-3",
    CROSS_ROOMS,
    6,
    target=30,
    placements=3,
    hand=6,
    twists=True,
    theft_cash=6,
)

# A positive value is a bank reward, a negative value transfers from one rival.
OPTIONS = {
    "Open Mic": "Encore",
    "Midnight Snacks": "Feed the House",
    "Garden Games": "Backyard Olympics",
    "Home Movies": "Festival Premiere",
    "Photo Booth": "Paid Portraits",
    "Pizza Night": "Sell by the Slice",
    "Outdoor Cinema": "Ticket Sales",
    "Talent Show": "Pass the Hat",
}


def alternative(rules: Rules, name: str) -> tuple[str, int, int]:
    if not rules.twists:
        raise ValueError("No alternate outcome")
    title, amount, cash = TWISTS[name]
    if rules.all_theft or amount == 3:
        return title, -amount, cash if rules.all_theft else rules.theft_cash
    return OPTIONS[name], 6 if cash == 0 else 4, cash
