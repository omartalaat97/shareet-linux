import os
import sys

from shareet.app import App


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
