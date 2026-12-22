"""Icon in the GNOME top bar, with a menu.

This talks D-Bus directly (StatusNotifierItem + dbusmenu), so no AppIndicator
library is needed. The desktop must run an indicator host: on Ubuntu that is the
"AppIndicator and KStatusNotifierItem Support" extension, which is on by default.
Without a host the tray is simply off.
"""

import os

from gi.repository import Gio, GLib

from shareet import APP_ID
from shareet.i18n import tr

# In a snap the desktop cannot see the icon theme inside it, so the item says where it is.
ICON_FOLDER = os.path.join(os.environ["SNAP"], "share", "icons") if os.environ.get("SNAP") else ""

WATCHER_NAME = "org.kde.StatusNotifierWatcher"
WATCHER_PATH = "/StatusNotifierWatcher"
ITEM_PATH = "/StatusNotifierItem"
MENU_PATH = "/MenuBar"

ICON_IDLE = APP_ID + "-symbolic"   # one colour, the panel paints it to fit the theme
ICON_RECORDING = APP_ID            # the full-colour logo, so recording is easy to see

ITEM_XML = """
<node>
  <interface name="org.kde.StatusNotifierItem">
    <property name="Category" type="s" access="read"/>
    <property name="Id" type="s" access="read"/>
    <property name="Title" type="s" access="read"/>
    <property name="Status" type="s" access="read"/>
    <property name="WindowId" type="u" access="read"/>
    <property name="IconName" type="s" access="read"/>
    <property name="IconThemePath" type="s" access="read"/>
    <property name="ItemIsMenu" type="b" access="read"/>
    <property name="Menu" type="o" access="read"/>
    <method name="Activate"><arg type="i" direction="in"/><arg type="i" direction="in"/></method>
    <method name="SecondaryActivate"><arg type="i" direction="in"/><arg type="i" direction="in"/></method>
    <method name="ContextMenu"><arg type="i" direction="in"/><arg type="i" direction="in"/></method>
    <method name="Scroll"><arg type="i" direction="in"/><arg type="s" direction="in"/></method>
    <signal name="NewIcon"/>
    <signal name="NewStatus"><arg type="s"/></signal>
  </interface>
</node>
"""

MENU_XML = """
<node>
  <interface name="com.canonical.dbusmenu">
    <property name="Version" type="u" access="read"/>
    <property name="TextDirection" type="s" access="read"/>
    <property name="Status" type="s" access="read"/>
    <method name="GetLayout">
      <arg type="i" direction="in"/><arg type="i" direction="in"/><arg type="as" direction="in"/>
      <arg type="u" direction="out"/><arg type="(ia{sv}av)" direction="out"/>
    </method>
    <method name="GetGroupProperties">
      <arg type="ai" direction="in"/><arg type="as" direction="in"/>
      <arg type="a(ia{sv})" direction="out"/>
    </method>
    <method name="GetProperty">
      <arg type="i" direction="in"/><arg type="s" direction="in"/><arg type="v" direction="out"/>
    </method>
    <method name="Event">
      <arg type="i" direction="in"/><arg type="s" direction="in"/><arg type="v" direction="in"/><arg type="u" direction="in"/>
    </method>
    <method name="AboutToShow"><arg type="i" direction="in"/><arg type="b" direction="out"/></method>
    <signal name="LayoutUpdated"><arg type="u"/><arg type="i"/></signal>
  </interface>
</node>
"""


class Tray:
    def __init__(self, on_show, on_toggle_record, on_toggle_pause,
                 on_open_folder, on_settings, on_language, on_quit):
        self.callbacks = {
            "show": on_show, "record": on_toggle_record, "pause": on_toggle_pause,
            "folder": on_open_folder, "settings": on_settings,
            "language": on_language, "quit": on_quit,
        }
        self.recording = False
        self.paused = False
        self.revision = 1
        self.items = []          # [(id, key, label)]; key "" is a separator
        self.registered = False
        self.available = False   # true while an indicator host is running

        self.bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        # A Flatpak may only own names that start with its app id; elsewhere the usual KDE name is used.
        if os.path.exists("/.flatpak-info"):
            self.service_name = "%s.StatusNotifierItem-%d" % (APP_ID, os.getpid())
        else:
            self.service_name = "org.kde.StatusNotifierItem-%d-1" % os.getpid()
        self._build_items()
        self._export_objects()
        Gio.bus_own_name_on_connection(
            self.bus, self.service_name, Gio.BusNameOwnerFlags.NONE, None, None)
        # Called now if the host is already running, and again when it starts later.
        Gio.bus_watch_name_on_connection(
            self.bus, WATCHER_NAME, Gio.BusNameWatcherFlags.NONE,
            self._host_appeared, self._host_vanished)

    # --- the menu content --------------------------------------------------

    def _build_items(self):
        entries = [("show", tr("show"))]
        entries.append(("record", tr("stop") if self.recording else tr("record")))
        if self.recording:
            entries.append(("pause", tr("resume") if self.paused else tr("pause")))
        entries.append(("", ""))
        entries.append(("folder", tr("open_folder")))
        entries.append(("settings", tr("settings")))
        entries.append(("language", tr("language")))
        entries.append(("", ""))
        entries.append(("quit", tr("quit")))
        self.items = []
        for number, (key, label) in enumerate(entries, start=1):
            self.items.append((number, key, label))

    @staticmethod
    def _item_properties(key, label):
        if key == "":
            return {"type": GLib.Variant("s", "separator")}
        return {"label": GLib.Variant("s", label), "enabled": GLib.Variant("b", True),
                "visible": GLib.Variant("b", True)}

    def _layout(self):
        """Root item 0 with every menu entry as a child (the shape dbusmenu expects)."""
        children = []
        for number, key, label in self.items:
            children.append(GLib.Variant("(ia{sv}av)", (number, self._item_properties(key, label), [])))
        return (0, {"children-display": GLib.Variant("s", "submenu")}, children)

    # --- D-Bus objects -----------------------------------------------------

    def _export_objects(self):
        item_info = Gio.DBusNodeInfo.new_for_xml(ITEM_XML).interfaces[0]
        menu_info = Gio.DBusNodeInfo.new_for_xml(MENU_XML).interfaces[0]
        self.bus.register_object(ITEM_PATH, item_info, self._item_call, self._item_property, None)
        self.bus.register_object(MENU_PATH, menu_info, self._menu_call, self._menu_property, None)

    def _item_property(self, _connection, _sender, _path, _interface, name):
        values = {
            "Category": GLib.Variant("s", "ApplicationStatus"),
            "Id": GLib.Variant("s", "shareet"),
            "Title": GLib.Variant("s", "Shareet"),
            "Status": GLib.Variant("s", "Active"),
            "WindowId": GLib.Variant("u", 0),
            "IconName": GLib.Variant("s", ICON_RECORDING if self.recording else ICON_IDLE),
            "IconThemePath": GLib.Variant("s", ICON_FOLDER),
            "ItemIsMenu": GLib.Variant("b", False),
            "Menu": GLib.Variant("o", MENU_PATH),
        }
        return values.get(name)

    def _item_call(self, _connection, _sender, _path, _interface, method, _parameters, invocation):
        if method == "Activate":
            GLib.idle_add(self._run, "show")  # a left click opens the bar
        invocation.return_value(None)

    def _menu_property(self, _connection, _sender, _path, _interface, name):
        values = {
            "Version": GLib.Variant("u", 3),
            "TextDirection": GLib.Variant("s", "ltr"),
            "Status": GLib.Variant("s", "normal"),
        }
        return values.get(name)

    def _menu_call(self, _connection, _sender, _path, _interface, method, parameters, invocation):
        if method == "GetLayout":
            invocation.return_value(GLib.Variant("(u(ia{sv}av))", (self.revision, self._layout())))
        elif method == "GetGroupProperties":
            rows = []
            for number, key, label in self.items:
                rows.append((number, self._item_properties(key, label)))
            invocation.return_value(GLib.Variant("(a(ia{sv}))", (rows,)))
        elif method == "GetProperty":
            number, name = parameters.unpack()
            invocation.return_value(GLib.Variant("(v)", (self._find_property(number, name),)))
        elif method == "Event":
            number, event, _data, _time = parameters.unpack()
            if event == "clicked":
                self._click(number)
            invocation.return_value(None)
        elif method == "AboutToShow":
            invocation.return_value(GLib.Variant("(b)", (False,)))
        else:
            invocation.return_value(None)

    def _find_property(self, number, name):
        for item_number, key, label in self.items:
            if item_number == number:
                return self._item_properties(key, label).get(name, GLib.Variant("s", ""))
        return GLib.Variant("s", "")

    def _click(self, number):
        for item_number, key, _label in self.items:
            if item_number == number and key:
                GLib.idle_add(self._run, key)

    def _run(self, key):
        self.callbacks[key]()
        return False

    # --- talking to the panel ----------------------------------------------

    def _host_appeared(self, connection, _name, _owner):
        self.available = True
        self.bus.call(
            WATCHER_NAME, WATCHER_PATH, WATCHER_NAME, "RegisterStatusNotifierItem",
            GLib.Variant("(s)", (self.service_name,)), None, Gio.DBusCallFlags.NONE, -1, None,
            self._registered)

    def _registered(self, bus, result):
        try:
            bus.call_finish(result)
            self.registered = True
        except GLib.Error as error:
            print("Tray: could not register:", error.message)

    def _host_vanished(self, _connection, _name):
        self.available = False
        self.registered = False

    def update(self, recording, paused):
        """Call after any change of state or language: the menu and icon follow."""
        self.recording = recording
        self.paused = paused
        self._build_items()
        self.revision += 1
        self.bus.emit_signal(None, MENU_PATH, "com.canonical.dbusmenu", "LayoutUpdated",
                             GLib.Variant("(ui)", (self.revision, 0)))
        self.bus.emit_signal(None, ITEM_PATH, "org.kde.StatusNotifierItem", "NewIcon", None)
