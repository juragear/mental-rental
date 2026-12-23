"""Observer-only counting for the frozen Icon game. No play or policy calls."""

from .model import Data


def _awards(frame: Data, p: str, cards: Data) -> list[Data]:
    visit = frame["receipt"].get("visit", {})
    parts = visit.get("pairs", [visit] if visit else [])
    awards = []
    for i, part in enumerate(parts):
        result = part if frame["actor"] == p else part.get("partner", {})
        if result.get("player", frame["actor"]) != p or not result.get("vp"):
            continue
        k = part["effect"]
        reason = "support" if i else ("event" if k.startswith("O") else "lead")
        awards.append(
            dict(
                card=k,
                name=cards[k]["name"],
                role=reason,
                vp=result["vp"],
                source=cards[part["item"]]["name"],
                symbol=part["symbol"],
            )
        )
    return awards


def _score(prior: Data, frame: Data, cards: Data) -> list[Data]:
    lines = []
    for p, start in prior["points"].items():
        awards = _awards(frame, p, cards)
        finish = frame["state"]["points"][p]
        if start + sum(a["vp"] for a in awards) != finish:
            raise ValueError(f"Unexplained score change for {p}")
        if not awards:
            continue
        terms = [str(start)] + [str(a["vp"]) for a in awards]
        parts = []
        for a in awards:
            support = " as support" if a["role"] == "support" else ""
            label = "point" if a["vp"] == 1 else "points"
            parts.append(f"{a['vp']} {label} from {a['name']}{support}")
        gain = ", plus ".join(parts)
        spoken = f"I’m on {start}. {gain}. That takes me to {finish}."
        if frame["actor"] != p:
            spoken = f"I get {gain}. I go from {start} to {finish}."
        lines.append(
            dict(
                player=p,
                start=start,
                finish=finish,
                awards=awards,
                equation=" + ".join(terms) + f" = {finish} VP",
                spoken=spoken,
            )
        )
    return lines


def _money(prior: Data, frame: Data) -> list[str]:
    r = frame["receipt"]
    moves = []
    if frame["kind"] == "deal":
        moves.append((r["buyer"], r["seller"], r["amount"]))
    if frame["kind"] == "rent":
        moves.extend((p, "rent", paid) for p, paid in r["paid"].items() if paid)
    if r.get("action") == "Work":
        moves.append(("bank", r["player"], 8))
    if r.get("cost"):
        moves.append((r["player"], "bank", r["cost"]))
    for f in r.get("visit", {}).get("flows", []):
        if f["kind"] == "cash":
            moves.append((f["src"], f["dst"], f["amount"]))
    balances = prior["cash"].copy()
    labels = []
    for src, dst, n in moves:
        if src in balances:
            balances[src] -= n
        if dst in balances:
            balances[dst] += n
        labels.append(f"{src} → {dst} · ${n}")
    if balances != frame["state"]["cash"]:
        raise ValueError("Cash movements do not reconcile")
    return labels


def _card_count(frame: Data) -> int:
    r = frame["receipt"]
    v = r.get("visit", {})
    count = int(frame["kind"] == "deal") + int(bool(r.get("drawn")))
    count += int(bool(r.get("card"))) + len(r.get("returns", []))
    count += int(v.get("effect", "").startswith("O"))
    return (
        count
        + len(r.get("drops", []))
        + sum(flow["kind"] == "card" for flow in v.get("flows", []))
    )


def _paperwork(prior: Data, frame: Data, cards: Data) -> list[str]:
    r = frame["receipt"]
    work = []
    if r.get("returns") and r.get("install", r["room"]) == frame["actor"]:
        price = cards[r["card"]]["price"]
        amounts = [cards[k]["price"] for k in r["returns"]]
        if max(0, price - sum(amounts)) != r["cost"]:
            raise ValueError("Bedroom exchange credit disagrees")
        diff = " − ".join(f"${n}" for n in [price] + amounts)
        work.append(f"Bedroom credit · {diff} → pay ${r['cost']} ($0 minimum)")
    if frame["kind"] != "rent":
        return work
    full = sum(
        sum(cards[k]["slots"] for k in stock) == 3
        for t, stock in prior["rooms"].items()
        if t.startswith("R")
    )
    if 20 + 3 * full != r["rent"]:
        raise ValueError("Rent does not match full rooms")
    formula = "20" + " + 3" * full
    work.append(f"Rent · {formula} = ${r['rent']}" if full else "Base rent · $20")
    seats = list(prior["cash"])
    i = (
        seats.index(prior["starter"])
        if "starter" in prior
        else (frame["month"] - 1) % len(seats)
    )
    due = r["rent"]
    for p in seats[i:] + seats[:i]:
        paid = r["paid"][p]
        if paid != min(due, r["bids"][p]):
            raise ValueError("Clockwise collection mismatch")
        extra = r["bids"][p] - paid
        label = f"{p} · ${due} − ${paid} = ${due - paid} left"
        work.append(label + (f" · keeps ${extra} excess" if extra else ""))
        due -= paid
    if due != r["short"]:
        raise ValueError("Outstanding amount mismatch")
    return work


def account(prior: Data, f: Data, cards: Data) -> Data:
    """One placement per person scoring, one handling per cash or card transfer."""
    r = f["receipt"]
    state = f["state"]
    score = _score(prior, f, cards)
    cash = _money(prior, f)
    rent = f["kind"] == "rent"
    visit = int(bool(r.get("room")))
    count_in = sum(map(len, prior["doors"].values())) + visit
    count_out = sum(map(len, state["doors"].values()))
    strike = state["strikes"] - prior["strikes"]
    if strike != int(bool(r.get("short"))):
        raise ValueError("Unexpected strike")
    moves = dict(
        cards=_card_count(f),
        money=len(cash),
        arrivals=visit,
        returns=count_in - count_out,
        markers=len(score),
        dial=strike,
        bids=len(state["cash"]) if rent else 0,
    )
    if min(moves.values()) < 0:
        raise ValueError("Inconsistent visitor count")
    return dict(scores=score, cash=cash, math=_paperwork(prior, f, cards), moves=moves)


def with_tracking(data: Data) -> Data:
    """Copy the frame wrappers. The original verified episode remains untouched."""
    if data["edition"] not in (
        "icon-1",
        "social7-1",
        "weeks-1",
        "weeks20-1",
        "initiative-1",
    ):
        raise ValueError("Manual table tracking requires the Icon rules")
    prior = data["frames"][0]["state"]
    frames = []
    for f in data["frames"]:
        tally = account(prior, f, data["cards"])
        frames.append(dict(f, upkeep=tally))
        prior = f["state"]
    return dict(data, frames=frames, track=True)
