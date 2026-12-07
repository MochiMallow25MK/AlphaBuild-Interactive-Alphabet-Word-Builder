# The shared state of the running system (who is logged in, which round is running...).

import threading


class AppState:
    def __init__(self):
        self.lock = threading.RLock()
        self.current = None        # who is using the system: {"role", "id", "name", "token", "public"}
        self.session_id = None     # row in the sessions table
        self.round_id = None       # row in the rounds table (a round = a set of words)
        self.camera_ok = False
        self.markers = []          # latest markers (used for rotation calibration)


state = AppState()
