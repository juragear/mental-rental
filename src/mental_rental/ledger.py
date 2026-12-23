"""Append-only research history. All private card identities stay in this file."""

from __future__ import annotations

import json
import os
from copy import deepcopy
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import TextIO

from .engine import check
from .negotiation import EVENTS, next_party
from .model import (
    Data,
    Rules,
    State,
    Player,
    Streams,
    canonical,
    digest,
    manifest,
    unique,
)

INITIAL = "GAME_INITIALIZED"
TURN = "ACTION_COMMITTED"
RENT = "RENT_SETTLED"
END = "GAME_ENDED"
DISCUSSION = ("RENT_TALK", "TOKEN_TALK")
INFO = (
    *DISCUSSION,
    "ACTIONS_EVALUATED",
    "ACTION_SELECTED",
    "ACTION_ATTEMPTED",
    "ACTION_REJECTED",
    END,
)


def restore(data: Data) -> State:
    values = deepcopy(data)
    players = values["players"]
    if set(players) != set(values["order"]):
        raise ValueError("Player order mismatch")
    values["players"] = {p: Player(**players[p]) for p in values["order"]}
    values["streams"] = Streams(**values["streams"])
    values["installed"] = {k: tuple(v) for k, v in values["installed"].items()}
    return State(**values)


def operations(before: State, after: State) -> list[Data]:
    """Only changed values are journalled. Ordered zones include actual shuffle outcomes."""
    old, new = asdict(before), asdict(after)
    changes = []
    for field, value in new.items():
        if value == old[field]:
            continue
        if field in ("players", "decks", "discards"):
            for key in sorted(value):
                if value[key] != old[field][key]:
                    changes.append(dict(field=field, key=key, value=value[key]))
        else:
            changes.append(dict(field=field, value=value))
    return changes


def reduce_event(s: State, changes: list[Data]) -> State:
    values = asdict(s)
    for op in changes:
        field = op["field"]
        if field not in values or field in ("game_id", "order"):
            raise ValueError("Invalid state field")
        if "key" in op:
            if (
                field not in ("players", "decks", "discards")
                or op["key"] not in values[field]
            ):
                raise ValueError("Invalid zone")
            values[field][op["key"]] = op["value"]
        else:
            values[field] = op["value"]
    return restore(values)


def envelope(
    sequence: int,
    kind: str,
    context: State,
    transaction: str,
    previous: str | None,
    payload: Data,
    before: str | None,
    after: str,
    parent: str | None = None,
) -> Data:
    actor = None if kind in (INITIAL, RENT, END) else context.active
    if kind in DISCUSSION:
        actor = payload["facts"]["actor"]
    correlation = transaction
    if kind in EVENTS:
        actor = payload["facts"]["actor"]
        correlation = payload["facts"]["offer"]["negotiation_id"]
    return dict(
        schema_version=1,
        game_id=context.game_id,
        sequence=sequence,
        event_id=f"{context.game_id}:{sequence}",
        transaction_id=transaction,
        correlation_id=correlation,
        parent_event_id=parent,
        month=context.month,
        round=context.round,
        active_player=None if kind == INITIAL else context.active,
        actor_id=actor,
        type=kind,
        payload=payload,
        visibility="research",
        viewers=[],
        mutates_state=kind not in INFO,
        before_hash=before,
        after_hash=after,
        previous_digest=previous,
    )


class Writer:
    def __init__(self, stream: TextIO):
        self.stream = stream
        self.count = 0
        self.previous: str | None = None
        self.state_hash: str | None = None
        self.failed = False
        self.closed = False
        self.transactions: dict[str, str] = {}

    def append(
        self,
        kind: str,
        s: State,
        payload: Data,
        transaction: str,
        result: State | None = None,
        parent: str | None = None,
    ) -> str:
        if self.failed or self.closed:
            raise ValueError("History closed")
        if kind != INITIAL and self.state_hash != s.hash():
            raise ValueError("Stale prior state")
        if kind not in INFO and transaction in self.transactions:
            raise ValueError("Duplicate transaction")
        after = (result or s).hash()
        row = envelope(
            self.count + 1,
            kind,
            s,
            transaction,
            self.previous,
            payload,
            self.state_hash,
            after,
            parent,
        )
        row["digest"] = digest(row)
        line = canonical(row) + "\n"
        self.failed = True
        if self.stream.write(line) != len(line):
            raise OSError("Incomplete ledger write")
        self.stream.flush()
        if kind not in INFO or kind == END:
            os.fsync(self.stream.fileno())
        self.failed = False
        self.count += 1
        self.previous = row["digest"]
        self.state_hash = after
        if kind not in INFO:
            self.transactions[transaction] = row["event_id"]
        self.closed = kind == END
        return row["event_id"]

    def start(self, inputs: Data, s: State) -> None:
        self.append(INITIAL, s, dict(manifest=inputs, setup=asdict(s)), "setup", s)

    def decision(
        self,
        s: State,
        transaction: str,
        options: list[Data],
        selected: Data,
        reason: str,
    ) -> str:
        evaluated = self.append(
            "ACTIONS_EVALUATED", s, dict(options=options), transaction
        )
        choice = self.append(
            "ACTION_SELECTED",
            s,
            dict(intent=selected, reason=reason),
            transaction,
            parent=evaluated,
        )
        return self.append(
            "ACTION_ATTEMPTED", s, dict(intent=selected), transaction, parent=choice
        )

    def commit(
        self,
        kind: str,
        s: State,
        result: State,
        tx: str,
        facts: Data,
        parent: str | None = None,
    ) -> None:
        payload = dict(facts=facts, operations=operations(s, result))
        self.append(kind, s, payload, tx, result, parent)

    def finish(self, s: State) -> None:
        self.append(
            END, s, dict(status=s.status, winner=s.winner, events=self.count + 1), "end"
        )


def decode(line: bytes, seq: int, previous: str | None) -> Data:
    if not line.endswith(b"\n"):
        raise ValueError("Incomplete trailing line")
    row = json.loads(line, object_pairs_hook=unique)
    if (
        not isinstance(row, dict)
        or row.get("sequence") != seq
        or row.get("schema_version") != 1
    ):
        raise ValueError("Invalid sequence or schema")
    signature = row.pop("digest")
    if signature != digest(row) or row["previous_digest"] != previous:
        raise ValueError("Broken event digest")
    row["digest"] = signature
    return row


def verify_commit(row: Data, prior: State, result: State) -> None:
    payload = row["payload"]
    facts = payload["facts"]
    if not isinstance(facts, dict) or canonical(operations(prior, result)) != canonical(
        payload["operations"]
    ):
        raise ValueError("Invalid operation batch")
    if row["type"] in EVENTS:
        old = prior.talk.get("pending")
        offer = result.talk.get("pending", old)
        if not offer:
            raise ValueError("Missing trade offer")
        actor = next_party(prior) if old else offer["proposer"]
        if (
            facts["offer"] != offer
            or facts["actor"] != actor
            or facts["type"] != row["type"]
        ):
            raise ValueError("Offer facts mismatch")
    elif row["type"] == TURN:
        p = facts["player"]
        if (
            p != prior.active
            or facts["state_hash"] != result.hash()
            or facts["transaction"] != row["transaction_id"]
            or facts["action"] != facts["intent"]["kind"]
            or facts["before"] != prior.players[p].cash
            or facts["after"] != result.players[p].cash
        ):
            raise ValueError("Turn facts mismatch")
    elif prior.actions:
        if set(facts) != set(prior.players):
            raise ValueError("Missing household payment")
    else:
        if set(facts) != set(prior.players):
            raise ValueError("Missing rent record")
        for p, item in facts.items():
            before = prior.players[p]
            if (
                item["player"] != p
                or item["due"] != before.rent
                or item["paid"] + item["short"] != item["due"]
                or item["cash"] != before.cash + item["income"] - item["paid"]
                or item["cash"] != result.players[p].cash
                or item["strikes"] != result.strikes
            ):
                raise ValueError("Settlement facts mismatch")


def verify_household(r: Rules, s: State, result: State, facts: Data) -> None:
    from .household import Exchange, Split
    from .engine import settle_month

    raw = facts[s.order[0]]["agreement"]
    offer = Split(
        raw["state"],
        raw["proposer"],
        tuple((p, n) for p, n in raw["shares"]),
        tuple(Exchange(**t) for t in raw["trades"]),
        tuple(raw["signed"]),
        raw["revision"],
    )
    claims = {p: v["goal"] for p, v in facts.items() if v["goal"]}
    expected, records = settle_month(
        r, s, claims, offer, tuple(facts[s.order[0]].get("broken", []))
    )
    if result != expected or canonical(records) != canonical(facts):
        raise ValueError("Household payment mismatch")


def apply_event(r: Rules, s: State | None, row: Data) -> State:
    kind, payload = row["type"], row["payload"]
    if not isinstance(payload, dict):
        raise ValueError("Invalid payload")
    if s is None:
        if kind != INITIAL or row["before_hash"] is not None:
            raise ValueError("Missing initialization")
        result = restore(payload["setup"])
        if (
            digest(manifest(r, result.streams.seed)) != result.game_id
            or digest(payload["manifest"]) != result.game_id
        ):
            raise ValueError("Manifest or rules mismatch")
    elif s.hash() != row["before_hash"] or s.game_id != row["game_id"]:
        raise ValueError("Invalid prior state")
    elif kind in (TURN, RENT, *EVENTS):
        market = kind in EVENTS and r.scenario.get("open_trading")
        if s.status != "running" or (
            not market and (kind != RENT) != (s.active is not None)
        ):
            raise ValueError("Invalid commit boundary")
        if (
            kind == "OFFER_CREATED"
            and not market
            and payload["facts"]["actor"] != s.active
        ):
            raise ValueError("Wrong trade initiator")
        result = reduce_event(s, payload["operations"])
        if result.sequence <= s.sequence or not isinstance(payload["facts"], dict):
            raise ValueError("Invalid commit")
        verify_commit(row, s, result)
        if kind == RENT and s.actions:
            verify_household(r, s, result, payload["facts"])
    elif kind in INFO:
        result = s
        if kind == END and (
            s.status == "running"
            or payload != dict(status=s.status, winner=s.winner, events=row["sequence"])
        ):
            raise ValueError("Invalid closure")
    else:
        raise ValueError("Unknown event")
    if kind not in INFO:
        check(r, result)
    if result.hash() != row["after_hash"] or result.game_id != row["game_id"]:
        raise ValueError("Invalid resulting state")
    return result


@dataclass
class History:
    events: list[Data]
    states: list[State]

    def at(self, sequence: int) -> State:
        if not 1 <= sequence <= len(self.events):
            raise IndexError("Sequence outside the verified history")
        return deepcopy(self.states[sequence - 1])

    def snapshot(self, sequence: int) -> Data:
        state = self.at(sequence)
        row = self.events[sequence - 1]
        if row["type"] not in (INITIAL, TURN, RENT, END, *EVENTS):
            raise ValueError("Choose a committed boundary")
        return dict(
            schema_version=1,
            game_id=state.game_id,
            sequence=sequence,
            event_digest=row["digest"],
            state_hash=state.hash(),
            state=asdict(state),
        )

    def restore_snapshot(self, snapshot: Data) -> State:
        expected = self.snapshot(snapshot["sequence"])
        if digest(snapshot) != digest(expected):
            raise ValueError("Stale or altered snapshot")
        return restore(snapshot["state"])


def replay(path: Path, r: Rules, through: int | None = None) -> History:
    """Verify the entire file or an explicitly requested inclusive prefix."""
    history = History([], [])
    state: State | None = None
    previous = None
    committed = set()
    with path.open("rb") as stream:
        for seq, line in enumerate(stream, 1):
            try:
                row = decode(line, seq, previous)
                if history.events and history.events[-1]["type"] == END:
                    raise ValueError("Record after closure")
                context = state
                state = apply_event(r, state, row)
                tx = row["transaction_id"]
                parent = row["parent_event_id"]
                if parent is not None and (
                    not history.events
                    or parent != history.events[-1]["event_id"]
                    or tx != history.events[-1]["transaction_id"]
                ):
                    raise ValueError("Broken decision chain")
                expected = envelope(
                    seq,
                    row["type"],
                    context or state,
                    tx,
                    previous,
                    row["payload"],
                    row["before_hash"],
                    row["after_hash"],
                    row["parent_event_id"],
                )
                if dict(expected, digest=row["digest"]) != row:
                    raise ValueError("Invalid envelope")
                if row["mutates_state"]:
                    if tx in committed:
                        raise ValueError("Duplicate transaction")
                    committed.add(tx)
            except (
                KeyError,
                ValueError,
                TypeError,
                IndexError,
                AttributeError,
            ) as error:
                raise ValueError(f"Sequence {seq}: {error}") from error
            history.events.append(row)
            history.states.append(state)
            previous = row["digest"]
            if seq == through:
                return history
    if through is not None or not history.events or history.events[-1]["type"] != END:
        raise ValueError(f"Sequence {len(history.events) + 1}: incomplete history")
    return history
