"""Tool catalog advertised at GET /tools."""

from __future__ import annotations

from typing import Any

TOOLS: list[dict[str, Any]] = [
    {
        "name": "get_status",
        "description": "读取 Class Widgets 应用信息、当前课表名、只读状态和运行态摘要。",
        "hidden": False,
        "inputSchema": {"type": "object", "additionalProperties": False, "properties": {}},
    },
    {
        "name": "get_runtime",
        "description": "读取当前时间、星期、周次、当前课程、下一节课和剩余时间。",
        "hidden": False,
        "inputSchema": {"type": "object", "additionalProperties": False, "properties": {}},
    },
    {
        "name": "list_schedules",
        "description": "列出本地课表文件，并标明当前正在使用的课表。",
        "hidden": True,
        "inputSchema": {"type": "object", "additionalProperties": False, "properties": {}},
    },
    {
        "name": "get_schedule",
        "description": "读取当前课表的完整 JSON（meta、subjects、days、overrides）。",
        "hidden": True,
        "inputSchema": {"type": "object", "additionalProperties": False, "properties": {}},
    },
    {
        "name": "list_subjects",
        "description": "列出当前课表中的科目。",
        "hidden": True,
        "inputSchema": {"type": "object", "additionalProperties": False, "properties": {}},
    },
    {
        "name": "get_day_entries",
        "description": "读取指定星期和循环周的当日课程（已应用 override）。不传参数时使用今天。",
        "hidden": True,
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "day_of_week": {"type": "integer", "minimum": 1, "maximum": 7, "description": "星期，1=周一，7=周日。省略则用今天。"},
                "week_of_cycle": {"type": "integer", "minimum": 1, "description": "循环周，从 1 开始。省略则用当前循环周。"},
                "include_breaks": {"type": "boolean", "description": "是否包含课间/空隙，默认 false。"},
            },
        },
    },
    {
        "name": "get_settings",
        "description": "读取允许 SecAgent 访问的 Class Widgets 全局设置。可传入 keys 过滤。",
        "hidden": True,
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "keys": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "点分层配置键，例如 preferences.opacity。省略则返回常用项。",
                }
            },
        },
    },
    {
        "name": "get_swap_state",
        "description": "读取今天的临时换课记录、换课界面所选星期/周次，以及是否已有当天换课。",
        "hidden": True,
        "inputSchema": {"type": "object", "additionalProperties": False, "properties": {}},
    },
    {
        "name": "switch_schedule",
        "description": "切换到指定名称的课表文件。",
        "hidden": True,
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "required": ["name"],
            "properties": {"name": {"type": "string", "description": "课表文件名（不含 .json）。"}},
        },
    },
    {
        "name": "add_schedule",
        "description": "新建一份空课表，不会自动切换。",
        "hidden": True,
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "required": ["name"],
            "properties": {"name": {"type": "string", "description": "新课表文件名（不含 .json）。"}},
        },
    },
    {
        "name": "save_schedule",
        "description": "把内存中的当前课表保存到文件。可另存为新名称。",
        "hidden": True,
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "properties": {"name": {"type": "string", "description": "保存名称，省略则覆盖当前课表文件。"}},
        },
    },
    {
        "name": "reload_schedule",
        "description": "从磁盘重新加载当前课表，丢弃未保存的内存修改。",
        "hidden": True,
        "inputSchema": {"type": "object", "additionalProperties": False, "properties": {}},
    },
    {
        "name": "update_schedule",
        "description": "用完整课表 JSON 替换当前课表。写入前会自动备份。默认保存到文件。",
        "hidden": True,
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "required": ["schedule"],
            "properties": {
                "schedule": {
                    "type": "object",
                    "description": "完整课表，需包含 meta、subjects、days，可选 overrides。",
                },
                "save": {"type": "boolean", "description": "是否立即保存，默认 true。"},
            },
        },
    },
    {
        "name": "set_schedule_meta",
        "description": "更新课表元数据，例如开学日期和最大循环周。",
        "hidden": True,
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "start_date": {"type": "string", "description": "开学日期，YYYY-MM-DD。"},
                "max_week_cycle": {"type": "integer", "minimum": 1, "description": "最大循环周。"},
                "save": {"type": "boolean", "description": "是否立即保存，默认 true。"},
            },
        },
    },
    {
        "name": "upsert_subject",
        "description": "新增或更新科目。传入 id 则更新，否则新建。",
        "hidden": True,
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "required": ["name"],
            "properties": {
                "id": {"type": "string"},
                "name": {"type": "string"},
                "simplified_name": {"type": "string"},
                "teacher": {"type": "string"},
                "icon": {"type": "string"},
                "color": {"type": "string"},
                "location": {"type": "string"},
                "is_local_classroom": {"type": "boolean"},
                "save": {"type": "boolean", "description": "是否立即保存，默认 true。"},
            },
        },
    },
    {
        "name": "delete_subject",
        "description": "删除科目。若仍被课程引用，需要 force=true。",
        "hidden": True,
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "required": ["id"],
            "properties": {
                "id": {"type": "string"},
                "force": {"type": "boolean"},
                "save": {"type": "boolean"},
            },
        },
    },
    {
        "name": "upsert_timeline",
        "description": "新增或更新一条时间线（某天的节次结构）。",
        "hidden": True,
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "id": {"type": "string"},
                "day_of_week": {
                    "type": "array",
                    "items": {"type": "integer", "minimum": 1, "maximum": 7},
                    "description": "适用星期，例如 [1] 表示周一。",
                },
                "weeks": {
                    "description": "适用周次：\"all\"、整数或整数数组。",
                    "anyOf": [
                        {"type": "string", "enum": ["all"]},
                        {"type": "integer"},
                        {"type": "array", "items": {"type": "integer"}}
                    ]
                },
                "date": {"type": "string", "description": "可选的具体日期 YYYY-MM-DD。"},
                "save": {"type": "boolean"},
            },
        },
    },
    {
        "name": "delete_timeline",
        "description": "删除一条时间线及其节次。",
        "hidden": True,
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "required": ["id"],
            "properties": {"id": {"type": "string"}, "save": {"type": "boolean"}},
        },
    },
    {
        "name": "upsert_entry",
        "description": "在指定时间线中新增或更新一节课/课间/活动。",
        "hidden": True,
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "required": ["timeline_id", "type", "start_time", "end_time"],
            "properties": {
                "timeline_id": {"type": "string"},
                "id": {"type": "string", "description": "已有条目 ID；省略则新建。"},
                "type": {"type": "string", "enum": ["class", "break", "activity", "free"]},
                "start_time": {"type": "string", "description": "开始时间 HH:MM。"},
                "end_time": {"type": "string", "description": "结束时间 HH:MM。"},
                "subject_id": {"type": "string"},
                "title": {"type": "string"},
                "save": {"type": "boolean"},
            },
        },
    },
    {
        "name": "delete_entry",
        "description": "删除时间线中的一个条目。",
        "hidden": True,
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "required": ["timeline_id", "id"],
            "properties": {
                "timeline_id": {"type": "string"},
                "id": {"type": "string"},
                "save": {"type": "boolean"},
            },
        },
    },
    {
        "name": "swap_classes",
        "description": "临时交换两节课的科目。这是当天换课，不是永久改课表。",
        "hidden": True,
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "required": ["entry_id_a", "entry_id_b"],
            "properties": {
                "entry_id_a": {"type": "string"},
                "entry_id_b": {"type": "string"},
                "day_of_week": {"type": "integer", "minimum": 1, "maximum": 7},
                "week_of_cycle": {"type": "integer", "minimum": 1},
            },
        },
    },
    {
        "name": "replace_class",
        "description": "把某节课临时替换成指定科目。这是当天换课。",
        "hidden": True,
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "required": ["entry_id", "subject_id"],
            "properties": {
                "entry_id": {"type": "string"},
                "subject_id": {"type": "string"},
                "day_of_week": {"type": "integer", "minimum": 1, "maximum": 7},
                "week_of_cycle": {"type": "integer", "minimum": 1},
            },
        },
    },
    {
        "name": "apply_day_as_today",
        "description": "把指定星期/周次的课表临时投射到今天显示。",
        "hidden": True,
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "required": ["day_of_week", "week_of_cycle"],
            "properties": {
                "day_of_week": {"type": "integer", "minimum": 1, "maximum": 7},
                "week_of_cycle": {"type": "integer", "minimum": 1},
            },
        },
    },
    {
        "name": "discard_today_swaps",
        "description": "撤销今天的全部临时换课，恢复原课表显示。",
        "hidden": True,
        "inputSchema": {"type": "object", "additionalProperties": False, "properties": {}},
    },
    {
        "name": "set_reschedule_day",
        "description": "设置或清除某天的调休（按另一个星期上课）。weekday 传 null 表示清除。",
        "hidden": True,
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "required": ["date"],
            "properties": {
                "date": {"type": "string", "description": "日期 YYYY-MM-DD。"},
                "weekday": {
                    "type": ["integer", "null"],
                    "minimum": 1,
                    "maximum": 7,
                    "description": "按星期几上课，1=周一。null 表示清除调休。",
                },
            },
        },
    },
    {
        "name": "set_setting",
        "description": "修改一项允许的全局设置。键使用点分层路径，例如 preferences.opacity。",
        "hidden": True,
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "required": ["key", "value"],
            "properties": {
                "key": {"type": "string"},
                "value": {},
            },
        },
    },
    {
        "name": "lock_settings",
        "description": "锁定或解锁全局设置项，防止界面或其他插件改动。",
        "hidden": True,
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "required": ["keys", "locked"],
            "properties": {
                "keys": {"type": "array", "items": {"type": "string"}},
                "locked": {"type": "boolean"},
            },
        },
    },
    {
        "name": "send_notification",
        "description": "通过 Class Widgets 发送一条应用内通知。",
        "hidden": True,
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "required": ["title"],
            "properties": {
                "title": {"type": "string"},
                "message": {"type": "string"},
                "level": {"type": "integer", "minimum": 0, "maximum": 3, "description": "0信息 1公告 2警告 3系统，默认 0。"},
                "duration": {"type": "integer", "minimum": 0, "description": "毫秒，默认 4000。"},
            },
        },
    },
]


def tool_by_name() -> dict[str, dict[str, Any]]:
    return {tool["name"]: tool for tool in TOOLS}
