# 插件文档

Class Widgets 2 与 SecAgent 各安装一个插件后，SecAgent 就可以在本机操作课表：换课、编辑课表、调休和改设置。

- Class Widgets 插件只负责在 `127.0.0.1` 提供 HTTP JSON 服务
- SecAgent 插件只负责连接该服务、注册工具和 Skill
- Class Widgets 不会写入 SecAgent 工作区，也不维护 MCP 配置

协议遵循 [SecAgent 插件文档](https://github.com/SECTL/SecAgent/blob/master/docs/plugins.md) 的「非 MCP 第三方应用连接」约定。

## 安装

两边必须装在**同一台电脑**上。

- Class Widgets 插件：[lyh2011/Class-Widgets-SecAgent-Plugin](https://github.com/lyh2011/Class-Widgets-SecAgent-Plugin)
- SecAgent 连接插件：[lyh2011/Class-Widgets-SecAgent-Connector](https://github.com/lyh2011/Class-Widgets-SecAgent-Connector)

分发包在各仓库 Releases：

| 文件 | 安装到 |
| --- | --- |
| `com.sectl.secagent-bridge-*.cwplugin` | Class Widgets 2 |
| `class-widgets-*.zip` | SecAgent |

也提供同内容的 `.zip`，CW 一般可以按 zip 导入。

### 1. Class Widgets

1. 打开 Class Widgets 2 → **设置** → **插件**
2. 导入 `dist/com.sectl.secagent-bridge-1.0.0.cwplugin`
3. 启用 **SecAgent 桥接**
4. 在插件设置页确认状态类似「已在 127.0.0.1:18765 等待 SecAgent」

启用后会：

- 监听 `127.0.0.1:18765`（被占用时会尝试后面 9 个端口）
- 生成随机令牌，写入 `~/.class-widgets/secagent-bridge.json`

### 2. SecAgent

1. 打开 SecAgent → **设置** → **插件** → **本地安装**
2. 选择 `dist/class-widgets-1.0.0.zip`（压缩包根目录必须是 `secagent-plugin.json`）
3. 启用 **Class Widgets**
4. 状态应变为「已连接 Class Widgets（127.0.0.1:18765）」

若仍显示等待令牌，先确认 CW 插件已启用，再在 SecAgent 里重新加载该插件。

### 重新打包

```bash
python3 scripts/pack.py
```

有官方 SDK 时也可以：

```bash
pip install class-widgets-sdk
cw-plugin-pack class-widgets -o dist/com.sectl.secagent-bridge-1.0.0.cwplugin
```

## 连接方式

```text
SecAgent 插件                     Class Widgets 插件
─────────────                     ──────────────────
轮询 GET /health        ──HTTP──►  127.0.0.1:18765
读取 GET /tools
调用 POST /tools/{name}
注册 class-widgets__* 工具
```

发现文件 `~/.class-widgets/secagent-bridge.json`：

```json
{
  "apiVersion": 1,
  "name": "Class Widgets",
  "pluginId": "com.sectl.secagent-bridge",
  "host": "127.0.0.1",
  "port": 18765,
  "token": "随机本地令牌"
}
```

SecAgent 插件会先读自己的 `plugins/config/class-widgets.json`，没有令牌再读上述文件。手动覆盖示例：

```json
{
  "host": "127.0.0.1",
  "port": 18765,
  "token": "与 CW 插件相同的令牌"
}
```

## HTTP 协议

服务只绑定 `127.0.0.1`。

| 方法 | 路径 | 鉴权 | 说明 |
| --- | --- | --- | --- |
| `GET` | `/health` | 否 | 探活 |
| `GET` | `/tools` | Bearer | 工具目录 |
| `POST` | `/tools/{toolName}` | Bearer | 调用工具，请求体为 JSON 参数 |

鉴权头：`Authorization: Bearer <token>`，或 `X-SecAgent-Token`。

健康检查：

```json
{ "apiVersion": 1, "name": "Class Widgets", "status": "ok" }
```

工具目录：

```json
{
  "apiVersion": 1,
  "tools": [
    {
      "name": "get_runtime",
      "description": "读取当前课程和剩余时间。",
      "hidden": false,
      "inputSchema": { "type": "object" }
    }
  ]
}
```

调用成功：`{ "ok": true, "result": ... }`  
调用失败：非 2xx，`{ "ok": false, "error": "..." }`

请求体上限 2 MiB。工具在 Class Widgets 主线程执行。

## SecAgent 工具

安装后，工具完整 key 为 `class-widgets__<工具名>`。  
`get_status`、`get_runtime` 可见；其余为隐藏工具，用 `secagent__call_hidden_tool` 调用。提到「课表 / 换课 / Class Widgets」时会自动加载 Skill。

约定：

- 星期：`1=周一 … 7=周日`
- 时间：`HH:MM`
- 日期：`YYYY-MM-DD`
- **换课 / 投射某天到今天** 是当天临时覆盖，跨天失效
- **upsert / update_schedule** 才是永久改课表，写入前会备份到课表目录 `secagent-backups/`（最多 20 份）

### 查询

| 工具 key | 作用 | 主要参数 |
| --- | --- | --- |
| `class-widgets__get_status` | 应用信息、当前课表、只读状态、当前课摘要 | 无 |
| `class-widgets__get_runtime` | 当前时间、星期、周次、当天条目、剩余时间 | 无 |
| `class-widgets__list_schedules` | 列出本地课表 | 无 |
| `class-widgets__get_schedule` | 当前课表完整 JSON | 无 |
| `class-widgets__list_subjects` | 列出科目 | 无 |
| `class-widgets__get_day_entries` | 某天课程（已应用 override） | `day_of_week`、`week_of_cycle`、`include_breaks` |
| `class-widgets__get_settings` | 允许访问的全局设置 | `keys` |
| `class-widgets__get_swap_state` | 当天临时换课状态 | 无 |

### 换课（临时）

| 工具 key | 作用 | 主要参数 |
| --- | --- | --- |
| `class-widgets__swap_classes` | 交换两节课 | `entry_id_a`、`entry_id_b`，可选星期/周次 |
| `class-widgets__replace_class` | 把某节换成指定科目 | `entry_id`、`subject_id` |
| `class-widgets__apply_day_as_today` | 把指定星期/周次投射到今天 | `day_of_week`、`week_of_cycle` |
| `class-widgets__discard_today_swaps` | 撤销当天全部临时换课 | 无 |

先 `get_day_entries` 拿到 `entry_id`，不要猜 ID。

### 课表编辑（永久）

| 工具 key | 作用 | 主要参数 |
| --- | --- | --- |
| `class-widgets__switch_schedule` | 切换课表 | `name`（不含 `.json`） |
| `class-widgets__add_schedule` | 新建空课表，不自动切换 | `name` |
| `class-widgets__save_schedule` | 保存；可另存 | 可选 `name` |
| `class-widgets__reload_schedule` | 从磁盘重载，丢弃未保存修改 | 无 |
| `class-widgets__update_schedule` | 用完整 JSON 替换当前课表 | `schedule`，可选 `save` |
| `class-widgets__set_schedule_meta` | 开学日期、循环周 | `start_date`、`max_week_cycle` |
| `class-widgets__upsert_subject` | 新增或更新科目 | `name`，可选 `id` |
| `class-widgets__delete_subject` | 删除科目 | `id`，仍被引用时需 `force` |
| `class-widgets__upsert_timeline` | 新增或更新一天的节次结构 | 新建必填 `day_of_week` |
| `class-widgets__delete_timeline` | 删除时间线 | `id` |
| `class-widgets__upsert_entry` | 新增或更新一节 | `timeline_id`、`type`、`start_time`、`end_time` |
| `class-widgets__delete_entry` | 删除一节 | `timeline_id`、`id` |

`type` 只能是 `class`、`break`、`activity`、`free`。

课表 JSON 结构：

```json
{
  "meta": { "id": "meta_...", "version": 2, "maxWeekCycle": 2, "startDate": "2026-09-01" },
  "subjects": [{ "id": "subj_...", "name": "语文" }],
  "days": [{
    "id": "day_...",
    "dayOfWeek": [1],
    "weeks": "all",
    "entries": [{
      "id": "entry_...",
      "type": "class",
      "startTime": "08:00",
      "endTime": "08:40",
      "subjectId": "subj_..."
    }]
  }],
  "overrides": []
}
```

### 设置与通知

| 工具 key | 作用 | 主要参数 |
| --- | --- | --- |
| `class-widgets__set_reschedule_day` | 调休或清除调休 | `date`，`weekday`（`null` 清除） |
| `class-widgets__set_setting` | 改一项允许的设置 | `key`、`value` |
| `class-widgets__lock_settings` | 锁定或解锁设置 | `keys`、`locked` |
| `class-widgets__send_notification` | 应用内通知 | `title`，可选 `message`、`level`、`duration` |

常用设置键：

- `locale.language`
- `schedule.time_offset`、`schedule.preparation_time`、`schedule.current_schedule`
- `preferences.opacity`、`preferences.mini_mode`、`preferences.scale_factor`、`preferences.current_theme`
- `interactions.hide.in_class`、`notifications.enabled`

不允许改 `plugins.*`、`app.version`、`app.debug_mode`、`network.plaza_url` 等内部项。

隐藏工具调用示例：

```json
{
  "name": "class-widgets__swap_classes",
  "arguments": {
    "entry_id_a": "entry_xxx",
    "entry_id_b": "entry_yyy"
  }
}
```

## 安全

- 只监听 loopback，不是完整鉴权；仍使用随机本地令牌
- 不要把令牌发到公网，也不要把服务绑到非本机地址
- 服务端会再校验工具名、参数和允许的设置键
- 永久改课表会先备份
- Class Widgets 侧卸载插件时会删除 `~/.class-widgets/secagent-bridge.json`

## 故障排查

| 现象 | 处理 |
| --- | --- |
| SecAgent 显示等待令牌 | 先启用 CW 插件，确认 `~/.class-widgets/secagent-bridge.json` 存在 |
| 未连接 / HTTP 401 | 令牌不一致。在 CW 插件设置里重新生成令牌，再重载 SecAgent 插件 |
| 端口被占用 | 在 CW 插件设置里改端口；桥接文件会更新 |
| 换课失败 | 用 `get_day_entries` 确认两节属于同一天，且 ID 来自当前课表 |
| 课表更新失败 | 课表可能只读，或 JSON 缺少 `meta` |
| 设置被拒绝 | 键不在允许列表，或已被 `lock_settings` 锁定 |

开发自检：

```bash
python3 -m unittest discover -s tests -v
```
