"""Cash or Credit. Verify player-selected splits and single settlement."""

from copy import deepcopy

import pytest

from mental_rental import house_rules as house
from mental_rental.cash_credit import initial, stage
from mental_rental.plus import DECK


def paid() -> house.Table:
    table = initial(4)
    for cmd in ("p8", "8"):
        for p in house.PLAYERS:
            table = stage(table, p, cmd)
    assert table.active == 1 and set(table.cash.values()) == {6}
    return table


def test_same_thirty_openings_as_six_dollar_reference() -> None:
    for n in range(1, 31):
        a, b = initial(n), house.initial(n, wage=6)
        assert a.rules.edition != b.rules.edition
        assert (a.seed, a.opener, a.beds, a.piles, a.cash) == (
            b.seed,
            b.opener,
            b.beds,
            b.piles,
            b.cash,
        )
        assert (a.rules.wage, a.rules.rent, a.rules.weeks, a.rules.target) == (
            6,
            32,
            10,
            20,
        )


@pytest.mark.parametrize("terms,credit,cash", [("C0", 2, 1), ("M0", 1, 2)])
def test_second_visit_splits_pot_and_ignores_moons(
    terms: str, credit: int, cash: int
) -> None:
    # Game 4 has two cash moons on the host and a star moon on the guest in K.
    g = stage(paid(), 1, "K0/" + terms)
    assert sum(g.vp.values()) == 0 and set(g.cash.values()) == {6}
    result = stage(g, 2, "K0")
    assert result.cash == {p: 6 + 4 * (p == cash) for p in house.PLAYERS}
    assert result.vp == {p: int(p == 2) + 2 * (p == credit) for p in house.PLAYERS}
    event = result.events[-1]
    assert (event["credit"], event["cash_seat"]) == (credit, cash)
    with pytest.raises(ValueError):
        stage(result, 3, "K0")


def test_counter_changes_only_split_and_includes_swap_before_guest_work() -> None:
    g = stage(paid(), 1, "S0")
    # The host has an S in slot 2. The guest gives a K for it.
    g = stage(g, 2, "?S/C2x12")
    g = stage(g, 1, "=M2x12")
    agreed = stage(g, 2, "yes")
    assert agreed.beds[2][0] == g.beds[1][1]
    assert agreed.beds[1][1] == g.beds[2][0]
    assert agreed.vp == g.vp and agreed.cash == {1: 8, 2: 4, 3: 6, 4: 6}
    before = deepcopy(agreed)
    for cmd in ("K0", "S3", "S1/C0"):
        with pytest.raises(ValueError):
            stage(agreed, 2, cmd)
    assert agreed == before
    final = stage(agreed, 2, "S1")
    assert final.beds[2][0] == g.piles["S"][0]
    assert final.piles["S"][-1] == g.beds[1][1]
    assert final.cash == {1: 8, 2: 14, 3: 6, 4: 6}
    assert final.vp == {1: 3, 2: 2, 3: 0, 4: 0}
    assert final.active == 3


def test_rejected_offer_does_not_bind_either_player() -> None:
    g = stage(paid(), 1, "L0/C0@3")
    with pytest.raises(ValueError):
        stage(g, 2, "L0")
    refused = stage(stage(g, 2, "?L/M2x11"), 1, "no")
    assert (refused.cash, refused.vp, refused.beds) == (g.cash, g.vp, g.beds)
    assert stage(refused, 2, "S0").active == 3
    closed = stage(refused, 1, "L/!")
    offered = stage(closed, 1, "L/C-1@2")
    result = stage(offered, 2, "L0")
    assert result.cash == {1: 9, 2: 7, 3: 6, 4: 6}
    assert result.vp == {1: 1, 2: 2, 3: 0, 4: 0}


def test_standalone_swaps_never_assign_party_rewards() -> None:
    g = initial(4)
    with pytest.raises(ValueError):
        stage(g, 2, "?3/C1")
    pending = stage(g, 2, "?3/2x12")
    with pytest.raises(ValueError):
        stage(pending, 3, "=M1")
    result = stage(stage(pending, 3, "=1x12"), 2, "yes")
    assert result.beds[2][0] == g.beds[3][1]
    assert result.cash == {1: 14, 2: 13, 3: 15, 4: 14}
    assert sum(result.vp.values()) == 0


def test_split_required_and_cannot_spend_future_rewards() -> None:
    g = paid()
    for cmd in ("K0/0", "K0/X0", "K0/C-7"):
        with pytest.raises(ValueError):
            stage(g, 1, cmd)
    host = stage(g, 1, "K0")
    for cmd in ("?K/1", "?K/M7", "?K/C-7", "K1"):
        with pytest.raises(ValueError):
            stage(host, 2, cmd)
    offer = stage(host, 2, "?K/C1")
    with pytest.raises(ValueError):
        stage(offer, 1, "=0")


def test_four_shifts_two_pairs_fund_rent_and_clear_week() -> None:
    g = paid()
    # Place four real matching cards in two pairs, conserving the deck.
    g.beds[1][0], g.beds[4][1] = g.beds[4][1], g.beds[1][0]
    for p, cmd in enumerate(("K1/C0", "K1", "G1/M0", "G3"), 1):
        assert DECK[g.beds[p][int(cmd[1]) - 1]].day == cmd[0]
        g = stage(g, p, cmd)
    assert g.week == 2 and not g.visits and not g.doors
    assert g.cash == {1: 16, 2: 12, 3: 12, 4: 16}
    assert sum(g.cash.values()) == 56
    for cmd in ("p8", "8"):
        for p in house.PLAYERS:
            g = stage(g, p, cmd)
    assert g.active == 2 and g.strikes == 0
    assert stage(g, 2, "K0").active == 3


def test_hidden_seal_visible_only_when_all_pay() -> None:
    from mental_rental.credit_seat import view

    g = initial(2)
    for seat in house.PLAYERS:
        g = stage(g, seat, "p8")
    before = view(g, 3)
    g = stage(g, 1, "11")
    assert before == view(g, 3)
    for seat in [2, 3, 4]:
        g = stage(g, seat, "7")
    assert "11,7,7,7" in view(g, 3)
    assert g.opener == 1 and g.strikes == 0


def test_reward_split_syntax_is_experimental() -> None:
    control = house.initial(4, wage=6)
    for cmd in ("p8", "8"):
        for p in house.PLAYERS:
            control = house.stage(control, p, cmd)
    with pytest.raises(ValueError):
        house.stage(control, 1, "K0/M1")
    with pytest.raises(ValueError):
        stage(control, 1, "K0/C2")


def test_preview_shows_direction_cards_and_invitation_after_decline() -> None:
    from mental_rental.credit_seat import view

    table = stage(paid(), 1, "S0/M-1")
    offer = stage(table, 2, "?S/C2x12")
    msg = view(offer, 1)
    assert "P2#1 K ↔ P1#2 S" in msg
    assert "P2 pays P1 $2" in msg and "P2 +2VP, P1 +$4" in msg
    counter = stage(offer, 1, "=M-3x12")
    msg = view(counter, 2)
    assert "P1 pays P2 $3" in msg and "P1 +2VP, P2 +$4" in msg
    assert "Declining keeps the posted invitation live" in msg
    after = stage(counter, 2, "no")
    assert "accepts its posted terms" in view(after, 2)
    assert stage(after, 2, "S0").events[-1]["price"] == -1
