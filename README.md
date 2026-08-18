# Class Widgets SecAgent 联动 Plugin

Class Widgets 2 侧插件，为 SecAgent 连接插件提供普通 HTTP JSON 服务。它不实现 MCP，也不修改 SecAgent 工作区配置。

插件启动后监听 `127.0.0.1:18765`（被占用时会尝试后面 9 个端口），提供 `/health`、`/tools` 和 `/tools/{name}` 接口，用于换课、编辑课表和调整设置。令牌写在 `~/.class-widgets/secagent-bridge.json`。永久改课表前会备份到课表目录 `secagent-backups/`。

SecAgent 端请安装 [Class-Widgets-SecAgent-Connector](https://github.com/lyh2011/Class-Widgets-SecAgent-Connector)；连接插件会自动重试并在服务可用时注册工具和 Skill。

完整说明见 [docs/plugins.md](docs/plugins.md)。

## 安装

1. 打开 Class Widgets 2 → **设置** → **插件**
2. 导入本仓库 Releases 中的 `.cwplugin`，或把本目录源码拷到 Class Widgets 的 `plugins/` 下
3. 启用 **SecAgent 桥接**

本地打包：

```bash
pip install class-widgets-sdk
cw-plugin-pack
```

## 安全

服务只绑定 loopback，`/tools` 仍校验 Bearer 令牌。不要把令牌发到公网。
