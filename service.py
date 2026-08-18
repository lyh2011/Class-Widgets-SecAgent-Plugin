"""Execute Class Widgets tools on the Qt main thread."""

from __future__ import annotations

import json
import uuid
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any, Callable

from catalog import TOOLS, tool_by_name
from constants import MAX_SCHEDULE_BACKUPS, PLUGIN_ID
from settings_policy import is_setting_key_allowed, pick_allowed_settings

ENTRY_TYPES = {"class", "break", "activity", "free"}


class ToolError(Exception):
    def __init__(self, message: str, status: int = 400) -> None:
        super().__init__(message)
        self.status = status


def generate_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex}"


def to_jsonable(value: Any) -> Any:
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, Enum):
        return value.value
    if hasattr(value, "model_dump"):
        try:
            return value.model_dump(mode="json")
        except TypeError:
            return to_jsonable(value.model_dump())
    if isinstance(value, dict):
        return {str(key): to_jsonable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [to_jsonable(item) for item in value]
    if hasattr(value, "__dict__"):
        return to_jsonable(vars(value))
    return str(value)


def require_str(args: dict[str, Any], key: str) -> str:
    value = args.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ToolError(f"参数 {key} 必须是非空字符串")
    return value.strip()


def optional_str(args: dict[str, Any], key: str) -> str | None:
    if key not in args or args[key] is None:
        return None
    if not isinstance(args[key], str):
        raise ToolError(f"参数 {key} 必须是字符串")
    return args[key]


def optional_bool(args: dict[str, Any], key: str, default: bool = True) -> bool:
    if key not in args or args[key] is None:
        return default
    if not isinstance(args[key], bool):
        raise ToolError(f"参数 {key} 必须是布尔值")
    return args[key]


def optional_int(args: dict[str, Any], key: str, *, minimum: int | None = None, maximum: int | None = None) -> int | None:
    if key not in args or args[key] is None:
        return None
    if isinstance(args[key], bool) or not isinstance(args[key], int):
        raise ToolError(f"参数 {key} 必须是整数")
    value = args[key]
    if minimum is not None and value < minimum:
        raise ToolError(f"参数 {key} 不能小于 {minimum}")
    if maximum is not None and value > maximum:
        raise ToolError(f"参数 {key} 不能大于 {maximum}")
    return value


class BridgeService:
    def __init__(self, api: Any, plugin_path: Path) -> None:
        self.api = api
        self.plugin_path = plugin_path
        self._notifier = None

    def dispatch(self, name: str, args: dict[str, Any] | None) -> Any:
        if name not in tool_by_name():
            raise ToolError(f"未知工具：{name}", 404)
        handler = HANDLERS.get(name)
        if handler is None:
            raise ToolError(f"工具未实现：{name}", 500)
        return handler(self, args or {})

    def catalog(self) -> list[dict[str, Any]]:
        return TOOLS

    def _app(self) -> Any:
        app = getattr(self.api, "_app", None)
        if app is None:
            raise ToolError("无法访问 Class Widgets 主程序", 500)
        return app

    def _swapper(self) -> Any:
        app = self._app()
        manager = getattr(app, "classSwapManager", None) or getattr(app, "_class_swap_manager", None)
        if manager is None:
            raise ToolError("当前 Class Widgets 版本未提供换课管理器", 500)
        return manager

    def _configs(self) -> Any:
        return self.api.globalconfig.configs

    def _current_schedule_name(self) -> str:
        return str(getattr(self._configs().schedule, "current_schedule", "") or "")

    def _schedule_dict(self) -> dict[str, Any]:
        schedule = self.api.schedule.get()
        if schedule is None:
            raise ToolError("当前没有课表", 404)
        dumped = to_jsonable(schedule)
        if not isinstance(dumped, dict):
            raise ToolError("课表数据无法序列化", 500)
        dumped.setdefault("subjects", [])
        dumped.setdefault("days", [])
        dumped.setdefault("overrides", [])
        return dumped

    def _apply_schedule(self, schedule: dict[str, Any], *, save: bool) -> dict[str, Any]:
        if self.api.schedule.readonly:
            raise ToolError("课表处于只读模式，无法修改", 409)
        self._backup_current_schedule()
        if not self.api.schedule.update(schedule):
            raise ToolError("更新课表失败：结构无效或被拒绝", 400)
        if save:
            self._save_current()
        return {"ok": True, "current_schedule": self._current_schedule_name(), "saved": save}

    def _save_current(self, name: str | None = None) -> bool:
        target = name or self._current_schedule_name()
        if not target:
            raise ToolError("当前课表没有名称，无法保存")
        if not self.api.schedulemanagement.save(target):
            raise ToolError("保存课表失败", 500)
        return True

    def _backup_current_schedule(self) -> str | None:
        schedule = self._schedule_dict()
        manager = getattr(self._app(), "schedule_manager", None)
        schedules_dir = Path(getattr(manager, "schedules_dir", self.plugin_path / "backups"))
        backup_dir = schedules_dir / "secagent-backups"
        backup_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        name = self._current_schedule_name() or "schedule"
        path = backup_dir / f"{name}_{stamp}.json"
        path.write_text(json.dumps(schedule, ensure_ascii=False, indent=2), encoding="utf-8")
        backups = sorted(backup_dir.glob("*.json"), key=lambda item: item.stat().st_mtime, reverse=True)
        for old in backups[MAX_SCHEDULE_BACKUPS:]:
            old.unlink(missing_ok=True)
        return str(path)

    def _save_configs(self) -> None:
        configs = self._configs()
        if hasattr(configs, "save"):
            configs.save(True)

    def _notifier_provider(self) -> Any:
        if self._notifier is None:
            icon = self.plugin_path / "icon.png"
            self._notifier = self.api.notification.register_provider(
                provider_id=f"{PLUGIN_ID}.notice",
                name="SecAgent",
                icon=str(icon) if icon.exists() else None,
            )
        return self._notifier


def _current_theme(service: BridgeService) -> str | None:
    try:
        theme = service.api.theme.current()
        if theme:
            return str(theme)
    except Exception:
        pass
    try:
        return str(service._configs().preferences.current_theme)
    except Exception:
        return None


def _get_status(service: BridgeService, _args: dict[str, Any]) -> dict[str, Any]:
    info = to_jsonable(service.api.application.get_info())
    runtime = service.api.runtime
    current_entry = to_jsonable(runtime.current_entry)
    current_subject = to_jsonable(runtime.current_subject)
    return {
        "app": info,
        "current_schedule": service._current_schedule_name(),
        "readonly": bool(service.api.schedule.readonly),
        "theme": _current_theme(service),
        "runtime": {
            "current_day_of_week": runtime.current_day_of_week,
            "current_week": runtime.current_week,
            "current_week_of_cycle": runtime.current_week_of_cycle,
            "current_status": runtime.current_status,
            "current_title": runtime.current_title,
            "current_subject": current_subject,
            "current_entry": current_entry,
        },
    }


def _get_runtime(service: BridgeService, _args: dict[str, Any]) -> dict[str, Any]:
    runtime = service.api.runtime
    remaining = to_jsonable(runtime.remaining_time)
    return {
        "current_time": to_jsonable(runtime.current_time),
        "current_day_of_week": runtime.current_day_of_week,
        "current_week": runtime.current_week,
        "current_week_of_cycle": runtime.current_week_of_cycle,
        "time_offset": runtime.time_offset,
        "schedule_meta": to_jsonable(runtime.schedule_meta),
        "current_status": runtime.current_status,
        "current_title": runtime.current_title,
        "current_subject": to_jsonable(runtime.current_subject),
        "current_entry": to_jsonable(runtime.current_entry),
        "current_day_entries": to_jsonable(runtime.current_day_entries),
        "next_entries": to_jsonable(runtime.next_entries),
        "remaining_time": remaining,
        "progress": runtime.progress,
    }


def _list_schedules(service: BridgeService, _args: dict[str, Any]) -> dict[str, Any]:
    return {
        "current": service._current_schedule_name(),
        "schedules": to_jsonable(service.api.schedulemanagement.list()),
    }


def _get_schedule(service: BridgeService, _args: dict[str, Any]) -> dict[str, Any]:
    return {
        "name": service._current_schedule_name(),
        "readonly": bool(service.api.schedule.readonly),
        "schedule": service._schedule_dict(),
    }


def _list_subjects(service: BridgeService, _args: dict[str, Any]) -> dict[str, Any]:
    return {"subjects": service._schedule_dict().get("subjects", [])}


def _get_day_entries(service: BridgeService, args: dict[str, Any]) -> dict[str, Any]:
    swapper = service._swapper()
    day = optional_int(args, "day_of_week", minimum=1, maximum=7) or int(swapper.getCurrentDayOfWeek())
    week = optional_int(args, "week_of_cycle", minimum=1) or int(swapper.getCurrentWeekOfCycle())
    include_breaks = optional_bool(args, "include_breaks", False)
    if include_breaks and hasattr(swapper, "_get_day_entries"):
        entries = swapper._get_day_entries(day, week, True)
    else:
        entries = swapper.getDayEntries(day, week)
    return {
        "day_of_week": day,
        "week_of_cycle": week,
        "entries": to_jsonable(entries),
    }


def _get_settings(service: BridgeService, args: dict[str, Any]) -> dict[str, Any]:
    keys = args.get("keys")
    if keys is not None:
        if not isinstance(keys, list) or any(not isinstance(item, str) for item in keys):
            raise ToolError("keys 必须是字符串数组")
        blocked = [key for key in keys if not is_setting_key_allowed(key)]
        if blocked:
            raise ToolError(f"不允许读取这些配置：{', '.join(blocked)}")
    data = to_jsonable(service._configs().data)
    if not isinstance(data, dict):
        raise ToolError("无法读取全局配置", 500)
    return {
        "settings": pick_allowed_settings(data, keys),
        "locked_keys": sorted(to_jsonable(service.api.globalconfig.locked_keys)),
    }


def _get_swap_state(service: BridgeService, _args: dict[str, Any]) -> dict[str, Any]:
    swapper = service._swapper()
    return {
        "has_today_swaps": bool(swapper.hasTodaySwaps()),
        "day_of_week": int(swapper.getPreferredDayOfWeek()),
        "week_of_cycle": int(swapper.getPreferredWeekOfCycle()),
        "max_week_cycle": int(swapper.getMaxWeekCycle()),
        "records": to_jsonable(swapper.getSwapRecords()),
    }


def _switch_schedule(service: BridgeService, args: dict[str, Any]) -> dict[str, Any]:
    name = require_str(args, "name")
    if not service.api.schedulemanagement.switch(name):
        raise ToolError(f"切换课表失败：{name}", 400)
    service._save_configs()
    return {"ok": True, "current_schedule": service._current_schedule_name()}


def _add_schedule(service: BridgeService, args: dict[str, Any]) -> dict[str, Any]:
    name = require_str(args, "name")
    if Path(name).name != name or name in {".", ".."}:
        raise ToolError("课表名称不合法")
    if not service.api.schedulemanagement.add(name):
        raise ToolError(f"无法新建课表：{name}，可能已存在", 409)
    return {"ok": True, "name": name}


def _save_schedule(service: BridgeService, args: dict[str, Any]) -> dict[str, Any]:
    name = optional_str(args, "name") or service._current_schedule_name()
    service._save_current(name)
    return {"ok": True, "name": name}


def _reload_schedule(service: BridgeService, _args: dict[str, Any]) -> dict[str, Any]:
    service.api.schedule.reload()
    return {"ok": True, "current_schedule": service._current_schedule_name()}


def _update_schedule(service: BridgeService, args: dict[str, Any]) -> dict[str, Any]:
    schedule = args.get("schedule")
    if not isinstance(schedule, dict) or "meta" not in schedule:
        raise ToolError("schedule 必须是包含 meta 的对象")
    result = service._apply_schedule(schedule, save=optional_bool(args, "save", True))
    result["backup"] = True
    return result


def _set_schedule_meta(service: BridgeService, args: dict[str, Any]) -> dict[str, Any]:
    schedule = service._schedule_dict()
    meta = schedule.setdefault("meta", {})
    start_date = optional_str(args, "start_date")
    max_week_cycle = optional_int(args, "max_week_cycle", minimum=1)
    if start_date is None and max_week_cycle is None:
        raise ToolError("至少提供 start_date 或 max_week_cycle")
    if start_date is not None:
        _parse_date(start_date)
        meta["startDate"] = start_date
    if max_week_cycle is not None:
        meta["maxWeekCycle"] = max_week_cycle
    result = service._apply_schedule(schedule, save=optional_bool(args, "save", True))
    result["meta"] = meta
    return result


def _upsert_subject(service: BridgeService, args: dict[str, Any]) -> dict[str, Any]:
    schedule = service._schedule_dict()
    subjects = schedule.setdefault("subjects", [])
    subject_id = optional_str(args, "id")
    name = require_str(args, "name")
    payload = {
        "id": subject_id or generate_id("subj"),
        "name": name,
        "simplifiedName": optional_str(args, "simplified_name"),
        "teacher": optional_str(args, "teacher"),
        "icon": optional_str(args, "icon"),
        "color": optional_str(args, "color"),
        "location": optional_str(args, "location"),
        "isLocalClassroom": optional_bool(args, "is_local_classroom", True),
    }
    existing = next((item for item in subjects if item.get("id") == payload["id"]), None)
    created = existing is None
    if existing:
        existing.update({key: value for key, value in payload.items() if value is not None or key in {"teacher", "icon", "color", "location", "simplifiedName"}})
        existing["name"] = name
        existing["isLocalClassroom"] = payload["isLocalClassroom"]
        payload = existing
    else:
        subjects.append(payload)
    result = service._apply_schedule(schedule, save=optional_bool(args, "save", True))
    result.update({"created": created, "subject": payload})
    return result


def _delete_subject(service: BridgeService, args: dict[str, Any]) -> dict[str, Any]:
    schedule = service._schedule_dict()
    subject_id = require_str(args, "id")
    referenced = []
    for day in schedule.get("days", []):
        for entry in day.get("entries", []):
            if entry.get("subjectId") == subject_id:
                referenced.append(entry.get("id"))
    if referenced and not optional_bool(args, "force", False):
        raise ToolError(f"科目仍被 {len(referenced)} 个条目引用，传入 force=true 才能删除")
    before = len(schedule.get("subjects", []))
    schedule["subjects"] = [item for item in schedule.get("subjects", []) if item.get("id") != subject_id]
    if len(schedule["subjects"]) == before:
        raise ToolError("找不到该科目", 404)
    if optional_bool(args, "force", False):
        for day in schedule.get("days", []):
            for entry in day.get("entries", []):
                if entry.get("subjectId") == subject_id:
                    entry["subjectId"] = None
        for override in schedule.get("overrides", []):
            if override.get("subjectId") == subject_id:
                override["subjectId"] = None
    result = service._apply_schedule(schedule, save=optional_bool(args, "save", True))
    result["deleted"] = subject_id
    return result


def _upsert_timeline(service: BridgeService, args: dict[str, Any]) -> dict[str, Any]:
    schedule = service._schedule_dict()
    days = schedule.setdefault("days", [])
    timeline_id = optional_str(args, "id")
    day_of_week = args.get("day_of_week")
    if day_of_week is not None:
        if not isinstance(day_of_week, list) or not all(isinstance(item, int) and 1 <= item <= 7 for item in day_of_week):
            raise ToolError("day_of_week 必须是 1-7 的整数数组")
    existing = next((item for item in days if item.get("id") == timeline_id), None) if timeline_id else None
    created = existing is None
    payload = existing or {"id": timeline_id or generate_id("day"), "entries": []}
    if day_of_week is not None:
        payload["dayOfWeek"] = day_of_week
    if "weeks" in args:
        payload["weeks"] = args.get("weeks")
    if "date" in args:
        payload["date"] = optional_str(args, "date")
    if created:
        if "dayOfWeek" not in payload:
            raise ToolError("新建时间线必须提供 day_of_week")
        days.append(payload)
    result = service._apply_schedule(schedule, save=optional_bool(args, "save", True))
    result.update({"created": created, "timeline": payload})
    return result


def _delete_timeline(service: BridgeService, args: dict[str, Any]) -> dict[str, Any]:
    schedule = service._schedule_dict()
    timeline_id = require_str(args, "id")
    before = len(schedule.get("days", []))
    schedule["days"] = [item for item in schedule.get("days", []) if item.get("id") != timeline_id]
    if len(schedule["days"]) == before:
        raise ToolError("找不到该时间线", 404)
    result = service._apply_schedule(schedule, save=optional_bool(args, "save", True))
    result["deleted"] = timeline_id
    return result


def _parse_date(value: str) -> None:
    try:
        datetime.strptime(value, "%Y-%m-%d")
    except ValueError as error:
        raise ToolError("日期必须是 YYYY-MM-DD") from error


def _parse_clock(value: str) -> datetime:
    try:
        return datetime.strptime(value, "%H:%M")
    except ValueError as error:
        raise ToolError("时间必须是 HH:MM") from error


def _validate_time_range(start_time: str, end_time: str) -> None:
    start = _parse_clock(start_time)
    end = _parse_clock(end_time)
    if end <= start:
        raise ToolError("结束时间必须晚于开始时间")


def _upsert_entry(service: BridgeService, args: dict[str, Any]) -> dict[str, Any]:
    schedule = service._schedule_dict()
    timeline_id = require_str(args, "timeline_id")
    timeline = next((item for item in schedule.get("days", []) if item.get("id") == timeline_id), None)
    if timeline is None:
        raise ToolError("找不到时间线", 404)
    entry_type = require_str(args, "type")
    if entry_type not in ENTRY_TYPES:
        raise ToolError("type 只能是 class、break、activity 或 free")
    start_time = require_str(args, "start_time")
    end_time = require_str(args, "end_time")
    _validate_time_range(start_time, end_time)
    entries = timeline.setdefault("entries", [])
    entry_id = optional_str(args, "id")
    existing = next((item for item in entries if item.get("id") == entry_id), None) if entry_id else None
    created = existing is None
    payload = existing or {"id": entry_id or generate_id("entry")}
    payload.update({
        "type": entry_type,
        "startTime": start_time,
        "endTime": end_time,
        "subjectId": optional_str(args, "subject_id"),
        "title": optional_str(args, "title"),
    })
    if created:
        entries.append(payload)
    result = service._apply_schedule(schedule, save=optional_bool(args, "save", True))
    result.update({"created": created, "entry": payload, "timeline_id": timeline_id})
    return result


def _delete_entry(service: BridgeService, args: dict[str, Any]) -> dict[str, Any]:
    schedule = service._schedule_dict()
    timeline_id = require_str(args, "timeline_id")
    entry_id = require_str(args, "id")
    timeline = next((item for item in schedule.get("days", []) if item.get("id") == timeline_id), None)
    if timeline is None:
        raise ToolError("找不到时间线", 404)
    before = len(timeline.get("entries", []))
    timeline["entries"] = [item for item in timeline.get("entries", []) if item.get("id") != entry_id]
    if len(timeline["entries"]) == before:
        raise ToolError("找不到该条目", 404)
    result = service._apply_schedule(schedule, save=optional_bool(args, "save", True))
    result["deleted"] = entry_id
    return result


def _day_week(service: BridgeService, args: dict[str, Any]) -> tuple[int, int]:
    swapper = service._swapper()
    day = optional_int(args, "day_of_week", minimum=1, maximum=7) or int(swapper.getPreferredDayOfWeek())
    week = optional_int(args, "week_of_cycle", minimum=1) or int(swapper.getPreferredWeekOfCycle())
    return day, week


def _swap_classes(service: BridgeService, args: dict[str, Any]) -> dict[str, Any]:
    entry_a = require_str(args, "entry_id_a")
    entry_b = require_str(args, "entry_id_b")
    if entry_a == entry_b:
        raise ToolError("不能和自己换课")
    day, week = _day_week(service, args)
    ok = bool(service._swapper().swapTwoEntries(entry_a, entry_b, day, week))
    if not ok:
        raise ToolError("换课失败，请确认两节课属于同一天且条目 ID 正确", 400)
    service._save_configs()
    return {"ok": True, "entry_id_a": entry_a, "entry_id_b": entry_b, "day_of_week": day, "week_of_cycle": week}


def _replace_class(service: BridgeService, args: dict[str, Any]) -> dict[str, Any]:
    entry_id = require_str(args, "entry_id")
    subject_id = require_str(args, "subject_id")
    day, week = _day_week(service, args)
    ok = bool(service._swapper().replaceEntry(entry_id, subject_id, day, week))
    if not ok:
        raise ToolError("替换课程失败，请确认条目和科目 ID", 400)
    service._save_configs()
    return {"ok": True, "entry_id": entry_id, "subject_id": subject_id, "day_of_week": day, "week_of_cycle": week}


def _apply_day_as_today(service: BridgeService, args: dict[str, Any]) -> dict[str, Any]:
    day = optional_int(args, "day_of_week", minimum=1, maximum=7)
    week = optional_int(args, "week_of_cycle", minimum=1)
    if day is None or week is None:
        raise ToolError("必须提供 day_of_week 和 week_of_cycle")
    ok = bool(service._swapper().applyPickerToToday(day, week))
    if not ok:
        raise ToolError("投射课表失败", 400)
    service._save_configs()
    return {"ok": True, "day_of_week": day, "week_of_cycle": week}


def _discard_today_swaps(service: BridgeService, _args: dict[str, Any]) -> dict[str, Any]:
    service._swapper().discardTodaySwaps()
    service._save_configs()
    return {"ok": True}


def _set_reschedule_day(service: BridgeService, args: dict[str, Any]) -> dict[str, Any]:
    date = require_str(args, "date")
    _parse_date(date)
    if "weekday" not in args:
        raise ToolError("必须提供 weekday；清除调休时请传 null")
    weekday = args.get("weekday")
    if weekday is not None:
        if isinstance(weekday, bool) or not isinstance(weekday, int) or not 1 <= weekday <= 7:
            raise ToolError("weekday 必须是 1-7 的整数或 null")
    mapping = dict(getattr(service._configs().schedule, "reschedule_day", {}) or {})
    if weekday is None:
        mapping.pop(date, None)
    else:
        mapping[date] = weekday
    service._configs().set("schedule.reschedule_day", mapping)
    service._save_configs()
    return {"ok": True, "date": date, "weekday": weekday, "reschedule_day": mapping}


def _set_setting(service: BridgeService, args: dict[str, Any]) -> dict[str, Any]:
    key = require_str(args, "key")
    if "value" not in args:
        raise ToolError("必须提供 value")
    if not is_setting_key_allowed(key):
        raise ToolError(f"不允许修改配置：{key}")
    if service.api.globalconfig.is_locked(key):
        raise ToolError(f"配置已锁定：{key}", 409)
    service._configs().set(key, args["value"])
    if key == "schedule.current_schedule" and isinstance(args["value"], str):
        service.api.schedulemanagement.switch(args["value"])
    service._save_configs()
    return {"ok": True, "key": key, "value": to_jsonable(args["value"])}


def _lock_settings(service: BridgeService, args: dict[str, Any]) -> dict[str, Any]:
    keys = args.get("keys")
    if not isinstance(keys, list) or not keys or any(not isinstance(item, str) or not item for item in keys):
        raise ToolError("keys 必须是非空字符串数组")
    locked = optional_bool(args, "locked", True)
    for key in keys:
        if not is_setting_key_allowed(key):
            raise ToolError(f"不允许锁定配置：{key}")
    if locked:
        service.api.globalconfig.lock(keys)
    else:
        service.api.globalconfig.unlock(keys)
    return {"ok": True, "keys": keys, "locked": locked}


def _send_notification(service: BridgeService, args: dict[str, Any]) -> dict[str, Any]:
    title = require_str(args, "title")
    message = optional_str(args, "message") or ""
    level = optional_int(args, "level", minimum=0, maximum=3) or 0
    duration = optional_int(args, "duration", minimum=0)
    if duration is None:
        duration = 4000
    service._notifier_provider().push(level, title, message, duration, True)
    return {"ok": True, "title": title}


Handler = Callable[[BridgeService, dict[str, Any]], Any]

HANDLERS: dict[str, Handler] = {
    "get_status": _get_status,
    "get_runtime": _get_runtime,
    "list_schedules": _list_schedules,
    "get_schedule": _get_schedule,
    "list_subjects": _list_subjects,
    "get_day_entries": _get_day_entries,
    "get_settings": _get_settings,
    "get_swap_state": _get_swap_state,
    "switch_schedule": _switch_schedule,
    "add_schedule": _add_schedule,
    "save_schedule": _save_schedule,
    "reload_schedule": _reload_schedule,
    "update_schedule": _update_schedule,
    "set_schedule_meta": _set_schedule_meta,
    "upsert_subject": _upsert_subject,
    "delete_subject": _delete_subject,
    "upsert_timeline": _upsert_timeline,
    "delete_timeline": _delete_timeline,
    "upsert_entry": _upsert_entry,
    "delete_entry": _delete_entry,
    "swap_classes": _swap_classes,
    "replace_class": _replace_class,
    "apply_day_as_today": _apply_day_as_today,
    "discard_today_swaps": _discard_today_swaps,
    "set_reschedule_day": _set_reschedule_day,
    "set_setting": _set_setting,
    "lock_settings": _lock_settings,
    "send_notification": _send_notification,
}
