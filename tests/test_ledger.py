import json
from unittest.mock import patch

import pytest

from mental_rental.ledger import Writer, replay
from mental_rental.model import Streams, load_rules, manifest, setup, digest, canonical
from mental_rental.simulation import simulate, resume


@pytest.fixture(scope="module")
def saved(tmp_path_factory):
    path = tmp_path_factory.mktemp("history") / "lease.jsonl"
    rules = load_rules()
    game = simulate(42, rules, ledger=path)
    return rules, path, game


def test_canonical_ledger(saved, tmp_path):
    r, path, game = saved
    other = tmp_path / "second.jsonl"
    assert simulate(42, r, ledger=other) == game == simulate(42, r)
    assert other.read_bytes() == path.read_bytes()
    with pytest.raises(FileExistsError):
        simulate(42, r, ledger=other)
    assert other.read_bytes() == path.read_bytes()


def test_ledger_replay(saved, monkeypatch):
    r, path, game = saved

    def forbidden(*args):
        pytest.fail("Replay called the policy or randomness")

    monkeypatch.setattr(Streams, "pick", forbidden)
    monkeypatch.setattr("mental_rental.simulation.choose", forbidden)
    history = replay(path, r)
    assert history.at(1) == game.start
    assert history.at(398) == game.final
    assert all(
        history.at(i).hash() == e["after_hash"] for i, e in enumerate(history.events, 1)
    )
    assert [
        e["after_hash"] for e in history.events if e["type"] == "ACTION_COMMITTED"
    ] == [t["state_hash"] for t in game.turns]
    assert history.at(1) == history.at(4) != history.at(5)
    assert replay(path, r, through=34).at(34) == history.at(34)
    with pytest.raises(ValueError, match="Sequence 1: Manifest"):
        replay(path, load_rules(wage=2))


@pytest.mark.parametrize(
    "damage", ["gap", "duplicate", "tail", "closure", "amount", "bad_hash", "malformed"]
)
def test_ledger_replay_damage(saved, tmp_path, damage):
    r, path, _ = saved
    lines = path.read_bytes().splitlines(keepends=True)
    target = 5
    if damage == "gap":
        del lines[4]
    elif damage == "duplicate":
        lines.insert(4, lines[3])
    elif damage == "tail":
        target = len(lines)
        lines[-1] = lines[-1][:-2]
    elif damage == "closure":
        target = len(lines)
        lines.pop()
    elif damage == "malformed":
        lines[4] = b"[]\n"
    else:
        row = json.loads(lines[4])
        if damage == "amount":
            row["payload"]["facts"]["after"] += 1
        else:
            row["after_hash"] = "incorrect"
            row.pop("digest")
            row["digest"] = digest(row)
        lines[4] = (canonical(row) + "\n").encode()
    broken = tmp_path / "damaged.jsonl"
    broken.write_bytes(b"".join(lines))
    with pytest.raises(ValueError, match=f"Sequence {target}:"):
        replay(broken, r)
    assert replay(broken, r, through=4).at(4) == setup(r, 42)


def test_canonical_ledger_rejected_and_failed_write(tmp_path):
    path = tmp_path / "partial"
    r = load_rules()
    s = setup(r, 42)
    with path.open("x") as stream:
        writer = Writer(stream)
        writer.start(manifest(r, 42), s)
        writer.append("ACTION_REJECTED", s, {"reason": "Wrong seat"}, "refusal")
        with patch.object(stream, "write", side_effect=OSError("Disk full")):
            with pytest.raises(OSError):
                writer.append("ACTION_ATTEMPTED", s, {}, "new")
        with pytest.raises(ValueError, match="closed"):
            writer.append("ACTION_ATTEMPTED", s, {}, "new")
    prefix = replay(path, r, through=2)
    assert prefix.at(1) == prefix.at(2)
    with pytest.raises(ValueError, match="incomplete"):
        replay(path, r)


@pytest.mark.parametrize("sequence", [5, 33, 34, 397, 398])
def test_snapshot_resume(saved, tmp_path, sequence):
    r, path, _ = saved
    history = replay(path, r)
    snapshot = json.loads(canonical(history.snapshot(sequence)))
    dest = tmp_path / "continued.jsonl"
    assert resume(r, path, snapshot, dest).events == history.events
    assert path.read_bytes() == dest.read_bytes()
    snapshot["state"]["streams"]["counters"]["starter"] += 1
    with pytest.raises(ValueError, match="Stale"):
        history.restore_snapshot(snapshot)
    with pytest.raises(ValueError, match="boundary"):
        history.snapshot(2)


def test_ledger_replay_eviction(tmp_path):
    r = load_rules(wage=1)
    path = tmp_path / "failed.jsonl"
    game = simulate(42, r, ledger=path)
    history = replay(path, r)
    assert history.states[-1] == game.final
    assert game.final.status == "evicted" and game.final.winner is None
