#!/usr/bin/env python3
"""Native KDE StatusNotifierItem tray icon for WhisperFlow with compact IconPixmap states."""

import os
import signal
import subprocess
import sys
from pathlib import Path

import dbus
import dbus.mainloop.glib
import dbus.service
from gi.repository import GLib
from PIL import Image, ImageDraw

CONFIG_FILE = Path.home() / ".config" / "whisperflow" / "config.json"
SNI_IFACE = "org.kde.StatusNotifierItem"
PROPS_IFACE = "org.freedesktop.DBus.Properties"


def _make_mic_pixmap(size: int, state: str) -> dbus.Struct:
    """Render a compact, well-padded mic icon as big-endian ARGB32 (iiay)."""
    scale = 4
    canvas = size * scale
    img = Image.new("RGBA", (canvas, canvas), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    if state == "rec":
        mic_color = (245, 70, 70, 255)
        stand_color = (245, 110, 110, 255)
    elif state == "busy":
        mic_color = (100, 185, 255, 255)
        stand_color = (150, 205, 255, 255)
    else:
        mic_color = (230, 234, 240, 235)
        stand_color = (205, 210, 218, 220)

    # Keep the mic compact (~52% height) centered inside the canvas so KDE panel doesn't blow it up
    cx = canvas / 2.0
    cy = canvas / 2.0
    s = canvas * 0.52

    # Mic capsule
    cap_w = s * 0.34
    cap_h = s * 0.50
    cap_top = cy - s * 0.46
    d.rounded_rectangle(
        (cx - cap_w / 2, cap_top, cx + cap_w / 2, cap_top + cap_h),
        radius=cap_w / 2,
        fill=mic_color,
    )

    # Cradle arc
    stroke = max(2, int(round(s * 0.09)))
    arc_rx = s * 0.32
    arc_top = cap_top + cap_h * 0.32
    arc_bot = cap_top + cap_h + s * 0.14
    d.arc(
        (cx - arc_rx, arc_top, cx + arc_rx, arc_bot),
        start=0,
        end=180,
        fill=stand_color,
        width=stroke,
    )

    # Stand stem and base
    stem_top = arc_bot - stroke * 0.2
    stem_bot = cy + s * 0.44
    d.line((cx, stem_top, cx, stem_bot), fill=stand_color, width=stroke)
    base_half = s * 0.22
    d.line((cx - base_half, stem_bot, cx + base_half, stem_bot), fill=stand_color, width=stroke)

    # Small recording dot in top-right corner when recording
    if state == "rec":
        dot_r = s * 0.14
        dx = cx + s * 0.36
        dy = cy - s * 0.36
        d.ellipse((dx - dot_r, dy - dot_r, dx + dot_r, dy + dot_r), fill=(255, 55, 55, 255))

    resized = img.resize((size, size), Image.LANCZOS)
    r, g, b, a = resized.split()
    argb = Image.merge("RGBA", (a, r, g, b)).tobytes()
    return dbus.Struct(
        (dbus.Int32(size), dbus.Int32(size), dbus.ByteArray(argb)),
        signature="iiay",
    )


def _make_pixmap_array(state: str) -> dbus.Array:
    return dbus.Array(
        [_make_mic_pixmap(22, state), _make_mic_pixmap(44, state)],
        signature="(iiay)",
    )


class WhisperFlowSNI(dbus.service.Object):
    def __init__(self, bus, bus_name, parent_pid: int):
        super().__init__(bus_name, "/StatusNotifierItem")
        self.bus = bus
        self.parent_pid = parent_pid
        self.state = "idle"
        self._pixmaps = {
            "idle": _make_pixmap_array("idle"),
            "rec": _make_pixmap_array("rec"),
            "busy": _make_pixmap_array("busy"),
        }
        self._props = {
            "Category": "ApplicationStatus",
            "Id": "whisperflow",
            "Title": "WhisperFlow",
            "Status": "Active",
            "IconName": "",
            "IconPixmap": self._pixmaps["idle"],
            "OverlayIconName": "",
            "AttentionIconName": "",
            "ItemIsMenu": False,
            "ToolTip": dbus.Struct(
                ("", self._pixmaps["idle"], "WhisperFlow (Ready)", "Hold Right Alt to speak"),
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

    def set_state(self, state: str):
        if state not in self._pixmaps:
            state = "idle"
        if self.state == state:
            return
        self.state = state
        pixmap = self._pixmaps[state]
        if state == "rec":
            title = "WhisperFlow: Recording..."
            sub = "Release Right Alt to transcribe"
        elif state == "busy":
            title = "WhisperFlow: Transcribing..."
            sub = "Converting speech to text"
        else:
            title = "WhisperFlow (Ready)"
            sub = "Hold Right Alt to speak"
        self._props["IconPixmap"] = pixmap
        self._props["ToolTip"] = dbus.Struct(
            ("", pixmap, title, sub),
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
        if cmd in ("rec", "idle", "busy"):
            sni.set_state(cmd)
        elif cmd == "quit":
            loop.quit()
            return False
        return True

    GLib.io_add_watch(sys.stdin, GLib.IO_IN | GLib.IO_HUP | GLib.IO_ERR, on_stdin)
    signal.signal(signal.SIGTERM, lambda *_: loop.quit())
    loop.run()


if __name__ == "__main__":
    main()
