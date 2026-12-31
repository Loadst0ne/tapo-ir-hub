"""Constants for the Tapo IR Hub integration."""
from __future__ import annotations

from typing import Final

from homeassistant.const import Platform

DOMAIN: Final = "tapo_ir"
INTEGRATION_VERSION: Final = "2.3.0rc6"
SIGNAL_NATIVE_FRAME: Final = f"{DOMAIN}_native_frame"
SIGNAL_INDEX_READY: Final = f"{DOMAIN}_index_ready"

PLATFORMS: list[Platform] = [
    Platform.BUTTON,
    Platform.CLIMATE,
    Platform.INFRARED,
    Platform.REMOTE,
    Platform.SENSOR,
    Platform.SWITCH,
]

# Config entry data keys.
CONF_HOST: Final = "host"
CONF_USERNAME: Final = "username"
CONF_PASSWORD: Final = "password"
CONF_CONNECTION_MODE: Final = "connection_mode"
CONF_TPLINK_ENTRY_ID: Final = "tplink_entry_id"
CONF_LEGACY_ENTITY_IDS: Final = "legacy_entity_ids"

CONNECTION_MODE_DIRECT: Final = "direct"
CONNECTION_MODE_SHARED: Final = "shared"
DIRECT_CONNECTION_OPTION: Final = "__direct__"

# Options keys.
CONF_AC_POWER: Final = "ac_power_format"
CONF_AC_SWING: Final = "ac_swing_mapping"
CONF_SCAN_INTERVAL: Final = "scan_interval"
CONF_NAME_OVERRIDES: Final = "name_overrides"

# Default re-query interval (seconds) for the background async task.
DEFAULT_SCAN_INTERVAL: Final = 300
MIN_SCAN_INTERVAL: Final = 30

# A shared core TP-Link coordinator can miss an occasional poll without the IR
# inventory or stored commands actually disappearing.  Keep cached entities
# available during short transport interruptions and create a Repair only for a
# sustained parent outage.
SHARED_PARENT_MIN_FAILURES: Final = 3
SHARED_PARENT_REPAIR_DELAY_SECONDS: Final = 600

# Manufacturer/model strings shown in the device registry.
MANUFACTURER: Final = "TP-Link"
HUB_MODEL: Final = "Tapo IR Hub (H1xx)"
REMOTE_MODEL: Final = "IR Remote profile"
IR_CATEGORY: Final = "ir.remote"

# Frontend and websocket API.
FRONTEND_URL: Final = "/tapo_ir_frontend"
CONTROL_CARD_FILENAME: Final = "tapo-ir-control-card.js"
WS_LIST: Final = "tapo_ir/remotes/list"
WS_SAVE_KEY: Final = "tapo_ir/key/save"
WS_CREATE_REMOTE: Final = "tapo_ir/remote/create"
WS_RENAME_REMOTE: Final = "tapo_ir/remote/rename"
WS_DELETE_KEY: Final = "tapo_ir/key/delete"
WS_DELETE_REMOTE: Final = "tapo_ir/remote/delete"
WS_LEARN: Final = "tapo_ir/learn"
WS_STOP_LEARN: Final = "tapo_ir/learn/stop"

REPAIR_SHARED_PARENT_UNAVAILABLE: Final = "shared_parent_unavailable"
