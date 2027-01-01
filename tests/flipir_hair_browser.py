"""Exercise the Tapo companion, optionally beside an untouched HAIR distribution."""

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

from panel_fixture import SIZES, visible_match
from playwright.sync_api import sync_playwright
from test_irdb import capture, db, fixture, nec, rca

ROOT = Path(__file__).parents[1]
MODULE = ROOT / "custom_components/tapo_ir/frontend/flipir-hair.js"

PAGE = """<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<style>
body{margin:0;background:#f5f7fa;color:#173038;font:15px system-ui}
home-assistant,ha-panel-ir-devices{display:block;height:100dvh}
dialog{padding:26px;border-radius:16px;border:none} dialog::backdrop{background:#18273760}
</style>
<home-assistant></home-assistant>
<dialog><input aria-label="Command" value="Keep this"><button>Cancel</button></dialog>
<script>
const root = document.querySelector("home-assistant");
root.attachShadow({mode:"open"}).innerHTML="<home-assistant-main></home-assistant-main>";
const shell = root.shadowRoot.querySelector("home-assistant-main").attachShadow({mode:"open"});
shell.innerHTML='<ha-panel-custom style="display:block"></ha-panel-custom>';
const container = shell.querySelector("ha-panel-custom");
customElements.define("ha-top-app-bar-fixed",class extends HTMLElement{
  constructor(){
    super();
    this.attachShadow({mode:"open"}).innerHTML =
      '<style>:host{height:100dvh;position:relative;display:block;overflow:hidden;--header-height:56px}'+
      'nav{height:var(--header-height);background:white;display:flex;gap:16px;align-items:center;padding:0 16px;font-weight:600}'+
      'header{position:absolute;inset-inline:0;top:var(--header-height);overflow:hidden;z-index:4}'+
      'article{position:absolute;inset:calc(var(--header-height) + var(--sub-row-height,0px)) 0 0;overflow:auto}'+
      'slot[name=subRow]::slotted(*){display:block;width:100%}</style>'+
      '<nav><slot name="navigationIcon"></slot>☰ &nbsp; HAIR</nav>'+
      '<header><slot name="subRow"></slot></header><article><slot></slot></article>';
    const header=this.shadowRoot.querySelector("header");
    const resize=()=>this.style.setProperty("--sub-row-height",header.offsetHeight+"px");
    this.observer=new ResizeObserver(resize);
    this.observer.observe(header);
    header.querySelector("slot").addEventListener("slotchange",resize);
  }
});
window.remote = {id:"remote",label:"Remote 1",source:"sniffed",dismissed:false,signals:[]};
window.writes = [];
window.noPersist = false;
let rx = "infrared.demo_ir_receiver_manual";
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
    if(msg.type==="hair/unknown/device"){
      if(msg.device_id!==remote.id)throw Error("Wrong group");
      return structuredClone(remote);
    }
    if(msg.type==="hair/unknown/rename"){
      if(msg.device_id!==remote.id)throw Error("Wrong remote");
      writes.push(msg);
      if(!noPersist)remote.label=msg.label;
      return {label:msg.label};
    }
    if(msg.type==="hair/unknown/signal/set-alias"){
      if(msg.device_id!==remote.id)throw Error("Wrong group");
      const row=remote.signals.find(s=>s.id===msg.signal_id);
      if(!row || row.alias || row.video || !row.last_heard_by.includes(rx))throw Error("Bad alias request");
      writes.push(msg);
      if(!noPersist)row.alias=msg.alias;
      return {alias:msg.alias};
    }
    if(msg.type==="tapo_ir/reference" && msg.action==="match")return lookup(msg.codes);
    if (msg.type === "hair/unknown/devices") return [{
      id:remote.id,fingerprint:"sample",protocol:"PRONTO",device_address:null,label:remote.label,
      hit_count:4,signal_count:remote.signals.length||4,source:"sniffed",dismissed:false,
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


def exercise(browser, args, width, height, index, replay=None):
    observations = []
    page = browser.new_page(viewport={"width": width, "height": height})
    page.set_default_timeout(3500)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))

    page.expose_function("lookup", lambda codes: db.identify(index, codes))

    def serve(route):
        path = route.request.url.removeprefix("http://tapo.test/")
        if path == "home":
            return route.fulfill(content_type="text/html", body=PAGE)
        if path.split("?")[0] in ("flipir-ui.js", "flipir-catalog.js"):
            return route.fulfill(
                content_type="text/javascript", path=str(MODULE.parent / path.split("?")[0])
            )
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

    def check_layout():
        js("() => new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))")
        assert card.evaluate("""el => {
          const root=el.shadowRoot,host=el.parentNode,header=host.shadowRoot.querySelector("header");
          const scroll=host.shadowRoot.querySelector("article").getBoundingClientRect();
          const b=el.getBoundingClientRect();
          if (el.slot!=="subRow" || b.bottom > scroll.top+0.5 || b.top < 56 ||
              b.width>innerWidth || el.scrollWidth>el.clientWidth+1 ||
              header.getBoundingClientRect().height<b.height-.5) return false;
          if (scroll.height<Math.min(145,innerHeight*.38)) return false;
          for(const e of root.querySelectorAll("main,.fi-result,.layout,.field,.pick,.actions")){
            if (e.scrollWidth>e.clientWidth+1) return false;
          }
          const title=root.querySelector('header').getBoundingClientRect();
          const main=root.querySelector('main');
          if(main && (main.getBoundingClientRect().top<title.bottom-.1 ||
             getComputedStyle(main).overflowY!=="auto")) return false;
          // The scrolling body clips offscreen rows. Compare all targets in each
          // region, including those that would be visible after scrolling.
          return [...root.querySelectorAll("header,main")].every(region=>{
            const controls=Array.from(region.querySelectorAll("button,select,a,.pick,summary"))
              .filter(e=>!e.closest("details:not([open])") || e.matches("summary")).map(e=>e.getBoundingClientRect());
            return controls.every((a,i)=>a.width>=43.9 && a.height>=43.9 &&
              controls.slice(i+1).every(b=>a.right<=b.left+.1||a.left+.1>=b.right||a.bottom<=b.top+.1||a.top+.1>=b.bottom));
          });
        }"""), (
            width,
            height,
            card.evaluate("""el=>[el,el.parentElement.shadowRoot.querySelector("article"),
           ...el.shadowRoot.querySelectorAll("main,.fi-result,.layout,.field,.pick,.actions,button,select,a")].map(e=>{
           const {x,y,width,height}=e.getBoundingClientRect();
           return [e.id||e.className||e.tagName,x,y,width,height,e.scrollWidth-e.clientWidth];})"""),
        )

    def snap(name):
        check_layout()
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
          container.append(panel);
        }""")
        page.get_by_role("button", name="Sniffer", exact=True).click()
        page.locator("ir-signal-monitor").wait_for()
        page.get_by_text("Demo H110", exact=True).first.wait_for()
        page.get_by_text("Demo H110", exact=True).first.click()
        page.wait_for_function('calls.some(c=>c.type==="hair/receivers/listen" && c.on)')
        assert js("calls.pop().receiver_entity_id === rx")
    else:
        js("""() => {
          const panel=document.createElement("ha-panel-ir-devices");
          panel.attachShadow({mode:"open"}).innerHTML="<ha-top-app-bar-fixed><div>Receiver</div></ha-top-app-bar-fixed>";
          container.append(panel);
        }""")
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
    js(
        """samples => {
      remote.signals=samples.map(({pwm,pulse}, i)=>({
        id:"key"+i,fingerprint:"fp"+i,source:"sniffed",alias:"",
        last_heard_by:[rx],frequency:Math.floor(1000000/pwm),
        raw_timings:pulse.split(",").map((s,i)=>Number(s)*(i%2?-1:1))
      })).reverse();
      remote.signals.push({...remote.signals[0],id:"other",last_heard_by:["infrared.other"]});
    }""",
        samples,
    )
    for i, expected in enumerate(counts):
        match = db.identify(index, samples[: i + 1])
        assert match["leaders"] == expected
        message = {"state": "match", "result": match, "revision": db.REVISION, "presses": i + 1}
        message["receiver"] = "infrared.demo_ir_receiver_manual"
        message["catalog"] = {
            "device_id": "remote",
            "signals": [{"id": f"key{n}", "fingerprint": f"fp{n}"} for n in range(i + 1)],
        }
        send(message)
        check_layout()
        observations.append(visible_match(card))
        if i == 0:
            card.locator("#saved").click()
            page.wait_for_function(
                "() => !!container.querySelector('ha-panel-ir-devices').shadowRoot.querySelector('tapo-flipir-hair').data.savedCount"
            )
            assert card.evaluate("el=>el.data.result.leaders") == 1
            card.locator("#saved").click()
            assert card.evaluate("el=>el.data.result.leaders") == expected
        if expected > 1:
            assert card.locator("option").count() == expected + 1
            assert card.get_by_role("button", name="Copy Remote").count() == 0
            names = {c["labels"][-1] for c in match["candidates"]}
            agreed = expected == len(match["candidates"]) and len(names) == 1 and None not in names
            assert card.get_by_role("button", name="Copy Latest button").count() == int(agreed)
            if agreed:
                assert "All profiles agree" in card.locator("main").inner_text()
                # A truncated tie cannot support an all-profile claim.
                send({**message, "result": {**match, "leaders": expected + 1}})
                assert card.get_by_role("button", name="Copy Latest button").count() == 0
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
    assert card.get_by_role("button", name="Copy Latest button").count() == 1
    snap("expanded")
    if width <= 680:
        card.locator("summary").click()
        check_layout()
        card.locator("summary").click()
    assert js("writes.length") == 0
    card.locator("#review").click()
    assert not card.locator("#choice0").is_checked()
    snap("review")
    card.locator("#cancel").click()
    assert js("writes.length") == 0
    # Named remotes, unrelated groups and replaced recordings must stay untouched.
    js("remote.label='Cinema'")
    card.locator("#review").click()
    assert card.locator(".pick.remote").count() == 0
    page.keyboard.press("Escape")
    assert card.locator("#review").is_visible()
    js("remote.label='Remote 1'")
    for change in (
        "remote.dismissed=true",
        "remote.medium='rf'",
        "remote.signals[0].fingerprint='replaced'",
        "remote.signals[0].last_heard_by=['infrared.unrelated']",
    ):
        js("window.original=structuredClone(remote);" + change)
        card.locator("#review").click()
        assert card.locator("#apply").count() == 0
        assert "changed" in card.locator("#status").inner_text()
        js("window.remote=original")
    assert js("writes.length") == 0
    # Interrupt an actual alias request, both on this group and on another hub.
    # The original catalog must be re-read before the next review is allowed.
    for other in (False, True):
        js("""() => {
          window.original = structuredClone(remote);
          window.normalSend = connection.sendMessagePromise;
          connection.sendMessagePromise = async m => {
            const result = await normalSend(m);
            if (m.type === 'hair/unknown/signal/set-alias' && writes.length === 1)
              await new Promise(resolve => {window.resumeWrite = resolve});
            if (m.type === 'hair/unknown/device' && writes.length) window.checkedId = m.device_id;
            return result;
          };
          window.checkedId = null; window.resumeWrite = null;
        }""")
        card.locator("#review").click()
        card.locator("#apply").click()
        page.wait_for_function("!!window.resumeWrite")
        incoming = {**message, "presses": len(samples) + 1}
        if other:
            incoming.update(hub="Other hub", receiver="infrared.other", entry_id="other")
            incoming["catalog"] = {**message["catalog"], "device_id": "other"}
        send(incoming)
        assert card.locator("#apply").is_disabled()
        js("resumeWrite()")
        text = card.locator("#status").inner_text()
        assert f"1/{len(samples)} verified" in text and "Demo H110" in text
        assert "New capture" in text and js("checkedId") == "remote"
        assert js("writes.length") == 1
        assert card.evaluate("el=>el.data.presses") == len(samples) + 1
        check_layout()
        js("connection.sendMessagePromise=normalSend;window.remote=original;writes.length=0")
        send(message)
    # A changed alias between review and save cannot be overwritten.
    card.locator("#review").click()
    js("remote.signals.find(r=>r.id==='key0').alias='My own name'")
    card.locator("#apply").click()
    assert card.locator("#status").inner_text().startswith("0/")
    assert js("writes.length") == 0
    card.locator("#review").click()
    assert card.locator(".pick").count() == len(samples)
    card.locator("#choice0").check()
    js("noPersist=true")
    card.locator("#apply").click()
    assert "could not be verified" in card.locator("#status").inner_text()
    js("noPersist=false")
    card.locator("#review").click()
    card.locator("#choice0").check()
    card.locator("#apply").click()
    assert (
        card.locator("#status").inner_text().startswith(f"{len(samples)}/{len(samples)} verified")
    )
    assert js("remote.label") == name
    actual = js("Object.fromEntries(remote.signals.map(r=>[r.id,r.alias]))")
    assert actual["key0"] == "My own name" and not actual["other"]
    for i in range(1, len(samples)):
        assert actual[f"key{i}"] == match["candidates"][0]["labels"][i]
    if args.hair:
        page.locator("ha-panel-ir-devices .devices-tab").click()
        page.get_by_role("button", name="Sniffer", exact=True).click()
        page.locator("ir-signal-monitor").get_by_text(name, exact=True).first.wait_for()
    snap("verified")
    # A long profile and a long hub name must wrap or truncate inside their own region.
    js("""() => {
      const card=container.querySelector('ha-panel-ir-devices').shadowRoot.querySelector('tapo-flipir-hair');
      const event=structuredClone(card.data);
      event.hub='Dining room '.repeat(15);
      event.result.candidates[0].name='IR'.repeat(75);
      event.result.candidates[0].labels[event.presses-1]='VolumeUp'.repeat(15);
      deliver(event);
    }""")
    check_layout()
    send(message)
    if replay:
        # The real HAIR handlers already ran in the temporary Core. Feed
        # their unmodified fixture through this version of the browser code.
        js(
            """data=>{
          window.remote=data.before;
          rx=data.event.receiver;
          window.writes=[];
        }""",
            replay,
        )
        send(replay["event"])
        check_layout()
        card.locator("#review").click()
        assert card.locator(".pick").count() == 4
        card.locator("#choice0").check()
        card.locator("#apply").click()
        assert card.locator("#status").inner_text().startswith("4/4 verified")
        assert js("writes.length") == 4
        assert js("remote.label") == replay["after"]["label"]
        aliases = {s["id"]: s["alias"] for s in replay["after"]["signals"]}
        assert js("Object.fromEntries(remote.signals.map(r=>[r.id,r.alias]))") == aliases
        page.locator("ha-panel-ir-devices .devices-tab").click()
        page.get_by_role("button", name="Sniffer", exact=True).click()
        monitor = page.locator("ir-signal-monitor")
        monitor.get_by_text(replay["after"]["label"], exact=True).first.wait_for()
        monitor.locator(".expand-btn").first.click()
        monitor.locator("ir-signal-alias .alias-name").first.wait_for()
        assert sorted(monitor.locator("ir-signal-alias .alias-name").all_inner_texts()) == sorted(
            aliases.values()
        )
        snap("readback")
        send(message)
    card.get_by_role("button", name="Copy Remote").click()
    assert card.locator("input").input_value() == name
    card.locator("#toggle").focus()
    page.keyboard.press("Enter")
    snap("compact")
    js("document.querySelector('dialog').showModal()")
    send(message)
    assert js("document.activeElement.tagName === 'INPUT'")
    assert card.evaluate("el=>!el.hasAttribute('popover')")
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
    assert js(
        'calls.every(c=>["tapo_ir/flipir/subscribe","tapo_ir/reference","hair/receivers/listen"].includes(c.type))'
    )
    assert not errors, errors
    print(width, "HAIR companion passed", counts)
    page.close()
    return observations, name, [actual[f"key{i}"] for i in range(len(samples))]


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--hair", type=Path, help="HAIR frontend folder (optional)")
    parser.add_argument("--index", type=Path, help="Existing pinned SQLite index (optional)")
    parser.add_argument("--shots", type=Path, help="Write preview screenshots (optional)")
    args = parser.parse_args()
    with TemporaryDirectory() as tmp, sync_playwright() as pw:
        index = args.index or fixture(tmp)
        browser = pw.chromium.launch()
        for width, height in SIZES:
            exercise(browser, args, width, height, index)
        browser.close()
