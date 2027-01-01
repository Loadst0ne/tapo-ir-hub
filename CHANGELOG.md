# Changelog

## 2.3.1 - 2027-01-01

- **Add Connected Device** keeps unsent recordings and their icons after an interrupted save. **Check hub** reads back the uncertain button before offering a retry.
- **Tapo IR Control Panel** keeps a draft on its original hub through a refresh. If that hub disappears, reconnect it or explicitly choose a replacement.
- **FlipIR Auto-ID** compares all near-duplicate raw samples in a stable order. Reversing the same captures preserves the match.
- **FlipIR in HAIR** checks the original Sniffer group if another capture interrupts naming. It reports how many names were verified before you review the next capture.
- The setup wizard and control card wait for the H110 to acknowledge learning before prompting you to press a button.
- Auto, Dry and Fan Only keep their no-temperature value through power-off. A target entered while off is recalled in Cool or Heat.
- Wig export uses a supported Pronto carrier at the 17 µs boundary. Native playback rejects frequencies that round to an unsupported Tapo period.

## 2.3.0 - 2027-01-01

### Connected devices and FlipIR Auto-ID

- Open **Visit** on an H110 to create a remote, add buttons to an existing remote and choose icons from Home Assistant. The hub now has transparent artwork at both supported resolutions.
- Learn several buttons in one session. Tapo verifies the saved keys and reports partial saves. Icon registration can be retried without repeating a capture.
- Enable **FlipIR Auto-ID** to identify remotes locally using a pinned Flipper-IRDB index. Compare previously saved signals on demand, narrow matching profiles with each distinct button and review suggestions before applying names. Existing aliases and manual edits are preserved.

### Optional HAIR integration

- Select the hub's native receiver in HAIR to start a single capture window. Choose its emitter for playback or copy a Tapo remote into the HAIR Wigs library.
- Compare profiles in the same way in Tapo and HAIR. FlipIR occupies a separate row above HAIR's tabs. **Review names** lets you choose which Sniffer labels to save and verifies each change by reading the catalog again.
- HAIR needs no patches. Paired tests use simulated hubs with HAIR 1.8.1. Physical reception and playback remain unverified. If you cancel during a **Fix** rearm, check **IR capture** and turn it off if necessary. Each window closes after one signal or 30 seconds.

### Hub reliability and AC controls

- Support first setup on an empty shared H110. Link remote devices to the correct hub even when Home Assistant maintains separate TP-Link and Tapo IR device records.
- Use the shared TP-Link inventory for background updates, fetch waveforms on demand and verify edits with fresh reads. Improve recovery, paused-entry handling and diagnostics.
- Add AC modes, fan and vane settings, temperature recall and experimental Mitsubishi MAX support. **Native H110** is the new default power format. Choose **Compatibility** in the hub options for the 2.1.0 boolean power fields.
- Retain the plugp100 factory fallback for 5.1, 5.2 and 6.x layouts.

See the [setup guide](README.md#add-a-connected-device-from-the-hub), [AC options](README.md#ac-climate-control) and [compatibility notes](COMPATIBILITY.md#hair-interoperability).

## 2.1.0 - 2026-09-05

### Fixed

- Learned custom buttons are verified from a direct child readback rather than
  the parent coordinator cache.
- Saving succeeds when the H110 replaces a provisional name such as
  `custom_source` with its own canonical key name.
- Creation readback never resolves to a pre-existing key. Hubs that hide pulse
  data report metadata verification separately from waveform verification.
- Reject ambiguous command aliases and validate complete command lists before
  sending; honor inter-command delays.
- Bound learning and cleanup, reject concurrent captures/saves, and scope card
  stop requests to the selected hub. Idle receive status waits for a signal;
  cancelled direct requests discard the interrupted session.
- Preserve sibling button drafts, prevent duplicate save clicks, and reset
  edits when configured remote selection changes.
- Use fresh shared-parent reads after mutations, isolate per-hub discovery
  errors, and keep last-scan diagnostics current.
- Close validation sessions on every exit, run coordinator shutdown cleanup,
  and preserve registry entries belonging to other integrations.
- Validate new-remote codes before creation and refuse to guess ownership of
  concurrently created remotes; verify rollback removal.
- Handle paginated direct-mode inventories and runtime authentication failures.
- Preserve unknown AC state, honor combined mode/temperature commands, and
  serialize AC state updates.
- Validate preview inputs without crashing; show discovery errors with bounded
  retries and describe encoded visualizations honestly.
- Refresh optional remote-card labels/icons, respect hub filters, disable
  missing entities, retain remotes when hub diagnostics are hidden, and surface
  action errors.
- Redact identifier-indexed configuration maps in diagnostics and preserve
  migration metadata during reconfiguration.

### Compatibility

- Require Home Assistant 2026.8 or newer for the core runtime and registry
  interfaces used by this integration.

### Added

- Added a trash control beside Save and Learn: confirmed deletion of saved
  buttons, verified child readback, and local removal of unsaved drafts.
  Deletes are locked during learning/saving and preserve other buttons and drafts.
- Added a Home Assistant Visual Editor for the Tapo IR Control Panel card.
- Added YAML-backed options for title, default hub, default remote, learning
  timeout, waveform visibility, and default numeric-silence trimming.

## 2.0.3 - 2026-08-30

### Fixed

- Added an explicit migration bridge for button entities created by the retired
  `tplink_ir` sidecar.
- Sidecar entity IDs are captured by remote identity and key identity/label,
  then transferred to Tapo IR when the old platform is unloaded.
- If the sidecar is still loaded, the mapping is retained in the config entry
  and applied on the next reload after sidecar removal.
- Existing dashboard, script, and automation references therefore retain their
  entity IDs instead of receiving unexpected numeric suffixes.

## 2.0.2 - 2026-08-30

### Fixed

- Shared Tapo IR entries now resume immediately when their owning core TP-Link
  entry transitions back to loaded after a device power-cycle or network
  recovery.
- Recovery no longer waits for an independent Tapo IR setup-retry backoff after
  the parent hub is already healthy.

## 2.0.1 - 2026-08-30

### Fixed

- Shared-session entries now reject stale cached child data whenever the owning
  TP-Link coordinator is unavailable.
- Tapo IR entities now become unavailable with their parent hub instead of
  presenting old remote data as healthy.

### Added

- Added privacy-safe config-entry diagnostics with parent coordinator health,
  remote inventory, label-source counts, and no credentials or IR waveforms.
- Added a translated Repair issue for an unavailable shared TP-Link parent,
  automatically cleared when the hub recovers.
- Added safe removal support for hub and remote devices no longer reported by
  the integration.
- Declared explicit platform request parallelism.

## 2.0.0 - 2026-08-30

### Fixed

- Fixed issue #1 across `plugp100` 5.1, 5.2, and 6.0 package layouts without
  reintroducing the exact dependency pin conflict from the markesss fork.
- Added an explicit H110 KLAP v2 fallback for firmware where automatic protocol
  detection fails.
- Replaced malformed control-byte, truncated, all-caps, and opaque generated
  labels with normalized, deterministic entity names.
- Moved key unique IDs from editable labels to stable protocol identity while
  preserving existing registry entity IDs during migration.

### Added

- Added credential-free shared-session mode based on the proven active
  `tplink_ir` sidecar architecture.
- Added verified remote and key create, edit, learn, rename, and delete
  transactions.
- Added standard `remote` entities for every virtual profile.
- Integrated the WhiteEyeYan AC climate feature with only confirmed HVAC modes
  and explicit error handling.
- Added the auto-loaded `custom:tapo-ir-control-card` utility editor with
  dropdown discovery, exact code text, visualization, learning, manual stop,
  conservative silence trimming, and atomic new-remote creation.
- Added focused tests for observed label corruption and IR code validation.

### Safety

- The utility card contains no IR transmit action.
- Learning never auto-saves a capture.
- Full waveform data is excluded from entity states and exposed only through
  admin-only WebSocket requests.
- Factory keys whose hubs expose only a protocol reference are represented
  honestly and remain usable; the editor does not invent a missing waveform.
- No IR command was transmitted while preparing this change.
- Write and transmit requests are never retried automatically, preventing one
  failed response from duplicating a physical action.
- AC status commands refuse incomplete source state instead of inventing values
  for unknown fields.
