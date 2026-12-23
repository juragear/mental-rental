"""Bedroom workshop v1. Every installed piece supplies one symbol per visit.

Recipes on furniture work only in your bedroom. A goal is a one-shot recipe
from your hand. Supply and demand never match on the same card.
"""

from dataclasses import dataclass, replace

from .variety_print import VARIETY_EDITIONS, PRINT


VERSION = "bedroom-cards-1"


@dataclass(frozen=True)
class Fixture:
    name: str
    slots: int
    price: int
    places: tuple[str, ...]
    supplies: str
    needs: str = ""
    vp: int = 0
    cash: int = 0
    draws: int = 0


HOME = ("home",)
KITCHEN = ("R05",)
LOUNGE = ("R06",)
GARAGE = ("R09",)
WASH = ("R07", "R08")

# A shared installation supplies its symbol to any visitor. Put a flexible
# piece in your bedroom instead to keep its supply and unlock its recipe.
CARDS: dict[str, Fixture] = {
    "F01": Fixture("Monstera", 1, 1, HOME + LOUNGE, "Fresh", "Gear", vp=1),
    "F02": Fixture("Reading lamp", 1, 2, HOME, "Focus", "Coffee", vp=1),
    "F03": Fixture("Art print", 1, 4, HOME + LOUNGE, "Fun", "Focus", vp=1, cash=1),
    "F04": Fixture("Woven rug", 2, 3, HOME + LOUNGE, "Fresh", "Fun", vp=1),
    "F05": Fixture("Vintage dresser", 2, 5, HOME, "Focus", "Gear", vp=1, draws=1),
    "F06": Fixture("PC", 2, 2, HOME, "Fun", "Coffee", cash=5),
    "F07": Fixture("Bookshelf", 1, 2, HOME + LOUNGE, "Focus", "Fresh", vp=1),
    "F09": Fixture("Writing desk", 1, 2, HOME, "Focus", "Coffee", vp=1),
    "F10": Fixture("Bedside safe", 1, 2, HOME, "Gear", "Focus", cash=4),
    "F11": Fixture("Herb pots", 1, 1, HOME + KITCHEN, "Fresh", "Focus", cash=3),
    "F12": Fixture("Copper pans", 1, 2, KITCHEN, "Gear"),
    "F13": Fixture("Tile mural", 1, 4, HOME + KITCHEN, "Fun", "Gear", vp=1, cash=1),
    "F14": Fixture("Breakfast bar", 2, 3, KITCHEN, "Coffee"),
    "F15": Fixture("Oak table", 2, 5, HOME + KITCHEN, "Focus", "Fun", vp=1, draws=1),
    "F16": Fixture("Meal prep station", 1, 2, KITCHEN, "Fresh"),
    "F17": Fixture("Coffee maker", 1, 2, HOME + KITCHEN, "Coffee", "Fresh", cash=4),
    "F18": Fixture("Pantry", 1, 2, KITCHEN, "Coffee"),
    "F19": Fixture("Recipe file", 1, 2, HOME + KITCHEN, "Focus", "Fresh", draws=1),
    "F20": Fixture("Freezer", 2, 2, KITCHEN, "Fresh"),
    "F21": Fixture("Framed poster", 1, 1, HOME + LOUNGE, "Fun", "Gear", vp=1),
    "F22": Fixture("Floor lamp", 1, 2, HOME + LOUNGE, "Focus", "Fun", vp=1),
    "F23": Fixture("Record wall", 1, 4, HOME + LOUNGE, "Fun", "Gear", vp=1, cash=1),
    "F24": Fixture("Plush sofa", 2, 3, LOUNGE, "Coffee"),
    "F25": Fixture(
        "Wall tapestry", 2, 5, HOME + LOUNGE, "Focus", "Fresh", vp=1, draws=1
    ),
    "F27": Fixture("Projector", 2, 2, LOUNGE, "Fun"),
    "F28": Fixture("Games console", 1, 2, HOME + LOUNGE, "Fun", "Focus", vp=1),
    "F29": Fixture("Noticeboard", 1, 2, HOME + LOUNGE, "Focus", "Gear", cash=4),
    "F30": Fixture("Sound system", 2, 2, LOUNGE, "Fun"),
    "F31": Fixture("Enamel sign", 1, 1, HOME + GARAGE, "Fun", "Focus", cash=3),
    "F32": Fixture("Tool display", 1, 2, HOME + GARAGE, "Gear", "Focus", cash=4),
    "F33": Fixture("Neon sign", 1, 4, HOME + GARAGE, "Fun", "Coffee", vp=1, cash=1),
    "F34": Fixture("Vintage bike", 2, 3, HOME + GARAGE, "Gear", "Fresh", vp=1),
    "F35": Fixture("Surfboard rack", 2, 5, HOME + GARAGE, "Gear", "Fun", vp=1, draws=1),
    "F36": Fixture("Power tools", 2, 2, GARAGE, "Gear"),
    "F38": Fixture("Storage rack", 1, 2, HOME + GARAGE, "Gear", "Focus", draws=1),
    "F39": Fixture("Bike stand", 2, 2, GARAGE, "Gear"),
    "F41": Fixture("Orchid", 1, 1, HOME + WASH, "Fresh", "Focus", vp=1),
    "F42": Fixture("Linen set", 1, 2, HOME + WASH, "Fresh", "Gear", vp=1),
    "F43": Fixture("Round mirror", 1, 4, HOME + WASH, "Focus", "Fresh", vp=1, cash=1),
    "F44": Fixture("Washstand", 2, 3, WASH, "Fresh"),
    "F45": Fixture("Mosaic panel", 2, 5, HOME + WASH, "Fun", "Fresh", vp=1, draws=1),
    "F47": Fixture("Steam iron", 1, 2, ("R08",), "Gear"),
    "F48": Fixture("Drying rack", 1, 2, ("R08",), "Fresh"),
    "F49": Fixture("Bathroom cabinet", 1, 2, ("R07",), "Gear"),
    "F50": Fixture("Barber chair", 2, 2, ("R07",), "Fresh"),
    "O04": Fixture("All-nighter", 0, 0, (), "", "Coffee", vp=2),
    "O07": Fixture("Movie marathon", 0, 0, (), "", "Fun", vp=2),
    "O08": Fixture("Bathroom makeover", 0, 0, (), "", "Gear", vp=2),
    "O18": Fixture("Move-out clean", 0, 0, (), "", "Fresh", vp=2),
    "O21": Fixture("Meal plan", 0, 0, (), "", "Focus", vp=2),
    "O36": Fixture("House party", 0, 0, (), "", "Fun", vp=2),
    "O39": Fixture("Flat-pack rescue", 0, 0, (), "", "Gear", vp=2),
    "O50": Fixture("Freelance deadline", 0, 0, (), "", "Focus", vp=2),
}


def _copies() -> list[str]:
    """Keep Open House's two copies of each non-luxury décor design."""
    doubles = {
        "F01",
        "F02",
        "F03",
        "F04",
        "F11",
        "F12",
        "F13",
        "F14",
        "F21",
        "F22",
        "F23",
        "F24",
        "F31",
        "F32",
        "F33",
        "F34",
        "F41",
        "F42",
        "F43",
        "F44",
    }
    return [
        f"{code}#{n}"
        for code in CARDS
        if code.startswith("F")
        for n in range(1, 3 if code in doubles else 2)
    ]


FURNITURE = _copies()
GOALS = [f"{code}#1" for code in CARDS if code.startswith("O")] + ["O18#2", "O36#2"]
_INSTANCES = {key: CARDS[key.split("#")[0]] for key in FURNITURE + GOALS}


_SOFA = replace(CARDS["F24"], supplies="Fun")
_COFFEE_BREAK = replace(CARDS["O04"], name="Coffee break", vp=0, cash=4)


@dataclass(frozen=True)
class Company:
    """Extra payouts when together, ordered as points, dollars, cards."""

    partner: tuple[int, int, int]
    bonus: tuple[int, int, int] = (0, 0, 0)


# Only the second visitor activates. Furniture adds the same bonus for both.
_SHARE_BOOKS = Company((0, 0, 1), (0, 0, 1))
_SAVE_ONE = Company((0, 1, 0), (0, 1, 0))
_SAVE_TWO = Company((0, 2, 0), (0, 2, 0))
COMPANY = {
    "F02": _SHARE_BOOKS,  # Reading lamp
    "F04": _SAVE_ONE,  # Woven rug
    "F07": _SHARE_BOOKS,  # Bookshelf
    "F09": _SAVE_TWO,  # Writing desk
    "F11": _SAVE_TWO,  # Herb pots
    "F15": _SAVE_ONE,  # Oak table
    "F28": Company((1, 0, 0), (1, 0, 0)),  # Games console
    "F29": _SAVE_TWO,  # Noticeboard
    "F34": _SAVE_TWO,  # Vintage bike
    "F42": _SAVE_ONE,  # Linen set
    "O04": Company((0, 4, 0)),  # Coffee break
    "O07": Company((0, 0, 1)),  # Movie marathon
    "O08": Company((1, 0, 0)),  # Bathroom makeover
    "O18": Company((0, 2, 0)),  # Move-out clean
    "O21": Company((0, 2, 0)),  # Meal plan
    "O36": Company((2, 0, 0)),  # House party
    "O39": Company((0, 3, 0)),  # Flat-pack rescue
    "O50": Company((0, 3, 0)),  # Freelance deadline
}


# Links changes only printed recipes. The same symbol can now open a second
# line of play in the bedroom or a better-paid but contestable public route.
FLEX_EDITIONS = ("visit", "tradein")
LINK_EDITIONS = ("links", "links2", *FLEX_EDITIONS)
SOCIAL_EDITIONS = ("company", *LINK_EDITIONS)
AGENT_EDITIONS = (*SOCIAL_EDITIONS, *VARIETY_EDITIONS)
VISIT_EDITIONS = (*FLEX_EDITIONS, *VARIETY_EDITIONS)
CREDIT_EDITIONS = ("tradein", *VARIETY_EDITIONS)
LINKS = {
    "F01": replace(CARDS["F01"], needs="Focus", vp=0, cash=4),
    "F06": replace(CARDS["F06"], vp=1, cash=3),
    "F09": replace(CARDS["F09"], supplies="Gear", needs="Focus"),
    "F11": replace(CARDS["F11"], needs="Coffee", vp=1, cash=0),
    "F19": replace(CARDS["F19"], vp=1),
    "F29": replace(CARDS["F29"], vp=1, cash=0),
    "F31": replace(CARDS["F31"], needs="Gear", cash=4),
    "F32": replace(CARDS["F32"], vp=1, cash=2),
    "F38": replace(CARDS["F38"], vp=1),
    "O04": replace(_COFFEE_BREAK, vp=1),
}
LINK_TITLES = {
    "F01": "Sell cuttings",
    "F06": "Finish a freelance job",
    "F09": "Submit a manuscript",
    "F11": "Host a garden brunch",
    "F19": "Test a new recipe",
    "F29": "Organise a repair café",
    "F31": "Advertise a garage sale",
    "F32": "Rent out the tools",
    "F38": "Sort the spare parts",
    "O04": "Run a pop-up café",
}


# Second printing. Lower the combined cash and VP payouts, with identical
# sources, requirements, event eligibility, base VP and installation costs.
LEAN_LINKS = {
    **LINKS,
    "F06": replace(LINKS["F06"], cash=1),
    "F32": replace(LINKS["F32"], cash=1),
    "O04": replace(LINKS["O04"], cash=2),
}
LEAN_COMPANY = {
    **COMPANY,
    "F11": _SAVE_ONE,
    "O04": Company((0, 2, 0)),
    "F29": _SAVE_ONE,
}

# Variety resolves contextual choices on the staged turn. Never inherit a static reward.
VARIETY = {
    k: replace(LEAN_LINKS.get(k[:3], base), name=PRINT[k][0], vp=0, cash=0, draws=0)
    for k, base in _INSTANCES.items()
}


def social_effect(key: str, edition: str) -> Company | None:
    if edition not in SOCIAL_EDITIONS:
        raise ValueError("Unknown social edition")
    catalog = LEAN_COMPANY if edition in ("links2", *FLEX_EDITIONS) else COMPANY
    return catalog.get(key[:3])


def get_card(key: str, edition: str = "base") -> Fixture:
    if edition not in EDITIONS:
        raise ValueError("Unknown card edition")
    if key not in _INSTANCES:
        raise ValueError(f"Unknown physical card {key}")
    if edition in VARIETY_EDITIONS:
        return VARIETY[key]
    card = _INSTANCES[key]
    if edition in LINK_EDITIONS:
        cards = LEAN_LINKS if edition in ("links2", *FLEX_EDITIONS) else LINKS
        return cards.get(key[:3], card)
    if edition == "company" and card is CARDS["O04"]:
        return _COFFEE_BREAK
    return _SOFA if edition == "kitchen" and card is CARDS["F24"] else card


COMMUNAL_VERSION = "bedroom-cards-2"
EDITIONS = {
    "base": VERSION,
    "communal": COMMUNAL_VERSION,
    "kitchen": "kitchen-coffee-1",
    "company": "company-1",
    "links": "links-1",
    "links2": "links-2",
    "visit": "visit-1",
    "tradein": "tradein-1",
    "variety": "variety-1",
    "adaptive": "adaptive-1",
    "pairs": "pairs-1",
    "bonus": "bonus-1",
    "icon": "icon-1",
    "social7": "social7-1",
    "weeks": "weeks-1",
    "weeks20": "weeks20-1",
    "initiative": "initiative-1",
}

# The VP marked with a shared-room icon on these cards comes from public supplies.
SHARED_POINT = frozenset(
    "F03 F05 F13 F15 F23 F25 F33 F35 F43 F45 O04 O07 O08 O18 O21 O36 O39 O50".split()
)
PRIVATE = {
    CARDS[code]: (CARDS[code].vp - 1, CARDS[code].cash, CARDS[code].draws)
    for code in SHARED_POINT
}


# The same public-star marking as Communal. At home use the cash or draw.
PRIVATE.update(
    {
        c: (0, c.cash, c.draws)
        for deck in (LINKS, LEAN_LINKS)
        for c in (deck[k] for k in ("F06", "F19", "F32", "F38"))
    }
)


def reward(c: Fixture, shared_source: bool, edition: str) -> tuple[int, int, int]:
    """A card's printed result, adjusted only for its marked point on a private visit."""
    if edition in VARIETY_EDITIONS:
        raise ValueError("Variety needs the actual room and player choices")
    if edition not in EDITIONS:
        raise ValueError("Unknown card edition")
    if edition in SOCIAL_EDITIONS and not shared_source and not c.slots:
        return 0, 0, 0
    if (
        not shared_source
        and edition in ("communal", "kitchen", *SOCIAL_EDITIONS)
        and c in PRIVATE
    ):
        return PRIVATE[c]
    return c.vp, c.cash, c.draws
