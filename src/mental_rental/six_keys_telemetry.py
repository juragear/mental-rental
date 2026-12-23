"""Telemetry, balance aggregation, and physical friction analytics for Six Keys batches."""

from __future__ import annotations

from collections import Counter, defaultdict
import csv
import json
from pathlib import Path

from .moving import NAMES
from .six_keys import LANDLORD_BONUS_KEY, seat_order
from .six_keys_batch import GameRunResult, PERSONAS
from .six_keys_events import EVENT_BY_CODE, EVENT_CARDS

RATING_KEYS: tuple[str, ...] = (
    "fun",
    "strategy",
    "negotiation",
    "bluffing",
    "room_variety",
    "abilities",
    "pacing",
    "comeback",
    "endgame",
    "ease_of_upkeep",
    "event_deck",
)

MEMORY_EVENTS: frozenset[str] = frozenset(
    {"EV03", "EV06", "EV09", "EV12", "EV13", "EV15"}
)
PHYSICAL_SYNC_EVENTS: frozenset[str] = frozenset(
    {"EV17", "EV18", "EV22", "EV23", "EV24"}
)


def _as_int(val: object, default: int = 0) -> int:
    if isinstance(val, bool):
        return int(val)
    if isinstance(val, (int, float)):
        return int(val)
    if isinstance(val, str) and val.lstrip("-").isdigit():
        return int(val)
    return default


def _as_ints(val: object) -> list[int]:
    if isinstance(val, list):
        return [_as_int(x) for x in val]
    return []


def _winner_seats(result: str, players: int) -> list[int]:
    if result in ("Eviction", "Timeout", ""):
        return []
    names = [x.strip() for x in result.split("&")]
    return [NAMES.index(n) for n in names if n in NAMES[:players]]


def _bonus_key_flipped(run: GameRunResult) -> tuple[bool, bool]:
    g = run.table.game
    if g.version not in LANDLORD_BONUS_KEY or g.result in ("Eviction", "Timeout"):
        return False, False
    rent_logs = [e for e in g.logs if e["event"] == "rent"]
    if not rent_logs:
        return False, False
    last = rent_logs[-1]
    paid = _as_ints(last["paid"])
    bill = _as_int(last["bill"])
    if sum(paid) < bill:
        return False, False
    top = max(paid)
    if top <= 0 or paid.count(top) != 1:
        return False, False
    raw_counts = g.key_counts()
    raw_best = max((raw_counts[p], g.cash[p]) for p in g.seats())
    raw_winners = " & ".join(
        NAMES[p] for p in g.seats() if (raw_counts[p], g.cash[p]) == raw_best
    )
    return True, raw_winners != g.result


def _rent_bluff_counters(
    rents: list[dict[str, object]],
) -> tuple[int, int, int, int, bool]:
    zero_bids = 0
    zero_heists = 0
    rent_lies = 0
    empty_fist_bluffs = 0
    for r in rents:
        paid = _as_ints(r["paid"])
        pledges = _as_ints(r["pledges"])
        bill = _as_int(r["bill"])
        cleared = sum(paid) >= bill
        for p_amt, pl_amt in zip(paid, pledges):
            if p_amt == 0:
                zero_bids += 1
                if cleared:
                    zero_heists += 1
                if pl_amt >= 3:
                    empty_fist_bluffs += 1
            if p_amt < pl_amt:
                rent_lies += 1
    last_short = bool(
        rents and sum(_as_ints(rents[-1]["paid"])) < _as_int(rents[-1]["bill"])
    )
    return zero_bids, zero_heists, rent_lies, empty_fist_bluffs, last_short


def _action_counters(run: GameRunResult) -> dict[str, int]:
    g = run.table.game
    builds = [e for e in g.logs if e["event"] == "build"]
    finishes = [e for e in g.logs if e["event"] == "finish"]
    return {
        "builds": len(builds),
        "rushes": sum(1 for b in builds if _as_int(b.get("count"), 1) == 2),
        "finishes": len(finishes),
        "key_steals": sum(
            1 for f in finishes if f.get("previous") not in (None, f.get("seat"))
        ),
        "wilds_used": sum(
            1 for b in builds if b.get("as_item") and b.get("as_item") != b.get("item")
        ),
        "garden_discards": sum(1 for b in builds if b.get("from_discard")),
        "kitchen_swaps": sum(1 for e in g.logs if e["event"] == "kitchen_swap"),
        "bathroom_peeks": sum(
            1 for _, ln in run.table.tape if ln.strip().startswith("peek ")
        ),
        "offers_made": sum(1 for _, ln in run.table.tape if "offer " in ln),
        "offers_accepted": sum(1 for _, ln in run.table.tape if "accept " in ln),
        "garage_sales": sum(1 for e in g.logs if e["event"] == "garage_sale"),
    }


def extract_game_row(run: GameRunResult) -> dict[str, object]:
    g = run.table.game
    w_seats = _winner_seats(g.result, g.players)
    init_op = next(
        (
            _as_int(e["seat"])
            for e in g.logs
            if e["event"] in ("work", "build") and _as_int(e["seat"], -1) >= 0
        ),
        0,
    )
    rel_order = seat_order(init_op, g.players)
    bonus_awarded, bonus_flipped = _bonus_key_flipped(run)
    rents = [e for e in g.logs if e["event"] == "rent"]
    events = [str(e["code"]) for e in g.logs if e["event"] == "week_event"]
    z_bids, z_heists, lies, fist_bluffs, last_short = _rent_bluff_counters(rents)
    w_type = (
        "Eviction"
        if g.result in ("Eviction", "Timeout")
        else ("Shared" if len(w_seats) > 1 else "Solo")
    )
    return {
        "seed": run.seed,
        "version": run.version,
        "players": run.players,
        "result": g.result,
        "winner_type": w_type,
        "winning_personas": "|".join(run.personas[s].key for s in w_seats),
        "winning_rel_seats": "|".join(
            str(rel_order.index(s) + 1) for s in w_seats if s in rel_order
        ),
        "weeks": g.week,
        "move_out_notice": any(e["event"] == "notice" for e in g.logs),
        "house_wipes": sum(1 for e in g.logs if e["event"] == "house_wipe"),
        "strikes": g.strikes,
        "bonus_key_awarded": bonus_awarded,
        "bonus_key_flipped_winner": bonus_flipped,
        "final_shortfall_win": last_short and g.result not in ("Eviction", "Timeout"),
        "events_flipped": "|".join(events),
        **_action_counters(run),
        "zero_bids": z_bids,
        "zero_heists": z_heists,
        "rent_lies": lies,
        "empty_fist_bluffs": fist_bluffs,
        "peak_table_coins": run.peak_table_coins,
        "peak_player_coins": run.peak_player_coins,
        "deck_reshuffles": run.deck_reshuffles,
        "hand_overflows": run.hand_overflows,
        "memory_flag_weeks": sum(1 for c in events if c in MEMORY_EVENTS),
        "physical_sync_weeks": sum(1 for c in events if c in PHYSICAL_SYNC_EVENTS),
        "retries": run.retries,
        "fallbacks": run.fallbacks,
        "duration_s": run.duration_s,
        "seats_map": "|".join(
            f"{NAMES[s]}:{run.personas[s].key}" for s in range(g.players)
        ),
    }


def save_single_run(run: GameRunResult, run_dir: Path) -> None:
    run_dir.mkdir(parents=True, exist_ok=True)
    meta = {
        "seed": run.seed,
        "players": run.players,
        "version": run.version,
        "personas": {NAMES[i]: p.key for i, p in enumerate(run.personas)},
        "result": run.table.game.result,
        "duration_s": run.duration_s,
    }
    (run_dir / "meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    tape_lines = [json.dumps([seat, line]) for seat, line in run.table.tape]
    (run_dir / "log.jsonl").write_text("\n".join(tape_lines) + "\n", encoding="utf-8")
    (run_dir / "transcript.txt").write_text(
        "\n".join(run.table.chat) + "\n", encoding="utf-8"
    )
    (run_dir / "reviews.json").write_text(
        json.dumps(run.reviews, indent=2), encoding="utf-8"
    )


def _tally_event_votes(
    runs: list[GameRunResult],
) -> tuple[Counter[str], Counter[str]]:
    best_votes: Counter[str] = Counter()
    prob_votes: Counter[str] = Counter()
    for run in runs:
        for rev in run.reviews:
            b_txt = str(rev.get("best_event", "")).upper()
            p_txt = str(rev.get("problem_event", "")).upper()
            for card in EVENT_CARDS:
                if card.code in b_txt or card.title.upper() in b_txt:
                    best_votes[card.code] += 1
                if card.code in p_txt or card.title.upper() in p_txt:
                    prob_votes[card.code] += 1
    return best_votes, prob_votes


def _compute_event_rows(runs: list[GameRunResult]) -> list[dict[str, object]]:
    seen: Counter[str] = Counter()
    strikes: Counter[str] = Counter()
    finishes: Counter[str] = Counter()
    steals: Counter[str] = Counter()
    rent_ratios: defaultdict[str, list[float]] = defaultdict(list)
    best_votes, prob_votes = _tally_event_votes(runs)
    for run in runs:
        g = run.table.game
        wk_ev: dict[int, str] = {}
        for e in g.logs:
            if e["event"] == "week_event":
                code = str(e["code"])
                wk_ev[_as_int(e["week"])] = code
                seen[code] += 1
        for e in g.logs:
            code = wk_ev.get(_as_int(e["week"]), "")
            if code and e["event"] == "finish":
                finishes[code] += 1
                if e.get("previous") not in (None, e.get("seat")):
                    steals[code] += 1
            elif code and e["event"] == "rent":
                paid_sum = sum(_as_ints(e["paid"]))
                bill = _as_int(e["bill"])
                rent_ratios[code].append(paid_sum / max(1, bill))
                if paid_sum < bill:
                    strikes[code] += 1
    return [
        {
            "code": c.code,
            "title": c.title,
            "category": c.category,
            "appearances": seen[c.code],
            "avg_finishes": round(finishes[c.code] / seen[c.code], 2)
            if seen[c.code]
            else 0.0,
            "avg_steals": round(steals[c.code] / seen[c.code], 2)
            if seen[c.code]
            else 0.0,
            "shortfall_rate": round(strikes[c.code] / seen[c.code], 2)
            if seen[c.code]
            else 0.0,
            "avg_rent_ratio": round(
                sum(rent_ratios[c.code]) / len(rent_ratios[c.code]), 2
            )
            if rent_ratios[c.code]
            else 0.0,
            "best_mentions": best_votes[c.code],
            "problem_mentions": prob_votes[c.code],
        }
        for c in EVENT_CARDS
    ]


def _write_csv(path: Path, rows: list[dict[str, object]]) -> None:
    if not rows:
        return
    fieldnames = list(dict.fromkeys(k for r in rows for k in r.keys()))
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def _persona_and_seat_stats(
    runs: list[GameRunResult],
) -> tuple[dict[str, float], dict[int, float]]:
    p_wins: defaultdict[str, float] = defaultdict(float)
    p_games: Counter[str] = Counter()
    s_wins: defaultdict[int, float] = defaultdict(float)
    s_games: Counter[int] = Counter()
    for run in runs:
        g = run.table.game
        w_seats = _winner_seats(g.result, g.players)
        share = (1.0 / len(w_seats)) if w_seats else 0.0
        init_op = next(
            (
                _as_int(e["seat"])
                for e in g.logs
                if e["event"] in ("work", "build") and _as_int(e["seat"], -1) >= 0
            ),
            0,
        )
        rel = seat_order(init_op, g.players)
        for seat_idx, persona in enumerate(run.personas):
            p_games[persona.key] += 1
            pos = rel.index(seat_idx) + 1
            s_games[pos] += 1
            if seat_idx in w_seats:
                p_wins[persona.key] += share
                s_wins[pos] += share
    p_rate = {
        p.key: round(100.0 * p_wins[p.key] / max(1, p_games[p.key]), 1)
        for p in PERSONAS
    }
    s_rate = {
        pos: round(100.0 * s_wins[pos] / max(1, s_games[pos]), 1)
        for pos in sorted(s_games)
    }
    return p_rate, s_rate


def aggregate_batch(runs: list[GameRunResult], batch_dir: Path) -> str:
    batch_dir.mkdir(parents=True, exist_ok=True)
    for run in runs:
        save_single_run(run, batch_dir / f"seed-{run.seed}")
    game_rows = [extract_game_row(r) for r in runs]
    ev_rows = _compute_event_rows(runs)
    rev_rows = [{"seed": r.seed, **rev} for r in runs for rev in r.reviews]
    _write_csv(batch_dir / "games.csv", game_rows)
    _write_csv(batch_dir / "events_impact.csv", ev_rows)
    _write_csv(batch_dir / "ratings.csv", rev_rows)
    md = _render_summary_md(runs, game_rows, ev_rows, rev_rows)
    (batch_dir / "summary.md").write_text(md, encoding="utf-8")
    return md


def _rating_averages(rev_rows: list[dict[str, object]]) -> dict[str, float]:
    valid = [rv for rv in rev_rows if "fun" in rv]
    denom = max(1, len(valid))
    return {
        k: round(sum(_as_int(rv.get(k), 5) for rv in valid) / denom, 2)
        for k in RATING_KEYS
    }


def _top_events_line(ev_rows: list[dict[str, object]], key: str) -> str:
    ranked = sorted(ev_rows, key=lambda x: _as_int(x[key]), reverse=True)[:5]
    return ", ".join(
        f"{r['code']} {EVENT_BY_CODE[str(r['code'])].title} ({r[key]})" for r in ranked
    )


def _render_summary_md(
    runs: list[GameRunResult],
    game_rows: list[dict[str, object]],
    ev_rows: list[dict[str, object]],
    rev_rows: list[dict[str, object]],
) -> str:
    n = max(1, len(runs))
    types = Counter(str(r["winner_type"]) for r in game_rows)
    p_rate, s_rate = _persona_and_seat_stats(runs)
    avg_weeks = sum(_as_int(r["weeks"]) for r in game_rows) / n
    notice_pct = 100.0 * sum(1 for r in game_rows if r["move_out_notice"]) / n
    bonus_pct = 100.0 * sum(1 for r in game_rows if r["bonus_key_awarded"]) / n
    flip_pct = 100.0 * sum(1 for r in game_rows if r["bonus_key_flipped_winner"]) / n
    max_table_c = max(_as_int(r["peak_table_coins"]) for r in game_rows)
    max_player_c = max(_as_int(r["peak_player_coins"]) for r in game_rows)
    avg_reshuf = sum(_as_int(r["deck_reshuffles"]) for r in game_rows) / n
    bluffs = sum(_as_int(r["empty_fist_bluffs"]) for r in game_rows)
    frictions = [
        f"- [{rv['seat']}/{rv['persona']}, seed {rv['seed']}] {rv['physical_friction']}"
        for rv in rev_rows
        if str(rv.get("physical_friction", "")).strip()
    ][:12]
    ver = runs[0].version if runs else "six-keys"
    lines = [
        f"# Mental Rental `{ver}` — {len(runs)}-Game Agent Batch Report",
        "",
        "## 1. Core Outcomes & Pacing",
        f"- **Games:** {len(runs)} (`Solo`: {types['Solo']}, `Shared`: {types['Shared']}, `Eviction`: {types['Eviction']})",
        f"- **Avg Length:** {avg_weeks:.2f} weeks | **Move-Out Notice triggered:** {notice_pct:.1f}%",
        f"- **Landlord's Bonus Key:** awarded in {bonus_pct:.1f}% of games, flipped/decided winner in {flip_pct:.1f}%",
        f"- **Persona Win Share (seat-rotated):** {p_rate}",
        f"- **W1 Turn-Order Win Share (1=Opener .. 4=Last):** {s_rate}",
        "",
        "## 2. Averaged Agent Ratings (1–10)",
        f"- {_rating_averages(rev_rows)}",
        "",
        "## 3. Event Card Favorites & Flagged Outliers",
        f"- **Most Praised:** {_top_events_line(ev_rows, 'best_mentions')}",
        f"- **Most Flagged:** {_top_events_line(ev_rows, 'problem_mentions')}",
        "",
        "## 4. Physical Ergonomics & Component Friction Telemetry",
        f"- **Coin Supply Sizing:** Peak total table coins = `{max_table_c}c`, Peak single player = `{max_player_c}c`",
        f"- **Deck Shuffling:** Avg `{avg_reshuf:.2f}` mid-game Item discard reshuffles per game",
        f"- **Empty-Fist Rent Bluffs (`pledge >= 3c`, `rent = 0c`):** `{bluffs}` occurrences",
        "- **Sample Agent Physical Friction Notes:**",
        *frictions,
    ]
    return "\n".join(lines) + "\n"
