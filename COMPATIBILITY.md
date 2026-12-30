# Tapo IR Hub 2.3.0rc2 compatibility review

Reviewed 2026-12-30 against upstream 2.1.0, the bundled icon commit 494a711 and local 2.2.1. Five forks expose ten branches. This candidate combines their compatible changes in one installable component. It keeps the existing config-entry version, protocol-based entity identities, direct and shared connection modes, and both dashboard cards.

## Contributions and decisions

| Contributor and source | Changes carried forward | Compatibility decision |
|---|---|---|
| [WhiteEyeYan](https://github.com/WhiteEyeYan/tapo-ir-hub/commit/290275b) | AC profile detection, compact status, five operating modes and complete IR state | Retain Auto 0 and Fixed 1 by default. Refuse incomplete states instead of guessing settings. |
| [markesss](https://github.com/markesss/tapo-ir-hub/commit/12ef7c6) | plugp100 5.2.0 device factory import | Already covered by the upstream three-layout loader. A strict 5.2.0 dependency would break other supported installations. |
| [markojaadam PR 2](https://github.com/Loadst0ne/tapo-ir-hub/pull/2) and [develop](https://github.com/markojaadam/tapo-ir-hub/commit/dba03bd) | Native integer power, pressed function IDs, Medium, Auto, Dry, Fan Only, temperature recall, vane positions, Mitsubishi MAX, shared and direct transports, tests | Alternative swing labels are selectable. MAX requires one recognized fan table. The original IR profile is never rewritten. Keep CI on main. |
| [tomatosource](https://github.com/tomatosource/tapo-ir-hub/commit/7c15d79) | Dual boolean power fields, full state on power-up and correct button ID for mode changes from off | The selectable compatibility format avoids retransmission. Their final branch removed its temporary arbitrary child query. This candidate also excludes it. |
| [ma11w00d PR 5](https://github.com/Loadst0ne/tapo-ir-hub/pull/5) | Fan Only 3, Dry 4 and matching HA actions with direct-mode observations | One shared mapping covers these values and the other AC contributions. |

Branch tips examined, with abbreviated Git object IDs

- WhiteEyeYan/main 290275b
- markesss/main 12ef7c6
- ma11w00d/main 39a6203 (unchanged upstream base), add-dry-fan-only-modes 4cab42b
- tomatosource/main 7c15d79
- markojaadam/main 7c78501, feat/h110-pressed-fid ca4762b, feat/mitsubishi-max-profile-remap 62a3b67, port/upstream-2.1.0-hardening 4f75f2d and develop dba03bd. The port and develop tips have identical file trees.

The local 2.2.1 work contributes shared-session recovery, cache-only background inventory, explicit waveform reads, readback checks, diagnostics and directional temperature IDs. Fresh parent reads now bracket shared mutations to discover new children before addressing them. Normal shared polling consumes the existing coordinator state.

## HAIR interoperability

Reviewed [HAIR 1.8.1](https://github.com/DAB-LABS/HAIR/tree/v1.8.1) on Home Assistant 2026.12.4. Tapo runs independently of HAIR and leaves its registry and files alone.

| Tapo object | Home Assistant and HAIR behavior |
|---|---|
| Physical hub | One native infrared emitter and one manual receiver. HAIR excludes its own observer from ordinary emitter selection. |
| Stored remote | Keeps its child device and remote entity. Copy a [Wig v3](https://github.com/DAB-LABS/HAIR/blob/v1.8.1/docs/wig-format.md) into HAIR and choose its device type, bindings and emitter there. |
| Stored button | Keeps its button entity. A portable key becomes a named Pronto signal. Hidden, oversized and unsupported waveforms are reported. Tapo can still send stored keys by name. |
| AC profile | Existing climate handling stays intact. Individual buttons cannot establish a climate matrix. |
| Receive mode | One explicitly armed capture goes to native subscribers. No background listening, radio support or automatic arming when HAIR opens. |

**Import.** The admin page reads only the selected remote on request. **Copy to HAIR** calls HAIR's own `hair/wigs/upload` handler. If that API changes, download the JSON and use HAIR's import UI. The operation adds a library item. Signal timings are quantized to Pronto cycles and a trailing space is normalized to HAIR's zero closing gap. Original waveforms remain unchanged.

**Plucker.** The [vendor contract](https://github.com/DAB-LABS/HAIR/blob/v1.8.1/docs/making-your-integration-pluckable.md) uses an explicitly selected emitter. The admin action `tapo_ir.send_learned_ir_command` accepts one Tapo remote target, a `command` label or protocol name and an `emitter_entity_id`. Only the chosen emitter receives the signal. The HAIR Tweezer captures within an open Plucker session and drops commands outside a session. Selecting physical hardware can operate appliances. HAIR 1.8.1 lacks the Tapo vendor definition. The [proposed registry entry](compat/hair/pluckable/tapo_ir.yaml) is for upstream review. All other features work without it.

**Transport.** The native emitter uses one hub-level `sendIrCmd` with `data.pwm` as integer microseconds per carrier period and `data.pulse` as comma-separated durations. Native timings include protocol repeats. The adapter rejects unmodulated signals, invalid polarity, unsupported carriers, over 4,096 durations or more than two seconds per request. It never creates a temporary key or falls back to a stored command. Physical firmware acceptance and appliance response require a bench test.

**Checks.** A disposable Home Assistant instance with HAIR discovered the native entities, imported a synthetic Wig into a temporary directory, and used the proposed vendor entry and real action dispatcher to pluck through the Tweezer without transmitting. Native receive and Pronto playback used a simulated H110.

## Verification and remaining hardware work

- Offline tests simulate a shared H110 with a TV, a set-top box and a non-IR sensor. They verify isolation while paused, recovery, capture without saving, creation, fresh readback, parent linking and preservation of existing devices. There are no live hub credentials, addresses, identifiers or IR signals in the fixtures.
- The browser test runs against a simulated admin connection at phone portrait, phone landscape and desktop widths. It exercises cancellation, timeouts, multi-button drafts, existing devices, icon search, metadata retries, partial writes, HAIR handoff, navigation and no automatic save.
- An isolated process on Home Assistant 2026.12.4 accepted the component imports, brand fallbacks, configuration options, panel registration parameters and seven setup request schemas. A temporary device registry kept TP-Link separate and linked all three simulated remotes to the correct IR hub.
- Hardware checks remain open. With the test hub powered, restore only its parent, IR entry and dedicated polling. Confirm that the existing child devices return before testing. Use **Visit** to learn a harmless button, save once, verify the retained name and waveform status, then check the child and existing remotes after a rescan. The physical remote itself can operate appliances during capture.
- Validate AC behavior separately on compatible equipment. An H110 with only a TV and set-top box cannot prove AC behavior. [Issue 4](https://github.com/Loadst0ne/tapo-ir-hub/issues/4) concerns stored AC preset transmission. No fork establishes a hardware fix for that issue. A hub acknowledgement cannot confirm an appliance response.
- Older supported Home Assistant releases and physical Mitsubishi MAX behavior still need coverage before a stable release.

## Rollback

Keep a separate copy of the installed component before testing. Restore that directory and restart Core to revert integration code. Device data created on a physical hub survives an integration rollback. Remove a test remote only if it is clearly identified and removal is intended.
