import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import RinUI


FluentPage {
    id: root
    title: qsTr("SecAgent 桥接")
    property string pluginId
    property var backend: PluginBackendBridge.get_backend(pluginId)

    ColumnLayout {
        Layout.fillWidth: true
        spacing: 4

        InfoBar {
            Layout.fillWidth: true
            title: qsTr("Local loopback only")
            text: qsTr("This plugin starts an HTTP JSON service on 127.0.0.1 so SecAgent can switch classes, edit the timetable, and change settings. It does not accept LAN connections.")
            severity: Severity.Info
        }

        SettingCard {
            Layout.fillWidth: true
            title: qsTr("Service status")
            description: backend ? backend.status : qsTr("Plugin backend is not ready")
            icon.name: "ic_fluent_plug_connected_20_regular"

            Button {
                text: qsTr("Restart")
                onClicked: if (backend) backend.restartServer()
            }
        }

        SettingCard {
            Layout.fillWidth: true
            title: qsTr("Listen port")
            description: qsTr("Default 18765. Only 127.0.0.1 is bound.")
            icon.name: "ic_fluent_usb_port_20_regular"

            SpinBox {
                from: 1024
                to: 65535
                editable: true
                value: backend ? backend.port : 18765
                onValueModified: if (backend) backend.setPort(value)
            }
        }

        SettingCard {
            Layout.fillWidth: true
            title: qsTr("Access token")
            description: qsTr("SecAgent reads ~/.class-widgets/secagent-bridge.json automatically. Copy this token only if you configure the connector manually.")
            icon.name: "ic_fluent_key_20_regular"

            RowLayout {
                spacing: 8
                TextField {
                    Layout.preferredWidth: 220
                    readOnly: true
                    echoMode: TextInput.Password
                    text: backend ? backend.token : ""
                }
                Button {
                    text: qsTr("Copy")
                    onClicked: if (backend) backend.copyToken()
                }
                Button {
                    text: qsTr("Regenerate")
                    onClicked: if (backend) backend.regenerateToken()
                }
            }
        }
    }
}
