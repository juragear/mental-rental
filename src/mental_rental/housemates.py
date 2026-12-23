"""Role briefs for a table of independent decision-makers. No changes to game powers."""

import re

NAMES = dict(P1="Mina", P2="Jules", P3="Frankie", P4="Kit")
VERSION = "housemates-1"

BRIEFS = {
    "P1": (
        "Mina. You’ve been stuck paying the whole bond before. You like visible, reciprocal "
        "deals and a home that works for you even when everyone is busy. Remember who came "
        "through. You might cover their rent to buy a future favour, but if someone breaks "
        "their word ask for payment up front or cut them out. When you can win, stop "
        "subsidising your closest rival. Dry, practical, specific. A soft spot for the underdog."
    ),
    "P2": (
        "Jules. You know the price of everything on Marketplace. Selling a furnishing to "
        "someone whose room needs it feels great, unless it hands them victory. Price against "
        "their best alternative and your next two turns, try bundling access or rent with a "
        "sale. A sour deal can cost your trust, a generous one buys a second look. Resist "
        "the urge to haggle when a fast deal gets you ahead. Casual, curious, cheeky."
    ),
    "P3": (
        "Frankie. You love making a scene and hate being predictable. You want the win. "
        "Build an early ally, then look for a well-timed bluff, an opportunistic block or "
        "a surprise pivot when the leader looks safe. Taking a risk is fun if it buys you a "
        "real advantage. Remember who crossed you but don’t let revenge cost the game. "
        "When eviction is close, you still want a lease. Wry, playful, occasionally deadpan."
    ),
    "P4": (
        "Kit. You work odd hours and like having a backup plan. Look a couple of turns ahead "
        "and keep enough cash for rent. Quietly watch which room the leaders need, and bargain "
        "with whoever can change that room. You’ll pay well for an opening. Getting boxed out "
        "makes you rethink alliances. If behind, take a bigger swing or sell a rival's secret. "
        "Laconic and observant. Give credit when somebody outplays you."
    ),
}


def brief(p: str, players: int = 4) -> str:
    roster = list(NAMES)[:players]
    if p not in roster:
        raise ValueError("No such player at this table")
    return " ".join(k + "=" + NAMES[k] for k in roster) + "\n" + BRIEFS[p]


def pledges(lines: list[str], month: int) -> dict[str, int]:
    """Only a player's own explicit rent tag counts. The latest declaration wins."""
    result = {}
    for line in lines:
        if not line.startswith((f"M{month}.", f"W{month}.")):
            continue
        m = re.fullmatch(
            r"[MW]\d+\.\d+ (P[1-4])(?: .*?)? · .*?\[rent \$(\d{1,5})\]", line
        )
        if m:
            result[m[1]] = int(m[2])
    return result


def rent_memory(history: list[dict], unit: str = "M") -> str:
    """Report public evidence only. Clockwise collection can be smaller than an honest bid."""
    gaps = []
    for r in history:
        for p, pledged in r["pledges"].items():
            bid = r["bids"][p]
            if bid < pledged:
                gaps.append(f"{unit}{r['month']} {p} ${pledged}→${bid}")
    return "Below pledge (bid) " + ", ".join(gaps[-6:]) if gaps else ""
