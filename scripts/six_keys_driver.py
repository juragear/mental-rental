"""Authoritative command-tape driver for live Six Keys 06.x playtests (2-4P)."""

from __future__ import annotations

import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from mental_rental.moving import NAMES  # noqa: E402
from mental_rental.six_keys import VERSION, setup  # noqa: E402
from mental_rental.six_keys_live import SixKeysTable, parse_seat  # noqa: E402


def _active_label(t: SixKeysTable) -> str:
    if t.opener_chooser >= 0:
        return f"OPENER({NAMES[t.opener_chooser]})"
    if t.overflow >= 0:
        return f"DISCARD({NAMES[t.overflow]})"
    return NAMES[t.active_seat()] if t.active_seat() >= 0 else "RENT"


def _load(run_dir: Path) -> SixKeysTable:
    meta = json.loads((run_dir / "meta.json").read_text(encoding="utf-8"))
    table = SixKeysTable(
        game=setup(meta["seed"], version=meta["version"], players=meta["players"])
    )
    log_file = run_dir / "log.jsonl"
    if log_file.exists():
        for raw in log_file.read_text(encoding="utf-8").splitlines():
            if raw.strip():
                seat_idx, line = json.loads(raw)
                table.submit(seat_idx, line)
    return table


def main() -> None:
    if len(sys.argv) < 3:
        raise SystemExit(
            "Usage: six_keys_driver.py <RUN_DIR> <init SEED [PLAYERS] [VERSION]|view NAME|status|cmd NAME LINE|transcript>"
        )
    run_dir = Path(sys.argv[1])
    if not run_dir.is_absolute():
        run_dir = ROOT / run_dir
    run_dir.mkdir(parents=True, exist_ok=True)
    mode = sys.argv[2]
    if mode == "init":
        seed = int(sys.argv[3])
        players = int(sys.argv[4]) if len(sys.argv) > 4 else 4
        version = sys.argv[5] if len(sys.argv) > 5 else VERSION
        (run_dir / "meta.json").write_text(
            json.dumps({"seed": seed, "players": players, "version": version}),
            encoding="utf-8",
        )
        (run_dir / "log.jsonl").write_text("", encoding="utf-8")
        t = _load(run_dir)
        print(
            f"Initialized {version} ({players}P, seed {seed}) in {run_dir}. Active: {NAMES[t.active_seat()]}"
        )
        return
    t = _load(run_dir)
    if mode == "status":
        print(
            f"Week {t.game.week}/{t.game.last_week} Turn {t.turn}/{t.week_turns()} Active={_active_label(t)} "
            f"Result={t.game.result or 'LIVE'} Paid={[NAMES[p] for p in t.paid]} "
            f"Offers={list(t.offers.keys())} Keys={ {k: NAMES[v] for k, v in t.game.keys.items()} }"
        )
        return
    if mode == "view":
        p = parse_seat(sys.argv[3])
        print(t.info(p))
        return
    if mode == "cmd":
        p = parse_seat(sys.argv[3])
        line = sys.argv[4]
        t.submit(p, line)
        with (run_dir / "log.jsonl").open("a", encoding="utf-8") as handle:
            handle.write(json.dumps([p, line]) + "\n")
        print(f"OK [{NAMES[p]}]: {line}")
        print(
            f"NEXT: Week {t.game.week}/{t.game.last_week} Turn {t.turn}/{t.week_turns()} Active={_active_label(t)} "
            f"Result={t.game.result or 'LIVE'} Paid={[NAMES[q] for q in t.paid]} Offers={list(t.offers.keys())}"
        )
        return
    if mode == "transcript":
        out = "\n".join(t.chat)
        (run_dir / "transcript.txt").write_text(out + "\n", encoding="utf-8")
        print(f"Wrote {len(t.chat)} lines to {run_dir / 'transcript.txt'}")
        return
    raise SystemExit(f"Unknown mode: {mode}")


if __name__ == "__main__":
    main()
