"""Playwright test of the wizard with real local matching and simulated Tapo I/O.

Run with no arguments for synthetic fixtures, or supply a pinned index, an icon
fixture and an output folder to exercise a larger local reference.
"""

import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from panel_fixture import SIZES, load_panel, visible_match
from playwright.sync_api import sync_playwright
from test_irdb import capture, db, fixture, nec, rca

module = Path(__file__).parents[1] / "custom_components/tapo_ir/frontend/tapo-ir-setup.js"


def exercise(browser, width, height, index, *, large=False, icons=None, shots=None):
    page = browser.new_page(viewport={"width": width, "height": height})
    page.set_default_timeout(3200)
    errors = []
    page.on("pageerror", lambda err: errors.append(str(err)))
    page.on("dialog", lambda d: d.accept())
    page.set_content(
        "<style>body{margin:0;background:#f4f6f8}</style><tapo-ir-setup></tapo-ir-setup>"
    )
    if icons:
        page.add_script_tag(path=icons)
    load_panel(page, module)
    page.expose_function("lookup", lambda codes: db.identify(index, codes))
    observations = []
    if large:
        codes = [rca(n) for n in (47, 55, 251, 9)]
        counts = [11, 6, 2, 1]
        expected = "TCL 65C635K"
    else:
        codes = [capture(nec(i)) for i in (1, 2, 3)]
        counts = [3, 2, 1]
        expected = "Acme A"
    page.evaluate(
        """([samples,library,unknown])=>{
        window.panel=document.querySelector("tapo-ir-setup");
        window.requests=[]; window.samples=samples; window.failure="install";
        window.queue=[...samples,samples.at(-1),unknown,samples.at(-1)];
        panel.hass={connection:{sendMessagePromise:async msg=>{
            requests.push(msg);
            if(msg.entry_id!=="lab")throw Error("Wrong hub");
            if(msg.type==="tapo_ir/hub")return {name:"Kitchen Black Eye",ready:true,
                reference:{ready:false},remotes:[{id:"tv",name:"Living room TV",buttons:[{label:"Extra",key_name:"key"}]}]};
            if(msg.type==="tapo_ir/learn")return {verified:true,code:JSON.stringify(queue.shift())};
            if(msg.type==="tapo_ir/reference"){
              if(failure===msg.action){failure="";throw Error("Offline test");}
              if(msg.action==="install")return library;
              if(msg.action==="match")return lookup(msg.codes);
              if(msg.action==="saved" && msg.remote_device_id==="tv")return {codes:samples.slice(0,-1),omitted:0};
            }
            if(msg.type==="tapo_ir/remote/create")return {verified:true,remote_device_id:"created",
                keys:msg.keys.map((_,i)=>({verified:true,key_name:"new"+i,waveform_verified:true}))};
            throw Error("Unexpected request");
        }}};
        panel.route={path:"/lab"};
    }""",
        [codes, db.status(index), capture(needle())],
    )

    def click(name):
        page.locator("#" + name).click()

    def snap(name):
        if shots:
            shots.mkdir(exist_ok=True, parents=True)
            page.screenshot(path=shots / f"{name}-{width}.png", full_page=True)

    def check(n):
        page.wait_for_function("n=>panel.lookup?.result?.leaders===n", arg=n)
        assert page.evaluate(
            "document.documentElement.scrollWidth<=innerWidth && panel.scrollWidth<=panel.clientWidth"
        )
        check_layout()

    def check_layout():
        assert page.locator("#reference").evaluate("""el=>{
          const controls=[...el.querySelectorAll("button,select,a,summary")]
            .map(e=>e.getBoundingClientRect()).filter(b=>b.width && b.height);
          return [el,...el.querySelectorAll(".fi-flow,.fi-name,.refactions,.pair")].every(
            node=>node.scrollWidth<=node.clientWidth+1) &&
            controls.every((a,i)=>a.width>=43.9 && a.height>=43.9 &&
            controls.slice(i+1).every(b=>a.right<=b.left+.1||a.left+.1>=b.right||
              a.bottom<=b.top+.1||a.top+.1>=b.bottom));
        }"""), (width, height)

    def reference():
        return page.locator("#reference").text_content()

    assert page.locator("#reference").get_attribute("aria-label") == "FlipIR Auto-ID"
    assert page.locator("#install").inner_text() == "Enable FlipIR Auto-ID"
    assert "Flipper-IRDB" in reference()
    click("install")
    assert "Offline test" in reference()
    click("install")
    assert page.locator("#reference .flipir-title").inner_text() == "FlipIR Auto-ID"
    click("next")
    page.evaluate('failure="match"')
    for i, n in enumerate(counts):
        if i:
            click("add")
        click("learn")
        if not i:
            click("retryMatch")
        check(n)
        observations.append(visible_match(page.locator("#reference")))
        assert page.locator("#reference .flipir-title").inner_text() == "FlipIR Auto-ID"
        assert page.locator("#label").input_value() == f"Button {i + 1}"
        assert page.evaluate("panel.device.name") == ""
        if n > 1:
            assert page.locator("#profiles option").count() == n + 1
            assert page.locator("#useName").count() == 0
            page.locator("#profiles").select_option(label=expected + " · TVs")
            check_layout()
            assert (
                page.locator("#reference .source")
                .get_attribute("href")
                .startswith("https://github.com/Lucaslhm/Flipper-IRDB/blob/" + db.REVISION)
            )
        if i == 0:
            snap("identify")
        if n == 2:
            snap("narrow")
        if n == 1:
            snap("closest")
            page.locator("#reference summary").click()
            check_layout()
            page.locator("#reference summary").click()
        if i == 0:
            click("useLabel")
            assert not page.locator("#label").input_value().startswith("Button ")
            page.locator("#label").fill("My own name")
    click("useLabels")
    assert page.evaluate("panel.rows[0].label") == "My own name"
    assert page.evaluate("panel.rows.slice(1).every(r=>!r.automatic)")
    assert expected in reference()
    click("save")
    assert "Name this device" in page.locator("#status").text_content()
    click("useName")
    assert page.locator("#device").input_value() == expected
    click("next")
    click("add")
    click("learn")
    page.wait_for_function("panel.lookup?.result?.duplicates===1")
    assert "counted once" in reference()
    click("useLabel")
    assert "already in use" in page.locator("#status").text_content()
    click("remove")
    check(1)
    assert page.evaluate("panel.lookup.result.duplicates") == 0
    assert not page.evaluate(
        "requests.some(m=>m.type.includes('create')||m.type.includes('save')||m.action==='saved')"
    )
    click("save")
    click("another")
    saved = page.evaluate("requests.find(r=>r.type==='tapo_ir/remote/create')")
    assert saved["name"] == expected
    assert saved["keys"][0]["label"] == "My own name"
    assert [k["label"] for k in saved["keys"][1:]] == db.identify(index, codes)["candidates"][0][
        "labels"
    ][1:]
    assert page.evaluate("!panel.lookup")
    click("change")
    page.locator("#remote").select_option(value="tv")
    click("checkSaved")
    check(counts[-2])
    assert page.locator("#useName").count() == 0
    click("next")
    click("learn")
    page.wait_for_function("panel.lookup?.result?.distinct===samples.length")
    assert "Partial match" in reference()
    click("learn")
    check(1)
    assert page.evaluate("panel.device.name") == "Living room TV"
    assert page.locator("#useName").count() == 0
    snap("saved-profile")
    click("checkSaved")
    page.wait_for_function("panel.lookup?.result?.distinct===1")
    click("toggleMatch")
    assert "FlipIR Auto-ID is off" in reference()
    assert page.evaluate("!panel.lookup && !panel.savedSamples.length")
    assert page.evaluate("requests.filter(m=>m.action==='saved').length===1")
    assert page.evaluate("requests.filter(m=>m.type.includes('create')).length===1")
    assert not errors, errors
    page.close()
    print(width, "FlipIR Auto-ID passed")
    return observations, saved["name"], [k["label"] for k in saved["keys"]]


def needle():
    return [4995, 3804, 1768, 2222, 987, 2193, 799, 399, 222, 333, 444, 3800, 401]


if __name__ == "__main__":
    with TemporaryDirectory() as tmp, sync_playwright() as pw:
        index = Path(sys.argv[1]) if len(sys.argv) > 1 else fixture(tmp)
        browser = pw.chromium.launch()
        for w, h in SIZES:
            exercise(
                browser,
                w,
                h,
                index,
                large=len(sys.argv) > 1,
                icons=sys.argv[2] if len(sys.argv) > 2 else None,
                shots=Path(sys.argv[3]) if len(sys.argv) > 3 else None,
            )
        browser.close()
