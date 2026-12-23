from dataclasses import replace
import pytest
from mental_rental.engine import Action, legal_actions, resolve, settle_month
from mental_rental.experiments import CHALLENGERS, variant
from mental_rental.household import Exchange, propose_rent, consent, rent_talk
from mental_rental.model import SCENARIO, load_rules, setup
from mental_rental.simulation import simulate, replay, resume


@pytest.fixture
def r():
    return load_rules(scenario=SCENARIO.with_name("household.json"))


def due(r):
    s = setup(r, 42)
    s.seat = 4
    s.round = 2
    s.actions = dict.fromkeys(s.order, 0)
    return s


def agree(s, offer):
    for q in s.order:
        if q != offer.proposer:
            offer = consent(s, offer, q)
    return offer


@pytest.mark.parametrize("p", ["P1", "P2", "P3", "P4"])
def test_shared_rent(r, p):
    s = due(r)
    s.players["P1"].cash = 15
    shares = dict(P1=12, P2=0, P3=6, P4=6)
    trades = (Exchange("P2", "P1", "F33#1"), Exchange("P1", "P2", "cash", 2))
    initial = s.hash()
    offer = propose_rent(r, s, p, shares, trades)
    with pytest.raises(ValueError):
        settle_month(r, s, {}, offer)
    signed = agree(s, offer)
    with pytest.raises(ValueError):
        settle_month(r, s, {}, replace(signed, trades=()))
    after, rows = settle_month(r, s, {}, signed)
    assert s.hash() == initial and after.strikes == 0 and after.month == 2
    assert sum(x["paid"] for x in rows.values()) == 24
    assert after.players["P1"].cash == 1 and after.players["P2"].cash == 8
    assert "F33#1" in after.players["P1"].hand and set(after.actions.values()) == {2}
    with pytest.raises(ValueError):
        settle_month(r, after, {}, signed)
    after.seat = 4
    with pytest.raises(ValueError):
        settle_month(r, after, {}, signed)


def test_short_rent(r):
    s = due(r)
    for n in [-1, 7, 1.5]:
        with pytest.raises(ValueError):
            propose_rent(r, s, "P1", dict.fromkeys(s.order, n))
    with pytest.raises(ValueError):
        propose_rent(
            r, s, "P1", dict.fromkeys(s.order, 6), (Exchange("P1", "P2", "cash", 1),)
        )
    offer = agree(s, propose_rent(r, s, "P1", dict.fromkeys(s.order, 1)))
    after, rows = settle_month(r, s, {}, offer)
    assert after.strikes == 1 and rows["P1"]["household_short"] == 20
    assert sum(x.cash for x in after.players.values()) == 20


def test_pooling(r):
    s = setup(r, 42)
    s.players["P2"].cash = 0
    plays = [
        a
        for a in legal_actions(r, s, "P2")
        if a.card == "O18#1" and a.targets == ("P3", "P4")
    ]
    single = next(a for a in plays if not a.approvals)
    shared = next(a for a in plays if a.approvals == ("P3",))
    alone = resolve(r, s, "P2", single)
    assert alone.actions["P2"] == 0 and alone.actions["P3"] == 2
    with pytest.raises(ValueError):
        resolve(r, s, "P2", shared)
    team = resolve(r, s, "P2", shared, ("P3",))
    assert team.actions["P2"] == team.actions["P3"] == 1
    assert team.players["P3"].cash == 8 and team.players["P2"].cash == 0
    assert legal_actions(r, team, "P2") == [Action("End")]
    s.actions["P2"] = 1
    assert single not in legal_actions(r, s, "P2") and shared in legal_actions(
        r, s, "P2"
    )
    s.actions["P3"] = 0
    assert shared not in legal_actions(r, s, "P2")


def test_conditional_rent(r):
    s = due(r)
    s.players["P2"].cash = 10
    m = variant(r, "minimum", "P1")
    offer, _ = rent_talk(m, s)
    assert dict(offer.shares) == dict(P1=2, P2=10, P3=6, P4=6)
    assert dict(rent_talk(variant(r, "freeloader", "P1"), s)[0].shares)["P1"] == 0


@pytest.mark.parametrize("agent", CHALLENGERS)
def test_agent_runs(r, agent):
    test = variant(r, agent, "P2")
    run = simulate(3, test)
    assert run.start.players == setup(r, 3).players
    assert run.final.status in ("survived", "evicted")
    assert run.final == simulate(3, test).final
    if agent == "freeloader":
        assert not any(row["paid"] for row in run.settlements if row["player"] == "P2")
    if agent == "leech":
        assert not any(t["spent"].get("P2") for t in run.turns if t["player"] != "P2")


def test_household_replay(r, tmp_path):
    path = tmp_path / "first.jsonl"
    run = simulate(42, r, ledger=path)
    h = replay(path, r)
    assert run.final == h.states[-1]
    assert len([e for e in h.events if e["type"] == "RENT_SETTLED"]) == 12
    for e in h.events:
        if e["type"] in ("RENT_TALK", "TOKEN_TALK"):
            assert e["before_hash"] == e["after_hash"]
    n = next(e["sequence"] for e in h.events if e["type"] == "RENT_SETTLED")
    copy = tmp_path / "continued.jsonl"
    resume(r, path, h.snapshot(n), copy)
    assert path.read_bytes() == copy.read_bytes()


def test_default_split_and_optional_topups():
    from mental_rental.household import default_rent

    r = load_rules(scenario=SCENARIO.with_name("default_rent.json"))
    s = due(r)
    s.players["P1"].cash = 3
    s.players["P2"].cash = 11
    after, rows = settle_month(r, s, {})
    assert [rows[p]["paid"] for p in sorted(s.order)] == [3, 6, 6, 6]
    assert after.strikes == 1 and after.players["P2"].cash == 5
    payment = default_rent(r, s, {"P2": 3})
    covered, rows = settle_month(r, s, {}, payment)
    assert covered.strikes == 0 and rows["P2"]["paid"] == 9
    with pytest.raises(ValueError):
        default_rent(r, s, {"P2": 4})
    with pytest.raises(ValueError):
        default_rent(r, s, {"P1": 1})
    with pytest.raises(ValueError):
        settle_month(r, s, {}, replace(payment, signed=()))
    deal = propose_rent(
        r, s, "P1", dict(P1=2, P2=10, P3=6, P4=6), (Exchange("P1", "P2", "F24#1"),)
    )
    assert "F24#1" in after.players["P1"].hand
    override, rows = settle_month(r, s, {}, agree(s, deal))
    assert rows["P1"]["paid"] == 2 and "F24#1" in override.players["P2"].hand


def test_fallback_replay(tmp_path):
    r = load_rules(scenario=SCENARIO.with_name("default_rent.json"))
    r.scenario["use_fallback"] = True
    r = variant(r, "minimum", "P1")
    path = tmp_path / "default.jsonl"
    g = simulate(0, r, ledger=path)
    assert g.final == replay(path, r).states[-1]
    assert any(x["agreement"]["proposer"] == "landlord" for x in g.settlements)


def test_default_preview_counts_income_and_caps_each_share(r, monkeypatch):
    monkeypatch.syspath_prepend("notebooks")
    from tabletop import default_coverage
    from mental_rental.household import default_rent

    s = due(r)
    assert default_coverage(r, s) is None
    r.scenario["household"]["default_split"] = True
    s.players["P1"].cash = 0
    s.players["P2"].cash = 20
    assert default_coverage(r, s) == 18
    card = next(k for k, c in r.cards.items() if c.effect["op"] == "income")
    s.installed[card] = ("P1", s.players["P1"].room)
    before = s.hash()
    expected = sum(dict(default_rent(r, s).shares).values())
    assert default_coverage(r, s) == expected > 18
    assert s.hash() == before


def test_tabletop_script(tmp_path):
    from pathlib import Path
    import subprocess
    import shutil

    html = Path("notebooks/tabletop.html").read_text()
    assert html.count("</script>") == 1 and html.rstrip().endswith("</script></html>")
    if shutil.which("node"):
        script = html.split("<script>")[1].split("</script>")[0]
        subprocess.run(["node", "--check"], input=script, text=True, check=True)
