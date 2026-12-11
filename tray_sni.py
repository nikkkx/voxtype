#!/usr/bin/env python3
"""Native KDE StatusNotifierItem tray icon for WhisperFlow (no XEmbed square)."""

import os
import signal
import subprocess
import sys
from pathlib import Path

import dbus
import dbus.mainloop.glib
import dbus.service
from gi.repository import GLib

CONFIG_FILE = Path.home() / ".config" / "whisperflow" / "config.json"
SNI_IFACE = "org.kde.StatusNotifierItem"
PROPS_IFACE = "org.freedesktop.DBus.Properties"


class WhisperFlowSNI(dbus.service.Object):
    def __init__(self, bus, bus_name, parent_pid: int):
        super().__init__(bus_name, "/StatusNotifierItem")
        self.bus = bus
        self.parent_pid = parent_pid
        self.recording = False
        self._props = {
            "Category": "ApplicationStatus",
            "Id": "whisperflow",
            "Title": "WhisperFlow",
            "Status": "Active",
            "IconName": "audio-input-microphone",
            "OverlayIconName": "",
            "AttentionIconName": "",
            "ItemIsMenu": False,
            "ToolTip": dbus.Struct(
                ("audio-input-microphone", dbus.Array([], signature="(iiay)"), "WhisperFlow (Ready)", "Hold Right Alt to speak"),
                signature="sa(iiay)ss",
            ),
        }

    @dbus.service.method(PROPS_IFACE, in_signature="ss", out_signature="v")
    def Get(self, interface, prop):
        if interface == SNI_IFACE and prop in self._props:
            return self._props[prop]
        raise dbus.exceptions.DBusException(f"Unknown property {interface}.{prop}")

    @dbus.service.method(PROPS_IFACE, in_signature="s", out_signature="a{sv}")
    def GetAll(self, interface):
        if interface == SNI_IFACE:
            return dbus.Dictionary(self._props, signature="sv")
        return dbus.Dictionary({}, signature="sv")

    @dbus.service.signal(SNI_IFACE)
    def NewIcon(self):
        pass

    @dbus.service.signal(SNI_IFACE)
    def NewToolTip(self):
        pass

    @dbus.service.signal(SNI_IFACE, signature="s")
    def NewStatus(self, status):
        pass

    @dbus.service.method(SNI_IFACE, in_signature="ii", out_signature="")
    def Activate(self, x, y):
        subprocess.Popen(["xdg-open", str(CONFIG_FILE)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    @dbus.service.method(SNI_IFACE, in_signature="ii", out_signature="")
    def SecondaryActivate(self, x, y):
        pass

    @dbus.service.method(SNI_IFACE, in_signature="is", out_signature="")
    def Scroll(self, delta, orientation):
        pass

    @dbus.service.method(SNI_IFACE, in_signature="ii", out_signature="")
    def ContextMenu(self, x, y):
        self.Activate(x, y)

    def set_recording(self, recording: bool):
        if self.recording == recording:
            return
        self.recording = recording
        icon_name = "media-record" if recording else "audio-input-microphone"
        title = "WhisperFlow: Recording..." if recording else "WhisperFlow (Ready)"
        sub = "Release Right Alt to transcribe" if recording else "Hold Right Alt to speak"
        self._props["IconName"] = icon_name
        self._props["ToolTip"] = dbus.Struct(
            (icon_name, dbus.Array([], signature="(iiay)"), title, sub),
            signature="sa(iiay)ss",
        )
        self.NewIcon()
        self.NewToolTip()


def main():
    dbus.mainloop.glib.DBusGMainLoop(set_as_default=True)
    bus = dbus.SessionBus()
    service_name = f"org.kde.StatusNotifierItem-{os.getpid()}-1"
    bus_name = dbus.service.BusName(service_name, bus)
    parent_pid = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    sni = WhisperFlowSNI(bus, bus_name, parent_pid)

    watcher = bus.get_object("org.kde.StatusNotifierWatcher", "/StatusNotifierWatcher")
    watcher_iface = dbus.Interface(watcher, "org.kde.StatusNotifierWatcher")
    watcher_iface.RegisterStatusNotifierItem(service_name)

    loop = GLib.MainLoop()

    def on_stdin(source, condition):
        if condition & (GLib.IO_HUP | GLib.IO_ERR):
            loop.quit()
            return False
        line = source.readline()
        if not line:
            loop.quit()
            return False
        cmd = line.strip().lower()
        if cmd == "rec":
            sni.set_recording(True)
        elif cmd == "idle":
            sni.set_recording(False)
        elif cmd == "quit":
            loop.quit()
            return False
        return True

    GLib.io_add_watch(sys.stdin, GLib.IO_IN | GLib.IO_HUP | GLib.IO_ERR, on_stdin)
    signal.signal(signal.SIGTERM, lambda *_: loop.quit())
    loop.run()


if __name__ == "__main__":
    main()
