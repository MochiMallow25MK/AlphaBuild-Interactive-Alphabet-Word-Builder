# Saves small settings (rotation zero point, gaze calibration) in local_settings.json.

import json
import os
import threading

import config

_lock = threading.Lock()


def _read():
    if not os.path.exists(config.SETTINGS_FILE):
        return {}
    try:
        with open(config.SETTINGS_FILE) as f:
            return json.load(f)
    except ValueError:
        return {}


def get(key, default=None):
    with _lock:
        return _read().get(key, default)


def put(key, value):
    with _lock:
        data = _read()
        data[key] = value
        with open(config.SETTINGS_FILE, "w") as f:
            json.dump(data, f)
