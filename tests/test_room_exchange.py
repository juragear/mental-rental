"""Seat competition remains voluntary and distinct from the ordinary card market."""

from dataclasses import replace

import pytest

from mental_rental.access_run import play, replay
from mental_rental.bedroom_access import History, Profile, best
from mental_rental.bedroom_play import choices
from mental_rental.bedrooms import start, stage
from mental_rental.communal_run import simulate
from mental_rental.room_exchange import bid_list, interest, package


def scene():
    s = start(14, edition="communal")
    s.turn = 1
    s.rooms["R05"] = ["F17#1"]
    s.doors = {"R05": ["P1"]}
    s.rooms["P2"] = ["F09#1"]
    s.hands = {"P2": [], "P3": ["O04#1", "F05#1"], "P4": []}
    s.rooms["P4"] = ["F02#1"]
    return s


def test_bids_use_one_private_hand_and_public_data():
    s = scene()
    h, style = History(), Profile(True)
    bids = bid_list(s, "R05", style, h, set())
    assert {b.player for b in bids} == {"P3", "P4"}
    for b in bids:
        turn = 2 if b.player == "P3" else 3
        masked = replace(
            s,
            turn=turn,
            seed=89,
            hands={b.player: s.hands[b.player]},
            reserve=[],
            deck=["?"] * len(s.deck),
        )
        assert b == interest(masked, "R05", "P2", style, h)
    assert best(choices(s, True)).move["room"] == "R05"
    b = replace(bids[0], item="F05#1", ask=1)
    mine = replace(s, hands={"P2": []})
    assert package(s, choices(s, True), style, h, b) == package(
        mine, choices(mine, True), style, h, replace(b, limit=100)
    )
    assert bid_list(s, "R05", style, h, {"P3"}) == bids[1:]
    assert not bid_list(replace(s, doors={}), "R05", style, h, set())
    assert not bid_list(s, "R05", Profile(True, skip_access="P2"), h, set())
    assert not h.deals


@pytest.mark.parametrize("seed,swap", [(1610000, ""), (1610010, "F44#2")])
def test_genuine_market_transaction_then_free_choice(seed, swap):
    log = replay(seed)
    i, d = next(
        (i, r["access"])
        for i, r in enumerate(log["rows"])
        if r.get("access", {}).get("trade")
    )
    t = d["trade"]
    assert t["swap"] == swap
    before, changed = (log["rows"][k]["state"] for k in (i - 2, i - 1))
    p, q = d["seller"], d["buyer"]
    assert t["item"] in before["hands"][q] and t["item"] in changed["hands"][p]
    assert changed["cash"][p] == before["cash"][p] - t["amount"]
    if swap:
        assert swap in before["hands"][p] and swap in changed["hands"][q]
    assert before["doors"] == changed["doors"]
    assert d["played_room"] != d["room"]
    assert d["used"] == bool(swap)  # The $1 trade still leaves the visitor blocked.
    assert log == replay(seed)


def test_multiple_bids_can_lose_the_spot_and_a_decline_keeps_the_best_move():
    r, events = play(1610009, True)
    d = next(e for e in events if len(e.get("bids", [])) == 2)
    assert d["price"] == 3 and d["buyer"] == "P3" and not d["used"]
    rows = []
    changed, _ = play(1610009, True, log=rows, decline=(d["month"], d["turn"]))
    assert r["opening"] == changed["opening"]
    choice = [e for e in rows if e.get("type") == "turn" and e["month"] == d["month"]][
        d["turn"]
    ]
    assert choice["room"] == d["room"] and not choice["access"]
    with pytest.raises(ValueError):
        play(1610009, True, "skip_access", "P3", decline=(4, 1))


def test_declining_furniture_is_costless_and_cannot_move_one_shots():
    _, offers = play(1610025, True)
    d = next(e for e in offers if e["kind"] == "furniture" and not e["accepted"])
    assert "trade" not in d and d["played_room"] == d["room"]
    s = start(10, edition="communal")
    with pytest.raises(ValueError):
        stage(
            s,
            dict(
                type="deal",
                seller="P1",
                buyer="P2",
                item=s.hands["P1"][-1],
                swap="",
                amount=1,
            ),
        )
    assert s == start(10, edition="communal")


def test_controls_keep_all_other_behaviours():
    for seed in (1610000, 1610006, 1610010, 1610132):
        assert play(seed, True, "noaccess") == simulate(
            seed, "communal", True, "noaccess"
        )
        _, offers = play(seed, True, "skip_access", "P3")
        assert all("P3" not in (e["buyer"], e["seller"]) for e in offers)
        _, others = play(seed, True, "skip_market", "P3")
        assert all(
            "P3" not in (e["buyer"], e["seller"]) for e in others if e.get("trade")
        )


def test_install_for_a_room_does_not_require_reusing_the_exact_piece():
    _, deals = play(1610132, False)
    deal = next(d for d in deals if d["kind"] == "install")
    assert deal["benefit_now"] and deal["yielded"] and deal["used"]
    assert not deal["benefit_later"]
    from mental_rental.access_run import totals

    assert totals([deal])["delivered"] == 1


def test_block_can_change_winner_even_if_the_leader_misses_their_point():
    game, offers = play(1610006, False)
    d = next(e for e in offers if e["kind"] == "block")
    assert d["used"] and d["full"] and d["target_vp"] == 0
    alternate, _ = play(1610006, False, decline=(d["month"], d["turn"]))
    assert game["winner"] == "P1" and alternate["winner"] == "P2"
