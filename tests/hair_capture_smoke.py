"""Optional Home Assistant 2026.12.4 and HAIR 1.8.1 capture test.

Run in a development environment containing Home Assistant and the integration
dependencies. Pass the directory containing the HAIR "hair" package. The test
uses a temporary config and simulated hub responses, including 30 s of silence.
"""

import asyncio
import hashlib
import inspect
import json
import shutil
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock, Mock, patch
from zipfile import ZipFile

from homeassistant import bootstrap, loader, setup
from homeassistant import config_entries as ce
from homeassistant.components import infrared as native
from homeassistant.const import __version__
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import Unauthorized
from homeassistant.helpers import entity_registry as er


async def wait_for(condition, seconds=3):
    async with asyncio.timeout(seconds):
        while not condition():
            await asyncio.sleep(0.02)


def sample(cmd):
    frame = (
        [9000, 4500]
        + [v for j in range(32) for v in (560, 1690 if (cmd >> j) & 1 else 560)]
        + [560]
    )
    return {"recv_status": 0, "pwm": 26, "pulse": ",".join(map(str, frame))}


def test_index(irdb, path):
    """Local, synthetic profiles with three, two and one matching keys."""
    archive = path.parent.parent / "fixture.zip"
    with ZipFile(archive, "w") as z:
        for name, buttons in (("One", 3), ("Two", 2), ("Three", 1)):
            content = "Filetype: IR signals file\nVersion: 1\n"
            for i, label in enumerate(("Menu", "Up", "Guide")[:buttons]):
                content += (
                    f"#\nname: {label}\ntype: parsed\nprotocol: NEC\n"
                    f"address: 08 00 00 00\ncommand: {18 + i:02X} 00 00 00\n"
                )
            z.writestr(f"snapshot/TVs/Sample/{name}.ir", content)
    with patch.object(irdb, "SHA256", hashlib.sha256(archive.read_bytes()).hexdigest()):
        return {"ready": True, **irdb.build_index(archive, path)}


async def run(tmp):
    from hair import receiver_window as rw
    from hair import (
        signal_monitor,
        signal_store,
        storage,
        wig_format,
    )
    from hair import websocket_api as hws
    from hair.ir_command import ProntoCommand

    from custom_components.tapo_ir import (
        button,
        coordinator,
        irdb,
        waveforms,
        websocket,
    )

    assert Path(coordinator.__file__).resolve().is_relative_to(tmp)
    for pwm in range(17, 50):
        exported = waveforms.wig_export(
            {"name": "Demo", "keys": [{"name": "a", "label": "Speed"}]},
            {"key_list": [{"name": "a", "pwm": pwm, "pulse": "9000,4500,560,560,560"}]},
        )
        assert not exported["skipped"]
        imported = wig_format.parse_wig(json.dumps(exported["wig"]))
        assert imported.wig and len(imported.wig.signals) == 1, pwm
        command = ProntoCommand(imported.wig.signals[0].pronto)
        payload = waveforms.encode_signal(command.modulation, command.get_raw_timings())
        assert payload["data"]["pwm"] == pwm
    print("All 33 Tapo periods survived HAIR Pronto decoding and emitter encoding")
    hass = HomeAssistant(tmp)
    assert hass.config.config_dir == tmp
    hass.config.skip_pip = True
    loader.async_setup(hass)
    hass.config_entries = ce.ConfigEntries(hass, {})
    await hass.config_entries.async_initialize()
    assert await bootstrap.async_load_base_functionality(hass)
    for domain in ("switch", "infrared"):
        assert await setup.async_setup_component(hass, domain, {})
    # Forward only the two platforms under test. No HTTP server, panel,
    # TP-Link connection or additional integration setup is needed.
    hass.config.components.add("tapo_ir")
    print("Temporary HA core, services and registries ready")
    hubs = []
    methods = [[], []]
    responses = [[], []]
    for i, name in enumerate(("First H110", "Other test H110")):
        uid = "virtual_h110_" + str(i)
        entry = ce.ConfigEntry(
            domain="tapo_ir",
            version=2,
            minor_version=1,
            title=name,
            data={},
            source="user",
            unique_id=uid,
            options={},
            entry_id=uid,
            subentries_data=(),
            discovery_keys={},
            state=ce.ConfigEntryState.LOADED,
        )
        hass.config_entries._entries[uid] = entry

        async def query(method, i=i):
            methods[i].append(method)
            assert method in ("startIrReceiveMode", "getIrReceiveStatus", "stopIrReceiveMode")
            if method == "getIrReceiveStatus":
                return responses[i].pop(0) if responses[i] else {"recv_status": -1}
            return {}

        api = NS(
            hub_id=uid,
            hub_name=name,
            hub_model="H110",
            hub_fw=None,
            host="test.invalid",
            identifier_domain="tapo_ir",
            async_query_hub=AsyncMock(side_effect=query),
        )
        c = coordinator.TapoIrCoordinator(hass, entry, api, 300)
        c.data = {}
        entry.runtime_data = c
        button.register_hub(hass, c)
        reg = er.async_get(hass)
        if i == 0:
            # Model an upgrade with a legacy receiver ID and a renamed switch.
            reg.async_get_or_create(
                "infrared",
                "tapo_ir",
                uid + "_infrared_receiver",
                config_entry=entry,
                device_id=c.hub_registry_id,
                suggested_object_id="first_h110_ir_receiver_manual",
            )
            reg.async_get_or_create(
                "switch",
                "tapo_ir",
                uid + "_ir_capture",
                config_entry=entry,
                device_id=c.hub_registry_id,
                suggested_object_id="renamed_capture_2",
            )
        for domain in ("infrared", "switch") if i == 0 else ("switch", "infrared"):
            await hass.config_entries.async_forward_entry_setups(entry, [domain])
        hubs.append(c)
    print(native.async_get_receivers(hass), hass.states.async_entity_ids("switch"))
    stores = storage.HAIRStore(hass)
    signals = signal_store.SignalStore(hass)
    monitor = signal_monitor.SignalMonitor(hass, signals, stores)
    hass.data["hair"] = {
        "test": {
            "device_manager": Mock(),
            "signal_store": signals,
            "store": stores,
            "signal_monitor": monitor,
            "capture_receivers": rw.CaptureReceiverStore(hass),
        }
    }
    await monitor.async_start()
    hass.config.components.add("hair")
    companion = Mock()
    companion.subscriptions = {}
    events = []
    companion.send_event.side_effect = lambda mid, payload: events.append(payload)
    websocket.async_register_websocket_api(hass)
    command = "tapo_ir/flipir/subscribe"
    handler, schema = hass.data["websocket_api"][command]
    msg = {"type": command, "id": 25}
    # Core elides schema validation for commands with no extra fields.
    if callable(schema):
        msg = schema(msg)
    companion.user.is_admin = False
    try:
        handler(hass, companion, msg)
    except Unauthorized:
        assert not companion.subscriptions
    else:
        raise AssertionError("A non-admin was allowed to subscribe")
    companion.user.is_admin = True
    handler(hass, companion, msg)
    assert 25 in companion.subscriptions
    assert set(monitor._receiver_subs) == set(native.async_get_receivers(hass))
    print("HAIR signal monitor automatically subscribed to both receivers")
    conn = Mock()
    conn.subscriptions = {}
    inspect.unwrap(hws.ws_capture_receivers)(hass, conn, {"id": 1})
    rows = conn.send_result.call_args.args[1]
    print(
        [
            (r["receiver_entity_id"], r["switch_entity_id"], r["source"], r["available"])
            for r in rows
        ]
    )
    assert len(rows) == 2 and all(r["available"] and r["source"] == "declared" for r in rows)
    assert methods == [[], []]
    rx = hubs[0].ir_receiver
    sw = hubs[0].ir_capture_switch
    target = {"receiver_entity_id": rx.entity_id}
    assert rx.entity_id == "infrared.first_h110_ir_receiver_manual"
    assert sw.entity_id == "switch.renamed_capture_2"
    assert (
        next(r for r in rows if r["receiver_entity_id"] == rx.entity_id)["switch_entity_id"]
        == sw.entity_id
    )

    def verify(on):
        attrs = hass.states.get(rx.entity_id).attributes
        assert (
            attrs["capturing"] == on
            and attrs["capture_mode"] == "single"
            and bool(attrs.get("window_ends_at")) == on
        ), attrs
        assert hass.states.is_state(sw.entity_id, "on" if on else "off")

    verify(False)
    listen = inspect.unwrap(hws.ws_command_listen)
    sniffer = inspect.unwrap(hws.ws_receiver_listen)
    await listen(hass, conn, {"id": 2})
    assert methods == [[], []]
    conn.subscriptions[2]()
    for on in (True, False):
        await sniffer(hass, conn, dict(id=3, on=on, **target))
        conn.send_error.assert_not_called()
        verify(on)
    print("Sniffer opened and closed declared switch. All-receiver listen stayed passive.")
    await listen(hass, conn, dict(id=4, **target))
    conn.send_error.assert_not_called()
    verify(True)
    conn.subscriptions[4]()
    await wait_for(lambda: not rx.capturing)
    verify(False)
    print("Editor cancellation closed hub")
    assert not events
    responses[0].append(sample(0xED12F708))
    await listen(hass, conn, dict(id=5, **target))
    verify(True)
    await wait_for(lambda: not rx.capturing and 5 not in conn.subscriptions)
    verify(False)
    conn.send_error.assert_not_called()
    event = conn.send_event.call_args.args
    await wait_for(lambda: events)
    assert events[-1]["state"] == "setup"

    # Install a fixture through the same handler with no network access.
    async def local_install(hass, path):
        return await hass.async_add_executor_job(test_index, irdb, path)

    with patch.object(websocket, "_enable_reference", local_install):
        await inspect.unwrap(websocket.ws_reference)(
            hass, companion, {"id": 26, "entry_id": "virtual_h110_0", "action": "install"}
        )
    await wait_for(lambda: len(events) == 2)
    assert events[-1]["result"]["leaders"] == 3, events
    print("Command editor", event[0], event[1]["type"], event[1].get("protocol"))
    assert (
        event[0] == 5
        and event[1]["type"] == "command_capture"
        and event[1]["pronto"]
        and event[1]["protocol"] == "NEC"
        and 5 not in conn.subscriptions
    )
    await sniffer(hass, conn, dict(id=6, on=True, **target))
    await listen(hass, conn, dict(id=7, **target))
    conn.subscriptions[7]()
    await hass.async_block_till_done()
    verify(True)
    await sniffer(hass, conn, dict(id=8, on=False, **target))
    verify(False)
    assert (
        methods[0].count("startIrReceiveMode") == methods[0].count("stopIrReceiveMode") == 4
        and not methods[1]
    ), methods
    print("Window ownership, single close and hub isolation verified", methods)
    responses[0].extend([sample(0xEC13F708), sample(0xEB14F708)])
    await hws._arm_listen(
        hass, conn, dict(id=9, **target), "test_capture", "test_timeout", keep_listening=True
    )
    await wait_for(lambda: methods[0].count("startIrReceiveMode") == 7 and rx.capturing, 5)
    # A hub ACK precedes completion of HAIR's service call. Cancel once
    # HAIR has processed the successful re-arm and owns that window.
    await hass.async_block_till_done()
    verify(True)
    captures = [call.args[1] for call in conn.send_event.call_args_list if call.args[0] == 9]
    assert [evt["type"] for evt in captures] == ["test_capture", "test_capture"], captures
    assert captures[0]["pronto"] != captures[1]["pronto"]
    conn.subscriptions[9]()
    await wait_for(lambda: not rx.capturing)
    verify(False)
    print("Two distinct presses in HAIR multi-press Fix flow rearmed successfully")
    await wait_for(lambda: len(events) == 4)
    assert [row["result"]["leaders"] for row in events[1:]] == [3, 2, 1], events
    assert events[-1]["result"]["candidates"][0]["labels"] == ["Menu", "Up", "Guide"]
    assert all(row["receiver"] == rx.entity_id for row in events)
    assert "pulse" not in json.dumps(events) and "pronto" not in json.dumps(events)
    print("FlipIR matched the editor and Fix presses on one HAIR remote, narrowing 3 -> 2 -> 1")
    assert (
        methods[0].count("startIrReceiveMode") == methods[0].count("stopIrReceiveMode") == 7
        and not methods[1]
    )
    start = hass.loop.time()
    await listen(hass, conn, dict(id=10, **target))
    verify(True)
    task = rx._task
    await asyncio.wait_for(asyncio.shield(task), 34)
    await wait_for(lambda: 10 not in conn.subscriptions)
    elapsed = hass.loop.time() - start
    verify(False)
    assert 29.9 < elapsed < 34 and conn.send_event.call_args.args == (
        10,
        {"type": "command_listen_timeout"},
    ), (elapsed, conn.send_event.call_args.args)
    assert (
        methods[0].count("startIrReceiveMode") == methods[0].count("stopIrReceiveMode") == 8
        and not methods[1]
    )
    print("Quiet receiver stopped and editor timed out in", round(elapsed, 2), "seconds")
    assert len(events) == 4
    responses[0].append(sample(0xED12F708))
    await sniffer(hass, conn, dict(id=11, on=True, **target))
    await wait_for(lambda: len(events) == 5 and not rx.capturing)
    assert events[-1]["presses"] == 4 and events[-1]["result"]["distinct"] == 3
    assert events[-1]["result"]["candidates"][0]["labels"][-1] == "Menu"
    assert methods[0].count("stopIrReceiveMode") == 9 and not methods[1]
    print("Sniffer repeat identified the latest button without adding evidence")
    replay = await check_interoperability(hass, companion, conn, events[-1], rx.entity_id)
    # A private Tapo cue must reach only its owner, without adding HAIR evidence.
    wizard = Mock()
    wizard.subscriptions = {}
    for client, mid, session in ((wizard, 50, "one"), (wizard, 51, "two"), (conn, 52, "one")):
        inspect.unwrap(websocket.ws_learn_ready)(hass, client, {"id": mid, "session": session})
    conn.send_event.reset_mock()
    responses[0].append(sample(0xED12F708))
    await inspect.unwrap(websocket.ws_learn)(
        hass,
        wizard,
        {"id": 53, "entry_id": hubs[0].config_entry.entry_id, "session": "one", "timeout": 5},
    )
    await hass.async_block_till_done()
    wizard.send_error.assert_not_called()
    wizard.send_event.assert_called_once()
    cue_id, cue = wizard.send_event.call_args.args
    assert cue_id == 50 and cue["session"] == "one" and 0 < cue["remaining"] <= 5
    assert wizard.send_result.call_args.args[1]["verified"]
    conn.send_event.assert_not_called()
    assert len(events) == 5
    for client, mid in ((wizard, 50), (wizard, 51), (conn, 52)):
        client.subscriptions.pop(mid)()
    print("Private ready cue reached only the matching session. HAIR stayed idle.")
    await check_playback(hass, conn, replay, reg, hubs, tmp)
    assert not methods[1]
    companion.subscriptions.pop(25)()
    await monitor.async_stop()
    return replay


async def check_playback(hass, conn, replay, reg, hubs, tmp):
    """Round trip a Tapo export via HAIR's Wig parser, importer and native sender."""
    from hair import config_flow, wig_format
    from hair import websocket_api as hair
    from hair.ir_command import ProntoCommand

    from custom_components.tapo_ir.waveforms import wig_export

    assert hass.config.config_dir == tmp
    emitters = {
        reg.async_get_entity_id("infrared", "tapo_ir", c.hub_id + "_infrared_emitter") for c in hubs
    }
    assert len(emitters) == 2 and None not in emitters
    assert {s.entity_id for s in await config_flow._async_get_emitters(hass)} == emitters
    assert set(await config_flow._async_get_native_receivers(hass)) == {
        c.ir_receiver.entity_id for c in hubs
    }
    profile = replay["event"]["result"]["candidates"][0]
    device = {
        "name": profile["name"],
        "keys": [{"name": str(i), "label": label} for i, label in enumerate(profile["labels"])],
    }
    raw = {"key_list": [dict(row, name=str(i)) for i, row in enumerate(replay["codes"])]}
    export = wig_export(device, raw)
    assert not export["skipped"]
    text = json.dumps(export["wig"])
    parsed = wig_format.parse_wig(text)
    assert parsed.wig and parsed.wig.name == replay["after"]["label"]
    assert [s.alias for s in parsed.wig.signals] == profile["labels"]
    await inspect.unwrap(hair.ws_wigs_upload)(
        hass, conn, {"id": 44, "text": text, "filename": "fixture.json"}
    )
    conn.send_error.assert_not_called()
    assert conn.send_result.call_args.args[1]["success"]
    # Replace the API even on the selected fake hub. No real network calls.
    emitter = reg.async_get_entity_id("infrared", "tapo_ir", hubs[0].hub_id + "_infrared_emitter")
    with patch.object(hubs[0].api, "async_query_hub", AsyncMock(return_value={})) as send:
        for i, signal in enumerate(parsed.wig.signals):
            await native.async_send_command(hass, emitter, ProntoCommand(signal.pronto))
            assert send.await_count == i + 1 and send.await_args.args[0] == "sendIrCmd"
            sent = send.await_args.args[1]["data"]
            source = replay["codes"][i]
            assert sent["pwm"] == source["pwm"]
            # Pronto rounds each interval to a carrier cycle and closes the final gap.
            actual = [int(n) for n in sent["pulse"].split(",")]
            expected = [int(n) for n in source["pulse"].split(",")]
            assert len(actual) in (len(expected), len(expected) + 1)
            assert all(abs(a - b) <= 26 for a, b in zip(actual, expected))
    print(
        "HAIR discovered both emitters, imported all three Tapo buttons and played them on the selected simulated hub."
    )


async def check_interoperability(hass, companion, conn, event, receiver):
    """Compare actual handler results and verify the temporary Sniffer catalog."""
    from hair import websocket_api as hair

    from custom_components.tapo_ir import websocket

    catalog = event["catalog"]
    device_id = catalog["device_id"]

    async def read():
        await inspect.unwrap(hair.ws_get_unknown_device)(
            hass, conn, {"id": 40, "device_id": device_id}
        )
        conn.send_error.assert_not_called()
        return conn.send_result.call_args.args[1]

    before = await read()
    assert before["id"] == device_id and before["source"] == "sniffed"
    assert before["label"] == "Remote 1"
    signals = {row["id"]: row for row in before["signals"]}
    assert len(signals) == len(catalog["signals"]) == 3
    codes = []
    for target in catalog["signals"]:
        row = signals[target["id"]]
        assert row["source"] == "sniffed" and not row.get("alias")
        assert row["fingerprint"] == target["fingerprint"]
        assert receiver in row.get("last_heard_by", [])
        assert row["raw_timings"] and row["frequency"]
        codes.append(
            {
                "pwm": round(1_000_000 / row["frequency"]),
                "pulse": ",".join(str(abs(n)) for n in row["raw_timings"]),
            }
        )
    await inspect.unwrap(websocket.ws_reference)(
        hass,
        companion,
        {"id": 41, "entry_id": event["entry_id"], "action": "match", "codes": codes},
    )
    companion.send_error.assert_not_called()
    assert companion.send_result.call_args.args[1] == event["result"]
    chosen = event["result"]["candidates"][0]
    # All writes here target HAIR's in-memory test instance and temporary storage.
    await inspect.unwrap(hair.ws_rename_unknown)(
        hass, conn, {"id": 42, "device_id": device_id, "label": chosen["name"]}
    )
    assert conn.send_result.call_args.args == (42, {"label": chosen["name"]})
    for target, name in zip(catalog["signals"], chosen["labels"], strict=True):
        await inspect.unwrap(hair.ws_set_signal_alias)(
            hass, conn, {"id": 43, "device_id": device_id, "signal_id": target["id"], "alias": name}
        )
        conn.send_error.assert_not_called()
        assert conn.send_result.call_args.args == (43, {"alias": name})
    after = await read()
    assert after["label"] == chosen["name"]
    renamed = {row["id"]: row for row in after["signals"]}
    for target, name in zip(catalog["signals"], chosen["labels"], strict=True):
        sid = target["id"]
        assert renamed[sid]["alias"] == name
        assert renamed[sid]["raw_timings"] == signals[sid]["raw_timings"]
        assert renamed[sid]["code"] == signals[sid]["code"]
    print(
        "Tapo and HAIR matches agree. HAIR returned the saved remote and three aliases with original timings."
    )
    return {"event": event, "before": before, "after": after, "codes": codes}


def source_digest(module):
    """Match a separate browser run to this test and integration, ignoring CRLF."""
    digest = hashlib.sha256()
    for path in [Path(__file__), *sorted(module.rglob("*"))]:
        if path.suffix in {".py", ".js", ".json"}:
            name = path.relative_to(module).as_posix() if path != Path(__file__) else path.name
            digest.update(name.encode() + b"\0" + path.read_bytes().replace(b"\r\n", b"\n"))
    return digest.hexdigest()


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions must be enabled.")
    if len(sys.argv) != 2:
        raise SystemExit(
            "Usage: python tests/hair_capture_smoke.py /path/to/HAIR/custom_components"
        )
    hair_dir = Path(sys.argv[1]).resolve(strict=True)
    version = json.loads((hair_dir / "hair" / "manifest.json").read_text(encoding="utf8"))[
        "version"
    ]
    print("Home Assistant", __version__, "HAIR", version)
    with tempfile.TemporaryDirectory(prefix="tapo-capture-test-") as tmp:
        module = Path(__file__).resolve().parents[1] / "custom_components" / "tapo_ir"
        shutil.copytree(
            module,
            Path(tmp) / "custom_components" / "tapo_ir",
            ignore=shutil.ignore_patterns("__pycache__"),
        )
        sys.path[:0] = [tmp, str(hair_dir)]
        replay = asyncio.run(run(tmp))
        bundle = hair_dir / "hair/frontend/dist/ha-panel-ir-devices.js"
        replay.update(
            core=__version__,
            hair=version,
            source=source_digest(module),
            bundle=hashlib.sha256(bundle.read_bytes().replace(b"\r\n", b"\n")).hexdigest(),
        )
        print("INTEROP_FIXTURE=" + json.dumps(replay, separators=(",", ":")))
        print("ALL PASSED")
