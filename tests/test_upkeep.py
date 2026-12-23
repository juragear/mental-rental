"""Point sums and handling estimates must agree with the public game ledger."""

from copy import deepcopy
import json

import pytest

from mental_rental.agent_replay import episode
from mental_rental.agent_table import fresh, command, record_line
from mental_rental.agent_watch import render
from mental_rental.bedrooms import Home
from mental_rental.upkeep import account, with_tracking
from mental_rental.score_seat import mark, expand, short, display
from mental_rental.model import Data


def example(vp: int = 2) -> tuple[Data, Data, Data]:
    prior = dict(
        points={"P1": 10, "P2": 7},
        cash={"P1": 4, "P2": 9},
        doors={"R05": ["P1"]},
        strikes=0,
    )
    cards = {k: {"name": k} for k in ("A", "B", "C", "D")}
    a = dict(
        item="A", effect="B", vp=vp, symbol="Coffee", partner=dict(player="P1", vp=2)
    )
    b = dict(item="C", effect="D", vp=1, symbol="Fun")
    f = dict(
        kind="turn",
        actor="P2",
        state=dict(prior, points={"P1": 12, "P2": 10}, doors={}),
        receipt=dict(
            room="R05",
            card="",
            returns=[],
            action="Draw",
            drawn="X",
            visit=dict(pairs=[a, b]),
        ),
    )
    return prior, f, cards


def test_guest_and_two_scoring_pairs() -> None:
    tally = account(*example())
    a, b = tally["scores"]
    assert a["equation"] == "10 + 2 = 12 VP"
    assert b["equation"] == "7 + 2 + 1 = 10 VP"
    assert b["awards"][1]["role"] == "support"
    assert tally["moves"] == dict(
        arrivals=1, returns=2, money=0, cards=1, dial=0, markers=2, bids=0
    )
    with pytest.raises(ValueError, match="Unexplained"):
        account(*example(1))


def test_credit_and_cash() -> None:
    prior, f, cards = example()
    prior["doors"] = {}
    cards["C"]["price"] = 5
    cards["A"]["price"] = 3
    f["receipt"] = dict(
        player="P2", room="P2", card="C", returns=["A"], action="Play", cost=2
    )
    f["state"].update(points=prior["points"], cash={"P1": 4, "P2": 7})
    tally = account(prior, f, cards)
    assert tally["moves"]["cards"] == 2 and tally["moves"]["money"] == 1
    assert "$5 − $3" in tally["math"][0]
    f["state"]["cash"]["P2"] = 6
    with pytest.raises(ValueError, match="Cash"):
        account(prior, f, cards)


def play(d: Data, p: str, command_args: list[str]) -> None:
    old = Home(**d["state"])
    if result := command(d, p, command_args):
        record_line(d, old, result)


@pytest.mark.parametrize("n", [2, 3, 4])
@pytest.mark.parametrize("late", [False, True])
def test_tracking_clockwise(n: int, late: bool) -> None:
    d = fresh(302, "icon", players=n)
    seats = list(d["state"]["points"])
    for p in seats * 2:
        play(d, p, ["play", "0"])
    for p in seats:
        play(d, p, ["bid", "1" if late else "12"])
    source = episode(d)
    before = deepcopy(source)
    result = with_tracking(source)
    assert source == before
    tally = result["frames"][-1]["upkeep"]
    assert tally["moves"]["money"] == (n if late else 2)
    assert tally["moves"]["bids"] == n
    assert tally["moves"]["dial"] == int(late)
    assert tally["moves"]["markers"] == 0
    html = render(source)
    payload = html.split('id="episode" type="application/json">')[1].split("</script>")[
        0
    ]
    assert json.loads(payload) == result
    assert '"track":true' not in render(source, watch=True)


def test_non_icon() -> None:
    with pytest.raises(ValueError, match="Icon"):
        with_tracking(episode(fresh(77, "bonus")))


def test_private_aliases_and_marker_check() -> None:
    assert short("F12#1+F18#2 O07#1") == "12+18b o07"
    assert (
        expand("7:K/@12/18b/12+11b Hello 14") == "7:K/@F12#1/F18#2/F12#1+F11#2 Hello 14"
    )
    assert expand("!F25#1") == "!F25#1"
    assert expand("offer 12b 10") == "offer F12#2 10"
    d = fresh(23, "icon", players=3)
    s = d["state"]
    s["points"]["P1"] = 2
    s["strikes"] = 1
    sheet: Data = {}
    with pytest.raises(ValueError, match="arithmetic"):
        mark(d, "P1", sheet, "v3 W")
    assert sheet.get("v", 0) == 0
    with pytest.raises(ValueError, match="Set marker"):
        mark(d, "P1", sheet, "v2 W")
    with pytest.raises(ValueError, match="Only P1"):
        mark(d, "P2", {}, "s1 W")
    assert mark(d, "P1", sheet, "s1 9:W") == "9:W"
    prior = display(d, "P1", 0)
    s["hands"]["P2"], s["hands"]["P3"] = s["hands"]["P3"], s["hands"]["P2"]
    assert prior == display(d, "P1", 0)
