"""Exercise the Tapo companion, optionally beside an untouched HAIR distribution."""

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import sync_playwright
from test_irdb import capture, db, fixture, nec, rca

ROOT = Path(__file__).parents[1]
MODULE = ROOT / "custom_components/tapo_ir/frontend/flipir-hair.js"

PAGE = """<!doctype html><meta name="viewport" content="width=device-width,initial-scale=1">
<style>
body{margin:0;background:#f5f7fa;color:#173038;font:15px system-ui}
home-assistant,ha-panel-ir-devices{display:block;height:100dvh}
dialog{padding:26px;border-radius:16px;border:none} dialog::backdrop{background:#18273760}
</style>
<home-assistant></home-assistant>
<dialog><input aria-label="Command" value="Keep this"><button>Cancel</button></dialog>
<script>
const root = document.querySelector("home-assistant");
const rx = "infrared.demo_ir_receiver_manual";
const rows = [{name:"Demo H110",receiver_entity_id:rx,ha_device_id:"device",
  available:true,source:"declared",medium:"ir",capturing:false,capture_mode:"single",
  capture_device:true,software_window:false,window_ends_at:null,settings:{},
  device_switches:[],switch_entity_id:"switch.demo_ir_capture"}];
window.calls = []; window.subs = new Set(); window.fail = false;
window.nav = (path) => {
  history.pushState(null,"",path);
  window.dispatchEvent(new CustomEvent("location-changed"));
};
window.deliver = event => {for(const cb of subs)cb(event)};
const connection = {
  async subscribeMessage(cb,msg) {
    if (msg.type !== "tapo_ir/flipir/subscribe") return async()=>{};
    calls.push(msg); subs.add(cb); window.late = cb;
    return async () => subs.delete(cb);
  },
  async subscribeEvents(){return async()=>{}},
  async sendMessagePromise(msg){
    if (msg.type === "hair/receivers/capture") return rows;
    if (msg.type === "hair/unknown/devices") return [{
      id:"remote",fingerprint:"sample",protocol:"PRONTO",device_address:null,label:null,
      hit_count:4,signal_count:4,source:"sniffed",dismissed:false,
      first_seen:new Date().toISOString(),last_seen:new Date().toISOString()
    }];
    if (msg.type === "hair/receivers/listen") {calls.push(msg);return {on:msg.on}}
    if (msg.type === "hair/sniffer/status") return {};
    return [];
  }
};
root.hass = {user:{is_admin:true},themes:{darkMode:false},language:"en",
  config:{components:["hair","tapo_ir"]},states:{[rx]:{entity_id:rx,state:"unknown",
    attributes:{device_class:"receiver",capturing:false,capture_mode:"single"}},
    "switch.demo_ir_capture":{state:"off",attributes:{}}},connection,
  async callWS(msg) {
    calls.push(msg);
    if (msg.type !== "tapo_ir/reference" || msg.action !== "install") throw Error("Unexpected command");
    if (fail) throw Error("No network");
    return {ready:true};
  }};
</script>"""


def exercise(browser, args, width, height, index):
    page = browser.new_page(viewport={"width": width, "height": height})
    page.set_default_timeout(3500)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))

    def serve(route):
        path = route.request.url.removeprefix("http://tapo.test/")
        if path == "home":
            return route.fulfill(content_type="text/html", body=PAGE)
        if path == "flipir.js":
            return route.fulfill(content_type="text/javascript", path=str(MODULE))
        if args.hair:
            if path == "hair.js":
                return route.fulfill(
                    content_type="text/javascript",
                    path=str(args.hair / "dist/ha-panel-ir-devices.js"),
                )
            if path.startswith("hair_panel/assets/"):
                asset = (args.hair / path.removeprefix("hair_panel/assets/")).resolve()
                if asset.is_relative_to(args.hair.resolve()) and asset.is_file():
                    return route.fulfill(path=str(asset))
        route.abort()

    page.route("**/*", serve)
    page.goto("http://tapo.test/home")
    js = page.evaluate
    card = page.locator("tapo-flipir-hair")

    def snap(name):
        if args.shots:
            args.shots.mkdir(exist_ok=True, parents=True)
            page.screenshot(path=args.shots / f"hair-{width}-{name}.png")

    def send(data):
        js("message => deliver(message)", {"hub": "Demo H110", "entry_id": "test", **data})
        assert js("document.documentElement.scrollWidth <= innerWidth")
        if card.count():
            rect = card.bounding_box()
            assert 0 <= rect["x"] and 0 <= rect["y"] and rect["x"] + rect["width"] <= width
            assert rect["y"] + rect["height"] <= height

    page.add_script_tag(url="/flipir.js", type="module")
    assert js("subs.size") == 0
    js('root.hass.user.is_admin=false;nav("/hair")')
    assert js("subs.size") == 0
    js('nav("/home");root.hass.user.is_admin=true')
    js('nav("/hair")')
    page.wait_for_function("subs.size===1")
    assert card.count() == 0
    if args.hair:
        page.add_script_tag(url="/hair.js", type="module")
        js("""async () => {
          await customElements.whenDefined("ha-panel-ir-devices");
          const panel = document.createElement("ha-panel-ir-devices");
          panel.hass=root.hass;
          root.append(panel);
        }""")
        page.get_by_role("button", name="Sniffer", exact=True).click()
        page.locator("ir-signal-monitor").wait_for()
        page.get_by_text("Demo H110", exact=True).first.wait_for()
        page.get_by_text("Demo H110", exact=True).first.click()
        page.wait_for_function('calls.some(c=>c.type==="hair/receivers/listen" && c.on)')
        assert js("calls.pop().receiver_entity_id === rx")
    send({"state": "setup"})
    card.locator("#toggle").click()
    assert "Flipper-IRDB" in card.evaluate("el=>el.shadowRoot.textContent")
    js("fail=true")
    card.locator("#install").click()
    assert "No network" in card.evaluate("el=>el.shadowRoot.textContent")
    js("fail=false")
    card.locator("#install").click()
    assert js('calls.filter(c=>c.action==="install" && c.entry_id==="test").length') == 2
    samples = (
        [rca(n) for n in (47, 55, 251, 9)] if args.index else [capture(nec(i)) for i in (1, 2, 3)]
    )
    counts = [11, 6, 2, 1] if args.index else [3, 2, 1]
    name = "TCL 65C635K" if args.index else "Acme A"
    for i, expected in enumerate(counts):
        match = db.identify(index, samples[: i + 1])
        assert match["leaders"] == expected
        message = {"state": "match", "result": match, "revision": db.REVISION, "presses": i + 1}
        send(message)
        if expected > 1:
            assert card.locator("option").count() == expected + 1
            assert card.get_by_role("button", name="Copy Remote").count() == 0
            names = {c["labels"][-1] for c in match["candidates"]}
            agreed = expected == len(match["candidates"]) and len(names) == 1 and None not in names
            assert card.locator("[data-copy]").count() == int(agreed)
            if agreed:
                assert "All profiles agree" in card.locator("main").inner_text()
                # A truncated tie cannot support an all-profile claim.
                send({**message, "result": {**match, "leaders": expected + 1}})
                assert card.locator("[data-copy]").count() == 0
                send(message)
            card.locator("select").select_option(index=1)
            assert (
                card.locator("a")
                .get_attribute("href")
                .startswith("https://github.com/Lucaslhm/Flipper-IRDB/blob/" + db.REVISION + "/")
            )
            if i == 1:
                snap("compare")
    assert name in card.evaluate("el=>el.shadowRoot.textContent")
    assert "Latest button" in card.evaluate("el=>el.shadowRoot.textContent")
    snap("expanded")
    card.get_by_role("button", name="Copy Remote").click()
    assert card.locator("input").input_value() == name
    card.locator("#toggle").click()
    snap("compact")
    js("document.querySelector('dialog').showModal()")
    send(message)
    assert js("document.activeElement.tagName === 'INPUT'")
    assert page.locator("dialog input").input_value() == "Keep this"
    assert name in card.evaluate("el=>el.shadowRoot.textContent")
    snap("modal")
    js("document.querySelector('dialog').close()")
    send({"state": "cleared"})
    assert card.count() == 0
    js("root.hass.themes.darkMode=true")
    send({**message, "hub": '<img src=x onerror="bad()">Demo H110'})
    assert card.locator("img").count() == 0
    send(message)
    card.locator("#toggle").click()
    snap("dark")
    card.locator("#reset").click()
    page.wait_for_function("subs.size===1")
    assert card.count() == 0
    send({"state": "error"})
    card.locator("#toggle").click()
    assert "index" in card.evaluate("el=>el.shadowRoot.textContent")
    card.locator("#pause").click()
    js("nav('/hair/other')")
    assert js("subs.size") == 0 and card.count() == 0
    js("nav('/home')")
    js("nav('/hair')")
    page.wait_for_function("subs.size===1")
    js("nav('/home')")
    js("late({state:'setup'})")
    assert js("subs.size") == 0 and card.count() == 0
    assert js('calls.every(c=>["tapo_ir/flipir/subscribe","tapo_ir/reference"].includes(c.type))')
    assert not errors, errors
    print(width, "HAIR companion passed", counts)
    page.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--hair", type=Path, help="HAIR frontend folder (optional)")
    parser.add_argument("--index", type=Path, help="Existing pinned SQLite index (optional)")
    parser.add_argument("--shots", type=Path, help="Write preview screenshots (optional)")
    args = parser.parse_args()
    with TemporaryDirectory() as tmp, sync_playwright() as pw:
        index = args.index or fixture(tmp)
        browser = pw.chromium.launch()
        for width, height in [(360, 740), (844, 390), (1080, 820)]:
            exercise(browser, args, width, height, index)
        browser.close()
