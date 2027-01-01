# Tapo IR Hub for Home Assistant

[![hacs][hacs-badge]][hacs-url]
[![release][release-badge]][release-url]
[![license][license-badge]](LICENSE)

Local control and management for the IR remotes stored on Tapo H1xx hubs such
as the H110. The integration creates native Home Assistant devices and entities
for each remote, with dashboard tools for everyday control and IR code
management.

**Upgrading from 2.1.0?** Review the [AC power options](#ac-climate-control) before using your climate controls. Version 2.3.0 defaults to **Native H110**. Choose **Compatibility** to retain the 2.1.0 power format.

## Features

- Local communication with the hub; no bridge, MQTT broker, or cloud service
  required
- Credential-free connection through Home Assistant's TP-Link integration
- Direct connection option for installations where a shared TP-Link hub is not
  available
- A Home Assistant device for every stored IR remote
- Readable, normalized button names and stable entity identities
- Standard `remote` entities with `remote.send_command` support
- Climate entities for compatible AC profiles
- Automatic discovery of remotes and buttons
- [Add Connected Device](#add-a-connected-device-from-the-hub) learns multiple buttons from the hub page
- [FlipIR Auto-ID](#flipir-auto-id) identifies a remote from learned or saved buttons
- [Optional HAIR support](#use-a-hub-with-hair) for capture, remote sharing and FlipIR suggestions in Sniffer
- Verified creation, editing, learning, renaming, and deletion
- Two dashboard cards:
  - **Tapo IR Control Panel** for managing remotes and IR codes
  - **Tapo IR Card** for button-based remote control

## Requirements

- Home Assistant 2026.8 or newer (the shared adapter uses current core
  TP-Link runtime and entity-registry APIs)
- A Tapo H1xx IR hub reachable on the local network
- For the recommended connection: a compatible hub configured in Home
  Assistant's TP-Link integration
- For a direct connection: the hub IP address and Tapo account credentials

The integration supports the `plugp100` factory layouts used by versions 5.1,
5.2, and 6.x.

## Installation

1. Add this repository to HACS as an **Integration**:

   [![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.][my-hacs-badge]][my-hacs-url]

2. Download **Tapo IR Hub** and restart Home Assistant.
3. Add the integration:

   [![Open your Home Assistant instance and start setting up a new integration.][my-config-badge]][my-config-url]

4. Select a connection method:
   - **Shared TP-Link hub (recommended):** choose a compatible hub already
     loaded by Home Assistant. Tapo IR Hub stores no credentials and uses the
     hub's established local session.
   - **Direct connection:** enter the hub IP address and the case-sensitive
     Tapo account username and password.

Repeat the setup flow for each IR hub.

## Add a connected device from the hub

1. As an administrator, open **Settings → Devices & services → Tapo IR Hub** and choose the physical hub. If two devices have the same name, use the one with **Rescan devices**.
2. Select **Visit** to open **Add Connected Device**. The page uses this hub only.
3. Choose **New device** and enter a name (optional with FlipIR Auto-ID), or **Existing device** and select a remote on this hub. Choose a device icon if you like.
4. Continue to **Buttons**. Name the button and optionally choose its own icon. Select **Learn IR code**. Wait for **Press the remote button now** before pressing the physical button once. Listening stops after one capture or 30 seconds. **Stop learning** cancels it.
5. Use **Add another button** to repeat. You can edit earlier drafts or discard an extra draft. Keep the tab open until you save.
6. Choose **Save device** or **Save buttons**. The wizard checks the hub's response and tells you if the firmware withheld the pulse data. **Retry icons** only retries Home Assistant metadata.

On an existing device, buttons save one at a time. If saving stops, keep the tab open and choose **Check hub**. The wizard checks the interrupted button against the hub and retains unsent drafts and their icons. A matching name and waveform confirm a lost reply. If a name conflicts or the hub hides the waveform, review the draft before you save. Closing the tab discards unsaved drafts.

Both icon fields open a scrollable grid. Search by name, keyword or prefix. The picker uses this server's Material Design index and loaded custom packs providing `getIconList()`. Open your dashboard first if it loads a custom pack only on demand. Choose **Use automatic icon** to remove an override.

Home Assistant stores the device icon on the primary `remote` entity and each button icon on its `button` entity. The device record has no separate icon field. Use **Existing device → Existing buttons** to change icons and **Save icons** without learning or transmitting.

<a id="identify-an-unknown-remote"></a>

### FlipIR Auto-ID

Learn a few different buttons and FlipIR Auto-ID will suggest matching remotes. It can also suggest which button to try next when several remotes share the same codes. The Tapo wizard and [FlipIR in HAIR](#flipir-auto-id-in-hair) share one local index.

1. On the hub's **Visit** page, choose **Enable FlipIR Auto-ID**. This downloads a pinned Flipper-IRDB archive from GitHub once for the whole server (about 22 MB). Allow about 100 MB of free space while indexing. The finished index uses about 36 MB.
2. For a **New device**, you can leave the device and button names blank. Learn one button, then use **Add another button** to learn a different one. Repeated signals count once. A suggested next button can help distinguish the remaining profiles. The physical remote can still operate nearby appliances.
3. Review the number of distinct signals matched. If several profiles tie, open the **Matching profiles** list to inspect a candidate. **Compare learned buttons** shows how its names line up with your drafts. A partial match can be a related model, an incomplete reference or a mix of remotes. Even a full match can describe several devices using the same codes.
4. Choose **Use** beside the remote or button name, or name multiple unnamed buttons together. The bulk action skips custom names and duplicates. Review drafts and select **Save device** when ready. Only captured buttons are saved. You can type names and save manually even when nothing matches.

For an **Existing device**, choose **Compare saved buttons** to read that remote once from this hub. You can include new drafts in the same comparison. **Exclude saved buttons** clears that sample. Names on the existing device and its saved buttons are preserved. An unavailable hub or hidden waveform can prevent comparison.

**Privacy and storage.** Matching takes place on the Home Assistant server. The reference contains public profiles only. Signals stay between the hub, Home Assistant and the administrator's tab. The installer requests a fixed archive without sending captures, names or IDs. The **View on Flipper-IRDB** link opens GitHub only when selected. The power icon pauses suggestions for this visit. To remove the shared index, remove only the file named below and reopen the wizard. Manual learning and HAIR work independently.

**Offline setup.** On a computer with Python 3.11 or newer, use the included builder with the [pinned ZIP](https://codeload.github.com/Lucaslhm/Flipper-IRDB/zip/677dcea60a8bcfb4071062bbb6bf518768505628). Run from the project root with the downloaded filename and an output directory.

```sh
python tools/build_reference.py Flipper-IRDB-677dcea60a8bcfb4071062bbb6bf518768505628.zip ./output
```

Copy only `flipper-677dcea60a-v1.sqlite3` from the output into `<HA config>/tapo_ir/` and reopen the wizard. Both methods verify the same SHA-256 before building. See the [matching details and limitations](COMPATIBILITY.md#flipir-auto-id) and [source credits](#credits-and-contributions).

### Use a hub with HAIR

Both shared and direct connections expose native infrared entities. HAIR is optional. See [HAIR interoperability](COMPATIBILITY.md#hair-interoperability) for tested versions and limitations.

- To send from HAIR, choose the physical hub's **IR emitter**. Hardware playback is experimental. A real emitter can operate appliances immediately.
- To copy a remote, choose **Existing device → Share with HAIR** or use the same option after saving a device. Review the buttons and skipped signals. **Copy to HAIR** saves a separate Wig in HAIR's Wigs library. Create a device there using that Wig and select the correct hub as its emitter. **Download Wig** also works without HAIR installed. Protect that file like a copy of the remote.
- Each import is a snapshot. It carries names and portable signals. Tapo entity IDs, icons, automations and AC state stay on the Tapo side. Importing twice can create two copies.
- To learn in HAIR 1.8.1, select the hub's **IR receiver** in the command editor and choose **Listen**. In the Sniffer, tap that receiver's name to start or stop capture. Point the remote at the hub and press one button. The hub stops after one signal or 30 seconds. Choose **Listen** again for another button.
- Opening HAIR, selecting a hub or listening on all receivers leaves the hubs idle. Cancel closes a window once HAIR has acknowledged opening it. If you cancel during a Fix rearm, check the hub's **IR capture** switch. You can turn it off directly. Each window ends after one signal or 30 seconds. A separate manual capture stays independent.
- Keep the hub's **IR capture** switch enabled for automatic learning. Existing receiver IDs may still end in `_manual`. You can still press **Listen for one IR signal (30 s)** on the hub page without HAIR. Native signals may trigger subscribed automations. The Tapo setup wizard keeps its own learning sessions private.

#### FlipIR Auto-ID in HAIR

Open HAIR as an administrator. In **Sniffer**, tap the Tapo receiver. In the command editor, select that receiver and choose **Listen**. Press one button on the physical remote. Once HAIR accepts a signal, Tapo adds a **FlipIR Auto-ID** row above the tabs. Its arrow expands or collapses the results. HAIR stays unmodified.

1. If prompted, choose **Enable FlipIR Auto-ID**. Keep HAIR open while the shared Flipper-IRDB index installs. FlipIR checks the first button automatically.
2. Listen again for a different button on the same remote. The wizard and HAIR show the same matches, next-button hint and suggested names for the same evidence. Repeats count once. When profiles tie, FlipIR only offers names they all agree on until you choose a profile.
3. The **database icon** compares previously saved Sniffer buttons from this remote and receiver. Tap again to return to the live samples. A new capture starts with the live samples.
4. Choose **Review names**, check the changes you want, then choose **Save names**. A numbered title like **Remote 1** needs a separate check. Custom titles and existing aliases are preserved. FlipIR reads the saved names back from HAIR and shows how many it verified. If the old names remain on screen, switch tabs and reopen Sniffer.
5. The **copy icons** also let you use a suggestion in an editor. On local HTTP, select and copy the highlighted text. Saving in Sniffer only names its catalog entries. It leaves other HAIR commands, automations and the physical hub's stored remotes alone.

FlipIR follows HAIR's remote groups separately for each Tapo receiver. Use the **reset arrow** to clear the tab's comparisons when switching between remotes that share codes. **Pause** hides the row until you leave HAIR and return. Both actions preserve HAIR's saved captures. The Tapo wizard has a separate, private learning session.

The comparison belongs to the visible admin tab. It can reflect captures heard by HAIR while the tab is open, including a listen started elsewhere. Leaving the page, hiding the tab or disconnecting ends the comparison. Inactive groups expire after ten minutes. [Compatibility and privacy details](COMPATIBILITY.md#flipir-on-the-hair-page)

### Temporarily unplugging a hub

Disable that hub's Tapo IR entry in **Devices & services**. In shared mode the separate TP-Link entry owns the network connection. Disable that specific parent entry too if you want to pause its retries. This also suspends any sensors paired to that parent. Pause any dedicated polling automations separately. Leave other entries alone. When the hub returns, enable the TP-Link entry first, then Tapo IR and any paused automations. Existing remotes and entity IDs stay registered.

## Home Assistant devices and entities

Each physical hub provides:

- **Rescan devices** button
- **Discovered devices** diagnostic sensor
- **Last scan** diagnostic sensor

Each stored IR remote appears as a child device with:

- one `button` entity per saved key;
- one `remote` entity for use with `remote.send_command`;
- one climate entity when the remote profile reports model `AC`.

Button labels are cleaned and formatted automatically. Control bytes and
truncated vendor metadata are removed, known protocol names are expanded, and
acronyms such as TV, USB, and OK remain intact. When a hub supplies only an
opaque generated identifier, Home Assistant shows a deterministic
**Unlabeled Button N** name instead of presenting the token as a meaningful
label. User-assigned entity names remain under Home Assistant's normal entity
registry control.

## Tapo IR Control Panel

The management card is bundled with the integration and loaded automatically.
Add it from the dashboard card picker or use:

```yaml
type: custom:tapo-ir-control-card
title: Tapo IR Control Panel
default_hub: ""
default_remote: ""
learn_timeout: 30
show_waveform: true
trim_silence: false
```

The card is designed for utility rather than remote control. It cannot transmit
an IR command.

The card supports both Home Assistant's Visual Editor and direct YAML editing.
The optional `default_hub` accepts a hub entry ID, hub ID, or hub name;
`default_remote` accepts a remote device ID or name. The learning timeout is
limited to 5-120 seconds.

When creating a remote in the control panel, refreshing the list keeps the original target. If that hub disappears, learning and saving are disabled until it returns or you choose another hub.

### Manage an existing remote

1. Select a remote.
2. Select a saved button or **+ New Button**.
3. Review, learn, or enter its IR code.
4. Use the row controls:
   - **Save** writes the code and verifies it against the hub.
   - **Plus** creates another button row.
   - **Refresh** redraws the visualization from the current text.
   - **Brain** starts IR learning.
   - **Stop** ends an active learning session.
   - **Trash** deletes a saved button from the hub after confirmation, or
     discards an unsaved draft without contacting the hub.

Deletion verifies that the saved button is gone before reporting success.
It does not delete the remote, even when removing its last button. Other buttons
and unsaved drafts are preserved. Existing Home Assistant references to a deleted
button become unavailable; update affected dashboards and automations and remove
the obsolete entity from the entity registry if no longer needed. Deletion cannot
be undone, so copy any available code before proceeding.

Editable waveforms use this representation:

```json
{"pwm":26,"pulse":"..."}
```

Numeric pulse values are plotted in sequence, not to a timing scale. Opaque
encodings receive a character-level comparison plot, not a decoded waveform.
Previewing does not prove that a code will control an appliance.

Some factory-provided keys are exposed by the hub only as a protocol name and
PWM value. These keys remain fully usable for control. The card displays the
available protocol reference and requires a learned or pasted waveform before
the saved code can be replaced.

### Create a remote

Choose **+ New Remote**, select the target hub, and enter the remote name plus
its first button. The remote is saved only after the first button has been
written and verified. If that transaction fails, the partially created remote
is removed when it can be identified safely and cleanup succeeds. If the hub
disconnects during creation or cleanup, inspect its remote list before retrying.
An unidentified remote is never adopted or deleted based on timing alone.

### Learn an IR code

Select the brain button and wait for **Press the physical remote now**.
The default timeout is 30 seconds. A capture fills the editor and updates the
visualization. Choose **Save** to store the signal. Capture, timeout, error or
manual cancellation ends receive mode. **Stop** applies to the selected session
on this hub. The editor stays locked until cleanup finishes and reports a failed stop.

The optional trim control removes explicit leading and trailing zero tokens
from numeric pulse sequences. It does not modify opaque encodings.

Management commands use Home Assistant's authenticated WebSocket API and
require an administrator account. Full waveform data is requested only while
using the editor and is not placed in normal entity states.

Some hubs hide pulse data even after accepting a learned button. In that case
the editor confirms the saved identity and label, but explicitly reports that
the waveform itself could not be compared. The last submitted code remains
visible for that editing session; it is not represented as hub-read waveform data.

## Tapo IR Card

The button-oriented card in `lovelace/tapo-ir-card.js` provides a conventional
remote-control dashboard with grid and handset layouts, automatic device
discovery, filters, collapsible panels, and diagnostic controls.

Installation and configuration are documented in
[lovelace/README.md](lovelace/README.md).

## AC climate control

AC profiles expose:

- Off, Cool, Heat, Auto, Fan Only and Dry
- Target temperature with in-session recall when leaving modes that use the -1 sentinel
- Auto, Low, Medium and High fan speeds
- Original Auto and Fixed swing controls or the alternative vane mapping

Each hub's options let you choose **Native H110** (integer power) or **Compatibility** (boolean power and on, as used in 2.1.0). Native is the default in 2.3.0. Select Compatibility if the AC needs both fields to turn on. Changing mode from off uses the power button identifier. The integration sends one command and never tries a second format automatically.

**Original** swing keeps Auto at 0 and Fixed at 1. **Vane** maps Swing to 0 and Auto to 1. Positions 2–6 depend on the appliance, and position 6 is experimental. MAX is experimental and appears only for AC profiles with the matching Mitsubishi fan table. It sends a transient profile and leaves the stored profile untouched. Choosing a regular speed clears MAX. Start with a supervised test because the hub cannot confirm physical response.

IR is one-way communication, so the climate entity represents the last known
profile state rather than measured feedback from the appliance. Ambient
temperature is not inferred from the target temperature. Commands are sent only
when the hub has supplied a complete AC state.

Confirm that the profile's fan and swing behavior matches the appliance before
using those controls in unattended automations.

## Connection modes

### Shared TP-Link session

Shared mode uses the loaded TP-Link coordinator and its child protocol wrappers.
It opens no additional hub connection and stores no Tapo credentials. This is
the recommended option when the hub is already available through Home
Assistant's TP-Link integration.

### Direct connection

Direct mode owns one serialized local `plugp100` connection. Read operations
may reconnect after a stale session; write and transmit operations are never
retried automatically.

## Reliability and safety

- Hub mutations are serialized per configured hub.
- Shared hubs consume the TP-Link coordinator cache for normal updates. The last scan sensor flags stale data. Learning and device creation require a healthy hub. A sustained outage triggers a Repair after at least three failed refreshes spanning ten minutes.
- Writes are refreshed and compared with their read-back result.
- Remote creation attempts verified cleanup of incomplete work.
- Nested protocol failures are surfaced instead of reported as success.
- AC commands do not fill unknown state with assumed values.
- Entity states contain command identity and friendly metadata, not raw pulse
  strings.
- The management card has no IR transmission API.
- Local command counters and events record hub acknowledgement. No telemetry leaves Home Assistant.

Config-entry diagnostics contain parent health and remote inventory while
redacting credentials, network addresses, device identifiers, and IR
waveforms. An unavailable shared parent also creates a Home Assistant Repair
issue that clears automatically after recovery.

### Options and removal

Use the integration's options to set the refresh interval (30-3600 seconds,
300 by default) and optional JSON name overrides mapping remote IDs to names.
The hub's Rescan button requests an earlier refresh.

To remove the integration, delete its entry under **Settings > Devices &
services**, then uninstall it in HACS and restart Home Assistant. This removes
Home Assistant entities, not remotes or codes stored on the hub. Remove any
manually installed dashboard resources/cards separately. Shared TP-Link entries
and entities are owned by the core integration and are not deleted.

## Troubleshooting

### Direct authentication fails

- Preserve the exact capitalization of the Tapo account username.
- Confirm that the hub IP is reachable from Home Assistant.
- If TP-Link Simple Setup copied stale credentials to the hub, factory-reset
  the hub and onboard it directly on an isolated 2.4 GHz network.
- Prefer the shared TP-Link connection when it is available.

### A button has no editable waveform

Factory remote profiles may expose a key by protocol reference without
returning its pulse data. The button can still be used normally. Use the brain
button to learn a replacement waveform before saving changes to that key.

### A new remote or button does not appear

Press **Rescan devices** on the hub or wait for the configured refresh interval.

## Development

Run the focused checks:

```text
python -m unittest discover -s tests -v
python -m compileall -q custom_components/tapo_ir
node --check custom_components/tapo_ir/frontend/tapo-ir-control-card.js
node --check custom_components/tapo_ir/frontend/tapo-ir-setup.js
node --check lovelace/tapo-ir-card.js
node tests/test_card.mjs
```

These dependency-free regression tests simulate hub and Home Assistant
boundaries. They do not certify all firmware versions or replace testing on a
running Home Assistant instance. The quality-scale checklist tracks remaining
work; no official integration tier is claimed.

With Python Playwright and Chromium installed, run `python tests/setup_panel_browser.py` and `python tests/identification_browser.py` for offline checks of the wizard and FlipIR Auto-ID. See [the compatibility review](COMPATIBILITY.md) for the fork comparison, test scope and hardware checks.

Release history and upgrade-specific details are available in
[CHANGELOG.md](CHANGELOG.md) and the
[GitHub releases](https://github.com/Loadst0ne/tapo-ir-hub/releases).

## License

[MIT](LICENSE) (c) Loadst0ne

[hacs-badge]: https://img.shields.io/badge/HACS-Custom-41BDF5.svg?style=for-the-badge
[hacs-url]: https://hacs.xyz/
[release-badge]: https://img.shields.io/github/v/release/Loadst0ne/tapo-ir-hub?style=for-the-badge
[release-url]: https://github.com/Loadst0ne/tapo-ir-hub/releases
[license-badge]: https://img.shields.io/github/license/Loadst0ne/tapo-ir-hub
[my-hacs-badge]: https://my.home-assistant.io/badges/hacs_repository.svg
[my-hacs-url]: https://my.home-assistant.io/redirect/hacs_repository/?owner=Loadst0ne&repository=tapo-ir-hub&category=integration
[my-config-badge]: https://my.home-assistant.io/badges/config_flow_start.svg
[my-config-url]: https://my.home-assistant.io/redirect/config_flow_start/?domain=tapo_ir

## Credits and contributions

**FlipIR Auto-ID** uses remote profiles from [Flipper-IRDB](https://github.com/Lucaslhm/Flipper-IRDB/tree/677dcea60a8bcfb4071062bbb6bf518768505628). Thank you to [Lucaslhm and the maintainers](https://github.com/Lucaslhm/Flipper-IRDB/blob/677dcea60a8bcfb4071062bbb6bf518768505628/README.md#maintainers) and [everyone who contributed recordings](https://github.com/Lucaslhm/Flipper-IRDB/graphs/contributors). The importer follows [Flipper Devices’ IR file format specification](https://developer.flipper.net/flipperzero/doxygen/infrared_file_format.html).

The database downloads separately. Its [CC0 notice](https://github.com/Lucaslhm/Flipper-IRDB/blob/677dcea60a8bcfb4071062bbb6bf518768505628/README.md) excludes commits before [2319685](https://github.com/Lucaslhm/Flipper-IRDB/commit/2319685f2cbf0cd3f809609622cade14d24fb819). This repository’s MIT license applies to the integration and does not relicense those recordings.

**Community contributions** helped shape this release. See the [fork review](COMPATIBILITY.md#contributions-and-decisions) for implementation details.

- [WhiteEyeYan](https://github.com/WhiteEyeYan/tapo-ir-hub/commit/290275b) contributed AC profile detection and state handling.
- [markojaadam](https://github.com/Loadst0ne/tapo-ir-hub/pull/2) contributed AC command handling, temperature recall, vane controls, Mitsubishi MAX support and tests.
- [tomatosource](https://github.com/tomatosource/tapo-ir-hub/commit/7c15d79) improved power-on behavior and mode changes from off.
- [ma11w00d](https://github.com/Loadst0ne/tapo-ir-hub/pull/5) documented and implemented Dry and Fan Only modes.
- [markesss](https://github.com/markesss/tapo-ir-hub/commit/12ef7c6) identified the updated device factory import for plugp100 5.2.

**Related projects**

- [Home Assistant](https://github.com/home-assistant/core) provides the native infrared interfaces and shared TP-Link connection. [plugp100](https://github.com/petretiandrea/plugp100) provides direct device access.
- [HAIR](https://github.com/DAB-LABS/HAIR/tree/v1.8.1) by David Bailey and contributors defines the Wig format and Plucker workflow. See [HAIR’s MIT license](https://github.com/DAB-LABS/HAIR/blob/v1.8.1/LICENSE).
- The icon picker uses [Material Design Icons by Pictogrammers](https://pictogrammers.com/library/mdi/) and any compatible icon packs loaded on your server. See the [Pictogrammers license](https://pictogrammers.com/docs/general/license/) and the terms of any additional packs you install.
