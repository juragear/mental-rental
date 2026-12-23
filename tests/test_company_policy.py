"""The invitation model uses public signals, and promises cannot reserve seats."""

from copy import deepcopy
from dataclasses import replace

import pytest

from mental_rental.bedroom_access import History, Profile, best
from mental_rental.bedroom_play import choices
from mental_rental.bedrooms import start
from mental_rental.company_policy import (
    Social,
    code,
    honour,
    interests,
    invite,
    project_offer,
    request,
    respond,
    visit,
)
from mental_rental.company_run import policy_for, replay, simulate


def scene():
    s = start(12, edition="company")
    s.rooms["R06"] = ["F27#1"]
    s.hands = {"P1": [], "P2": ["O36#1", "O07#1"], "P3": [], "P4": []}
    s.points["P1"] = 3
    return s


def commitment():
    s = scene()
    policy, h, offers = Social(Profile(True)), History(), []
    guest = invite(s, choices(s, True), policy, h, offers)
    assert guest is not None and guest.move["room"] == "R06"
    d = offers[0]
    assert d["promised"] == "O36" and d["host"] == "P2"
    return replace(s, turn=1, doors={"R06": ["P1"]}), policy, h, d


def test_host_knows_own_cards_and_guest_discloses_only_room_preferences():
    s = scene()
    first = deepcopy(s)
    style, h = Social(Profile(True)), History()
    interest = interests(s, choices(s, True))
    d = request(s, style, h, interest, [])
    assert d["promised"] == "O36"
    masked = replace(
        s, seed=999, hands={"P2": s.hands["P2"]}, deck=["?"] * len(s.deck), reserve=[]
    )
    assert request(masked, style, h, interest, []) == d
    assert project_offer(replace(masked, turn=1), "P1", "R06", style, h) == d
    guest = replace(masked, hands={"P1": []})
    assert respond(guest, choices(guest, True), h, d) is not None
    h.distrust["P1", "P2"] = 3
    assert respond(guest, choices(guest, True), h, d) is None
    assert s == first


def test_the_host_can_choose_movie_over_party_and_the_guest_remembers():
    s, policy, h, d = commitment()
    before = deepcopy(s)
    options = choices(s, True)
    assert code(best(options)) == "O07"
    chosen = honour(s, options, policy, h, d)
    assert chosen and code(chosen) == "O07"
    assert visit(chosen)["partner"]["draws"] == 1
    assert d["status"] == "betrayed" and h.distrust == {("P1", "P2"): 1}
    assert s == before


@pytest.mark.parametrize("insist", [True, False])
def test_faithful_deviation_changes_only_the_response(insist):
    s, policy, h, d = commitment()
    if not insist:
        policy = replace(policy, honour="P2")
    c = honour(s, choices(s, True), policy, h, d, insist)
    assert c and code(c) == "O36" and d["status"] == "kept" and not h.distrust


@pytest.mark.parametrize("blocked", [True, False])
def test_missing_supply_and_full_room_are_never_counted_as_betrayal(blocked):
    s, policy, h, d = commitment()
    if blocked:
        s.doors["R06"].append("P4")
    else:
        s.rooms["R06"].clear()
    assert honour(s, choices(s, True), policy, h, d) is None
    assert d["status"] == ("blocked" if blocked else "unavailable")
    assert not h.distrust


@pytest.mark.parametrize("trial", ["skip_access", "skip_invite", "solo", "independent"])
def test_one_seat_declining_all_invitations(trial):
    r = simulate(1610020, False, trial, "P3")
    assert all("P3" not in (d["host"], d["guest"]) for d in r["invites"])
    if trial != "skip_invite":
        assert all("P3" not in (d["buyer"], d["seller"]) for d in r["offers"])
    if trial == "independent":
        assert all(d["actor"] != "P3" for d in r["effects"])


def test_rerun_preserves_opening_and_exposes_an_actual_betrayal():
    a = replay(1610020, False)
    assert a == replay(1610020, False)
    d = next(e for e in a["invites"] if e["month"] == 10 and e["turn"] == 0)
    assert d["status"] == "betrayed" and d["actual"] == "O07"
    b = simulate(1610020, False, override=(10, 1, "keep"))
    assert a["result"]["opening"] == b["result"]["opening"]
    assert any(
        e["month"] == 10 and e["turn"] == 0 and e["status"] == "kept"
        for e in b["invites"]
    )
    c = simulate(1610020, False, override=(10, 0, "decline"))
    assert not any(e["month"] == 10 and e["turn"] == 0 for e in c["invites"])


def test_invalid_experiments_and_unsupported_seats():
    for trial, seat in [
        ("other", ""),
        ("honour", "P0"),
        ("skip_invite", ""),
        ("full", "P1"),
    ]:
        with pytest.raises(ValueError):
            policy_for(False, trial, seat)
    with pytest.raises(ValueError):
        simulate(2, True, "solo", "P2", override=(3, 0, "keep"))
    with pytest.raises(ValueError):
        simulate(2, True, override=(3, 0, "force"))
