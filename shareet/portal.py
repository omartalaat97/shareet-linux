"""Talk to the XDG desktop portal (ScreenCast and GlobalShortcuts) over D-Bus.

The portal works with "requests": we call a method, then wait for a Response
signal that carries the answer. These calls block (the user may be looking at
a picker dialog), so run them in a worker thread, never in the GTK thread.
"""

import threading
import uuid

from gi.repository import Gio, GLib

PORTAL_NAME = "org.freedesktop.portal.Desktop"
PORTAL_PATH = "/org/freedesktop/portal/desktop"
REQUEST_INTERFACE = "org.freedesktop.portal.Request"
SESSION_INTERFACE = "org.freedesktop.portal.Session"

SOURCE_MONITOR = 1
SOURCE_WINDOW = 2
CURSOR_HIDDEN = 1
CURSOR_EMBEDDED = 2


class PortalCancelled(Exception):
    """The user closed the portal dialog."""


class PortalError(Exception):
    """The portal answered with an error, or does not offer the feature."""


def _token():
    return "shareet_" + uuid.uuid4().hex[:12]


class Portal:
    """Shared plumbing: one call that waits for the Response signal."""

    def __init__(self):
        self.bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        # The request path contains our unique bus name without ":" and with "_".
        self.sender = self.bus.get_unique_name()[1:].replace(".", "_")

    def call(self, interface, method, arguments, options):
        """Call a portal method. `arguments` is a list of (type, value) pairs;
        `options` is the last a{sv} argument. Returns the Response results."""
        token = _token()
        options = dict(options, handle_token=GLib.Variant("s", token))
        request_path = "%s/request/%s/%s" % (PORTAL_PATH, self.sender, token)

        answer = {}
        done = threading.Event()

        def on_response(_connection, _sender, _path, _interface, _signal, parameters, _data):
            answer["code"], answer["results"] = parameters.unpack()
            done.set()

        # Subscribe first, so a fast answer cannot be missed.
        subscription = self.bus.signal_subscribe(
            PORTAL_NAME, REQUEST_INTERFACE, "Response", request_path, None,
            Gio.DBusSignalFlags.NONE, on_response, None)
        try:
            types = "".join(kind for kind, _ in arguments) + "a{sv}"
            values = [value for _, value in arguments] + [options]
            self._call_sync(interface, method, GLib.Variant("(%s)" % types, tuple(values)))
            done.wait()
        finally:
            self.bus.signal_unsubscribe(subscription)

        if answer["code"] == 1:
            raise PortalCancelled()
        if answer["code"] != 0:
            raise PortalError("The portal request failed (code %d)." % answer["code"])
        return answer["results"]

    def _call_sync(self, interface, method, parameters, fd_list=None):
        try:
            return self.bus.call_with_unix_fd_list_sync(
                PORTAL_NAME, PORTAL_PATH, interface, method, parameters, None,
                Gio.DBusCallFlags.NONE, -1, fd_list, None)
        except GLib.Error as error:
            raise PortalError(error.message)

    def get_property(self, interface, name):
        try:
            reply = self.bus.call_sync(
                PORTAL_NAME, PORTAL_PATH, "org.freedesktop.DBus.Properties", "Get",
                GLib.Variant("(ss)", (interface, name)), None, Gio.DBusCallFlags.NONE, -1, None)
        except GLib.Error:
            return None  # the portal does not have this interface
        return reply.unpack()[0]


class ScreenCast(Portal):
    """One screen-sharing session: pick a source, then read it from PipeWire."""

    INTERFACE = "org.freedesktop.portal.ScreenCast"

    def __init__(self):
        super().__init__()
        self.session = None
        self.pipewire_fd = None
        self.on_closed = None  # called (in the GTK thread) if the session ends by itself

    def available_cursor_modes(self):
        return self.get_property(self.INTERFACE, "AvailableCursorModes") or 0

    def open(self, source_type, show_pointer, restore_token=""):
        """Show the picker (unless the token is still valid) and open the stream.

        Returns a dict: node_id, size, position, restore_token.
        """
        results = self.call(self.INTERFACE, "CreateSession", [], {
            "session_handle_token": GLib.Variant("s", _token())})
        self.session = results["session_handle"]
        self.bus.signal_subscribe(
            PORTAL_NAME, SESSION_INTERFACE, "Closed", self.session, None,
            Gio.DBusSignalFlags.NONE, self._session_closed, None)

        if show_pointer:
            cursor_mode = CURSOR_EMBEDDED
        else:
            cursor_mode = CURSOR_HIDDEN
        options = {
            "types": GLib.Variant("u", source_type),
            "multiple": GLib.Variant("b", False),
            "cursor_mode": GLib.Variant("u", cursor_mode),
            "persist_mode": GLib.Variant("u", 2),  # remember until the user revokes it
        }
        if restore_token:
            options["restore_token"] = GLib.Variant("s", restore_token)
        self.call(self.INTERFACE, "SelectSources", [("o", self.session)], options)

        results = self.call(self.INTERFACE, "Start", [("o", self.session), ("s", "")], {})
        if not results.get("streams"):
            raise PortalError("The portal gave no video stream.")
        node_id, properties = results["streams"][0]

        reply, fd_list = self._call_sync(
            self.INTERFACE, "OpenPipeWireRemote",
            GLib.Variant("(oa{sv})", (self.session, {})))
        self.pipewire_fd = fd_list.get(reply.unpack()[0])

        return {
            "node_id": node_id,
            "size": properties.get("size"),          # (width, height) in logical pixels
            "position": properties.get("position"),  # (x, y) of a monitor
            "restore_token": results.get("restore_token", ""),
        }

    def _session_closed(self, *_args):
        if self.on_closed:
            GLib.idle_add(self.on_closed)

    def close(self):
        if self.session:
            self.on_closed = None
            try:
                self.bus.call_sync(
                    PORTAL_NAME, self.session, SESSION_INTERFACE, "Close", None, None,
                    Gio.DBusCallFlags.NONE, -1, None)
            except GLib.Error:
                pass  # already closed
            self.session = None


class GlobalShortcuts(Portal):
    """Ctrl+Alt+R and Ctrl+Alt+P, even when another window has the focus."""

    INTERFACE = "org.freedesktop.portal.GlobalShortcuts"

    def __init__(self, on_shortcut):
        super().__init__()
        self.on_shortcut = on_shortcut  # called in the GTK thread with a shortcut id

    def is_available(self):
        return self.get_property(self.INTERFACE, "version") is not None

    def bind(self, shortcuts):
        """shortcuts: list of (id, description, preferred trigger)."""
        results = self.call(self.INTERFACE, "CreateSession", [], {
            "session_handle_token": GLib.Variant("s", _token())})
        session = results["session_handle"]
        self.bus.signal_subscribe(
            PORTAL_NAME, self.INTERFACE, "Activated", PORTAL_PATH, None,
            Gio.DBusSignalFlags.NONE, self._activated, None)

        wanted = [
            (shortcut_id, {
                "description": GLib.Variant("s", description),
                "preferred_trigger": GLib.Variant("s", trigger)})
            for shortcut_id, description, trigger in shortcuts
        ]
        self.call(self.INTERFACE, "BindShortcuts",
                  [("o", session), ("a(sa{sv})", wanted), ("s", "")], {})

    def _activated(self, _connection, _sender, _path, _interface, _signal, parameters, _data):
        _session, shortcut_id, _timestamp, _options = parameters.unpack()
        GLib.idle_add(self.on_shortcut, shortcut_id)
