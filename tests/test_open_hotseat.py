"""Browser protocol tests. Exercise HTTP parsing with no listening socket in CI."""

from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
import json
from types import SimpleNamespace

import pytest

from mental_rental.open_hotseat import Hotseat, _Handler
from mental_rental.open_run import simulate
from mental_rental.table import flatmates


SEED = 1610000
SALE = dict(type="deal", seller="P4", buyer="P2", item="F24#1", amount=1)
WORK = dict(type="turn", index=0)


@pytest.fixture()
def game():
    return Hotseat(SEED)


def play(game, **body):
    return game.move(dict(revision=game.state()["revision"], **body))


def reject(game, **body):
    old = game.state()
    with pytest.raises(ValueError):
        play(game, **body)
    assert old == game.state()


def test_seeded_setup_and_monotone_reset(game):
    before = game.state()
    assert before["version"] == "open-house-1"
    assert before["order"] == ["P4", "P1", "P2", "P3"]
    assert before["bedrooms"]["P4"] == "R04" and len(before["layout"]) == 9
    assert before["state"]["left"] == 53 and "decks" not in before["state"]
    assert before["state"]["active"] == "P4" and before["revision"] == 0
    assert before["moves"][0]["kind"] == "Work"
    assert before["moves"][1]["kind"] == "Draw"
    assert before["moves"][2]["card"] == "F21#1" and before["moves"][2]["cost"] == 1
    drawn = play(game, type="turn", index=1, clearance=[], visit=None)
    assert drawn["receipt"]["card"] == drawn["state"]["hands"]["P4"][-1]
    assert drawn["state"]["left"] == 52
    reset = play(game, type="reset", seed=42)
    assert reset["receipt"] == {"type": "reset", "seed": 42}
    assert reset["layout"] != before["layout"]
    play(game, type="reset", seed=SEED)
    assert game.state() == {**before, "revision": 3}
    with pytest.raises(ValueError):
        game.move(dict(revision=0, **WORK))


def test_single_commit_when_two_tabs_use_the_same_revision(game):
    def attempt(_):
        try:
            return game.move(dict(revision=0, **WORK))["revision"]
        except ValueError:
            return -1

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(attempt, range(2))) == [-1, 1]
    assert game.state()["state"]["cash"]["P4"] == 16


def test_sale_consent_and_bundle(game):
    play(game, type="turn", index=2)
    play(game, type="turn", index=3)
    reject(game, **{**SALE, "amount": 9})
    purchase = play(game, **SALE)
    assert purchase["receipt"] == {**SALE, "swap": ""}
    assert purchase["state"]["active"] == "P2"
    action = next(a for a in purchase["moves"] if a["card"] == "F24#1")
    assert action["approvals"] == ["P1"] and action["returns"] == ["F30#1"]
    assert action["visits"] == []
    req = dict(type="turn", index=action["index"])
    reject(game, **req)
    terms = [dict(owner="P1", cash=1, cover=2)]
    bad = dict(item="F30#1", owner="P1", fee=1, consent=True)
    reject(game, **req, clearance=terms, visit=bad)
    result = play(game, **req, clearance=terms)
    state = result["state"]
    assert result["receipt"]["clearance"] == terms
    assert state["cash"] == {"P1": 7, "P2": 3, "P3": 8, "P4": 8}
    assert state["cover"] == [("P2", "P1", 2)]
    assert state["points"]["P2"] == 4 and state["points"]["P4"] == 3
    assert action["preview"] == dict(points=state["points"], rent=state["rent"])
    assert "F30#1" in state["hands"]["P1"]


def test_guest_and_signed_swap(game):
    play(game, type="turn", index=2)
    play(game, type="turn", index=3)
    req = dict(type="turn", index=1)
    visit = dict(item="F30#1", owner="P1", fee=1, consent=False)
    reject(game, **req, visit=visit)
    out = play(game, **req, visit={**visit, "consent": True})
    assert out["state"]["doors"] == {"R06": "P2"}
    assert all(not move["visits"] for move in out["moves"] if move["kind"] == "Draw")
    assert out["receipt"]["visit"]["payout"] == 3
    assert out["state"]["cash"]["P2"] == 10
    trade = {**SALE, "swap": "F12#1", "amount": -2}
    result = play(game, **trade)
    assert result["receipt"] == trade
    assert (
        result["state"]["cash"]["P4"] == 5 and "F12#1" in result["state"]["hands"]["P4"]
    )
    assert (
        result["state"]["cash"]["P2"] == 12
        and "F24#1" in result["state"]["hands"]["P2"]
    )


def test_preview_is_read_only_and_blind_to_hidden_draws(game):
    original = game._state.hash()
    before = game.state()
    assert game._state.hash() == original
    assert not any(k in json.dumps(before) for k in game._state.decks["furnishings"])
    game._state.decks["furnishings"].reverse()
    assert game.state() == before
    after = play(game, type="turn", index=2)
    forecast = after["moves"][3]
    assert forecast["preview"]["rent"] == 23
    benefit = dict(
        item="F30#1", owner="P1", room="R06", cash=3, host_cash=0, draws=0, host_draws=0
    )
    assert forecast["visits"] == [benefit]
    installed = play(game, type="turn", index=3)
    assert installed["state"]["points"] == forecast["preview"]["points"]
    assert installed["moves"][0]["visits"] == []
    assert installed["moves"][1]["visits"] == [benefit]


def replay_turn(data, row):
    move = next(
        x
        for x in data["moves"]
        if x["kind"] == row["action"]
        and x["room"] == row["room"]
        and (x["kind"] != "Play" or x["card"] == row["card"])
        and x["returns"] == list(row["returns"])
    )
    assert move["preview"] == dict(
        points=row["state"]["points"], rent=row["state"]["rent"]
    )
    visit = None
    if v := row["visit"]:
        benefit = next(x for x in move["visits"] if x["item"] == v["item"])
        assert benefit["cash"] + benefit["host_cash"] == v["payout"]
        assert benefit["draws"] == len(v["drawn"])
        assert benefit["host_draws"] == len(v["host_drawn"])
        visit = dict(item=v["item"], owner=v["host"], fee=v["fee"], consent=True)
    return dict(
        type="turn", index=move["index"], clearance=row["clearance"], visit=visit
    )


def test_complete_recorded_game_can_be_played_by_people(game):
    trace = []
    simulate(flatmates(), SEED, trace=trace)
    data = game.state()
    assert data["state"] == trace[0]["state"]
    for record in trace[1:]:
        for row in record["events"]:
            if "action" in row:
                body = replay_turn(data, row)
            elif row["event"] == "TRADE_COMMITTED":
                fields = ["seller", "buyer", "item", "amount", "swap"]
                body = dict(type="deal", **{k: row[k] for k in fields})
            else:
                continue
            data = game.move(dict(revision=data["revision"], **body))
            assert data["state"] == row["state"]
        bill = record["bill"]
        data = play(game, type="rent", promises=bill["promises"], bids=bill["bids"])
        assert data["state"] == record["state"]
        assert data["receipt"] == dict(type="rent", **bill)
    assert not data["moves"]


def test_rent_after_eight_turns_and_terminal_state(game):
    plan = dict.fromkeys(game.state()["order"], 5)
    rent = dict(type="rent", promises=plan, bids={**plan, "P4": 4})
    reject(game, **rent)
    for month in range(1, 4):
        for _ in range(8):
            out = play(game, **WORK)
        assert not out["moves"] and out["state"]["active"] is None
        if month == 1:
            play(game, **SALE)
        reject(game, **{**rent, "bids": {**plan, "P1": 200}})
        out = play(game, **rent)
        assert out["state"]["strikes"] == month and out["receipt"]["short"] == 1
        assert out["receipt"]["paid"] == rent["bids"]
    assert out["state"]["status"] == "evicted" and not out["moves"]
    reject(game, **WORK)
    reject(game, **rent)
    reject(game, **SALE)


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"type": "reset", "seed": True},
        {"type": "reset", "seed": -1},
        {"type": "reset", "seed": 2**53},
        {**WORK, "index": True},
        {**WORK, "index": -1},
        {**WORK, "index": 200},
        {**WORK, "unknown": 42},
        {**WORK, "clearance": [None]},
        {**WORK, "visit": []},
        {**SALE, "seller": []},
        {**SALE, "amount": True},
        {**SALE, "item": "O36#2"},
        {"type": "rent", "promises": 0, "bids": []},
    ],
)
def test_malformed_and_illegal_moves_leave_state_intact(game, body):
    reject(game, **body)


class Connection:
    """BaseHTTPRequestHandler consumes the same bytes as a browser sends."""

    def __init__(self, wire):
        self.wire = BytesIO(wire)
        self.output = BytesIO()

    def makefile(self, *args):
        return self.wire

    def sendall(self, data):
        self.output.write(data)

    def settimeout(self, seconds):
        pass


HOST = "127.0.0.1:8765"
ORIGIN = "http://" + HOST


def http(game, route="/api/move", body=None, **headers):
    method = "GET" if body is None else "POST"
    data = b"" if body is None else body
    fields = {
        "Host": HOST,
        "Content-Length": str(len(data)),
        "Content-Type": "application/json",
    }
    if body is not None:
        fields["Origin"] = ORIGIN
    fields.update(headers)
    lines = [f"{method} {route} HTTP/1.1"]
    lines.extend(f"{k}: {v}" for k, v in fields.items() if v is not None)
    conn = Connection(("\r\n".join(lines) + "\r\n\r\n").encode() + data)
    table = SimpleNamespace(page=b"table", server_port=8765, table=game)
    _Handler(conn, ("127.0.0.1", 1234), table)
    response, payload = conn.output.getvalue().split(b"\r\n\r\n", 1)
    assert b"Cache-Control: no-store" in response
    assert b"Access-Control-Allow-Origin" not in response
    return int(response.split()[1]), payload


def test_local_page_and_json_routes(game):
    assert http(game, "/", **{"Sec-Fetch-Site": "none"}) == (200, b"table")
    assert http(game, "/serve.py")[0] == 404
    assert http(game, "/../cards")[0] == 404
    assert http(game, "/api/state", Host="localhost")[0] == 403
    assert http(game, "/api/state", Origin="null")[0] == 403
    status, data = http(game, "/api/state", **{"Sec-Fetch-Site": "same-origin"})
    assert status == 200 and json.loads(data) == game.state()
    body = b'{"type":"turn","index":0,"revision":0}'
    status, data = http(game, body=body)
    assert status == 200 and json.loads(data)["receipt"]["action"] == "Work"
    status, data = http(game, body=body)
    assert status == 400 and set(json.loads(data)) == {"error"}
    assert game.state()["revision"] == 1


def test_reject_cross_site_or_malformed_data(game):
    body = b'{"type":"turn","index":0,"revision":0}'
    for headers in [
        {"Origin": None},
        {"Host": "local.invalid"},
        {"Origin": "http://127.0.0.1:8766"},
        {"Sec-Fetch-Site": "cross-site"},
    ]:
        assert http(game, body=body, **headers)[0] == 403
    for headers in [
        {"Content-Type": "text/plain"},
        {"Content-Length": "17000"},
        {"Content-Length": None},
        {"Transfer-Encoding": "chunked"},
    ]:
        assert http(game, body=body, **headers)[0] == 400
    for bad in [b"[]", b"\xff", b"not json", body[:-1] + b',"index":0}']:
        assert http(game, body=bad)[0] == 400
    assert game.state()["revision"] == 0
