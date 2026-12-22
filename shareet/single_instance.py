"""One running copy inside a snap, without owning a name on the D-Bus.

A normal install lets GApplication keep one copy running through a D-Bus name. The Snap
Store sends a snap that owns such a name to a manual review, so in a snap the application
is "non unique" and this file does the same job with a Unix socket in the runtime folder
of the snap:

- the running copy listens on the socket;
- a second start, `shareet --toggle` or `shareet --pause` connects, sends one word and exits.
"""

import os
import socket

from gi.repository import GLib

SOCKET_NAME = "shareet.sock"


def in_snap():
    return bool(os.environ.get("SNAP"))


def socket_path():
    # In a snap this folder is /run/user/<uid>/snap.shareet, which the snap may write to.
    return os.path.join(os.environ["XDG_RUNTIME_DIR"], SOCKET_NAME)


def send(command):
    """Send a command to the running copy. False when no copy answers."""
    client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    client.settimeout(2)
    try:
        client.connect(socket_path())
        client.sendall(command.encode())
    except OSError:
        return False
    finally:
        client.close()
    return True


class Listener:
    """Runs the function that belongs to each command a second copy sends."""

    def __init__(self, commands):
        self.commands = commands  # {"activate": function, "toggle-record": function, ...}
        self.server = None

    def start(self):
        path = socket_path()
        if os.path.exists(path):
            os.remove(path)  # nobody answered it, so it is left over from a crash
        self.server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.server.bind(path)
        self.server.listen(5)
        GLib.io_add_watch(self.server.fileno(), GLib.IO_IN, self._on_connection)

    def _on_connection(self, _fd, _condition):
        connection, _address = self.server.accept()
        with connection:
            connection.settimeout(1)
            try:
                command = connection.recv(100).decode().strip()
            except OSError:
                command = ""
        function = self.commands.get(command)
        if function:
            function()
        return True  # keep listening

    def stop(self):
        if self.server:
            self.server.close()
            self.server = None
            if os.path.exists(socket_path()):
                os.remove(socket_path())
