# Hand gestures: MediaPipe finds the hand, dollarpy recognizes the movement.
# Same idea as the midterm, now with five gestures:
#   submit (swipe), next (circle), switch (Z), login (square), logout (triangle)

import json
import math
import os
import time

import cv2
import mediapipe as mp
from dollarpy import Recognizer, Template, Point

import config

mp_hands = mp.solutions.hands
mp_drawing = mp.solutions.drawing_utils


def distance(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def size_of(points):
    """Width or height of the area covered by the movement (the bigger one)."""
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    return max(max(xs) - min(xs), max(ys) - min(ys))


class Segmenter:
    """Cuts the stream of hand positions into separate gestures.
    A gesture starts when the hand moves fast and ends when the hand is still
    (or disappears) for a short time."""

    def __init__(self):
        self.recording = False
        self.points = []
        self.previous = None
        self.still_count = 0
        self.lost_count = 0
        self.ignore_until = 0.0

    def in_cooldown(self, now=None):
        if now is None:
            now = time.time()
        return now < self.ignore_until

    def update(self, point, now=None):
        """point is (x, y) or None when no hand is visible.
        Returns a list of points when a gesture has just finished, otherwise None."""
        if now is None:
            now = time.time()

        if self.in_cooldown(now):
            self.previous = point
            return None

        if point is None:
            self.previous = None
            if self.recording:
                self.lost_count += 1
                if self.lost_count >= config.LOST_FRAMES:
                    return self.finish(now)
            return None

        self.lost_count = 0
        previous = self.previous
        self.previous = point
        speed = 0.0
        if previous is not None:
            speed = distance(previous, point)

        if not self.recording:
            if previous is not None and speed > config.START_SPEED:
                self.recording = True
                self.points = [previous, point]
                self.still_count = 0
            return None

        self.points.append(point)
        if speed < config.STOP_SPEED:
            self.still_count += 1
        else:
            self.still_count = 0
        if self.still_count >= config.STILL_FRAMES or len(self.points) >= config.MAX_POINTS:
            return self.finish(now)
        return None

    def finish(self, now):
        points = self.points
        if 0 < self.still_count < len(points):
            points = points[:-self.still_count]      # remove the still part at the end
        self.recording = False
        self.points = []
        self.still_count = 0
        self.lost_count = 0
        if len(points) < config.MIN_POINTS or size_of(points) < config.MIN_SIZE:
            return None                              # too small, probably not a gesture
        self.ignore_until = now + config.COOLDOWN
        return points


def load_templates():
    """Returns a dictionary: gesture name -> list of recorded samples."""
    if not os.path.exists(config.TEMPLATES_FILE):
        return {}
    with open(config.TEMPLATES_FILE) as f:
        return json.load(f)


def save_templates(templates):
    with open(config.TEMPLATES_FILE, "w") as f:
        json.dump(templates, f)


def resample(points, n=64):
    """Spreads n points evenly along the path (so the speed of the hand does not matter)."""
    lengths = [0.0]
    for i in range(1, len(points)):
        lengths.append(lengths[-1] + distance(points[i - 1], points[i]))
    total = lengths[-1]
    if total == 0:
        return list(points)
    result = []
    j = 1
    for k in range(n):
        target = total * k / (n - 1)
        while j < len(points) - 1 and lengths[j] < target:
            j += 1
        span = lengths[j] - lengths[j - 1]
        u = 0.0 if span == 0 else (target - lengths[j - 1]) / span
        result.append((points[j - 1][0] + (points[j][0] - points[j - 1][0]) * u,
                       points[j - 1][1] + (points[j][1] - points[j - 1][1]) * u))
    return result


def corner_strength(points):
    """How sharply the path turns at its three sharpest corners (average, in degrees).
    A circle has no corners (about 30 degrees), a square has sharp ones (60 degrees or more)."""
    pts = resample(points, 64)
    step = 3
    turns = []
    for i in range(step, len(pts) - step):
        a = math.atan2(pts[i][1] - pts[i - step][1], pts[i][0] - pts[i - step][0])
        b = math.atan2(pts[i + step][1] - pts[i][1], pts[i + step][0] - pts[i][0])
        diff = abs(math.degrees(b - a)) % 360
        turns.append((min(diff, 360 - diff), i))
    turns.sort(reverse=True)
    peaks = []
    for value, index in turns:                  # pick the sharpest corners that are not neighbours
        if all(abs(index - other[1]) >= 8 for other in peaks):
            peaks.append((value, index))
        if len(peaks) == 3:
            break
    values = [p[0] for p in peaks] + [0.0] * (3 - len(peaks))
    return sum(values) / 3


def circle_or_square(points, name, templates):
    """A circle and a square look alike to dollarpy. When the answer is one of them,
    decide again by counting corners, comparing with the examples you recorded."""
    if name not in ("next", "login") or "next" not in templates or "login" not in templates:
        return name
    circle_value = sum(corner_strength(s) for s in templates["next"]) / len(templates["next"])
    square_value = sum(corner_strength(s) for s in templates["login"]) / len(templates["login"])
    value = corner_strength(points)
    if abs(value - circle_value) <= abs(value - square_value):
        return "next"
    return "login"


def classify(points, templates):
    """Compares the movement with all recorded templates using dollarpy.
    Returns (gesture name, score) or (None, score) if nothing matches well."""
    # New Template objects are built every time because dollarpy changes the
    # lists it is given while it works.
    template_list = []
    for name, samples in templates.items():
        for sample in samples:
            template_list.append(Template(name, [Point(x, y, 1) for x, y in sample]))
    if not template_list:
        return None, 0.0
    movement = [Point(x, y, 1) for x, y in points]
    try:
        name, score = Recognizer(template_list).recognize(movement)
    except Exception:
        return None, 0.0
    if name is None or score < config.MIN_SCORE:
        return None, score
    return circle_or_square(points, name, templates), score


def create_hands():
    return mp_hands.Hands(static_image_mode=False,     # video mode (faster than image mode)
                          max_num_hands=1,
                          model_complexity=0,         # lightest model
                          min_detection_confidence=0.6,
                          min_tracking_confidence=0.5)


def find_hand_point(frame, rgb, hands):
    """Finds the hand. Returns (x, y) between 0 and 1, or None. Draws the hand on frame."""
    results = hands.process(rgb)
    if results.multi_hand_landmarks:
        hand = results.multi_hand_landmarks[0]
        mp_drawing.draw_landmarks(frame, hand, mp_hands.HAND_CONNECTIONS)
        landmark = hand.landmark[config.TRACK_LANDMARK]
        return (landmark.x, landmark.y)
    return None


def draw_text(frame, text, y, color=(255, 255, 255)):
    cv2.putText(frame, text, (10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 0), 4)
    cv2.putText(frame, text, (10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)


def draw_trail(frame, points):
    height, width = frame.shape[:2]
    for i in range(1, len(points)):
        a = (int(points[i - 1][0] * width), int(points[i - 1][1] * height))
        b = (int(points[i][0] * width), int(points[i][1] * height))
        cv2.line(frame, a, b, (0, 255, 255), 3)
