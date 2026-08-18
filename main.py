"""
SecAgent 桥接
在 Class Widgets 内提供 loopback HTTP 服务，供 SecAgent 操作课表、换课和设置。
"""

from __future__ import annotations

import json
import secrets
from pathlib import Path

from ClassWidgets.SDK import CW2Plugin, ConfigBaseModel, PluginAPI
from PySide6.QtCore import Property, Signal, Slot
from PySide6.QtGui import QGuiApplication

from constants import (
    API_VERSION,
    DEFAULT_HOST,
    DEFAULT_PORT,
    PLUGIN_ID,
    SERVICE_NAME,
    bridge_file_path,
)
from http_server import LoopbackServer
from qt_bridge import QtInvoker
from service import BridgeService


class BridgeConfig(ConfigBaseModel):
    enabled: bool = True
    port: int = DEFAULT_PORT
    token: str = ""


class Plugin(CW2Plugin):
    statusChanged = Signal()
    tokenChanged = Signal()
    portChanged = Signal()

    def __init__(self, api: PluginAPI) -> None:
        super().__init__(api)
        self.config = BridgeConfig()
        self._status = "未启动"
        self._bound_port = DEFAULT_PORT
        self._server: LoopbackServer | None = None
        self._invoker: QtInvoker | None = None
        self._service: BridgeService | None = None
        self._settings_qml = "assets/settings.qml"

    def on_load(self) -> None:
        super().on_load()
        if self.pid is None:
            return

        self.api.config.register_plugin_model(self.pid, self.config)
        if not self.config.token:
            self.config.token = secrets.token_urlsafe(32)
            self.api.config.save()
        self.tokenChanged.emit()
        self.portChanged.emit()

        self.api.ui.register_settings_page(
            qml_path=self._settings_qml,
            title="SecAgent 桥接",
            icon="ic_fluent_plug_connected_20_regular",
        )

        self._service = BridgeService(self.api, Path(self.PATH))
        self._invoker = QtInvoker(self._service.dispatch)
        self._start_server()

    def on_unload(self) -> None:
        self._stop_server()
        self._remove_bridge_file()
        try:
            self.api.ui.unregister_settings_page(self._settings_qml)
        except Exception:
            pass

    @Property(str, notify=statusChanged)
    def status(self) -> str:
        return self._status

    @Property(str, notify=tokenChanged)
    def token(self) -> str:
        return self.config.token

    @Property(int, notify=portChanged)
    def port(self) -> int:
        return int(self._bound_port or self.config.port or DEFAULT_PORT)

    @Property(str, constant=True)
    def listenAddress(self) -> str:
        return DEFAULT_HOST

    @Slot(int)
    def setPort(self, port: int) -> None:
        if port < 1024 or port > 65535:
            self._set_status(f"端口无效：{port}")
            return
        if int(self.config.port) == port and self._server is not None:
            return
        self.config.port = port
        self.api.config.save()
        self.portChanged.emit()
        self._restart_server()

    @Slot()
    def regenerateToken(self) -> None:
        self.config.token = secrets.token_urlsafe(32)
        self.api.config.save()
        self.tokenChanged.emit()
        if self._server is not None:
            self._server.update_token(self.config.token)
        self._write_bridge_file()
        self._set_status(f"已在 {DEFAULT_HOST}:{self.port} 重新生成令牌")

    @Slot(result=bool)
    def copyToken(self) -> bool:
        clipboard = QGuiApplication.clipboard()
        if clipboard is None:
            return False
        clipboard.setText(self.config.token)
        return True

    @Slot()
    def restartServer(self) -> None:
        self._restart_server()

    def _start_server(self) -> None:
        if not self.config.enabled:
            self._set_status("HTTP 服务已关闭")
            return
        if self._service is None or self._invoker is None:
            self._set_status("桥接服务未初始化")
            return
        try:
            server = LoopbackServer(
                host=DEFAULT_HOST,
                port=int(self.config.port or DEFAULT_PORT),
                token=self.config.token,
                tools=self._service.catalog(),
                dispatch=self._invoker.call,
            )
            bound = server.start()
        except Exception as error:  # noqa: BLE001
            self._set_status(f"启动失败：{error}")
            return
        self._server = server
        self._bound_port = bound
        if bound != int(self.config.port):
            self.config.port = bound
            self.api.config.save()
        self.portChanged.emit()
        self._write_bridge_file()
        self._set_status(f"已在 {DEFAULT_HOST}:{bound} 等待 SecAgent")

    def _stop_server(self) -> None:
        server = self._server
        self._server = None
        if server is not None:
            server.stop()

    def _restart_server(self) -> None:
        self._stop_server()
        self._start_server()

    def _set_status(self, message: str) -> None:
        self._status = message
        self.statusChanged.emit()

    def _write_bridge_file(self) -> None:
        path = bridge_file_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "apiVersion": API_VERSION,
            "name": SERVICE_NAME,
            "pluginId": PLUGIN_ID,
            "host": DEFAULT_HOST,
            "port": self.port,
            "token": self.config.token,
        }
        temporary = path.with_suffix(".tmp")
        temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        temporary.replace(path)
        try:
            path.chmod(0o600)
            path.parent.chmod(0o700)
        except OSError:
            pass

    def _remove_bridge_file(self) -> None:
        path = bridge_file_path()
        try:
            if path.exists():
                path.unlink()
        except OSError:
            pass
