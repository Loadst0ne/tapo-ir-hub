# Changelog

## 2.3.0rc7 • Unreleased

- Share FlipIR Auto-ID's profile comparison, confidence indicators and button suggestions between the Tapo wizard and HAIR.
- Compare saved Sniffer buttons on demand. Review proposed names, keep existing aliases and verify each selected change through HAIR's own catalog.
- Give FlipIR a dedicated row above HAIR's tabs, with labeled icons and a scrollable review area. Remove the floating card.
- Add paired checks for capture, naming, Wig import, simulated playback and both interfaces. [Hardware validation remains open](COMPATIBILITY.md#paired-release-checks).

## 2.3.0rc6 • Unreleased

- Show FlipIR Auto-ID on the HAIR page when HAIR captures a button through a Tapo hub. Reuse the local Flipper-IRDB index and offer the same opt-in setup from the card.
- Group captures by receiver and HAIR remote. Compare tied profiles, see suggested next buttons and copy names without changing HAIR's labels or saved commands.
- Keep comparisons in memory for the current admin visit. Clear them on demand or pause the companion while continuing to learn in HAIR.

## 2.3.0rc5 • Unreleased

- Let HAIR open the selected H110's learning mode from the command editor or Sniffer. Each hub advertises its own **IR capture** switch and the time remaining to receive a single signal.
- Stop on cancellation, a received signal or timeout. Keep the manual Listen button and existing receiver IDs. Leave the Tapo setup wizard's captures private.

## 2.3.0rc4 • Unreleased

- Name the wizard’s remote identification feature **FlipIR Auto-ID**. Existing Flipper-IRDB indexes continue to work without a new download.
- Add source credits and contributor links at the end of the README.

## 2.3.0rc3 • Unreleased

- Add opt-in local Flipper-IRDB matching to the hub wizard, with an offline index builder.
- Combine distinct learned buttons and optional saved signals. Show shared codes, partial coverage, profile sources and suggestions for the next button.
- Allow unnamed drafts while learning and offer individual or bulk names after review. Preserve manual names and saved buttons.

## 2.3.0rc2 • Unreleased

- Choose a new or existing remote first, then learn multiple buttons. Choose device and button icons from the loaded Home Assistant library.
- Verify all new keys before confirming a new device. Report partial additions and retry icon registration independently.
- Add native infrared emitters and manually armed receivers, HAIR Wig export and import, and an admin action for replay through a selected emitter. See [HAIR interoperability](COMPATIBILITY.md#hair-interoperability).

## 2.3.0rc1 • Unreleased

- Bundle transparent H110 icons and add an admin-only **Visit** page for learning a remote directly from a hub.
- Support first setup on an empty shared H110. Scope capture cancellation to one session, handle paused entries, and link learned remotes to the correct IR device in split Home Assistant registries.
- Use passive shared inventory updates and explicit fresh transaction reads. Retrieve stored pulses on demand with bounded pagination, caching and forced verification for edits.
- Add local command diagnostics, parent failure tracking and delayed recovery warnings.
- Combine AC mode, fan, vane, button identifier and transient Mitsubishi profile support. Review [power and swing settings](README.md#ac-climate-control) before upgrading.
- Preserve the plugp100 factory fallback for 5.1, 5.2 and 6.x layouts.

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
