#!/usr/bin/env python3
"""High-throughput Gemini API batch playtest runner for Mental Rental Six Keys.

Usage (once GEMINI_API_KEY is exported or in .env and `pip install -U google-genai`):
    python3 scripts/run_six_keys_api_batch.py --games 30 --concurrency 12 --model gemini-3.5-flash-lite
    python3 scripts/run_six_keys_api_batch.py --games 30 --concurrency 10 --model gemini-4-hydrogen
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from mental_rental.six_keys import VERSION, audit  # noqa: E402
from mental_rental.six_keys_batch import (  # noqa: E402
    GameRunResult,
    play_async_game,
)
from mental_rental.six_keys_telemetry import aggregate_batch  # noqa: E402


def _load_dotenv(dotenv_path: Path) -> None:
    if not dotenv_path.exists():
        return
    for raw in dotenv_path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if line and not line.startswith("#") and "=" in line:
            k, _, v = line.partition("=")
            os.environ.setdefault(k.strip(), v.strip().strip("'\""))


async def _run_batch(args: argparse.Namespace) -> None:
    _load_dotenv(ROOT / ".env")
    if not os.environ.get("GEMINI_API_KEY"):
        raise SystemExit("GEMINI_API_KEY is not set (export it or add it to .env).")
    from google import genai  # type: ignore[import-not-found]

    client = genai.Client()
    call_sem = asyncio.Semaphore(args.concurrency * 4)
    game_sem = asyncio.Semaphore(args.concurrency)

    async def api_ask(
        seat: int, phase_name: str, prompt: str, schema: dict[str, object]
    ) -> dict[str, object]:
        del seat, phase_name
        async with call_sem:
            interaction = await asyncio.to_thread(
                client.interactions.create,
                model=args.model,
                input=prompt,
                store=False,
                response_format={
                    "type": "text",
                    "mime_type": "application/json",
                    "schema": schema,
                },
            )
            text = interaction.output_text or "{}"
            parsed = json.loads(text)
            return parsed if isinstance(parsed, dict) else {}

    async def run_one(idx: int) -> GameRunResult:
        seed = args.base_seed + idx
        async with game_sem:
            res = await play_async_game(
                seed,
                api_ask,
                version=args.version,
                players=args.players,
                game_index=idx,
            )
            audit(res.table.game)
            print(
                f"[{idx + 1}/{args.games}] seed={seed} -> {res.table.game.result} "
                f"({res.table.game.week}w, {res.duration_s}s)"
            )
            return res

    t0 = time.monotonic()
    runs = await asyncio.gather(*(run_one(i) for i in range(args.games)))
    out_dir = Path(args.out_dir)
    md = aggregate_batch(list(runs), out_dir)
    elapsed = round(time.monotonic() - t0, 1)
    print(f"\nCompleted {len(runs)} games in {elapsed}s -> {out_dir / 'summary.md'}\n")
    print(md)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Six Keys AI playtest batches.")
    parser.add_argument("--games", type=int, default=30)
    parser.add_argument("--players", type=int, default=4)
    parser.add_argument("--base-seed", type=int, default=603000)
    parser.add_argument("--concurrency", type=int, default=12)
    parser.add_argument("--model", type=str, default="gemini-3.5-flash-lite")
    parser.add_argument("--version", type=str, default=VERSION)
    parser.add_argument(
        "--out-dir",
        type=str,
        default=str(ROOT / "outputs" / "playtests" / "six_keys" / "api-batch-066"),
    )
    asyncio.run(_run_batch(parser.parse_args()))


if __name__ == "__main__":
    main()
