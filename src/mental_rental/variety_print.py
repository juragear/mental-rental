"""Per-copy Variety 1 printing. Physical IDs, prices, slots and symbols stay stable."""

from typing import NamedTuple

PRINT: dict[str, tuple[str, str]] = {
    "F01#1": (
        "Monstera",
        "Take $3, or give the other visitor a Fresh furnishing from your hand for 1 VP and $3.",
    ),
    "F01#2": (
        "Propagation jars",
        "Draw one furnishing. If its main symbol is already in your bedroom, reveal it for 1 VP.",
    ),
    "F02#1": (
        "Reading lamp",
        "Draw two and keep one. The other visitor may buy the spare from you for $1. Discard it if unsold.",
    ),
    "F02#2": (
        "Study timer",
        "Take $2. If you’re alone in a shared room, also score 1 VP.",
    ),
    "F03#1": (
        "Art print",
        "Score 1 VP. If the other visitor has Fun in their bedroom, they may pay you $2 to score 1 VP too.",
    ),
    "F03#2": (
        "Portrait easel",
        "Take $4, or give the other visitor $2 from your pocket to score 2 VP.",
    ),
    "F04#1": (
        "Woven rug",
        "Take $1 per occupied slot in your bedroom. If you have company, also score 1 VP.",
    ),
    "F04#2": (
        "Dance mat",
        "Score 1 VP. If you and the other visitor have the same number of occupied bedroom slots, you both draw one.",
    ),
    "F05#1": (
        "Vintage dresser",
        "Score 1 VP. You may exchange a furnishing from your hand for the top discard if it’s a furnishing.",
    ),
    "F06#1": ("PC", "Take $5, or spend $1 to score 1 VP and draw a furnishing."),
    "F07#1": (
        "Bookshelf",
        "Draw one. You and the other visitor may swap a furnishing from each hand to score 1 VP apiece.",
    ),
    "F09#1": (
        "Writing desk",
        "Score 1 VP. Take $3 extra if a second piece here supplies Coffee.",
    ),
    "F10#1": ("Bedside safe", "Take $4, or pay the bank $4 to score 2 VP."),
    "F11#1": (
        "Herb pots",
        "Score 1 VP. If you have company, split $3 from the bank however you like between you.",
    ),
    "F11#2": (
        "Brunch cart",
        "Take $2. The other visitor may buy brunch from you for $1 to earn you both 1 VP.",
    ),
    "F13#1": (
        "Tile mural",
        "Score 1 VP. If the piece you used as a supply fills two slots, also draw one.",
    ),
    "F13#2": ("Magnetic spice rack", "Take $2 per different main symbol in this room."),
    "F15#1": (
        "Oak table",
        "Score 1 VP. If the other visitor buys a two-slot furnishing from you at an agreed price, you both get $2.",
    ),
    "F17#1": (
        "Coffee maker",
        "Alone, take $4. With company, the other visitor picks $4 or 1 VP. You get what’s left.",
    ),
    "F19#1": (
        "Recipe file",
        "Score 1 VP. Reveal a furnishing from your hand that fits an empty space here to draw one.",
    ),
    "F21#1": (
        "Framed poster",
        "Take $2, or discard a Fun furnishing from your hand for 1 VP and $2.",
    ),
    "F21#2": (
        "Ticket stub collection",
        "Take $3, or sell the other visitor a Fun furnishing at an agreed price for 1 VP on top.",
    ),
    "F22#1": (
        "Floor lamp",
        "Score 1 VP. With company, each of you may discard one furnishing to draw one.",
    ),
    "F22#2": (
        "Shadow theatre",
        "Take $3. If a different piece here also supplies Focus, score 1 VP too.",
    ),
    "F23#1": (
        "Record wall",
        "Score 1 VP. With company, each of you earns $1 per Fun furnishing in your own bedroom.",
    ),
    "F23#2": (
        "DJ decks",
        "Take $4, or discard a furnishing matching a symbol in the other visitor’s bedroom for 2 VP.",
    ),
    "F25#1": (
        "Wall tapestry",
        "Score 1 VP. Take $3 more if your bedroom and the shared room together show at least three main symbols.",
    ),
    "F28#1": (
        "Games console",
        "Score 1 VP, or agree to pay $1 each to the bank for 2 VP each.",
    ),
    "F29#1": (
        "Noticeboard",
        "Take $2, or sell a furnishing from your hand to any housemate at an agreed price and score 1 VP.",
    ),
    "F31#1": (
        "Enamel sign",
        "Take $3, or discard a furnishing from your hand for its printed price plus $2.",
    ),
    "F31#2": (
        "Chalkboard sign",
        "Take $2. Name a symbol, then reveal and keep the top furnishing. A correct guess earns 1 VP.",
    ),
    "F32#1": (
        "Tool display",
        "Take $2. The other visitor may pay you $2 for a draw and 1 VP.",
    ),
    "F32#2": (
        "Workbench",
        "Take $3, or discard a one-slot and a two-slot furnishing from your hand for 2 VP.",
    ),
    "F33#1": (
        "Neon sign",
        "Score 1 VP. Take $2 if this is the only Fun furnishing in your bedroom.",
    ),
    "F33#2": (
        "Photo booth",
        "Take $3, or score 1 VP each if you and the other visitor have a matching bedroom symbol.",
    ),
    "F34#1": (
        "Vintage bike",
        "Score 1 VP. If you’re the first visitor, you may deliver a furnishing from hand to anyone for $3 from the bank.",
    ),
    "F34#2": (
        "Cargo bike",
        "Take $4, or give the other visitor a two-slot furnishing from your hand for 1 VP and $2.",
    ),
    "F35#1": (
        "Surfboard rack",
        "Score 1 VP. If your bedroom has an empty slot, draw two, keep one and discard the other.",
    ),
    "F38#1": (
        "Storage rack",
        "Take $2, or buy a furnishing from the other visitor at an agreed price and score 1 VP.",
    ),
    "F41#1": (
        "Orchid",
        "Score 1 VP. If this room has exactly one furnishing, take $2.",
    ),
    "F41#2": (
        "Terrarium",
        "Take $3. If your bedroom has three different main symbols, score 1 VP too.",
    ),
    "F42#1": (
        "Linen set",
        "Take $3, or discard a Fresh furnishing from your hand to score 1 VP and draw one.",
    ),
    "F42#2": (
        "Clothes hamper",
        "Take $2 per occupied slot here, or draw one and take $1.",
    ),
    "F43#1": (
        "Round mirror",
        "Score 1 VP. If the other visitor’s bedroom also shows Focus, draw one and give them $1 from the bank.",
    ),
    "F43#2": (
        "Vanity lights",
        "Take $3, or reveal three different main symbols from your hand for 1 VP and a draw.",
    ),
    "F45#1": (
        "Mosaic panel",
        "Score 1 VP. If every slot here is filled and every piece shows a different main symbol, take $3.",
    ),
    "F12#1": ("Copper pans", "Fun with company"),
    "F12#2": ("Burr grinder", "Coffee when alone"),
    "F14#1": ("Breakfast bar", "Focus when alone"),
    "F14#2": ("Espresso bar", "Fun with company"),
    "F16#1": ("Meal prep station", "Gear when full"),
    "F18#1": ("Pantry", "Fresh when full"),
    "F20#1": ("Freezer", "Coffee with company"),
    "F24#1": ("Plush sofa", "Fun when full"),
    "F24#2": ("Window seat", "Fresh when alone"),
    "F27#1": ("Projector", "Focus when alone"),
    "F30#1": ("Sound system", "Gear when full"),
    "F36#1": ("Power tools", "Focus when alone"),
    "F39#1": ("Bike stand", "Fresh with company"),
    "F44#1": ("Washstand", "Focus with company"),
    "F44#2": ("Potting sink", "Gear when alone"),
    "F47#1": ("Steam iron", "Focus when full"),
    "F48#1": ("Drying rack", "Fun when alone"),
    "F49#1": ("Bathroom cabinet", "Fresh when full"),
    "F50#1": ("Barber chair", "Fun when full"),
    "O04#1": (
        "Coffee break",
        "Split $6 between you. Whoever gets less money scores 2 VP. An even split gives you 1 VP each.",
    ),
    "O07#1": (
        "Movie marathon",
        "You get 2 VP and your guest draws one. If they buy the snacks for $2 from you, you both score 1 VP and draw one instead.",
    ),
    "O08#1": (
        "Bathroom makeover",
        "Remove a furnishing here for 2 VP, or leave the room intact for 1 VP each.",
    ),
    "O18#1": (
        "Move-out clean",
        "Score 1 VP each. Each of you may sell a furnishing from hand to the bank for its printed price.",
    ),
    "O18#2": (
        "Clothes swap",
        "Score 1 VP, or exchange a furnishing with the other visitor to score 2 VP each.",
    ),
    "O21#1": (
        "Meal plan",
        "Score 1 VP each. If you each reveal a different kitchen furnishing from hand, also take $3 each.",
    ),
    "O36#1": ("House party", "Score 1 VP each, or 2 VP each if this room is full."),
    "O36#2": (
        "Noise complaint",
        "Score 2 VP. Discard the Fun source you used unless the other visitor pays you $2.",
    ),
    "O39#1": (
        "Flat-pack rescue",
        "Each take $3 and 1 VP, or score 2 VP each if the other visitor gives you a two-slot furnishing.",
    ),
    "O50#1": (
        "Freelance deadline",
        "Take $6, or discard two furnishings from your hand for 2 VP and give the other visitor $3 from the bank.",
    ),
}

ALTERNATIVES: dict[str, tuple[str, str]] = {
    "F12#1": ("Fun", "company"),
    "F12#2": ("Coffee", "alone"),
    "F14#1": ("Focus", "alone"),
    "F14#2": ("Fun", "company"),
    "F16#1": ("Gear", "full"),
    "F18#1": ("Fresh", "full"),
    "F20#1": ("Coffee", "company"),
    "F24#1": ("Fun", "full"),
    "F24#2": ("Fresh", "alone"),
    "F27#1": ("Focus", "alone"),
    "F30#1": ("Gear", "full"),
    "F36#1": ("Focus", "alone"),
    "F39#1": ("Fresh", "company"),
    "F44#1": ("Focus", "company"),
    "F44#2": ("Gear", "alone"),
    "F47#1": ("Focus", "full"),
    "F48#1": ("Fun", "alone"),
    "F49#1": ("Fresh", "full"),
    "F50#1": ("Fun", "full"),
}


class Icon(NamedTuple):
    """One unconditional result, printed beside the full bedroom power."""

    vp: int = 0
    cash: int = 0
    draws: int = 0

    @property
    def label(self) -> str:
        if self.cash:
            return f"${self.cash}"
        return f"Draw {self.draws}" if self.draws else f"{self.vp} VP"


# Each card highlights a single reward from its text. Variable earnings use
# one unit or the minimum payout. Drawing never triggers a second choice.
_ICON_GROUPS = {
    Icon(vp=1): (
        "F03#1 F04#2 F05#1 F09#1 F11#1 F13#1 F15#1 F19#1 F22#1 "
        "F23#1 F25#1 F28#1 F34#1 F35#1 F41#1 F45#1"
    ),
    Icon(draws=1): "F01#2 F02#1 F07#1 F31#2 F42#2 F43#1",
    Icon(cash=2): "F02#2 F04#1 F11#2 F13#2 F21#1 F29#1 F32#1 F33#1 F38#1",
    Icon(cash=3): "F01#1 F21#2 F22#2 F31#1 F32#2 F33#2 F41#2 F42#1 F43#2",
    Icon(cash=4): "F03#2 F10#1 F17#1 F23#2 F34#2",
    Icon(cash=5): "F06#1",
}
SUPPORT = {k: icon for icon, keys in _ICON_GROUPS.items() for k in keys.split()}


def support_label(k: str, edition: str) -> str:
    return SUPPORT[k].label if edition in ICON_EDITIONS and k in SUPPORT else ""


SOCIAL7_EDITIONS = ("social7", "weeks", "weeks20", "initiative")
ICON_EDITIONS = ("icon", *SOCIAL7_EDITIONS)
SINGLE_POWER_EDITIONS = ("bonus", *ICON_EDITIONS)
PAIR_EDITIONS = ("pairs", *SINGLE_POWER_EDITIONS)
ADAPTIVE_EDITIONS = ("adaptive", *PAIR_EDITIONS)
VARIETY_EDITIONS = ("variety", *ADAPTIVE_EDITIONS)
ADAPTIVE_TEXT = {
    "F32#2": "Take $3, or give the other visitor a furnishing whose main symbol powers one of their bedroom pieces for 2 VP.",
    "F33#1": "Take $2. Score 1 VP if your bedroom has more Fun symbols than each other bedroom.",
    "F43#1": "Draw one furnishing. With company, score 1 VP per different symbol your bedrooms share.",
}


SOCIAL_TEXT = {
    "F07#1": "Draw one. Swap a furnishing with the other visitor to score 2 VP each.",
    "F02#1": "Score 1 VP. Draw two and keep one. The other visitor may buy the spare for $1. Discard it if unsold.",
    "F33#2": "Take $3. If you and the other visitor share a bedroom symbol, score 1 VP each.",
}


def power(key: str, edition: str) -> str:
    if edition in SOCIAL7_EDITIONS and key in SOCIAL_TEXT:
        return SOCIAL_TEXT[key]
    if edition in ADAPTIVE_EDITIONS and key in ADAPTIVE_TEXT:
        return ADAPTIVE_TEXT[key]
    if edition not in VARIETY_EDITIONS:
        raise ValueError("Expected a Variety edition")
    return PRINT[key][1]
