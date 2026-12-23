"""Keep the cards, deals, rent and other seats fixed when testing aggression."""

import pytest

from mental_rental.bot_watch import from_run
from mental_rental.company_run import aggression, replay, simulate
from mental_rental.pair_seat import compact, play


@pytest.mark.parametrize("bad", ("", "NNN", "NNNNN", "NNNA ", "nnaa", "AANX", 1, None))
def test_reject_invalid_lineup(bad):
    with pytest.raises(ValueError, match="seat flags"):
        aggression(bad)


def test_fixed_roles_and_unmodified_controls():
    assert aggression("ANNN") == ("P1",)
    assert aggression("AANA") == ("P1", "P2", "P4")
    for mask, flag in (("AAAA", True), ("NNNN", False)):
        assert replay(1610011, edition="links2", rivals=mask) == replay(
            1610011, edition="links2", rivals=flag
        )
    with pytest.raises(ValueError, match="unmodified"):
        simulate(1, True, rivals="NNNA", override=(1, 1, "keep"))


def test_switch_one_tactic_replays_only_the_eligible_seat():
    normal = replay(1610011, edition="links2")
    g = replay(1610011, edition="links2", rivals="NNAN")
    assert g == replay(1610011, edition="links2", rivals="NNAN")
    assert g["result"]["opening"] == normal["result"]["opening"]
    assert normal["result"]["winner"] == "P2"
    assert g["result"]["winner"] == "P3"
    data = from_run(g)
    assert data["aggressive"] == ["P3"]
    assert [f["cut"]["player"] for f in data["frames"] if "cut" in f] == ["P3"]


def test_no_intervention_means_unchanged_game():
    for mask in ("NNNA", "AAAN"):
        g = replay(1610000, False, edition="links2", rivals=mask)
        other = replay(
            1610000,
            False,
            edition="links2",
            rivals=mask[:3] + ("A" if mask[-1] == "N" else "N"),
        )
        assert not any(c["player"] == "P4" for c in g["cuts"] + other.get("cuts", []))
        assert g["rows"] == other["rows"]


def test_agent_summary_preserves_legal_play_and_rejects_other_commands():
    msg = "P4 $9 2vp [F07#1:Focus] \n\n1 Draw  P4 | 1.0 F07#1 1v"
    text = compact(msg)
    assert "[F07#1:Focus<Fresh]" in text and "1.0 F07#1 1v" in text
    with pytest.raises(ValueError):
        play("P1", "cedar", "new links2")


def test_purchase_refreshes_both_menus_before_waiting(monkeypatch):
    from mental_rental import pair_seat

    seen = []

    def fake_session(path, seat, args):
        seen.append((path.stem, seat, args))

    monkeypatch.setattr(pair_seat, "session", fake_session)
    assert not play("P2", "maple", "buy F07#1 2")
    assert seen == [("maple", "P2", ["buy", "F07#1", "2"])]
    assert play("P3", "cedar", "offer F07#1 2|play 0")
    assert play("P4", "cedar", "-")
