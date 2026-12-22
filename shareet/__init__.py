"""Shareet for Linux: a small screen recorder for Wayland."""

import os

from . import migrate

migrate.run()  # old Laqta folders become Shareet folders, once

# The environment variable lets a test run a second copy next to the real one.
APP_ID = os.environ.get("SHAREET_APP_ID", "io.github.shareet")
VERSION = "0.1.0"

# GStreamer finds LADSPA plugins (RNNoise, for voice clean-up) through this variable.
# It must be set before GStreamer starts, and this file is the first one imported.
_plugin_dir = os.path.join(migrate.NEW_DATA, "ladspa")
os.environ["LADSPA_PATH"] = os.pathsep.join(
    [p for p in (os.environ.get("LADSPA_PATH"), _plugin_dir) if p])
