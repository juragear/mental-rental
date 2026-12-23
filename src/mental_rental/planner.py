"""Three-decision beam search over public projections, with no random draws."""

from dataclasses import dataclass, replace
from .model import State, Rules, Streams
from .engine import (
    Action,
    free_event,
    legal_actions,
    price,
    eligible,
    score,
    ranking,
    control,
    owned,
    remove,
    _apply,
)
from .powers import bonuses, available
from .room_bots import negotiate_key
from .social import adaptive, persona, trust, help_token
from .lease import balance, ballot_limit, lost, record_payment, carries
from .jobs import contract, tactic
from .territory import Key
from .opportunity_bots import draw_premium
from .profiles import weights
from .strategy_play import draw_value, projected, spend


@dataclass
class Path:
    board: State
    moves: tuple[Action, ...] = ()
    credit: float = 0
    value: float = 0
    reclaim: str = ""
    paid: int = 0


def visible(s: State, p: str) -> State:
    public = {"ties": s.memory.get("ties", {}).copy()}
    if "outstanding" in s.memory:
        public["outstanding"] = balance(s)
    for name in ("record", "returns"):
        if name in s.memory:
            public[name] = {k: list(v) for k, v in s.memory[name].items()}
    players = {
        q: replace(v, hand=v.hand.copy() if q == p else [], banked=v.banked.copy())
        for q, v in s.players.items()
    }
    return replace(
        s,
        players=players,
        decks={d: ["?"] * len(v) for d, v in s.decks.items()},
        streams=Streams(0),
        memory=public,
        talk={},
        game_id="",
    )


def clone(s: State) -> State:
    return replace(
        s,
        players={
            q: replace(v, hand=v.hand.copy(), banked=v.banked.copy())
            for q, v in s.players.items()
        },
        installed=s.installed.copy(),
        talk=s.talk.copy(),
        discards={k: v.copy() for k, v in s.discards.items()},
        permissions=s.permissions.copy(),
        actions=s.actions.copy(),
        active_events=s.active_events.copy(),
        spent_keys=s.spent_keys.copy(),
        distrust=s.distrust.copy(),
        decks=s.decks.copy(),
    )


def blind_draw(s: State, d: str) -> float:
    if not available(s, d):
        return 0
    if s.decks[d]:
        s.decks[d] = s.decks[d][1:]
    else:
        s.discards[d].pop()
    return 1.55 if d == "furnishings" else 1.35


def project_key(r: Rules, s: State, p: str, k: Key, a: Action) -> float:
    s.players[p].cash += k.reward - k.fee
    s.players[k.owner].cash += k.fee
    s.spent_keys.append(k.room)
    if k.room in r.scenario.get("jobs", {}).get("shifts", {}):
        deck = r.scenario["jobs"]["shifts"][k.room]["draw"]
        return blind_draw(s, deck) if deck and a.kind == "Work" else 0
    if k.room == "R06":
        s.actions[p] += 1
    if k.room == "R07":
        s.distrust.pop(p, None)
    if k.room == "R05":
        other = min((q for q in s.order if q != p), key=lambda q: s.players[q].cash)
        s.players[other].cash += 1
    if k.room in ("R02", "R09", "R03", "R08"):
        deck = (
            "opportunities"
            if k.room == "R03" or (k.room == "R08" and a.mode == "furnishings")
            else "furnishings"
        )
        return blind_draw(s, deck)
    return 0


def project(
    r: Rules, s: State, p: str, a: Action, key: Key | None
) -> tuple[State, float]:
    t = clone(s)
    cards = 0.0
    if a.kind == "Draw":
        cards += blind_draw(t, a.mode)
        t.actions[p] -= 1
    else:
        _apply(r, t, p, a)
    perks = bonuses(r, s, p, a.kind, a.card, a.mode, bool(a.approvals))
    cash = sum(n for n, _ in perks.values())
    t.players[p].cash += min(cash, price(r, s, a)) if a.kind == "Play" else cash
    for _, d in perks.values():
        if d:
            cards += blind_draw(t, d)
    if key:
        cards += project_key(r, t, p, key, a)
    if a.kind == "Draw" and a.mode == "opportunities":
        cards += draw_premium(r, s, p)
        # A live goal is especially valuable once space is scarce.
        goals = sum(bool(r.cards[k].goal) for k in s.players[p].hand)
        if goals == 0 or len(owned(s, p)) >= 5:
            cards += 0.85
        if r.scenario.get("balance", {}).get("judgement"):
            # Furnish first if there is still no way to score most of the deck.
            if len(owned(s, p)) < 3 and not any(
                r.cards[k].rooms for k in s.players[p].hand
            ):
                cards *= 0.60
            if not s.decks[a.mode] and len(s.discards[a.mode]) == 1:
                last = s.discards[a.mode][0]
                if last not in s.players[p].hand and not eligible(r, s, p, last):
                    cards *= 0.50
    if t.month == r.config["lease_months"] and not t.actions[p]:
        cards = (
            0.65
            if a.kind == "Draw"
            and a.mode == "opportunities"
            and t.players[p].cash >= t.players[p].rent
            and len(owned(t, p)) >= 3
            else 0
        )
    if a.kind == "Draw" and r.scenario.get("balance", {}).get("outlook"):
        # An unknown draw gets less attractive with alternatives already in hand.
        if a.mode == "opportunities":
            cards *= 0.70 if len(owned(s, p)) < 3 else 0.88
    return t, cards


def rent_forecast(r: Rules, s: State, p: str) -> float:
    """Approximate other turns by a shift if short. Don't assume unseen rescue cards."""
    for q, v in s.players.items():
        if q != p and s.actions[q] and v.cash < v.rent:
            v.cash += r.config["work_wage"]
    for k, (owner, _) in s.installed.items():
        if r.cards[k].effect["op"] == "income":
            s.players[owner].cash += 1
    gap = balance(s) + sum(max(0, v.rent - v.cash) for v in s.players.values())
    cap = ballot_limit(r, gap)
    cover = sum(min(cap, max(0, v.cash - v.rent)) for v in s.players.values())
    predicted = None
    if gap and adaptive(r, p):
        from .lease_bots import projected_cover

        cover, predicted = projected_cover(r, s, p, gap)
    me = s.players[p]
    debt = max(0, me.rent - me.cash)
    for v in s.players.values():
        v.cash = max(0, v.cash - v.rent)
    if gap <= cover and gap and me.cash > 0:
        if predicted is not None:
            me.cash -= predicted
        elif r.scenario.get("table", {}).get("open_rescue"):
            from .commitments import allocate, fair_pledges

            i = (s.month - 1) % len(s.order)
            order = s.order[i:] + s.order[:i]
            spare = {q: v.cash for q, v in s.players.items()}
            offers = fair_pledges(order, gap, spare)
            me.cash -= allocate(order, offers, gap)[p]
        else:
            me.cash -= min(me.cash, cap, gap)
    # Open rescue pledges nothing when even all helpers together fall short.
    if gap > cover and carries(r) and r.scenario["table"].get("open_rescue"):
        cover = 0
    record_payment(r, s, max(0, gap - cover))
    if gap > cover:
        if (w := weights(r, p)) and not lost(r, s):
            return -2.8 * w["safety"]
        return -1000 if lost(r, s) else (-1.4 if persona(r, p) == "leech" else -2.8)
    goals = [k for k in me.hand if r.cards[k].goal and eligible(r, s, p, k)]
    if goals:
        goal = max(goals, key=lambda k: r.cards[k].vp)
        me.hand.remove(goal)
        me.banked.append(goal)
    if w := weights(r, p):
        return -debt * 0.48 * w["safety"]
    return -debt * (0.12 if persona(r, p) in ("leech", "minimum") else 0.48)


def advance(r: Rules, t: State, p: str) -> float:
    t.used = t.reclaimed = False
    if t.actions[p]:
        t.round += 1
        return 0
    strikes = t.strikes
    adjustment = rent_forecast(r, t, p)
    if r.scenario.get("balance", {}).get("selective"):
        if lost(r, t) or (
            not balance(t)
            and strikes == t.strikes
            and any(score(r, t, q) >= r.config["victory_target"] for q in t.order)
        ):
            return adjustment
    if t.month < r.config["lease_months"]:
        t.month += 1
        t.round = 1
        t.seat = (t.order.index(p) - t.month + 1) % len(t.order)
        t.actions = dict.fromkeys(t.order, r.config["rounds_per_month"])
        t.discards["opportunities"].extend(t.active_events)
        t.active_events.clear()
        t.spent_keys.clear()
        t.distrust = {q: m for q, m in t.distrust.items() if m >= t.month}
    return adjustment


def finish_value(r: Rules, s: State, p: str) -> float:
    """Use the actual tie-break order when a projected inspection ends the game."""
    own = ranking(r, s, p)
    rival = max(ranking(r, s, q) for q in s.order if q != p)
    if lost(r, s):
        return -1000.0
    # A visible win should beat a speculative extra draw or saving the key.
    lead = own[0] - rival[0]
    return float(lead + (25 if own > rival else -5) + 0.01 * min(40, own[1]))


def evaluate(r: Rules, s: State, p: str, leader: str) -> float:
    if not s.actions[p] and adaptive(r, p):
        return finish_value(r, s, p)
    if w := weights(r, p):
        return projected(r, s, p, w)
    me = s.players[p]
    pts = score(r, s, p)
    rival = score(r, s, leader)
    if not s.actions[p]:
        top = max(score(r, s, q) for q in s.order if q != p)
        return (
            pts
            - 0.8 * top
            + 8 * (pts > top)
            + 4 * (pts == top)
            + min(me.cash, 40) * 0.015
        )
    left = r.config["lease_months"] - s.month
    money = 0.28 * min(9, me.cash) + 0.04 * min(12, max(0, me.cash - 9))
    if s.actions[p] == 1 and me.cash < me.rent:
        money -= 1.1
    own = owned(s, p)
    homes = {s.installed[i][1] for i in own}
    if "elegant" in r.scenario:
        homes.intersection_update(r.scenario["territory"]["keys"])
    controlled = {x for x in homes if control(r, s, x) == p}
    assets = (
        sum(r.cards[i].category == "Amenity" for i in own)
        if "powers" in r.scenario or "elegant" not in r.scenario
        else 0
    )
    control_count = len(controlled)
    future = min(1, left / 3) * (0.6 * control_count + 0.88 * assets)
    if "jobs" in r.scenario:
        shifts = r.scenario["jobs"]["shifts"]
        style = tactic(r, p)
        strength = 2.5 if style == "monopoly" else 0.38
        if style in shifts and style in controlled:
            future += min(1, left / 3) * 2.12
        future += min(1, left / 3) * strength * len(controlled.intersection(shifts))
    goals = max(
        (r.cards[k].vp for k in me.hand if r.cards[k].goal and eligible(r, s, p, k)),
        default=0,
    )
    if adaptive(r, p):
        rival = max(score(r, s, q) for q in s.order if q != p)
        future += 0.18 * goals
    return pts - rival * 0.53 + money + future + goals * 0.65 - 0.55 * (p in s.distrust)


def candidates(r: Rules, s: State, p: str, options: list[Action]) -> list[Action]:
    choices = []
    seen = set()
    if r.scenario.get("balance", {}).get("forecast"):
        i = (s.order.index(p) + s.month + s.round - 1) % len(s.order)
        order = s.order[i:] + s.order[:i]
        options = sorted(
            options,
            key=lambda a: order.index(a.approvals[0]) if a.approvals else len(order),
        )
    for a in options:
        if a.kind in ("End", "Reclaim"):
            continue
        if (
            a.kind == "Work"
            and not a.card
            and any(x.kind == "Work" and x.card for x in options)
        ):
            continue
        if a.approvals:
            if a.kind != "Event" or len(a.approvals) != 1:
                continue
            q = a.approvals[0]
            if a.targets and q not in a.targets:
                continue
            if not help_token(r, s, p, q, a.targets, a.card):
                continue
        signature = (
            a.kind,
            a.card,
            a.mode,
            a.room,
            a.targets,
            a.returns,
            bool(a.approvals),
        )
        if signature in seen:
            continue
        seen.add(signature)
        choices.append(a)
    return choices


def cautious_gift(r: Rules, s: State, p: str, a: Action, leader: str) -> float:
    """Stress test. Expect a short rival to work before spending my token to help."""
    amount = r.cards[a.card].effect["amount_each"]
    benefit = 0.0
    for q in a.targets:
        if q == p:
            continue  # My own payout is already in the planner's cash projection.
        v = s.players[q]
        expected = v.cash + (r.config["work_wage"] if s.actions[q] else 0)
        saved = min(amount, max(0, v.rent - expected))
        benefit += (0.16 + 0.22 * s.strikes) * saved
        benefit -= 0.42 * (leader == q)
    return benefit


def event_value(r: Rules, s: State, p: str, a: Action, leader: str) -> float:
    c = r.cards[a.card]
    if eligible(r, s, p, a.card):
        return -0.65 * c.vp
    style = persona(r, p)
    if a.targets:
        if r.scenario.get("table", {}).get("selfish"):
            return cautious_gift(r, s, p, a, leader)
        rescued = sum(
            min(c.effect["amount_each"], max(0, s.players[q].rent - s.players[q].cash))
            for q in a.targets
            if q != p
        )
        thanks = sum(trust(s, p, q) > 0 for q in a.targets)
        weight = 0.16 if style in ("leech", "minimum") else 0.47
        return (
            (weight + 0.22 * s.strikes) * rescued
            + 0.38 * thanks
            - 0.42 * (leader in a.targets)
        )
    if c.effect["op"] == "work_bonus":
        shifts = sum(v.cash < v.rent and s.actions[q] > 0 for q, v in s.players.items())
        return 0.27 * shifts if style == "cooperative" else 0
    if c.effect["op"] == "discount" and s.actions[p] > 1:
        return (
            0.35
            * sum(
                s.players[q].cash >= s.players[q].rent + 1 and s.actions[q] > 0
                for q in s.order
            )
            if style == "cooperative"
            else 0
        )
    return 0


def prefixes(
    r: Rules, s: State, p: str, options: list[Action]
) -> list[tuple[State, tuple[Action, ...], float]]:
    """Only cash, sale and overtime can be free. Their effects commute.
    Build subsets iteratively, checking key availability and duplicate names.
    """
    starts: list[tuple[State, tuple[Action, ...], float]] = [(s, (), 0.0)]
    style = tactic(r, p)
    if "combo" not in r.scenario or style == "bank":
        return starts
    for a in options:
        if not free_event(r, a) or (style == "hoard" and contract(r, a.kind, a.card)):
            continue
        for board, moves, credit in starts.copy():
            if moves and a not in legal_actions(r, board, p):
                continue
            key = negotiate_key(r, board, p, a)[0]
            if contract(r, a.kind, a.card) and not key:
                continue
            t, _ = project(r, board, p, a, key)
            if w := weights(r, p):
                starts.append((t, moves + (a,), credit + spend(r, board, p, a, w)))
                continue
            # Spend a ready goal reluctantly. Table-wide effects may also help rivals.
            c = r.cards[a.card]
            loss = c.vp * (0.65 if eligible(r, board, p, a.card) else 0.09)
            if r.scenario.get("balance", {}).get("selective") and not eligible(
                r, board, p, a.card
            ):
                loss = c.vp * 0.28
            if c.temporary:
                loss += 0.05 * sum(q != p and board.actions[q] > 0 for q in board.order)
            if style == "rush":
                loss = -8
            starts.append((t, moves + (a,), credit - loss))
    return starts


def explore(
    r: Rules, node: Path, p: str, leader: str, options: list[Action], drop: str = ""
) -> list[Path]:
    # Search complete turns at equal depth. Never prune the setup card before
    # seeing the discounted install, extra income, challenge or draw it enables.
    paths = []
    for board, moves, gain in prefixes(r, node.board, p, options):
        if not board.actions[p]:
            t = clone(board)
            value = gain + advance(r, t, p) + evaluate(r, t, p, leader)
            paths.append(Path(t, moves + (Action("End"),), gain, value))
            continue
        follow = legal_actions(r, board, p) if moves else options
        choices = (
            [a for a in follow if not free_event(r, a)]
            if "combo" in r.scenario
            else follow
        )
        start = (
            replace(node, board=board, credit=node.credit + gain * 0.85**node.paid)
            if moves
            else node
        )
        branches = paid_paths(r, start, p, leader, choices, drop)
        for path in branches:
            if moves:
                path.moves = node.moves + moves + (path.moves[-1],)
        paths.extend(branches)
    return paths


def placement_credit(r: Rules, s: State, p: str, a: Action) -> float:
    bonus = 0.28 * r.cards[a.card].vp if persona(r, p) == "builder" else 0.0
    for k in a.returns:
        victim = s.installed[k][0]
        if victim != p and trust(s, p, victim) < 0:
            bonus += 0.45
    if a.returns and adaptive(r, p):
        from .space_bots import recapture_risk

        bonus -= recapture_risk(r, s, p, a)
    return bonus


def paid_paths(
    r: Rules, node: Path, p: str, leader: str, options: list[Action], drop: str = ""
) -> list[Path]:
    s = node.board
    paths = []
    for a in candidates(r, s, p, options):
        key = None if drop else negotiate_key(r, s, p, a)[0]
        if contract(r, a.kind, a.card) and (not key or tactic(r, p) == "hoard"):
            continue
        t, draws = project(r, s, p, a, key)
        bonus = placement_credit(r, s, p, a) if a.kind == "Play" else 0.0
        if tactic(r, p) == "bank" and a.kind == "Event":
            continue
        if tactic(r, p) == "cycle" and a.kind == "Draw" and a.mode == "opportunities":
            bonus += 1.5
        if w := weights(r, p):
            if a.kind == "Event":
                bonus += spend(r, s, p, a, w)
            if a.kind == "Draw":
                draws = draw_value(r, s, p, a, w, draws)
        elif a.kind == "Event":
            bonus += event_value(r, s, p, a, leader)
            if r.scenario.get("balance", {}).get("forecast") and not eligible(
                r, s, p, a.card
            ):
                # Playing a card loses its option to score, even before the goal is live.
                bonus -= (
                    r.cards[a.card].vp
                    * (
                        0.45
                        if a.targets
                        else r.scenario["balance"].get("job_loss", 0.30)
                    )
                    * min(1, (r.config["lease_months"] - s.month) / 2)
                )
        bonus += advance(r, t, p)
        # Marginal value declines as unknown cards accumulate.
        credit = (
            node.credit
            + (bonus + draws / (1 + 0.14 * len(s.players[p].hand))) * 0.85**node.paid
        )
        value = evaluate(r, t, p, leader) + credit
        paths.append(
            Path(
                t, node.moves + (a,), credit, value, drop or node.reclaim, node.paid + 1
            )
        )
    return paths


def plan(r: Rules, s: State, p: str, options: list[Action]) -> tuple[Action, str, str]:
    if not s.actions[p] and len(options) == 1:
        return Action("End"), "No action tokens left", ""
    board = visible(s, p)
    leader = max((q for q in board.order if q != p), key=lambda q: score(r, board, q))
    cfg = r.scenario["planner"]
    paths = explore(r, Path(board), p, leader, options)
    if (
        "elegant" not in r.scenario
        and len(owned(board, p)) >= r.config["ownership_tokens_per_player"]
    ):
        drop = min(owned(board, p), key=lambda k: r.cards[k].vp)
        t = clone(board)
        remove(t, drop)
        t.reclaimed = True
        plays = [
            a for a in legal_actions(r, t, p) if a.kind == "Play" and a.card != drop
        ]
        paths += explore(r, Path(t), p, leader, plays, drop)
    beam = sorted(paths, key=lambda n: n.value, reverse=True)[: cfg["width"]]
    for _ in range(1, cfg["depth"] if s.actions[p] else 1):
        branches = []
        for node in beam:
            t = node.board
            if not t.actions[p]:
                branches.append(node)
            else:
                branches.extend(explore(r, node, p, leader, legal_actions(r, t, p)))
        beam = sorted(branches, key=lambda n: n.value, reverse=True)[: cfg["width"]]
    best = beam[0]
    names = [
        (
            ("Free" if free_event(r, a) else a.kind)
            + " "
            + (r.cards[a.card].name if a.card else a.mode)
        ).strip()
        for a in best.moves
    ]
    why = (
        ("Reclaim " + r.cards[best.reclaim].name + " first. " if best.reclaim else "")
        + "Plan against "
        + leader
        + " · "
        + " → ".join(names)
    )
    return best.moves[0], why, best.reclaim
