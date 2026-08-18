"""Shared defaults for the Class Widgets <-> SecAgent loopback bridge."""

from pathlib import Path

API_VERSION = 1
SERVICE_NAME = "Class Widgets"
DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 18765
MAX_BODY_BYTES = 2 * 1024 * 1024
MAX_SCHEDULE_BACKUPS = 20
BRIDGE_DIRNAME = ".class-widgets"
BRIDGE_FILENAME = "secagent-bridge.json"
PLUGIN_ID = "com.sectl.secagent-bridge"


def bridge_file_path() -> Path:
    return Path.home() / BRIDGE_DIRNAME / BRIDGE_FILENAME
