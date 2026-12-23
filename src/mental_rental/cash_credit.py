"""Cash or Credit 1. Use only the visit room on each of the 48 existing cards."""

from dataclasses import replace

from . import house_rules as h

EDITION = "cash-or-credit-1"
RULES = replace(h.RULES, edition=EDITION, wage=6, split=0, party_points=2, party_cash=4)


def initial(i: int) -> h.Table:
    table = h.initial(i, wage=6)
    table.rules = RULES
    return table


def stage(g: h.Table, p: int, line: str) -> h.Table:
    """C and M refer to the guest's reward, also when the host counters."""
    if g.rules != RULES:
        raise ValueError("Expected a Cash or Credit table")
    return h.stage(g, p, line)
