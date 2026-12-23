"""Read-only Chromium smoke test. Pass standalone tracked replay HTML paths."""

from pathlib import Path
import sys

from playwright.sync_api import Page, sync_playwright

WEEKLY = {
    "weeks-1": ("Weeks 1", 15),
    "weeks20-1": ("Weeks 20", 20),
    "initiative-1": ("Initiative", 20),
}

SCAN = """() => {
    if (!tracked || !pieces.manual) throw Error("Expected manual mode")
    const counts = {coins:0, dials:0, shared:0}
    for (let i=0; i<steps.length; i++) {
        seek(i,true)
        const before=previous(i), after=steps[i].state
        const players=seats.filter(p=>before.points[p]!==after.points[p])
        const short=before.strikes!==after.strikes
        if(pos!==i || needsHandling()!==!!(short||players.length))
            throw Error("Wrong handling at "+i)
        if(players.length>1)counts.shared++
        for(const p of players.reverse()) {
            const coin=$('coin-'+p)
            if(!needsHandling() || !$('next').disabled || coin.disabled ||
               coin.parentElement.id!=='well-'+before.points[p])
                throw Error("No manual gate at "+i)
            coin.click()
            document.querySelector('[data-vp="'+after.points[p]+'"]').click()
            counts.coins++
        }
        if(short) {
            document.querySelector('[data-strikes="'+after.strikes+'"]').click()
            counts.dials++
        }
        if(needsHandling() || +document.querySelector('#dial [aria-pressed=true]').textContent!==after.strikes)
            throw Error("Unsettled step "+i)
        for(const p of seats) {
            if($('coin-'+p).parentElement.id!=='well-'+after.points[p] ||
               $('vp-'+p).textContent!==after.points[p]+'VP')
                throw Error("Incorrect coin or mat at "+i)
        }
    }
    return counts
}"""

LAYOUT = """goal => {
    const boxes=$$('.scoreCoin').map(measure)
    for(let i=0;i<boxes.length;i++) {
        const a=boxes[i]
        for(const b of boxes.slice(i+1))
            if(a.left<b.right && b.left<a.right && a.top<b.bottom && b.top<a.bottom)
                throw Error('Overlapping coins')
    }
    if (document.body.scrollWidth>innerWidth)throw Error('Wide layout')
    if (measure($('controls')).bottom>innerHeight)throw Error('Long layout')
    if ($$('.goal [data-vp]').map(b=>b.dataset.vp).join()!==String(goal))
        throw Error('Expected a single victory threshold at '+goal)
}"""


def check_weeks(page: Page, edition: str, target: int) -> None:
    assert edition in page.title()
    assert page.evaluate("victoryPoints") == target
    assert "Week 1 / 10" in page.inner_text("#status")
    assert page.evaluate("handLimit===7 && ownTurnLimit && iconEdition")
    buttons = page.locator("#months button")
    assert 1 <= buttons.count() <= 10
    for n, label in enumerate(buttons.all_text_contents(), 1):
        assert label == f"W{n}"
        assert buttons.nth(n - 1).get_attribute("title") == f"Go to week {n}"
    page.click("#help")
    guide = page.inner_text("#sheet").lower()
    terms = (edition.lower(), f"at {target} vp", "guest", "before rent", "week 10")
    assert all(term in guide for term in terms)
    assert "month" not in guide and "16 vp" not in guide
    page.click("#close")
    page.keyboard.press("End")
    assert page.evaluate("pos===steps.length-1")
    last = page.evaluate("current()")
    assert page.locator("#months .active").inner_text() == f"W{last['month']}"
    assert page.evaluate(
        "steps.slice(0,-1).every(f=>Math.max(...Object.values(f.state.points))<victoryPoints)"
    )
    winner = last["state"]["winner"]
    if winner:
        points = last["state"]["points"][winner]
        assert f"{winner} wins with {points} VP" in page.inner_text("#now")
        if last["kind"] == "turn":
            assert points >= target
            assert "before rent" in page.inner_text("#now")
            assert "No rent due" in page.inner_text("#pot")
            assert page.locator('[data-info="bill"]').count() == 0
            page.click("#now .story")
            assert winner in page.inner_text("#sheet h3").split()
            page.click("#close")
        else:
            assert last["kind"] == "rent" and last["month"] == 10
            assert points < target and last["receipt"]["short"] == 0
    page.click("#start")


def check_controls(page: Page, url: str) -> None:
    score = page.evaluate("steps.findIndex((f,i)=>seats.some(p=>difference(i,p).vp))")
    if score < 1:
        return
    page.goto(f"{url}#step={score}")
    assert not page.evaluate("needsHandling()")
    page.keyboard.press("r")
    assert page.evaluate("needsHandling()")
    page.keyboard.press("ArrowRight")
    assert page.evaluate("pos") == score
    player, old, new = page.evaluate("""() => {
        const p=pendingSeats()[0]
        return [p,previous(pos).points[p],current().state.points[p]]
    }""")
    page.click(f"#coin-{player}")
    page.click(f'[data-vp="{old}"]')
    assert "Try again" in page.inner_text("#cue")
    page.click(f'[data-vp="{new}"]')
    assert page.locator(f"#well-{new} #coin-{player}").count() == 1
    page.click("#repeat")
    page.locator(f"#coin-{player}").drag_to(page.locator(f'[data-vp="{new}"]'))
    assert page.locator(f"#well-{new} #coin-{player}").count() == 1
    page.click("#back")
    page.click("#next")
    page.locator(f"#coin-{player}").press("Enter")
    for _ in range(new - old):
        page.keyboard.press("ArrowRight")
    page.keyboard.press("Enter")
    assert page.locator(f"#well-{new} #coin-{player}").count() == 1
    page.click("#repeat")
    page.click("#trackMode")
    assert not page.evaluate("needsHandling()")
    page.keyboard.press("r")
    assert not page.evaluate("needsHandling()")
    page.click("#trackMode")
    page.click("#start")


def check_dial(page: Page) -> None:
    step = page.evaluate(
        "steps.findIndex((f,i)=>f.state.strikes!==previous(i).strikes)"
    )
    if step < 1:
        return
    page.evaluate("i=>seek(i-1)", step)
    page.click("#next")
    page.click('[data-strikes="0"]')
    assert "Try again" in page.inner_text("#cue")
    page.click('[data-strikes="1"]')
    assert not page.evaluate("needsHandling()")
    page.click("#start")


def check_play(page: Page) -> None:
    step = page.evaluate(
        "steps.findIndex((f,i)=>seats.filter(p=>difference(i,p).vp).length===1)"
    )
    if step < 1 or step == page.evaluate("steps.length-1"):
        return
    page.select_option("#speed", "4")
    page.evaluate("i=>seek(i-1)", step)
    page.click("#play")
    page.wait_for_function("needsHandling()")
    page.evaluate("()=>{cutoff=0;tick()}")
    assert page.evaluate("pos") == step
    page.click(".scoreCoin.waiting")
    page.click(".destination.target")
    page.wait_for_function("i=>pos>i", arg=step)
    page.click("#start")


def check(page: Page, file: Path, first: bool) -> None:
    url = file.resolve().as_uri()
    page.goto(f"{url}#step=0")
    weekly = WEEKLY.get(page.evaluate("data.edition"))
    for w, h in [(1024, 768), (1280, 720), (1440, 900)]:
        page.set_viewport_size({"width": w, "height": h})
        page.evaluate(LAYOUT, weekly[1] if weekly else 16)
    if weekly:
        check_weeks(page, *weekly)
    check_controls(page, url)
    check_dial(page)
    page.emulate_media(reduced_motion="reduce")
    if first:
        check_play(page)
    print(file.name, page.evaluate(SCAN), flush=True)
    page.emulate_media(reduced_motion="no-preference")


def main() -> None:
    if not sys.argv[1:]:
        raise SystemExit("Supply one or more tracked replay HTML files.")
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page()
        page.set_default_timeout(4000)
        errors: list[str] = []
        page.on("pageerror", lambda e: errors.append(e.stack))
        for i, name in enumerate(sys.argv[1:]):
            check(page, Path(name), i == 0)
            assert not errors, errors
        browser.close()


if __name__ == "__main__":
    main()
