"""One trusted pass-and-play table. The browser receives all hands, never deck order."""

import json
from dataclasses import asdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Lock
from typing import Protocol

from .card_trial import card_trial, reward
from .engine import install, price
from .finished_rooms import board, deal
from .model import Data, Rules, State, unique
from .open_house import (
    DESIGN,
    VERSION,
    Clearance,
    Visit,
    free,
    inspect_house,
    options,
    prepare_house,
    stage_home,
)
from .open_market import Deal, settle
from .open_policy import view
from .open_run import snapshot
from .planner import clone
from .table import flatmates
from .territory import Action


def _start(r: Rules, seed: int) -> State:
    if type(seed) is not int or not 0 <= seed < 2**53:
        raise ValueError("Choose a nonnegative seed that the browser can represent")
    return deal(r, seed)[0]


def _preview(r: Rules, s: State, a: Action) -> Data:
    """Project public points and visit benefits before negotiated payments."""
    p = s.active
    if not p:
        raise ValueError("No active player")
    t = clone(view(s, p))
    if a.kind == "Play":
        install(r, t, p, a)
    if a.kind == "Draw":
        # The draw uses one masked slot before any amenity pays out.
        t.decks["furnishings"].pop()
    b = board(r, t, DESIGN)
    result: Data = dict(preview=dict(points=b.points, rent=b.rent), visits=[])
    if a.kind == "Work" or free(t, DESIGN, p) < 1:
        return result
    for item, (owner, room) in sorted(t.installed.items()):
        if room in t.memory.get("doors", {}) or r.cards[item].category != "Amenity":
            continue
        if owner != p and r.rooms[room].beds:
            continue
        effect = reward(r, t, p, item, DESIGN.uplift * int(room in b.full))
        result["visits"].append(
            dict(
                item=item,
                owner=owner,
                room=room,
                cash=effect.cash,
                host_cash=effect.host_cash,
                draws=effect.draws,
                host_draws=effect.host_draws,
            )
        )
    return result


def _document(r: Rules, s: State, revision: int) -> Data:
    moves = [
        dict(
            index=i,
            kind=a.kind,
            card=a.card,
            room=a.room,
            returns=list(a.returns),
            approvals=list(a.approvals),
            cost=price(r, s, a) if a.kind == "Play" else 0,
            **_preview(r, s, a),
        )
        for i, a in enumerate(options(r, s, DESIGN))
    ]
    return dict(
        version=VERSION,
        revision=revision,
        seed=s.streams.seed,
        order=s.order.copy(),
        layout=s.layout.copy(),
        bedrooms={p: v.room for p, v in s.players.items()},
        month=s.month,
        round=s.round,
        moves=moves,
        state=snapshot(r, s, DESIGN),
    )


def _fields(obj: object, **expected: type) -> Data:
    if not isinstance(obj, dict) or obj.keys() != expected.keys():
        raise ValueError("Expected fields " + ", ".join(expected))
    for name, kind in expected.items():
        if type(obj[name]) is not kind:
            raise ValueError(f"Invalid {name}")
    return obj


def _turn(r: Rules, s: State, body: Data) -> tuple[State, Data]:
    visit = body.pop("visit", None)
    body.setdefault("clearance", [])
    _fields(body, index=int, clearance=list)
    moves = options(r, s, DESIGN)
    if not 0 <= body["index"] < len(moves):
        raise ValueError("Choose an available move")
    terms = tuple(
        Clearance(**_fields(x, owner=str, cash=int, cover=int))
        for x in body["clearance"]
    )
    if visit is not None:
        visit = Visit(**_fields(visit, item=str, owner=str, fee=int, consent=bool))
    return stage_home(r, s, DESIGN, moves[body["index"]], terms, visit)


def _stage(r: Rules, s: State, kind: str, body: Data) -> tuple[State, Data]:
    if kind == "turn":
        return _turn(r, s, body)
    if kind == "deal":
        # The shared computer submits both players' final consent together.
        body.setdefault("swap", "")
        _fields(body, seller=str, buyer=str, item=str, amount=int, swap=str)
        trade = Deal(**body)
        consent = (trade.seller, trade.buyer)
        return settle(r, s, DESIGN, trade, consent), asdict(trade)
    if kind == "rent":
        _fields(body, promises=dict, bids=dict)
        out, bill = inspect_house(r, s, DESIGN, body["promises"], body["bids"])
        return out, asdict(bill)
    if kind == "reset":
        _fields(body, seed=int)
        return _start(r, body["seed"]), body
    raise ValueError("Unknown request")


class Hotseat:
    """A stale move must never select a fresh action that reused its index."""

    def __init__(self, seed: int) -> None:
        self._rules = prepare_house(card_trial(flatmates(), "open"))
        self._state = _start(self._rules, seed)
        self._revision = 0
        self._lock = Lock()

    def state(self) -> Data:
        with self._lock:
            return _document(self._rules, self._state, self._revision)

    def move(self, request: object) -> Data:
        if not isinstance(request, dict):
            raise ValueError("Expected a JSON object")
        body = request.copy()
        revision = body.pop("revision", None)
        kind = body.pop("type", None)
        with self._lock:
            if type(revision) is not int or revision != self._revision:
                raise ValueError("This turn has changed. Refresh the table.")
            out, receipt = _stage(self._rules, self._state, kind, body)
            result = _document(self._rules, out, self._revision + 1)
            result["receipt"] = dict(type=kind, **receipt)
            self._state, self._revision = out, self._revision + 1
            return result


class _Handler(BaseHTTPRequestHandler):
    """Only the local page may submit moves. No static file or listing routes."""

    server: "_Server"
    timeout = 5

    def _local(self) -> bool:
        host = f"127.0.0.1:{self.server.server_port}"
        origins = self.headers.get_all("Origin", [])
        sites = self.headers.get_all("Sec-Fetch-Site", [])
        reading = self.command == "GET"
        return (
            self.headers.get_all("Host") == [host]
            and (origins == ["http://" + host] or (reading and not origins))
            and (
                not sites or sites == ["same-origin"] or (reading and sites == ["none"])
            )
        )

    def _send(self, status: int, data: bytes, mime: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; "
            "img-src data:; font-src data:; connect-src 'self'; frame-ancestors 'none'; "
            "base-uri 'none'; form-action 'none'",
        )
        self.end_headers()
        self.wfile.write(data)

    def _json(self, status: int, data: Data) -> None:
        self._send(status, json.dumps(data).encode(), "application/json")

    def do_GET(self) -> None:
        if not self._local():
            self._json(403, {"error": "Use the local table URL"})
        elif self.path == "/":
            self._send(200, self.server.page, "text/html")
        elif self.path == "/api/state":
            self._json(200, self.server.table.state())
        else:
            self._json(404, {"error": "Unknown location"})

    def _read(self) -> object:
        lengths = self.headers.get_all("Content-Length", [])
        if (
            len(self.headers.get_all("Content-Type", [])) != 1
            or self.headers.get_content_type() != "application/json"
            or "Transfer-Encoding" in self.headers
            or len(lengths) != 1
            or not lengths[0].isdecimal()
            or not 0 < int(lengths[0]) <= 16384
        ):
            raise ValueError("Send a JSON move of at most 16 KiB")
        size = int(lengths[0])
        raw = self.rfile.read(size)
        if len(raw) != size:
            raise ValueError("Incomplete move")
        try:
            return json.loads(raw.decode("utf8"), object_pairs_hook=unique)
        except (ValueError, RecursionError) as exc:
            raise ValueError("Malformed JSON move") from exc

    def do_POST(self) -> None:
        if not self._local():
            self._json(403, {"error": "Only the local table may submit moves"})
        elif self.path != "/api/move":
            self._json(404, {"error": "Unknown location"})
        else:
            try:
                result = self.server.table.move(self._read())
            except ValueError as exc:
                self._json(400, {"error": str(exc)})
            else:
                self._json(200, result)


class _Table(Protocol):
    def state(self) -> Data: ...
    def move(self, request: object) -> Data: ...


class _Server(ThreadingHTTPServer):
    def __init__(self, page: bytes, table: _Table, port: int) -> None:
        self.page = page
        self.table = table
        super().__init__(("127.0.0.1", port), _Handler)


def server(
    page: bytes, seed: int, port: int = 8765, *, table: _Table | None = None
) -> ThreadingHTTPServer:
    """Use as a context manager so the listening socket always closes."""
    return _Server(page, Hotseat(seed) if table is None else table, port)
