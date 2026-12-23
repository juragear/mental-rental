"""Private seat console. Each accepted decision is persisted under an advisory lock."""

from __future__ import annotations
import fcntl
import json
from pathlib import Path
import sys
import time
from .plus import DECK, House, Invite, ROOMS, checkout, party_rewards, stage, start

ROOT = Path("outputs/playtests/plus")
SERIES = {"pilot": ("porch-1", 253100, 3), "study": ("porch-2", 253200, 30)}


SERIES["move"] = ("porch-5", 253200, 4)
SERIES["confirm"] = ("porch-5", 253204, 26)
SERIES["matched"] = ("porch-5", 253200, 30)
EXAMPLES = (3, 4, 11, 18, 23, 26)
SAMPLES = {"shift": EXAMPLES, "call": EXAMPLES}
FLOOR_CASES = (2, 3, 12, 16, 20, 25)
SAMPLES.update(floor=FLOOR_CASES, chorus=FLOOR_CASES)
SERIES["shift"] = ("porch-6", 253200, len(EXAMPLES))
SERIES["call"] = ("porch-7", 253200, len(EXAMPLES))
SERIES["open"] = ("porch-8", 254100, 30)
SERIES["duet"] = ("porch-9", 254100, 30)
SERIES["floor"] = ("porch-10", 254100, len(FLOOR_CASES))
SERIES["chorus"] = ("porch-11", 254100, len(FLOOR_CASES))
SERIES["split"] = ("porch-12", 254100, len(FLOOR_CASES))
SAMPLES["split"] = FLOOR_CASES
SERIES["lease"] = ("porch-13", 254100, 30)
SERIES["market"] = ("porch-10", 255000, 30)
SERIES["lastcall"] = ("porch-14", 255300, 30)
ENDINGS = (("floor", 1), ("market", 2), ("market", 1), ("floor", 4))
SERIES["finale"] = ("paired", 0, len(ENDINGS) * 2)


def initial(label: str, i: int) -> House:
    n = SERIES[label][2]
    if not 1 <= i <= n:
        raise ValueError("Unknown table")
    if label == "finale":
        base, number = ENDINGS[(i - 1) % len(ENDINGS)]
        g = week_eight(base, number)
        if i > len(ENDINGS):
            g.edition = "porch-15"
        return g
    return opening(label, i)


def opening(label: str, i: int) -> House:
    version, seed, _ = SERIES[label]
    if label in SAMPLES:
        i = SAMPLES[label][i - 1]
    return start(seed + i - 1, version, (i - 1) % 4 + 1)


def read_game(label: str, i: int) -> House:
    g = initial(label, i)
    path = ROOT / label / f"{i}.jsonl"
    if path.exists():
        for line in path.read_text().splitlines():
            p, x = json.loads(line)
            g = stage(g, p, x)
    return g


def three_weeks() -> House:
    """Resume the first Open Floor showcase before anyone has acted in week eight."""
    return week_eight("floor", 1)


def week_eight(label: str, i: int) -> House:
    if (label, i) not in ENDINGS:
        raise ValueError("Choose a saved Open Floor ending")
    g = opening(label, i)
    with (ROOT / label / f"{i}.jsonl").open(encoding="utf-8") as log:
        for line in log:
            p, move = json.loads(line)
            g = stage(g, p, move)
            if g.week == 8:
                return g
    raise ValueError("The Open Floor showcase did not reach week eight")


def faces(ids: list[str]) -> str:
    return "".join(DECK[c].code for c in ids)


def info(g: House, r: str) -> str:
    name = r + faces(g.piles[r][:1])
    if r not in g.offers:
        return name
    if len(g.visits[r]) == 2:
        return r + "--"
    o = g.offers[r]
    reserve = f"@{o.only}" if o.only else ""
    swap = f"x{o.give}{o.want}" if o.give else ""
    return f"{name}({o.host}/{o.price}{reserve}{swap})"


def seq(values: dict[int, int]) -> str:
    return ",".join(str(values.get(i, "-")) for i in range(1, 5))


def speech(e: dict) -> str:
    words = [f"{j}:{cmd} {msg}" for j, cmd, msg in e.get("talk", [])]
    if e["chat"]:
        words.append(f"{e['p']}:{e['chat']}")
    return " ".join(words)


def visible(cards: list[str]) -> str:
    return " ".join(f"{DECK[t].day}/{DECK[t].night}{DECK[t].reward}" for t in cards)


def swap_preview(g: House) -> str:
    if not g.called:
        return ""
    if g.pitches:
        return "".join(preview(g, o) for o in g.pitches.values() if o)
    offer = g.counter or g.offers[g.called]
    return preview(g, offer)


def preview(g: House, offer: Invite) -> str:
    if not offer.give:
        return ""
    h, p = offer.host, offer.only
    a, b = g.beds[h].copy(), g.beds[p].copy()
    x, y = offer.give - 1, offer.want - 1
    a[x], b[y] = b[y], a[x]
    stars = []
    for seat, bed, partner in [(h, a, b), (p, b, a)]:
        moon, tip = party_rewards(g.rules, g.called, bed, partner)
        sun = sum(DECK[t].day == g.called for t in bed) if seat == p else 0
        net = offer.price if seat == h else g.rules.wage - offer.price
        stars.append(f"P{seat}+{sun}sun+{moon}moon cash{net + tip:+}")
    return " Deal now " + " ".join(stars)


def view(g: House, p: int) -> str:
    mode = g.due(p)
    last = [h for h in g.history if not h["p"]]
    news = ""
    clear = g.rules.call_now and g.rules.move_scored
    if last and clear:
        news = " last " + seq(last[-1]["pledges"]) + " paid " + seq(last[-1]["paid"])
    elif last and mode != "bid":
        news = " prev" + seq(last[-1]["paid"])
    detail = ""
    if mode != "bid":
        cards = visible if clear else faces
        beds = " ".join(f"{i}=" + cards(b) for i, b in g.beds.items())
        detail = beds + " " + " ".join(info(g, r) for r in ROOMS)
        if clear:
            detail += swap_preview(g)
    chat = " ".join(
        speech(e)
        for e in g.history
        if e["p"] and (e["chat"] or e.get("talk")) and e["week"] == g.week
    )
    funds = f" HOUSE ${sum(g.cash.values())}" if g.rules.swap_job else ""
    if g.called:
        mode += " " + g.called
    if g.counter:
        c = g.counter
        term = f"x{c.give}{c.want}" if c.give else ""
        mode += f" P{c.only} asks {c.price}{term} yes/pass"
    if g.talk:
        chat += " " + " ".join(f"{j}:{cmd} {msg}" for j, cmd, msg in g.talk)
    return (
        f"{mode}{funds} w{g.week} s{g.strikes} first{g.opener} v{seq(g.vp)} \u0024{seq(g.cash)} "
        f"say{seq(g.promises)}{news} {detail} {chat}"
    )


def do_lines(label: str, p: int, games: dict[int, House], lines: list[str]) -> None:
    for line in lines:
        if not line.strip():
            continue
        n, _, choice = line.strip().partition(" ")
        try:
            i = int(n)
            updated = stage(games[i], p, choice.strip())
            records = [(p, choice.strip()), *checkout(updated)]
            for seat, amount in records[1:]:
                updated = stage(updated, seat, amount)
            with (ROOT / label / f"{i}.jsonl").open("a") as out:
                out.writelines(json.dumps(r) + "\n" for r in records)
            games[i] = updated
        except (KeyError, ValueError) as e:
            print(f"Rejected {n} {e}")


def recall(g: House, p: int, first_week: int = 1) -> str:
    out = []
    for e in g.history:
        if e["week"] < first_week:
            continue
        if not e["p"]:
            bonus = (
                f" lease+{e['lease_value']}toP{e['lease_holder']}"
                if "lease_holder" in e
                else ""
            )
            out.append(f"pay{seq(e['paid'])}{bonus} v{seq(e['vp'])} s{e['strikes']}")
        else:
            for seat, cmd, chat in e.get("talk", []):
                out.append(f"{seat} {cmd} {chat}".strip())
            out.append(f"{e['p']} {e['cmd']} {e['chat']}".strip())
    return " / ".join(out) + f" END winner{g.result} $" + seq(g.cash)


def batch(label: str, p: int, lines: list[str], review: bool = False) -> bool:
    folder = ROOT / label
    folder.mkdir(exist_ok=True)
    with (folder / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        games = {i: read_game(label, i) for i in range(1, SERIES[label][2] + 1)}
        if review:
            for num in lines:
                if num.strip():
                    g = games[int(num)]
                    if g.result is not None:
                        print(num, recall(g, p, 8 if label == "finale" else 1))
            return True
        do_lines(label, p, games, lines)
        pending = False
        for i, g in games.items():
            if g.due(p) not in ("-", "end"):
                if label == "finale":
                    print(i, "PARTNER" if g.rules.hospitality else "OWN", view(g, p))
                else:
                    print(i, view(g, p))
                pending = True
        if all(g.result is not None for g in games.values()):
            print("FINISHED. Use review with game numbers one per line.")
            return True
        return pending


if __name__ == "__main__":
    label, seat, *args = sys.argv[1:]
    if int(seat) not in range(1, 5):
        raise ValueError("Unknown seat")
    lines = sys.stdin.read().splitlines()
    deadline = time.monotonic() + (15.0 if "listen" in args else 0.8)
    while True:
        if batch(label, int(seat), lines, "review" in args):
            break
        if time.monotonic() >= deadline:
            print("WAIT")
            break
        lines = []
        time.sleep(0.4)
