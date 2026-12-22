import os
import sys

from shareet import settings as settings_file


def use_xwayland_if_wanted():
    """GNOME on Wayland cannot place a window or tell where it is. XWayland can, so with
    "Remember the capsule position" on, Shareet starts there. This must happen before GTK loads."""
    if os.environ.get("GDK_BACKEND") or not os.environ.get("DISPLAY"):
        return
    if settings_file.load()["xwayland"]:
        os.environ["GDK_BACKEND"] = "x11"


use_xwayland_if_wanted()
from shareet.app import App  # noqa: E402 (GTK must load after the backend is chosen)


def log_to_file():
    """Started from the menu, the output goes nowhere. Keep it in a file, for problems like a stuck stop."""
    if sys.stdout is not None and sys.stdout.isatty():
        return
    state = os.environ.get("XDG_STATE_HOME") or os.path.join(os.path.expanduser("~"), ".local", "state")
    os.makedirs(os.path.join(state, "shareet"), exist_ok=True)
    log = open(os.path.join(state, "shareet", "shareet.log"), "a", buffering=1, encoding="utf-8")
    sys.stdout = sys.stderr = log


log_to_file()
sys.exit(App().run(sys.argv))
