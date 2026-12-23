"""A single activation, ordinary prices, and two paths through the same supply."""

from dataclasses import replace
from copy import deepcopy

import pytest

from mental_rental.agent_replay import episode
from mental_rental.agent_table import fresh, session, view
from mental_rental.agent_watch import read
from mental_rental.bedroom_cards import (
    FURNITURE,
    GOALS,
    LINKS,
    LINK_TITLES,
    SOCIAL_EDITIONS,
    get_card,
    reward,
)
from mental_rental.bedroom_play import choices
from mental_rental.bedrooms import Home, SEATS, moves, stage, start, validate
from mental_rental.bot_watch import from_run
from mental_rental.company_run import replay
from mental_rental.rivalry import disrupt, exposed


@pytest.mark.parametrize("edition", ["links", "links2"])
def test_fixed_opening_and_inventory(edition):
    assert replace(start(81, edition="company"), edition=edition) == start(
        81, edition=edition
    )
    inventory = FURNITURE + GOALS
    data = episode(fresh(11, edition))
    assert len(data["cards"]) == len(inventory) == 75
    for k in inventory:
        old = get_card(k, "company")
        current = get_card(k, edition)
        assert (
            replace(
                old,
                supplies=current.supplies,
                needs=current.needs,
                vp=current.vp,
                cash=current.cash,
            )
            == current
        )
        assert (current != old) == (k[:3] in LINKS)
        assert data["cards"][k]["recipe"] == LINK_TITLES.get(k[:3], "")
        assert not current.needs or current.needs != current.supplies
    with pytest.raises(ValueError):
        start(4, capacity=4, edition=edition)


def board(edition="links2"):
    return Home(
        7, {p: [] for p in SEATS}, FURNITURE.copy(), GOALS.copy(), edition=edition
    )


def place(s, k, p):
    (s.deck if k in FURNITURE else s.reserve).remove(k)
    (s.rooms if k in FURNITURE else s.hands)[p].append(k)


@pytest.mark.parametrize("edition", ["links", "links2"])
def test_lamp_supports_money_or_scoring_without_spending_or_triggering_both(edition):
    s = board(edition)
    for k in ["F02#2", "F01#2", "F09#1"]:
        place(s, k, "P1")
    validate(s)
    before = deepcopy(s)
    options = moves(s)[1]
    assert options["room"] == "P1"
    assert [(v["item"], v["effect"]) for v in options["visits"]] == [
        ("F02#2", "F01#2"),
        ("F02#2", "F09#1"),
    ]
    for i, expected in [(0, (12, 0)), (1, (8, 1)), (None, (8, 0))]:
        after, _ = stage(s, dict(type="turn", index=1, visit=i))
        assert (after.cash["P1"], after.points["P1"]) == expected
        assert after.rooms == before.rooms
    with pytest.raises(ValueError):
        stage(s, dict(type="turn", index=1, visit=[0, 1]))
    assert s == before
    assert moves(replace(s, edition="company"))[1]["visits"] == []


@pytest.mark.parametrize(
    "key,source,vp,home,dollars,bonus,other,draws",
    [
        ("F01#2", "F19#1", 0, 0, 4, 0, 0, 0),
        ("F06#1", "F17#1", 1, 0, 1, 0, 0, 0),
        ("F09#1", "F19#1", 1, 1, 0, 2, 2, 0),
        ("F11#1", "F17#1", 1, 1, 0, 1, 1, 0),
        ("F19#1", "F16#1", 1, 0, 0, 0, 0, 1),
        ("F29#1", "F12#1", 1, 1, 0, 1, 1, 0),
        ("F31#2", "F12#1", 0, 0, 4, 0, 0, 0),
        ("F32#2", "F19#1", 1, 0, 1, 0, 0, 0),
        ("F38#1", "F19#1", 1, 0, 0, 0, 0, 1),
        ("O04#1", "F17#1", 1, 0, 2, 0, 2, 0),
    ],
)
def test_links2_recipes(key, source, vp, home, dollars, bonus, other, draws):
    s = board()
    place(s, source, "R05")
    place(s, key, "P1")
    validate(s)
    c = get_card(key, s.edition)
    private = (home, dollars, draws) if c.slots else (0, 0, 0)
    assert reward(c, False, s.edition) == private
    assert bool(moves(s)[2]["visits"]) == bool(c.slots)
    s.doors["R05"] = ["P3"]
    after, row = stage(s, dict(type="turn", index=2, visit=0))
    assert row["visit"]["effect"] == key
    assert after.cash["P1"] == 8 + dollars + bonus and after.cash["P3"] == 8 + other
    assert after.points["P1"] == vp and after.points["P3"] == 0
    assert len(after.deck) == len(s.deck) - 1 - draws
    assert after.discard == ([] if c.slots else [key])


def test_only_edition_specific_payouts_change():
    assert [get_card("F06#1", e).cash for e in SOCIAL_EDITIONS] == [5, 3, 1, 1, 1]
    for e in SOCIAL_EDITIONS:
        assert f"{e} M1" in view(fresh(2, e), "P1")
    with pytest.raises(ValueError):
        fresh(1, "base")
    with pytest.raises(ValueError):
        replay(1, edition="unknown")
    with pytest.raises(ValueError):
        replay(1, trial="solo", seat="P1", rivals=True)


def test_live_edition_roundtrip(tmp_path):
    path = tmp_path / "table.json"
    session(path, "new", ["links2"])
    session(path, "P1", ["play", "0"])
    data = read(path)
    assert data["edition"] == "links-2"
    assert data["cards"]["F01#2"]["cash"] == 4
    assert data["frames"][-1]["state"]["cash"]["P1"] == 16
    with pytest.raises(ValueError):
        session(tmp_path / "bad.json", "new", ["bad"])


def test_bot_replay_preserves_conversation_and_deal_order():
    g = replay(1610761, True, edition="links2")
    frames = from_run(g)["frames"]
    assert len(frames) == 189
    assert frames[47]["text"] == "To P2 · Monstera for $4?"
    assert frames[50]["receipt"]["amount"] == 2
    assert frames[51]["receipt"]["visit"]["cash"] == 4
    assert frames[58]["receipt"]["swap"] == "F15#1"
    assert frames[59]["receipt"]["visit"]["vp"] == 1
    assert frames[139]["betrayal"]["guest"] == "P2"
    assert frames[168]["betrayal"]["guest"] == "P3"
    assert frames[-1]["state"]["winner"] == "P4"
    g["rows"][27]["state"]["points"]["P1"] += 1
    with pytest.raises(ValueError, match="snapshot mismatch"):
        from_run(g)


def test_scoring_cut_uses_public_evidence_and_only_spare_cash():
    s = board()
    s.hands["P1"].append("F17#1")
    s.deck.remove("F17#1")
    place(s, "F02#1", "P1")
    place(s, "F19#1", "P4")
    place(s, "F16#1", "R05")
    s.points["P4"] = 6
    options = choices(s, True)
    best = max(options, key=lambda c: c.score)
    original = deepcopy(s)
    c, cut = disrupt(s, options, best, 0)
    assert c.move["returns"] == ["F16#1"] and cut["target"] == "P4"
    assert c.vp >= best.vp
    assert disrupt(replace(s, hands={}, deck=[], reserve=[]), options, best, 0) == (
        c,
        cut,
    )
    assert disrupt(s, options, best, 3) == (best, {})
    assert original == s
    place(s, "F41#1", "R07")
    assert not disrupt(s, options, best, 0)[1]
    assert not exposed(replace(s, points=dict.fromkeys(SEATS, 0)))


def test_rival_rows_match_moves_and_explain_real_target():
    g = replay(1610597, True, edition="links2", rivals=True)
    frames = from_run(g)["frames"]
    assert frames[105]["receipt"]["item"] == "F17#1"
    cut = frames[107]
    assert cut["cut"]["target"] == "P4" and cut["cut"]["needs"] == "Fresh"
    assert cut["receipt"]["returns"] == ["F16#1"]
    assert cut["receipt"]["visit"]["vp"] == 1
    assert sum("cut" in f for f in frames) == len(g["cuts"]) == 6
    assert frames[85]["receipt"]["amount"] == -3
