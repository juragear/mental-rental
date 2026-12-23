"""Physical cards and public supply checks for the Variety table."""

from itertools import permutations

from .bedroom_cards import Fixture, get_card
from .model import Data
from .variety_print import ALTERNATIVES, PAIR_EDITIONS, SINGLE_POWER_EDITIONS, power


def card(k: str) -> Fixture:
    return get_card(k, "variety")


def symbols(k: str, company: bool, full: bool) -> tuple[str, ...]:
    main = card(k).supplies
    if not main:
        return ()
    if k in ALTERNATIVES:
        extra, when = ALTERNATIVES[k]
        if {"company": company, "alone": not company, "full": full}[when]:
            return main, extra
    return (main,)


def bundles(singles: list[Data], edition: str) -> list[Data]:
    """Only disjoint pairs. At home, two pairs would require four slots."""
    options = [v for v in singles if card(v["effect"]).slots]
    if len({v["item"] for v in options}) < 2:
        return []
    result = []
    for n in (2, 3):
        for group in permutations(options, n):
            ids = {k for v in group for k in (v["item"], v["effect"])}
            if len(ids) != 2 * n:
                continue
            # The two support payouts commute, with no decisions between them.
            if (
                edition in SINGLE_POWER_EDITIONS
                and n == 3
                and group[1]["effect"] > group[2]["effect"]
            ):
                continue
            result.append(dict(group[0], pairs=[dict(v) for v in group]))
    return result


def connections(
    room: str, stock: list[str], effects: list[str], guest: str, edition: str
) -> list[Data]:
    full = sum(card(k).slots for k in stock) == 3
    result = []
    for item in stock:
        available = symbols(item, bool(guest), full)
        for key in effects:
            need = card(key).needs
            if key != item and need in available:
                result.append(
                    dict(
                        item=item,
                        effect=key,
                        symbol=need,
                        room=room,
                        guest=guest,
                        text=power(key, edition),
                    )
                )
    if edition in PAIR_EDITIONS:
        result.extend(bundles(result, edition))
    return result
