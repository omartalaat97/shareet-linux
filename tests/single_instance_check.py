"""Single instance in a snap: a second copy talks to the first one through a socket."""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

folder = tempfile.mkdtemp()
os.environ["XDG_RUNTIME_DIR"] = folder

from gi.repository import GLib  # noqa: E402
from shareet import single_instance  # noqa: E402

# Nobody listens yet: nothing answers.
assert single_instance.send("activate") is False
print("no copy running: ok")

# A socket file that nobody listens on (left by a crash) does not stop a new copy.
open(single_instance.socket_path(), "w").close()

received = []
listener = single_instance.Listener({
    "activate": lambda: received.append("activate"),
    "toggle-record": lambda: received.append("toggle-record"),
})
listener.start()


def run_loop_a_little():
    context = GLib.MainContext.default()
    while context.pending():
        context.iteration(False)


for command in ("activate", "toggle-record", "unknown-word", "toggle-record"):
    assert single_instance.send(command) is True
    run_loop_a_little()
assert received == ["activate", "toggle-record", "toggle-record"], received
print("commands reach the running copy, unknown words are ignored: ok")

listener.stop()
assert not os.path.exists(single_instance.socket_path())
assert single_instance.send("activate") is False
print("socket removed on stop: ok")

# The App chooses a non-unique application in a snap and a normal one elsewhere.
from gi.repository import Gio  # noqa: E402
from shareet.app import App  # noqa: E402

os.environ.pop("SNAP", None)
assert App().get_flags() == Gio.ApplicationFlags.FLAGS_NONE
os.environ["SNAP"] = "/snap/shareet/x1"
assert App().get_flags() == Gio.ApplicationFlags.NON_UNIQUE
print("application flags: ok")

# --toggle and --pause: sent to the running copy; an error when none runs.
app = App()
options = GLib.VariantDict.new(None)
assert app.handle_local_options_in_snap(options) == -1  # no copy: this one starts
options.insert_value("toggle", GLib.Variant("b", True))
assert app.handle_local_options_in_snap(options) == 1   # no copy to toggle
listener = single_instance.Listener({"toggle-record": lambda: received.append("from --toggle")})
listener.start()
assert app.handle_local_options_in_snap(options) == 0
run_loop_a_little()
assert received[-1] == "from --toggle", received
listener.stop()
print("--toggle: ok")
