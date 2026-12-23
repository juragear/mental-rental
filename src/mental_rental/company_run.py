"""Company-1 invitation experiment on the same Communal openings and rent model."""

from collections import Counter
from dataclasses import asdict, dataclass, field

from .access_run import commit, commitments, decide, totals
from .bedroom_access import History, NAMES, best, terms
from .bedroom_cards import EDITIONS, SOCIAL_EDITIONS, get_card
from .bedroom_play import Choice, choices
from .bedrooms import Home, SEATS, start
from .communal_run import METRICS, inspect_month, profile, record, trade
from .company_policy import Social, code, honour, invite, pending, visit
from .model import Data, digest
from .rivalry import disrupt

VERSION = "company-bots-1"


def policy_for(shared: bool, trial: str, seat: str) -> Social:
    if trial in ("skip_invite", "honour", "independent"):
        if seat not in SEATS:
            raise ValueError("Expected a seat for the Company policy")
        if trial == "independent":
            return Social(profile(shared, "solo", seat), independent=seat)
        base = profile(shared, "full", "")
        return (
            Social(base, skip=seat)
            if trial == "skip_invite"
            else Social(base, honour=seat)
        )
    if trial not in ("full", "skip_access", "solo", "noaccess"):
        raise ValueError("Unknown Company trial")
    return Social(profile(shared, trial, seat))


@dataclass
class Table:
    policy: Social
    log: list[Data] | None
    h: History = field(default_factory=History)
    access: list[Data] = field(default_factory=list)
    invites: list[Data] = field(default_factory=list)
    stats: Counter[str] = field(default_factory=Counter)
    effects: list[Data] = field(default_factory=list)
    rivals: tuple[str, ...] = ()
    cuts: list[Data] = field(default_factory=list)


def choose(s: Home, t: Table, intervention: str) -> tuple[Home, Choice, Data]:
    style, h = t.policy.style, t.h
    options = choices(s, style.shared, commitment=terms(h.deals, s.active))
    if s.active == t.policy.independent:
        return s, best([c for c in options if "partner" not in visit(c)]), {}
    if d := pending(t.invites, s, s.active):
        if c := honour(s, options, t.policy, h, d, intervention == "keep"):
            return s, c, {}
    if c := commitments(s, style, h, options, t.access):
        return s, c, {}
    if intervention != "decline":
        if c := invite(s, options, t.policy, h, t.invites):
            return s, c, {}
    after, choice, access = decide(s, style, h, t.access, options)
    if s.active in t.rivals and not access:
        choice, cut = disrupt(s, options, choice, terms(h.deals, s.active))
        if cut:
            t.cuts.append(cut)
    return after, choice, access


def card_name(code_: str) -> str:
    return get_card(code_ + "#1", "company").name


def invitation_lines(d: Data) -> list[str]:
    host, guest = d["host"], d["guest"]
    name = card_name(d["promised"])
    benefit = d["bonus"]
    payout = " + ".join(
        f"{benefit[k]} {label}"
        for k, label in (("vp", "VP"), ("cash", "cash"), ("draws", "draw"))
        if benefit[k]
    )
    return [
        f"{host} to {guest} · Go to the {NAMES[d['room']]} and I'll play {name}. You get {payout}.",
        f"{guest} · " + ("I'm in." if d["accepted"] else "I'll pass."),
    ]


def outcome(d: Data) -> str:
    p = d["host"]
    if d["status"] == "blocked":
        return f"{p} · Someone took the last place."
    if d["status"] == "unavailable":
        return f"{p} · I can't play {card_name(d['promised'])} anymore."
    if d["status"] == "kept":
        return f"{p} · {card_name(d['promised'])}, as promised."
    return f"{p} · I've changed my mind. " + (
        f"I'll play {card_name(d['actual'])} instead."
        if d["actual"]
        else "I'm taking another move."
    )


def note_effect(s: Home, t: Table, c: Choice, due: Data | None) -> None:
    v = visit(c)
    if not v.get("partner"):
        return
    other = v["partner"]
    t.effects.append(
        dict(
            month=s.month,
            turn=s.turn,
            actor=s.active,
            other=other["player"],
            effect=v["effect"],
            room=c.move["room"],
            vp=v["vp"],
            cash=v["cash"],
            draws=v["draws"],
            bonus=other,
            invited=bool(
                due and due["guest"] == other["player"] and due["room"] == v["room"]
            ),
        )
    )


def announce_cut(cut: Data, previous: Data) -> str:
    """Use the public trade, room and target when describing the tactical move."""
    actor, target = cut["player"], cut["target"]
    new = card_name(cut["card"][:3]).lower()
    old = " and ".join(card_name(k[:3]).lower() for k in cut["removed"])
    name = cut["effect"].lower()
    if (
        previous.get("event") == "TRADE_COMMITTED"
        and previous["seller"] == target
        and previous["item"] == cut["card"]
    ):
        words = f"Thanks for the {new}. I’m putting it where the {old} was."
    elif cut["turn"] % 2:
        words = f"Out goes the {old}. Where will you get {cut['needs']} for your {name} now?"
    else:
        words = f"I’m swapping the {old} for the {new}. There goes the last shared {cut['needs']}."
    return f"{actor} to {target} · {words}"


def acting(s: Home, t: Table, intervention: str = "") -> Home:
    s = trade(s, t.h, t.policy.style, t.stats, t.log)
    due = pending(t.invites, s, s.active)
    before, cuts = len(t.invites), len(t.cuts)
    s, c, access = choose(s, t, intervention)
    talk: list[str] = []
    if due:
        due["actual"] = code(c)
        due["actual_room"] = c.move["room"]
        due["actual_partner"] = visit(c).get("partner", {})
        if t.log is not None:
            talk.append(outcome(due))
    if len(t.invites) != before:
        d = t.invites[-1]
        if d["accepted"] and c.move["room"] != d["room"]:
            raise ValueError("Guest did not enter the promised room")
        if t.log is not None:
            talk.extend(invitation_lines(d))
    if t.log is not None and len(t.cuts) > cuts:
        talk.append(announce_cut(t.cuts[-1], t.log[-1]))
    note_effect(s, t, c, due)
    return commit(s, c, access, t.policy.style, t.access, t.stats, t.log, talk)


def invite_counts(t: Table) -> Data:
    statuses = Counter(d["status"] for d in t.invites)
    if statuses["pending"] or any(
        d["accepted"] == (d["status"] == "declined") for d in t.invites
    ):
        raise ValueError("Unresolved invitation")
    return dict(
        invites=len(t.invites),
        agreed=len(t.invites) - statuses["declined"],
        **{k: statuses[k] for k in ("kept", "betrayed", "blocked", "unavailable")},
        activations=len(t.effects),
        invited_plays=sum(e["invited"] for e in t.effects),
        partner_vp=sum(e["bonus"]["vp"] for e in t.effects),
        partner_income=sum(e["bonus"]["cash"] for e in t.effects),
        partner_draws=sum(e["bonus"]["draws"] for e in t.effects),
    )


def aggression(seats: bool | str) -> tuple[str, ...]:
    """A and N specify only the disruption policy, in fixed P1 to P4 order."""
    if isinstance(seats, bool):
        return SEATS if seats else ()
    if not isinstance(seats, str) or len(seats) != len(SEATS) or set(seats) - set("AN"):
        raise ValueError("Expected four A/N seat flags")
    return tuple(p for p, flag in zip(SEATS, seats) if flag == "A")


def simulate(
    seed: int,
    shared: bool,
    trial: str = "full",
    seat: str = "",
    *,
    trace: bool = False,
    edition: str = "company",
    rivals: bool | str = False,
    override: tuple[int, int, str] | None = None,
) -> Data:
    if override and (trial != "full" or override[2] not in ("decline", "keep")):
        raise ValueError("A single change requires full play and a known decision")
    attackers = aggression(rivals)
    if attackers and (trial != "full" or override):
        raise ValueError("Rival play requires an unmodified full table")
    t = Table(policy_for(shared, trial, seat), [] if trace else None, rivals=attackers)
    if edition not in SOCIAL_EDITIONS:
        raise ValueError("Expected a social card edition")
    s = start(seed, edition=edition)
    opening = digest([s.hands, s.deck, s.reserve])
    record(t.log, s, 1, 1, [])
    while s.status == "running":
        while s.active:
            change = (
                override[2] if override and (s.month, s.turn) == override[:2] else ""
            )
            s = acting(s, t, change)
        s = inspect_month(s, t.h, t.policy.style, t.stats, t.log)
    result = dict(
        seed=seed,
        edition=s.edition,
        shared=int(shared),
        trial=trial,
        seat=seat,
        opening=opening,
        winner=s.winner or "-",
        evicted=int(not s.winner),
        strikes=s.strikes,
        **s.points,
        **{k: t.stats[k] for k in METRICS},
        **totals(t.access),
        **invite_counts(t),
    )
    return dict(
        seed=seed,
        version="rival-bots-1" if attackers else VERSION,
        **({"cuts": t.cuts, "aggressive": list(attackers)} if attackers else {}),
        cards=EDITIONS[s.edition],
        profile=asdict(t.policy),
        result=result,
        offers=t.access,
        invites=t.invites,
        effects=t.effects,
        rows=t.log,
    )


def replay(
    seed: int,
    shared: bool = True,
    trial: str = "full",
    seat: str = "",
    *,
    edition: str = "company",
    rivals: bool | str = False,
) -> Data:
    return simulate(
        seed, shared, trial, seat, trace=True, edition=edition, rivals=rivals
    )
