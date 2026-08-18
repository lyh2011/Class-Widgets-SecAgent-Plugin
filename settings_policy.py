"""Allowlist for Class Widgets global settings that SecAgent may read or write."""

from __future__ import annotations

from typing import Any, Iterable

ALLOWED_PREFIXES = (
    "locale.",
    "schedule.",
    "preferences.",
    "interactions.",
    "notifications.enabled",
    "notifications.volume",
    "notifications.default_duration",
    "app.auto_startup",
    "network.auto_check_updates",
    "network.mirror_enabled",
    "network.current_mirror",
)

BLOCKED_PREFIXES = (
    "plugins.",
    "app.version",
    "app.channel",
    "app.debug_mode",
    "app.no_logs",
    "network.releases_url",
    "network.plaza_url",
    "network.mirrors",
)

SETTING_KEY_HINTS = [
    "locale.language",
    "schedule.current_schedule",
    "schedule.preparation_time",
    "schedule.time_offset",
    "schedule.default_duration.class_",
    "schedule.default_duration.break_",
    "schedule.default_duration.activity",
    "schedule.reschedule_day",
    "preferences.current_theme",
    "preferences.scale_factor",
    "preferences.opacity",
    "preferences.widget_corner_radius",
    "preferences.widgets_anchor",
    "preferences.widgets_offset_x",
    "preferences.widgets_offset_y",
    "preferences.widgets_layer",
    "preferences.mini_mode",
    "preferences.lighting_effect",
    "preferences.font",
    "preferences.font_weight",
    "preferences.current_preset",
    "interactions.hover_fade",
    "interactions.hide.state",
    "interactions.hide.in_class",
    "interactions.hide.clicked",
    "interactions.hide.maximized",
    "interactions.hide.fullscreen",
    "interactions.hide.mini_mode",
    "notifications.enabled",
    "notifications.volume",
    "notifications.default_duration",
    "app.auto_startup",
    "network.auto_check_updates",
    "network.mirror_enabled",
    "network.current_mirror",
]


def is_setting_key_allowed(key: str) -> bool:
    if not key or ".." in key:
        return False
    for blocked in BLOCKED_PREFIXES:
        if key == blocked.rstrip(".") or key.startswith(blocked):
            return False
    return any(key == prefix.rstrip(".") or key.startswith(prefix) for prefix in ALLOWED_PREFIXES)


def get_by_path(data: Any, key: str) -> Any:
    current = data
    for part in key.split("."):
        if isinstance(current, dict) and part in current:
            current = current[part]
        else:
            raise KeyError(f"找不到配置项：{key}")
    return current


def pick_allowed_settings(data: dict[str, Any], keys: Iterable[str] | None = None) -> dict[str, Any]:
    selected = list(keys) if keys else SETTING_KEY_HINTS
    result: dict[str, Any] = {}
    for key in selected:
        if not is_setting_key_allowed(key):
            continue
        try:
            result[key] = get_by_path(data, key)
        except KeyError:
            continue
    return result
