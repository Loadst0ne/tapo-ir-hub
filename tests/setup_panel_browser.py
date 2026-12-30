"""Offline browser checks. Run manually with Playwright and Chromium installed."""

from pathlib import Path
from playwright.sync_api import sync_playwright
import sys

module = Path(__file__).parents[1] / "custom_components/tapo_ir/frontend/tapo-ir-setup.js"
with sync_playwright() as pw:
    browser = pw.chromium.launch()
    for width, height in [(360, 740), (844, 390), (1080, 740)]:
        page = browser.new_page(viewport=dict(width=width, height=height))
        errors = []
        page.on("pageerror", lambda err: errors.append(str(err)))
        page.set_content(
            "<style>body{margin:0;background:#f4f6f8}</style><tapo-ir-setup></tapo-ir-setup>"
        )
        page.add_script_tag(path=str(module))
        page.evaluate("""() => {
          window.calls=[];
          window.mode="paused";
          window.panel=document.querySelector("tapo-ir-setup");
          panel.hass={connection:{sendMessagePromise:async(msg)=>{
            calls.push(msg);
            if(msg.entry_id!=="kitchen") throw Error("Wrong hub");
            if(msg.type==="tapo_ir/hub") return {name:"Kitchen Black Eye",ready:mode!=="paused",paused:mode==="paused",device_id:"kitchen"};
            if(msg.type==="tapo_ir/learn") {
              if(mode==="stop") return new Promise((resolve,reject)=>{window.cancelCapture=reject});
              if(mode==="timeout") throw Error("No IR signal was received");
              return {verified:true,code:'{"pwm":26,"pulse":"1,2"}'};
            }
            if(msg.type==="tapo_ir/learn/stop"){cancelCapture(Error("IR learning was stopped"));return {stopped:1}}
            if(msg.type==="tapo_ir/remote/create" || msg.type==="tapo_ir/key/save") return {verified:true,remote_device_id:"new"};
            throw Error("Unexpected request");
          }}};
          panel.route={path:"/kitchen"};
        }""")

        def click(name):
            page.locator("#" + name).click(timeout=1800)

        def status():
            return page.locator("#status").text_content()

        assert "paused" in status() and not page.locator("#learn").is_visible()
        assert len(page.evaluate("calls")) == 1
        page.evaluate('mode="ready"')
        click("reload")
        click("learn")
        assert "device name" in status()
        page.fill("#device", "Kitchen fan")
        page.fill("#label", "Speed")
        if len(sys.argv) > 1:
            page.screenshot(path=str(Path(sys.argv[1]) / f"setup-{width}.png"))
        assert page.evaluate("panel.scrollWidth<=panel.clientWidth")
        page.evaluate('mode="stop"')
        click("learn")
        assert page.locator("#stop").is_visible()
        click("stop")
        assert "stopped" in status()
        page.evaluate('mode="timeout"')
        click("learn")
        assert "No IR signal" in status()
        page.evaluate('mode="ready"')
        click("learn")
        assert "captured" in status() and not any(
            "create" in m["type"] for m in page.evaluate("calls")
        )
        click("save")
        assert "Verified" in status()
        click("another")
        assert page.locator("#device").is_disabled()
        page.fill("#label", "Timer")
        click("learn")
        click("save")
        calls = page.evaluate("calls")
        assert calls[-1]["remote_device_id"] == "new" and calls[-1]["label"] == "Timer"
        assert calls[2]["session"] == calls[3]["session"]
        assert [m["type"].split("/", 1)[1] for m in calls] == [
            "hub",
            "hub",
            "learn",
            "learn/stop",
            "learn",
            "learn",
            "remote/create",
            "learn",
            "key/save",
        ]
        click("another")
        page.fill("#label", "Light")
        page.evaluate('mode="stop"')
        click("learn")
        page.evaluate('panel.route={path:"/"}')
        assert page.evaluate("calls.at(-1).type") == "tapo_ir/learn/stop"
        assert not errors, errors
        print(width, "passed")
    browser.close()
