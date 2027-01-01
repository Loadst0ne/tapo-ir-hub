# Tapo IR Hub 2.3.1 compatibility review

Reviewed 2026-12-30 against upstream 2.1.0, the bundled icon commit 494a711 and local 2.2.1. Five forks expose ten branches. Version 2.3.0 combines their compatible changes in one installable component. It keeps the existing config-entry version, protocol-based entity identities, direct and shared connection modes, and both dashboard cards.

## Contributions and decisions

| Contributor and source | Changes carried forward | Compatibility decision |
|---|---|---|
| [WhiteEyeYan](https://github.com/WhiteEyeYan/tapo-ir-hub/commit/290275b) | AC profile detection, compact status, five operating modes and complete IR state | Retain Auto 0 and Fixed 1 by default. Refuse incomplete states instead of guessing settings. |
| [markesss](https://github.com/markesss/tapo-ir-hub/commit/12ef7c6) | plugp100 5.2.0 device factory import | Already covered by the upstream three-layout loader. A strict 5.2.0 dependency would break other supported installations. |
| [markojaadam PR 2](https://github.com/Loadst0ne/tapo-ir-hub/pull/2) and [develop](https://github.com/markojaadam/tapo-ir-hub/commit/dba03bd) | Native integer power, pressed function IDs, Medium, Auto, Dry, Fan Only, temperature recall, vane positions, Mitsubishi MAX, shared and direct transports, tests | Alternative swing labels are selectable. MAX requires one recognized fan table. The original IR profile is never rewritten. Keep CI on main. |
| [tomatosource](https://github.com/tomatosource/tapo-ir-hub/commit/7c15d79) | Dual boolean power fields, full state on power-up and correct button ID for mode changes from off | The selectable compatibility format avoids retransmission. Their final branch removed its temporary arbitrary child query. Version 2.3.0 also excludes it. |
| [ma11w00d PR 5](https://github.com/Loadst0ne/tapo-ir-hub/pull/5) | Fan Only 3, Dry 4 and matching HA actions with direct-mode observations | One shared mapping covers these values and the other AC contributions. |

Branch tips examined, with abbreviated Git object IDs

- WhiteEyeYan/main 290275b
- markesss/main 12ef7c6
- ma11w00d/main 39a6203 (unchanged upstream base), add-dry-fan-only-modes 4cab42b
- tomatosource/main 7c15d79
- markojaadam/main 7c78501, feat/h110-pressed-fid ca4762b, feat/mitsubishi-max-profile-remap 62a3b67, port/upstream-2.1.0-hardening 4f75f2d and develop dba03bd. The port and develop tips have identical file trees.

The local 2.2.1 work contributes shared-session recovery, cache-only background inventory, explicit waveform reads, readback checks, diagnostics and directional temperature IDs. Fresh parent reads now bracket shared mutations to discover new children before addressing them. Normal shared polling consumes the existing coordinator state.

<a id="flipper-irdb-identification"></a>

## FlipIR Auto-ID

**Source and scope.** The optional installer verifies [Flipper-IRDB revision 677dcea](https://github.com/Lucaslhm/Flipper-IRDB/tree/677dcea60a8bcfb4071062bbb6bf518768505628) against SHA-256 `d7969c603b505b1d46493647ce03abc54846115fb03597647ee6349a10467145`. The integration and its source archive contain no database. The [upstream notice](https://github.com/Lucaslhm/Flipper-IRDB/blob/677dcea60a8bcfb4071062bbb6bf518768505628/README.md) excludes submissions before 2319685 from its CC0 coverage. The archive and reference have their own provenance, independent of this project's license.

The indexer reads [Flipper IR signal files](https://developer.flipper.net/flipperzero/doxygen/infrared_file_format.html) directly from the archive. Each usable file is a separate candidate with a path, category, brand where available, and button labels. Converted code sets can cover many products. Library-format files mixing unrelated remotes, examples, invalid records and unsupported inputs are skipped. The pinned archive yielded 8,919 profiles from 9,001 IR files, with 294,531 button records. Of these, 244,601 have protocol identities and 49,930 use timing comparisons. Files and button aliases can overlap.

| Evidence | How the wizard uses it |
|---|---|
| Decoded signal | Compare protocol, address and command, including extended bits. Normalize complementary fields, recognized repeats and RC toggle bits. Supported families include NEC and NEC42 variants, Pioneer-compatible NEC frames, Samsung32, Sony SIRC, RC5/RC5X, RC6 mode 0, RCA and Kaseikyo. |
| Undecoded signal | Match raw traces of equal length with similar carrier frequencies. Check each timing and the mean relative error. One stored trace contributes at most one vote. A short, malformed or unsupported capture can be skipped. |
| Multiple buttons | Count distinct matching commands in each file. Every tied leader has equal standing. Prefer a suggested next key whose signal separates profiles even when other profiles call the key something different. Keep partial results visible when no single profile explains everything. |
| User review | A shared signal alone cannot establish a physical model. Show coverage and the number tied, with up to 40 profiles for inspection. No probability is inferred. Apply names only on request. No code is imported, sent or tested on an appliance. |

A normalized protocol identity tolerates timing jitter while retaining command bits. The raw fallback helps with unknown formats. Ranking by distinct signals avoids relying on button names, file popularity or the number of repeated presses. If evidence conflicts, additional buttons can change or widen the lead. Stateful AC commands, changing payloads, unrecognized repeat patterns, or missing models can prevent identification. The wizard does not estimate a brand from an address alone.

**Operational boundaries.** One server-wide, on-demand download is shared across concurrent requests. Installation runs in a temporary directory and replaces the index after a successful build. A failed or unavailable download leaves manual learning available. There is no scheduled network refresh. Changing the pin requires testing a fresh archive, digest and index. Matching uses an executor and a read-only SQLite connection. It compares up to 128 samples per request with drafts first and reports omitted signals. The same hub-scoped admin connection reads saved buttons only on request. The browser discards that sample when switching remotes. Matching never calls the emitter, saves a key or changes the HAIR library.

## HAIR interoperability

Reviewed [HAIR 1.8.1](https://github.com/DAB-LABS/HAIR/tree/v1.8.1) on Home Assistant 2026.12.4. Tapo runs independently of HAIR and leaves its registry and files alone.

| Tapo object | Home Assistant and HAIR behavior |
|---|---|
| Physical hub | One native infrared emitter and one receiver with an **IR capture** switch on the same device. HAIR excludes its own observer from ordinary emitter selection. |
| Stored remote | Keeps its child device and remote entity. Copy a [Wig v3](https://github.com/DAB-LABS/HAIR/blob/v1.8.1/docs/wig-format.md) into HAIR and choose its device type, bindings and emitter there. |
| Stored button | Keeps its button entity. A portable key becomes a named Pronto signal. Hidden, oversized and unsupported waveforms are reported. Tapo can still send stored keys by name. |
| AC profile | Existing climate handling stays intact. Individual buttons cannot establish a climate matrix. |
| Receive mode | HAIR can open a single 30-second window on a selected hub. The hub closes after one signal. The manual Listen button still works. |

**Learning from HAIR.** The [HAIR receiver contract](https://github.com/DAB-LABS/HAIR/blob/v1.8.1/docs/receivers.md) uses a boolean `capturing`, the registered `capture_switch` entity ID, `capture_mode` set to `single` and an open window's `window_ends_at`. The switch returns after the hub acknowledges `startIrReceiveMode`. The receiver publishes a valid frame to native subscribers before closing. A cancellation discards any pending frame. The switch starts off on every load. Listing or selecting receivers never polls for IR. The wizard and the native receiver share a per-hub lock and keep cancellation separate.

**Import.** The admin page reads only the selected remote on request. **Copy to HAIR** calls HAIR's own `hair/wigs/upload` handler. If that API changes, download the JSON and use HAIR's import UI. The operation adds a library item. Signal timings are quantized to Pronto cycles and a trailing space is normalized to HAIR's zero closing gap. Original waveforms remain unchanged.

**Plucker.** The [vendor contract](https://github.com/DAB-LABS/HAIR/blob/v1.8.1/docs/making-your-integration-pluckable.md) uses an explicitly selected emitter. The admin action `tapo_ir.send_learned_ir_command` accepts one Tapo remote target, a `command` label or protocol name and an `emitter_entity_id`. Only the chosen emitter receives the signal. The HAIR Tweezer captures within an open Plucker session and drops commands outside a session. Selecting physical hardware can operate appliances. HAIR 1.8.1 lacks the Tapo vendor definition. The [proposed registry entry](compat/hair/pluckable/tapo_ir.yaml) is a design example. Stock Plucker support is excluded from this release's interoperability claims. Capture, FlipIR, Wig import and native emission all work without that file.

**Transport.** The native emitter uses one hub-level `sendIrCmd` with `data.pwm` as integer microseconds per carrier period and `data.pulse` as comma-separated durations. Native timings include protocol repeats. The adapter rejects unmodulated signals, invalid polarity, unsupported carriers, over 4,096 durations or more than two seconds per request. It never creates a temporary key or falls back to a stored command. Physical firmware acceptance and appliance response require a bench test.

**Checks.** A disposable Home Assistant instance with HAIR discovered the native entities, imported a synthetic Wig into a temporary directory, and used the proposed vendor entry and real action dispatcher to pluck through the Tweezer without transmitting. Native receive and Pronto playback used a simulated H110.

With two simulated hubs, HAIR automatically found the capture switches in both platform load orders. The Sniffer opened and closed the selected switch. The command editor decoded a synthetic NEC frame, cancellation left an independently opened window alone, and the Fix flow rearmed after each of two distinct presses. The second hub received no calls. The command editor timed out after 30 seconds of silence. Physical reception through HAIR still needs a remote and an online hub after activation.

If a Fix listen is cancelled while HAIR is waiting for a rearm to return, HAIR 1.8.1 can miss its switch-off request. Tapo cannot infer a cancellation it never received. Turn off **IR capture** to stop immediately, or allow the single-signal window to expire. The cancellation test covers a completed rearm. This timing case remains open.

### FlipIR on the HAIR page

The Tapo integration registers its own Home Assistant frontend module. A visible administrator tab on `/hair` subscribes to `tapo_ir/flipir/subscribe`. Tapo inserts its own element in Home Assistant's measured `subRow` slot on the app bar, with an inline fallback for a missing or occupied slot. A bounded scroll area keeps the HAIR tab strip and controls accessible. The module relies on HAIR's current panel element and Home Assistant's open shadow roots. If that structure changes, the row may be unavailable. HAIR's files, forms, styles and device definitions remain untouched.

The server pairs a validated native Tapo frame with the [HAIR 1.8.1 signal monitor](https://github.com/DAB-LABS/HAIR/blob/v1.8.1/custom_components/hair/signal_monitor.py)'s `hair_signal_detected` event for the same available receiver within three seconds. It matches the original timings before Pronto quantization. Unpaired frames expire. The event must identify the receiver, remote and signal. User-fired events, Mirror rows, radio captures, other receivers and the Tapo wizard cannot populate a comparison. A change to the HAIR route or event format may prevent suggestions. Native learning works independently.

Each subscription groups observations by Tapo entry, receiver and HAIR catalog device ID. Stable signal IDs and equivalent waveforms prevent repeated presses from adding evidence. HAIR may group similar remotes together or split one remote into several groups. Use the reset arrow to clear the visit. Each tab keeps up to eight recent groups in server memory, up to 128 signals and 2 MB of pulse text per group. Older samples are dropped with a visible notice. No waveform is returned over the FlipIR subscription or written to the reference index. HAIR retains its own normal capture history.

The wizard and companion share one matcher and result view. A tie offers only unanimous button names until a profile is selected. A truncated tie cannot prove unanimity. The companion receives ordered signal IDs and fingerprints. **Compare saved HAIR buttons** and **Review names** explicitly fetch the current Sniffer group via `hair/unknown/device`. Comparison takes only eligible IR observations from that group and receiver. The reference index remains read-only during matching.

**Save names** calls HAIR's existing [catalog actions](https://github.com/DAB-LABS/HAIR/blob/v1.8.1/custom_components/hair/websocket_api.py) for the checked changes. The companion uses `hair/unknown/rename` for a blank or explicitly selected numbered title and `hair/unknown/signal/set-alias` for unnamed buttons. It rechecks the remote, receiver, signal IDs, fingerprints and remaining selections before each write. It reads the catalog again after each change. HAIR has no atomic batch operation. An interrupted batch can retain earlier changes. A concurrent edit during a write can still race. Reopen Sniffer to refresh its list. Promoted devices, open editor fields and hub storage stay separate.

### Paired release checks

In 2.3.1, a new capture during **Save names** pauses further writes. The Tapo companion reads the original group again to verify the last request and reports the count with its original hub and remote. Review the new capture before saving any remaining names. The Tapo wizard and control card use a separate readiness notification scoped to the requesting connection and learning session. Private captures stay out of Sniffer.

Qualify a shared feature only after both integrations perform the intended action and the receiving side confirms the outcome. The ordinary CI browser fixtures exercise layout and failure handling. Release checks also require the unmodified HAIR build and an isolated Home Assistant environment. Keep the generated test log outside the package.

1. In a development environment with Home Assistant 2026.12.4 or 2027.1.0b0 and HAIR 1.8.1 dependencies, run the backend test. It uses a temporary configuration, two fake H110s and synthetic IR frames. No server restart or installed-component changes are needed.

   ```sh
   python tests/hair_capture_smoke.py /path/to/HAIR/custom_components > backend.txt
   ```

2. From the same Tapo source revision, run the paired browser checks with Playwright Chromium and the [pinned reference](README.md#flipir-auto-id). The verifier checks the source digest and HAIR frontend digest before replaying the backend results.

   ```sh
   python tests/verify_interop.py --backend-log backend.txt --hair /path/to/HAIR/custom_components/hair/frontend --index /path/to/flipper-677dcea60a-v1.sqlite3 --shots dist/checks
   ```

3. Confirm the visible profile lists, suggestions, saved names and button aliases agree across the wizard and HAIR. The Chromium test uses the untouched HAIR bundle, a simulated Home Assistant shell and WebSocket responses, and a replay of the temporary Core's Sniffer records. It expands Sniffer and reads the saved aliases from HAIR's own UI. Four reference signals narrow 11 → 6 → 2 → 1. It checks controls at 320×568, 360×740, 844×390 and 1080×820. The backend test separately validates receiver selection, timeout, catalog writes, Wig import and playback into the selected simulated emitter.

4. Before claiming physical compatibility, repeat the relevant actions in both installed UIs on an online H110 with a known remote. Verify the same match and aliases after reopening, hardware response, isolation of other receivers and cancellation. A real transmission needs a safe target. Record any missing evidence as pending.

## Verification and remaining hardware work

- Offline tests simulate a shared H110 with a TV, a set-top box and a non-IR sensor. They verify isolation while paused, recovery, capture without saving, creation, fresh readback, parent linking and preservation of existing devices. There are no live hub credentials, addresses, identifiers or IR signals in the fixtures.
- The browser test runs against a simulated admin connection at phone portrait, phone landscape and desktop widths. It exercises cancellation, timeouts, multi-button drafts, existing devices, icon search, metadata retries, partial writes, HAIR handoff, navigation and no automatic save.
- An isolated process on Home Assistant 2026.12.4 accepted the component imports, brand fallbacks, configuration options, panel registration parameters and eight setup request schemas. A temporary device registry kept TP-Link separate and linked all three simulated remotes to the correct IR hub.
- An isolated Home Assistant instance built the pinned index and read 75 saved buttons across four remotes on a shared H110. Matching after disconnecting the hub produced a single partial leader, full and partial ties, and a missing profile. No writes or transmissions were needed. The full-index browser fixture narrowed 11 → 6 → 2 → 1 over four synthetic captures.
- The live production wizard and persistent hardware writes remain untested. On a test device, learn a harmless button, save once, verify the retained name and waveform status, then check the child and existing remotes after a rescan. The physical remote itself can operate appliances during capture.
- Validate AC behavior separately on compatible equipment. An H110 with only a TV and set-top box cannot prove AC behavior. [Issue 4](https://github.com/Loadst0ne/tapo-ir-hub/issues/4) concerns stored AC preset transmission. No fork establishes a hardware fix for that issue. A hub acknowledgement cannot confirm an appliance response.
- The paired tests used unmodified HAIR 1.8.1 with Home Assistant 2026.12.4 for RC7 and 2027.1.0b0 for 2.3.0 and 2.3.1. Version 2.3.1 also checks all 33 supported integer carrier periods through HAIR's Wig parser and Pronto decoder, private readiness, and interrupted name updates. Earlier supported Home Assistant versions and physical Mitsubishi MAX behavior remain unverified.

## Rollback

Keep a separate copy of the installed component before testing. Restore that directory and restart Core to revert integration code. Device data created on a physical hub survives an integration rollback. Remove a test remote only if it is clearly identified and removal is intended.
