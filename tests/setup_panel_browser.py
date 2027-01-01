"""Browser regression with simulated hubs. Optionally use a local icon fixture for previews."""

import sys
from pathlib import Path

from panel_fixture import SIZES, load_panel
from playwright.sync_api import sync_playwright

module = Path(__file__).parents[1] / "custom_components/tapo_ir/frontend/tapo-ir-setup.js"
with sync_playwright() as pw:
    browser = pw.chromium.launch()

    def exercise(width, height):
        page = browser.new_page(viewport={"width": width, "height": height})
        page.set_default_timeout(2400)
        errors = []
        page.on("pageerror", lambda err: errors.append(str(err)))
        page.set_content(
            "<style>body{margin:0;background:#f4f6f8}</style><tapo-ir-setup></tapo-ir-setup>"
        )
        load_panel(page, module)
        page.evaluate("""()=>{
          window.customIcons={phu:{getIconList:async()=>[{name:"living-room"}]},
            bad:{getIconList:async()=>{ throw Error("Missing pack") }}};
          window.fetch=async url=>{
            if(url!=="/static/mdi/iconList.json") throw Error("Unexpected request");
            return {ok:true,json:async()=>[{name:"fan",keywords:["blower"]},{name:"timer"},
              ...Array.from({length:8000},(_,i)=>({name:"sample-"+i}))]};
          };
          window.calls=[];window.mode="paused";
          window.panel=document.querySelector("tapo-ir-setup");
          panel.hass={connection:{
          subscribeMessage:async(cb,msg)=>{
            if(msg.type!=="tapo_ir/learn/ready")throw Error("Unexpected subscription");
            window.armed=()=>cb({session:msg.session,remaining:28.6});
            window.stale=()=>cb({session:"other",remaining:28});
            window.subscribed=true;
            return ()=>{window.subscribed=false};
          },
          sendMessagePromise:async msg=>{
            calls.push(msg);
            if(msg.type==="hair/wigs/upload"){
              if(JSON.parse(msg.text).signals[0].alias!=="Menu")throw Error("Wrong button");
              return {success:true,filename:"kitchen-box.json"};
            }
            if(msg.entry_id!=="kitchen") throw Error("Wrong hub");
            if(msg.type==="tapo_ir/hub")return {name:"Kitchen Black Eye",hair_loaded:true,ready:mode!=="paused",paused:mode==="paused",device_id:"kitchen",
              remotes:[{id:"tv",name:"Kitchen TV",buttons:[{label:"Power",key_name:"pwr",icon:"mdi:power"}]},
                {id:"box",name:"Kitchen VSeeBox",buttons:[{label:"Menu",key_name:"menu",default_icon:"mdi:menu"}]}]};
            if(msg.type==="tapo_ir/learn"){
              if(mode==="stop")return new Promise((_,reject)=>{window.cancelCapture=reject});
              if(mode==="timeout")throw Error("No IR signal was received");
              return {verified:true,code:'{"pwm":26,"pulse":"1,2"}'};
            }
            if(msg.type==="tapo_ir/learn/stop"){cancelCapture(Error("IR learning was stopped"));return {stopped:1}}
            if(msg.type==="tapo_ir/remote/create")return {verified:true,remote_device_id:"new",
              keys:msg.keys.map((k,i)=>({key_name:"canonical-"+i,verified:true,waveform_verified:i===0}))};
            if(msg.type==="tapo_ir/key/check"){
              if(mode==="unavailable")throw Error("Hub busy");
              const remote=structuredClone(panel.device);
              const state=mode==="lost"?"verified":"absent";
              if(state==="verified")remote.buttons.push({key_name:"recovered",label:msg.label});
              return {remote,state,key_name:state==="verified"?"recovered":null};
            }
            if(msg.type==="tapo_ir/key/save") {
              if(msg.label==="Failure" && mode!=="retry" || msg.label==="Lost")throw Error("Readback error");
              return {verified:true,remote_device_id:msg.remote_device_id,
                      key_name:msg.label==="Light"?"new-key":"saved-"+msg.label};
            }
            if(msg.type==="tapo_ir/wig"){
              if(msg.remote_device_id!=="box")throw Error("Wrong hub selection");
              return {wig:{format:"hair-wig/3",name:"Kitchen VSeeBox",signals:[{alias:"Menu",pronto:"0000 006C 0002 0000 015A 00AD 0016 0000"}]},skipped:[]};
            }
            if(msg.type==="tapo_ir/icons/set"){
              if(mode==="unregistered")throw Error("Registration pending");
              return {updated:msg.changes.length};
            }
            throw Error("Unexpected request");
          }}};
          panel.route={path:"/kitchen"};
        }""")
        if len(sys.argv) > 2:
            page.add_script_tag(path=sys.argv[2])

        def click(name):
            page.locator("#" + name).click()

        def status():
            return page.locator("#status").text_content()

        def snap(name):
            if len(sys.argv) > 1:
                page.wait_for_timeout(100)
                page.screenshot(path=str(Path(sys.argv[1]) / f"{name}-{width}.png"), full_page=True)

        def pick(button, icon):
            click(button)
            page.fill("#search", icon)
            page.locator(f'button[title="{icon}"]').click()

        assert "paused" in status() and page.evaluate("calls.length") == 1
        page.evaluate('mode="ready"')
        click("reload")
        click("next")
        assert "device name" in status()
        page.fill("#device", "Kitchen fan")
        click("deviceIcon")
        if len(sys.argv) > 2:
            page.wait_for_function('panel.$("count").textContent.includes("9,333")')
            snap("library")
        page.wait_for_function("panel.$('tiles').children.length>5")
        assert page.evaluate("panel.$('tiles').children.length<140")
        page.locator("#search").press("ArrowDown")
        page.keyboard.press("End")
        assert page.evaluate("panel.$('grid').scrollTop>5000")
        page.fill("#search", "no-matches-at-all")
        assert "No icons found" in page.locator("#count").text_content()
        if len(sys.argv) <= 2:
            page.fill("#search", "blower")
            assert page.locator("#tiles button").count() == 1
            page.fill("#search", "phu:")
            assert page.locator("#tiles button").count() == 1
        page.fill("#search", "fan")
        page.mouse.move(2, 2)
        snap("icons")
        page.locator('button[title="mdi:fan"]').click()
        snap("device")
        click("next")
        page.fill("#label", "Speed")
        pick("buttonIcon", "mdi:fan")
        page.evaluate('mode="stop"')
        click("learn")
        assert "Starting" in status() and "Press" not in status()
        page.evaluate("stale()")
        assert "Press" not in status()
        page.evaluate("armed()")
        assert "Press" in status() and "29 seconds" in status()
        click("stop")
        page.evaluate("armed()")
        assert not page.evaluate("subscribed")
        assert "stopped" in status()
        page.evaluate('mode="timeout"')
        click("learn")
        assert "No IR signal" in status()
        page.evaluate('mode="ready"')
        click("learn")
        click("add")
        page.fill("#label", " speed ")
        click("learn")
        assert "already" in status()
        page.fill("#label", "Timer")
        pick("buttonIcon", "mdi:timer")
        click("learn")
        assert "captured" in status()
        assert page.evaluate("panel.scrollWidth<=panel.clientWidth")
        snap("buttons")
        assert not any("create" in m["type"] for m in page.evaluate("calls"))
        page.evaluate('mode="unregistered"')
        click("save")
        assert "Buttons saved" in status()
        page.evaluate('mode="ready"')
        click("icons")
        assert "hid" in status()
        calls = page.evaluate("calls")
        assert calls[2]["session"] == calls[3]["session"]
        assert len([m for m in calls if "create" in m["type"]]) == 1
        assert calls[-3]["keys"] == [
            {"label": k, "code": '{"pwm":26,"pulse":"1,2"}'} for k in ("Speed", "Timer")
        ]
        assert calls[-1]["changes"] == [
            {"icon": "mdi:fan"},
            {"key_name": "canonical-0", "icon": "mdi:fan"},
            {"key_name": "canonical-1", "icon": "mdi:timer"},
        ]
        assert calls[-1] == calls[-2]
        click("another")
        page.fill("#label", "Oscillate")
        click("learn")
        click("save")
        assert "Verified" in status()
        assert page.evaluate("calls.at(-1).remote_device_id") == "new"
        click("reload")
        click("existing")
        page.locator("#remote").select_option("box")
        page.locator("summary").click()
        snap("existing")
        click("export")
        assert page.evaluate("calls.at(-1).type") == "tapo_ir/wig"
        snap("hair")
        click("copy")
        assert "kitchen-box.json" in page.locator("#summary").text_content()
        assert page.evaluate("calls.at(-1).type") == "hair/wigs/upload"
        click("dismiss")
        click("saved0")
        click("automatic")
        click("icons")
        assert page.evaluate("calls.at(-1).changes") == [{"key_name": "menu", "icon": ""}]
        click("next")
        page.fill("#label", "menu")
        click("learn")
        assert "already" in status()
        page.fill("#label", "Home")
        if len(sys.argv) <= 2:
            pick("buttonIcon", "phu:living-room")
        click("learn")
        click("save")
        assert "Verified" in status()
        assert (
            page.evaluate("calls.filter(c=>c.type.endsWith('key/save')).at(-1).remote_device_id")
            == "box"
        )
        assert len(page.evaluate("calls.filter(c=>c.type.endsWith('remote/create'))")) == 1
        click("another")
        page.fill("#label", "Light")
        pick("buttonIcon", "mdi:timer")
        click("learn")
        click("add")
        page.fill("#label", "Failure")
        click("learn")
        click("add")
        page.fill("#label", "Turbo")
        pick("buttonIcon", "mdi:fan")
        click("learn")
        click("save")
        assert "1 of 3 confirmed" in status()
        assert page.evaluate("calls.at(-1).changes") == [
            {"key_name": "new-key", "icon": "mdi:timer"}
        ]
        pending = page.evaluate("panel.rows.map(r=>[r.label,r.code,r.icon])")
        assert [r[0] for r in pending] == ["Failure", "Turbo"]
        assert pending[1][1:] == ['{"pwm":26,"pulse":"1,2"}', "mdi:fan"]
        page.evaluate('mode="unavailable"')
        click("reload")
        assert "Drafts kept" in status()
        page.evaluate('mode="retry"')
        click("reload")
        assert page.evaluate("panel.rows.map(r=>[r.label,r.code,r.icon])") == pending
        assert (
            page.evaluate("calls.filter(m=>m.type.endsWith('key/save')).at(-1).label") == "Failure"
        )
        click("save")
        assert "Verified" in status()
        assert page.evaluate("calls.at(-1).changes") == [
            {"key_name": "saved-Turbo", "icon": "mdi:fan"}
        ]
        assert page.evaluate(
            "calls.filter(m=>m.type.endsWith('key/save')).slice(-4).map(m=>m.label)"
        ) == ["Light", "Failure", "Failure", "Turbo"]
        # Even a lost response to the only key must not cause a duplicate write.
        click("another")
        page.fill("#label", "Lost")
        pick("buttonIcon", "mdi:timer")
        click("learn")
        click("save")
        assert "0 of 1 confirmed" in status()
        page.evaluate('mode="lost"')
        click("reload")
        assert "Verified" in status()
        assert page.evaluate("calls.at(-1).changes") == [
            {"key_name": "recovered", "icon": "mdi:timer"}
        ]
        assert (
            page.evaluate("calls.filter(m=>m.type.endsWith('key/save')&&m.label==='Lost').length")
            == 1
        )
        click("reload")
        click("existing")
        click("next")
        page.fill("#label", "Source")
        page.evaluate('mode="stop"')
        click("learn")
        page.evaluate('panel.route={path:"/"}')
        assert page.evaluate("calls.at(-1).type") == "tapo_ir/learn/stop"
        assert not errors, errors
        print(width, "passed")
        page.close()

    for width, height in SIZES:
        exercise(width, height)

    # The dashboard control card is separate from the setup wizard.
    page = browser.new_page()
    page.set_default_timeout(3000)
    page.set_content("<tapo-ir-control-card></tapo-ir-control-card>")
    page.add_script_tag(path=str(module.with_name("tapo-ir-control-card.js")))
    page.evaluate("""()=>{
      const card=window.card=document.querySelector("tapo-ir-control-card");
      window.log=[]; window.offline=false;
      card.setConfig({default_hub:"a"});
      card.hass={connection:{
        subscribeMessage:async (cb,msg)=>{
          window.notifyReady=()=>cb({session:msg.session,remaining:27});
          window.activeSession=msg.session;
          return ()=>{window.activeSession=null};
        },
        sendMessagePromise:async m=>{
          const hubs=[{entry_id:"a",name:"A",remotes:[]},{entry_id:"b",name:"B",remotes:[]}];
          if(m.type==="tapo_ir/remotes/list")return {hubs:offline?hubs.slice(1):hubs,errors:[]};
          log.push([m.type,m.entry_id]);
          if(m.type==="tapo_ir/learn" && m.session===activeSession)
            return new Promise(resolve=>{ window.capture=()=>resolve({verified:true,
              code:'{"pwm":26,"pulse":"9000,4500,560"}'}) });
          throw Error("Unexpected request");
        }
      }};
    }""")
    page.fill("[data-field=new-remote-name]", "Fan")
    page.fill("[data-row-field=label]", "Speed")
    page.locator("[data-action=learn]").first.click()
    assert "Starting" in page.locator(".notice").inner_text()
    page.evaluate("notifyReady()")
    assert "Press the physical remote now" in page.locator(".notice").inner_text()
    page.evaluate("capture()")
    page.wait_for_function("!!card._draftRows[0].code && !activeSession")
    page.evaluate("offline=true")
    page.locator("[data-action=reload]").click()
    assert page.locator("[data-action=save-row]").is_disabled()
    assert page.locator("[data-action=learn]").first.is_disabled()
    assert page.locator("[data-row-field=label]").input_value() == "Speed"
    assert page.locator("[data-row-field=code]").input_value()
    assert page.evaluate("log") == [["tapo_ir/learn", "a"]]
    page.evaluate("offline=false")
    page.locator("[data-action=reload]").click()
    assert page.locator("[data-field=hub]").input_value() == "a"
    assert page.locator("[data-action=save-row]").is_enabled()
    print("Control card waited for readiness and retained the original hub")
    browser.close()
