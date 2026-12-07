# Listens to reacTIVision (TUIO messages over UDP).
# For every marker it keeps: letter, position (x, y), rotation angle and rotation section.
#
# reacTIVision sends these TUIO messages for every camera frame:
#   alive -> the session ids of all markers that are visible now
#   set   -> session id, marker id, x, y, angle (radians), ... for one marker
#   fseq  -> end of the frame

import math
import threading
import time

from pythonosc.dispatcher import Dispatcher
from pythonosc.osc_server import BlockingOSCUDPServer

import config
import settings_store

SECTION_CENTERS = [60, 180, 300]       # three sections of 120 degrees: 0-120, 120-240, 240-360


def marker_to_letter(marker_id):
    # Marker 0 = A, marker 1 = B, ... marker 25 = Z. Other markers are ignored.
    if 0 <= marker_id <= 25:
        return chr(ord("A") + marker_id)
    return None


def circular_distance(a, b):
    d = abs(a - b) % 360
    return min(d, 360 - d)


def pick_section(angle, previous):
    """Returns 0, 1 or 2. The marker stays in its section until the angle is clearly
    inside another one, so the content does not flicker near the 120 degree borders."""
    if previous is not None:
        if circular_distance(angle, SECTION_CENTERS[previous]) <= 60 + config.SECTION_MARGIN_DEGREES:
            return previous
    best = 0
    for i in range(3):
        if circular_distance(angle, SECTION_CENTERS[i]) < circular_distance(angle, SECTION_CENTERS[best]):
            best = i
    return best


class MarkerTracker:
    def __init__(self, on_letters, on_markers):
        self.on_letters = on_letters       # called with the word, for example "CAT"
        self.on_markers = on_markers       # called with the list of markers
        self.objects = {}                  # session id -> marker information
        self.last_word = ""
        self.candidate = ""
        self.candidate_count = 0
        self.dirty = False
        self.last_emit = 0.0
        self.offset = settings_store.get("rotation_offset", 0.0)

    # ---------- reading the TUIO messages ----------
    def handle(self, address, *args):
        if len(args) == 0:
            return
        command = args[0]
        if command == "alive":
            alive_ids = set(args[1:])
            for session_id in list(self.objects.keys()):
                if session_id not in alive_ids:
                    del self.objects[session_id]       # marker disappeared
                    self.dirty = True
        elif command == "set":
            session_id, marker_id, x, y, angle = args[1], args[2], args[3], args[4], args[5]
            obj = self.objects.get(session_id)
            if obj is None:
                obj = {"id": marker_id, "c": math.cos(angle), "s": math.sin(angle), "section": None}
                self.objects[session_id] = obj
            else:
                a = config.ANGLE_SMOOTHING          # smooth the angle with its cosine and sine
                obj["c"] += a * (math.cos(angle) - obj["c"])
                obj["s"] += a * (math.sin(angle) - obj["s"])
            obj["id"] = marker_id
            obj["x"] = x
            obj["y"] = y
            self.dirty = True
        elif command == "fseq":
            self.end_of_frame()

    # ---------- angles ----------
    def direction_angle(self, obj):
        """Smoothed angle in degrees (0 to 360), turning the right way, before the zero point."""
        degrees = math.degrees(math.atan2(obj["s"], obj["c"]))
        if not config.ROTATION_CLOCKWISE:
            degrees = -degrees
        return degrees % 360

    def adjusted_angle(self, obj):
        return (self.direction_angle(obj) - self.offset) % 360

    def calibrate_zero(self):
        """Uses the angle of the left-most marker as the new 0 degrees. Returns the offset or None."""
        found = [o for o in self.objects.values() if marker_to_letter(o["id"]) is not None]
        if not found:
            return None
        found.sort(key=lambda o: o["x"])
        self.offset = self.direction_angle(found[0])
        settings_store.put("rotation_offset", self.offset)
        self.dirty = True
        return self.offset

    # ---------- results ----------
    def snapshot(self):
        markers = []
        for obj in self.objects.values():
            letter = marker_to_letter(obj["id"])
            if letter is None:
                continue
            angle = self.adjusted_angle(obj)
            obj["section"] = pick_section(angle, obj["section"])
            x = 1 - obj["x"] if config.TABLE_FLIP_X else obj["x"]
            y = 1 - obj["y"] if config.TABLE_FLIP_Y else obj["y"]
            markers.append({"id": obj["id"], "letter": letter, "x": round(x, 4), "y": round(y, 4),
                            "angle": round(angle, 1), "section": obj["section"]})
        markers.sort(key=lambda m: m["x"])
        return markers

    def end_of_frame(self):
        # 1. the word, from left to right
        found = []
        for obj in self.objects.values():
            letter = marker_to_letter(obj["id"])
            if letter is not None:
                found.append((obj["x"], letter))
        found.sort()
        if config.FLIP_LETTER_ORDER:
            found.reverse()
        word = "".join(letter for x, letter in found)
        if word == self.candidate:
            self.candidate_count += 1
        else:
            self.candidate = word
            self.candidate_count = 1
        if self.candidate_count >= config.STABLE_FRAMES and word != self.last_word:
            self.last_word = word
            self.on_letters(word)

        # 2. the live marker list (not more often than MARKER_SEND_HZ)
        now = time.time()
        if self.dirty and now - self.last_emit >= 1.0 / config.MARKER_SEND_HZ:
            self.last_emit = now
            self.dirty = False
            markers = self.snapshot()
            self.on_markers(markers)

    def start(self):
        dispatcher = Dispatcher()
        dispatcher.map("/tuio/2Dobj", self.handle)
        server = BlockingOSCUDPServer(("127.0.0.1", config.TUIO_PORT), dispatcher)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        print("Listening for reacTIVision (TUIO) on port", config.TUIO_PORT)
