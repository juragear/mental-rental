"""Offline archive checks and disposable live spectator integration in Chromium."""

from pathlib import Path
from http.server import ThreadingHTTPServer
from tempfile import TemporaryDirectory
from threading import Thread

from playwright.sync_api import Page, sync_playwright

from mental_rental.agent_table import recording, session
from mental_rental.agent_watch import Stream, read, routes
from mental_rental.bedrooms import SEATS


def offline(page: Page) -> None:
    data = read(recording())
    page.goto(recording().resolve().with_name("Watch.html").as_uri() + "#step=74")
    assert "Mirror gone" in page.inner_text(".entry.selected")
    assert page.inner_text("#R07 .piece") == "Linen set"
    assert page.inner_text("#discard").endswith("7")
    page.click("#repeat")
    assert page.locator(".fly").count()
    page.click("#back")
    assert not page.locator(".fly").count()
    assert "Round mirror" in page.inner_text("#R07")
    page.keyboard.press("ArrowRight")
    page.click("#hand-P3")
    assert "12 cards" in page.inner_text("#sheet")
    page.locator("#sheet .pick").first.click()
    page.click("[data-hand=P3].soft")
    page.keyboard.press("Escape")
    page.click("#jump")
    page.click("[data-filter=Replacements]")
    page.locator(".go").first.click()
    assert page.input_value("#seek") == "74"
    page.click(".story")
    assert "Before and after" in page.inner_text("#sheet")
    page.keyboard.press("Escape")
    page.click("#movesTab")
    page.click("#feed [data-go='69']")
    assert "short" in page.inner_text("#now")
    page.keyboard.press("End")
    page.click("[data-info=bill]")
    assert "P3" in page.inner_text("#sheet")
    page.keyboard.press("Escape")
    page.click("#analysis")
    assert "80 card moves" in page.inner_text("#sheet")
    assert "9 of 50 drawn cards installed" in page.inner_text("#sheet")
    page.keyboard.press("Escape")
    page.click("#chatTab")
    page.click("#feed [data-go='100']")
    assert page.input_value("#seek") == "100"
    page.select_option("#speed", "4")
    page.click("#play")
    page.wait_for_function("pos===103")
    assert "P3 wins" in page.inner_text("#now")
    page.click("#start")
    assert page.input_value("#seek") == "0"
    assert page.evaluate("steps") == data["frames"]


def scan(page: Page) -> None:
    page.evaluate("""()=>{
      for(let i=steps.length-1;i>=0;i--){
        seek(i)
        const f=steps[i],s=f.state
        if((f.text&&!document.querySelector('.entry.selected')?.textContent.includes(f.text))
          ||seats.some(p=>document.getElementById('cash-'+p).textContent!=='$'+s.cash[p]
          ||document.getElementById('vp-'+p).textContent!==s.points[p]+'VP'
          ||document.querySelectorAll('#hand-'+p+' .little').length!==s.hands[p].length))
          throw Error('Display mismatch at step '+i)
        if(document.querySelectorAll('.piece').length!==Object.values(s.rooms).flat().length)
          throw Error('Room mismatch at step '+i)
      }
    }""")
    for w, h in [
        (360, 780),
        (390, 850),
        (768, 1024),
        (1024, 768),
        (1280, 720),
        (1440, 900),
    ]:
        page.set_viewport_size(dict(width=w, height=h))
        page.evaluate("seek(74)")
        assert page.evaluate("document.body.scrollWidth<=innerWidth"), w
        assert page.evaluate("""()=>[...document.querySelectorAll('.piece')].every(e=>
            e.getBoundingClientRect().bottom<=e.parentElement.getBoundingClientRect().bottom+1)"""), (
            w
        )
    page.emulate_media(reduced_motion="reduce")
    page.click("#next")
    assert page.locator(".fly").count() == 0


def track(page: Page, path: Path, url: str) -> None:
    page.goto(url)
    session(path, "P1", ["say", "Watch me </script>"])
    page.wait_for_function("pos===1")
    assert "Watch me </script>" in page.inner_text("#feed")
    page.click("#back")
    for p in SEATS * 2:
        session(path, p, ["play", "0"])
    page.wait_for_function("steps.length===10")
    assert page.input_value("#seek") == "0"
    page.click("#follow")
    assert page.input_value("#seek") == "9"
    for p in SEATS[:3]:
        session(path, p, ["bid", "6"])
    public = page.request.get(url + "frames").json()
    assert public["seed"] is None and len(public["frames"]) == 10
    assert page.request.get(url + "live.json").status == 404
    session(path, "P4", ["bid", "6"])
    page.wait_for_function("pos===10")
    assert "Rent paid" in page.inner_text("#now")


def physical(page: Page) -> None:
    page.evaluate("""()=>{
      renderAt(0,true)
      for(let i=0;i<steps.length;i++){
        if(i)renderAt(i,true)
        const f=current(),s=f.state,old=previous(i),r=f.receipt,v=r.visit
        const cash=$$('.fly.payout').reduce((n,t)=>n+Number(t.dataset.cash||0),0)
        const vp=$$('.fly.payout').reduce((n,t)=>n+Number(t.dataset.vp||0),0)
        const paid=Object.values(r.paid||{}).reduce((x,y)=>x+y,0)
        const expected=(r.cost||0)+(v?.cash||0)+(v?.partner?.cash||0)
          +Math.abs(r.amount||0)+paid+(r.action==='Work'?8:0)
        if(cash!==(i?expected:32))throw Error('Wrong cash at '+i)
        if(vp!==seats.reduce((n,p)=>n+s.points[p]-old.points[p],0))throw Error('Wrong VP at '+i)
        const incoming=seats.flatMap(p=>s.hands[p].filter(k=>!i||!old.hands[p].includes(k)))
        const cards=incoming.concat(s.discard.slice(old.discard.length),r.card?[r.card]:[])
        const flying=$$('.fly[data-flying-card]').map(t=>t.dataset.flyingCard)
        if(cards.sort().join()!=flying.sort().join())throw Error('Wrong card movement at '+i)
        if($$('[id^=meeple-]').length!==4)throw Error('Missing pawn at '+i)
        for(const p of seats){
          const room=Object.keys(s.doors).find(t=>s.doors[t].includes(p))
          const expected=room?'chairs-'+room:'hook-'+p
          if($('meeple-'+p).parentElement.id!==expected)throw Error('Pawn in wrong place at '+i)
          if($('cashstack-'+p).children.length!==s.cash[p]||$('vpstack-'+p).children.length!==s.points[p])
            throw Error('Resource mismatch at '+i)
        }
      }
      seek(0)
      if($$('.fly').length)throw Error('Motion left behind')
    }""")


def links(page: Page) -> None:
    root = recording().resolve().parent.parent / "links"
    page.goto((root / "Watch.html").as_uri() + "#step=59")
    assert "Links 2" in page.locator("#source").text_content()
    page.click('#P2 [data-card="F02#2"]')
    assert "Sell cuttings" in page.inner_text("#sheet")
    assert "Submit a manuscript" in page.inner_text("#sheet")
    page.keyboard.press("Escape")
    page.click("#jump")
    page.click("[data-filter=Conflict]")
    assert page.locator(".go").count() == 2
    page.locator(".go").first.click()
    assert page.input_value("#seek") == "139"
    page.click(".story")
    assert "could still play House party" in page.inner_text("#sheet")
    page.keyboard.press("Escape")
    physical(page)
    page.goto((root / "Rivals.html").as_uri() + "#step=107")
    assert "Rivals" in page.locator("#source").text_content()
    page.click(".story")
    assert "P4 lost the last shared Fresh" in page.inner_text("#sheet")
    page.keyboard.press("Escape")
    physical(page)


def main() -> None:
    with TemporaryDirectory() as tmp, sync_playwright() as api:
        path = Path(tmp) / "demo.json"
        session(path, "new", [])
        browser = api.chromium.launch()
        page = browser.new_page(viewport=dict(width=1440, height=900))
        page.set_default_timeout(6500)
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        offline(page)
        physical(page)
        scan(page)
        page.emulate_media(reduced_motion="no-preference")
        links(page)
        with ThreadingHTTPServer(("127.0.0.1", 0), routes(Stream(path))) as server:
            worker = Thread(target=server.serve_forever, daemon=True)
            worker.start()
            try:
                track(page, path, f"http://127.0.0.1:{server.server_port}/")
            finally:
                server.shutdown()
                worker.join()
        browser.close()
        assert not errors, errors
    print(
        "Passed all 506 steps across three games, navigation, animation, 6 layouts and live rent."
    )


if __name__ == "__main__":
    main()
