# The controller connects everything: gestures, face login, logout, mood, gaze,
# calibration and enrolling faces. The webcam loop (vision.py) calls it for every picture.

import json
import threading
import time

import auth
import config
import database as db
import face_id
import gaze
import logger
from state import state


def public_user(role, record, method=None):
    """The information the web page may know about a user (no parent contact details)."""
    info = {"role": role, "id": record["id"], "name": record["full_name"],
            "photo": record.get("photo_path"), "login_method": method}
    if role == "child":
        info["color"] = record.get("favorite_color")
        info["gender"] = record.get("gender")
        info["hobby"] = record.get("hobby")
    return info


class Controller:
    def __init__(self, hub):
        self.hub = hub
        self.identifier = face_id.FaceIdentifier()
        self.expression = None             # set by server.py (ExpressionReader)
        self.mapper = gaze.GazeMapper()
        self.tracker = None                # set by server.py (MarkerTracker)
        self.scan = None                   # face login in progress
        self.calib = None                  # gaze calibration in progress
        self.enroll = None                 # face enrolment in progress
        self.last_mood_time = 0.0
        self.lock = threading.RLock()

    # ------------------------------------------------------------ gestures
    def on_gesture(self, name, score):
        with state.lock:
            current = state.current
        accepted = False
        if name == "login" and current is None:
            accepted = True
            self.start_face_login()
        elif name == "logout" and current is not None:
            accepted = True
            self.logout()
        elif name in ("submit", "next", "switch") and current is not None and current["role"] == "child":
            accepted = True
        if current is not None:
            logger.log_event("gesture", {"name": name, "score": round(score, 2), "accepted": accepted})
        self.hub.broadcast({"type": "gesture", "name": name, "accepted": accepted})

    # ------------------------------------------------------------ login and logout
    def start_face_login(self):
        if not self.identifier.is_ready():
            self.hub.broadcast({"type": "login_status", "status": "failed",
                                "message": "The face model is missing. Run download_models.py."})
            return
        with self.lock:
            self.scan = {"embeddings": [], "started": time.time()}
        self.hub.broadcast({"type": "login_status", "status": "scanning",
                            "message": "Looking for your face..."})

    def _users_with_faces(self):
        users = []
        for role, table in (("child", "children"), ("admin", "admins")):
            for row in db.query("SELECT * FROM " + table + " WHERE face_embeddings IS NOT NULL"):
                try:
                    embeddings = json.loads(row["face_embeddings"])
                except ValueError:
                    continue
                if embeddings:
                    users.append({"role": role, "id": row["id"], "name": row["full_name"],
                                  "embeddings": embeddings, "record": row})
        return users

    def _finish_scan(self):
        with self.lock:
            scan, self.scan = self.scan, None
        if not scan["embeddings"]:
            self._login_failed("I could not see a face. Look at the camera and try again.")
            return
        users = self._users_with_faces()
        user, score, second = face_id.best_match(scan["embeddings"], users)
        if user is None:
            logger.log_event("face_login_failed", {"score": round(score, 2)})
            self._login_failed("I do not know this face. Ask the teacher for help.")
            return
        self.login_user(user["role"], user["record"], "face")

    def _login_failed(self, message):
        self.hub.broadcast({"type": "login_status", "status": "failed", "message": message})

    def login_user(self, role, record, method):
        """Starts a session for a child or an admin and tells the web page."""
        with state.lock:
            had_user = state.current is not None
        if had_user:
            self.logout(announce=False)
        session_id = logger.start_session(role, record["id"], method)
        token = auth.new_token(role, record["id"])
        info = public_user(role, record, method)
        with state.lock:
            state.current = {"role": role, "id": record["id"], "name": record["full_name"],
                             "token": token, "public": info}
            state.session_id = session_id
            state.round_id = None
        logger.log_event("login", {"method": method})
        self.mapper.smooth = None
        self.hub.broadcast({"type": "login_status", "status": "success", "user": info, "token": token,
                            "message": "Welcome, " + record["full_name"] + "!"})
        return token

    def logout(self, announce=True):
        with state.lock:
            current, session_id, round_id = state.current, state.session_id, state.round_id
            state.current, state.session_id, state.round_id = None, None, None
        if current is None:
            return
        if round_id:
            logger.close_round(round_id)
        if session_id:
            db.execute("INSERT INTO events (session_id, user_role, user_id, event_type) VALUES (%s, %s, %s, 'logout')",
                       (session_id, current["role"], current["id"]))
            logger.end_session(session_id)
        auth.drop_token(current["token"])
        with self.lock:
            self.scan = None
        if announce:
            self.hub.broadcast({"type": "logout"})

    # ------------------------------------------------------------ messages from the web page
    def on_client_message(self, msg):
        kind = msg.get("type")
        with state.lock:
            current, session_id = state.current, state.session_id
        if kind == "request_login" and current is None:
            self.start_face_login()
        elif kind == "logout":
            self.logout()
        if current is None:
            return
        if kind == "event":
            logger.log_event(str(msg.get("event_type", "event"))[:40], msg.get("detail"))
        elif kind == "round_start" and current["role"] == "child":
            with state.lock:
                if state.round_id:
                    logger.close_round(state.round_id)
                state.round_id = logger.start_round(session_id, current["id"], int(msg.get("total", 6)))
        elif kind == "answer":
            with state.lock:
                round_id = state.round_id
            if round_id:
                logger.log_answer(round_id, str(msg.get("word", "")), str(msg.get("submitted", "")),
                                  bool(msg.get("correct")), float(msg.get("seconds", 0)))
        elif kind == "round_end":
            with state.lock:
                round_id, state.round_id = state.round_id, None
            if round_id:
                percent = logger.close_round(round_id)
                self.hub.broadcast({"type": "round_saved", "percent": percent})
        elif kind == "gaze_hits" and session_id:
            logger.add_gaze_hits(session_id, msg.get("zones", {}))

    # ------------------------------------------------------------ webcam pictures
    def face_needed(self):
        with state.lock:
            child_here = state.current is not None and state.current["role"] == "child"
        return bool(self.scan or self.calib or self.enroll or child_here)

    def on_face_frame(self, frame_bgr, landmarks):
        """Called about 8 times per second while a face is needed.
        landmarks is None when no face is visible."""
        now = time.time()

        if self.scan:
            if landmarks is not None:
                value = self.identifier.embed(frame_bgr, landmarks)
                if value is not None:
                    self.scan["embeddings"].append(value)
            enough = len(self.scan["embeddings"]) >= config.LOGIN_SAMPLES
            timeout = now - self.scan["started"] > config.LOGIN_TIMEOUT_SECONDS
            if enough or timeout:
                self._finish_scan()

        if self.enroll:
            if landmarks is not None:
                value = self.identifier.embed(frame_bgr, landmarks)
                if value is not None:
                    self.enroll["embeddings"].append(value)
            enough = len(self.enroll["embeddings"]) >= 6
            timeout = now - self.enroll["started"] > 12
            if enough or timeout:
                self._finish_enroll()

        if self.calib:
            self._calibration_step(landmarks, now)

        with state.lock:
            current = state.current
            session_id = state.session_id
        if current is not None and current["role"] == "child" and landmarks is not None:
            features = gaze.features(landmarks)
            x, y = self.mapper.map(features)
            self.hub.broadcast({"type": "gaze", "x": round(x, 3), "y": round(y, 3)})
            if self.expression is not None and now - self.last_mood_time >= config.EXPRESSION_EVERY_SECONDS:
                self.last_mood_time = now
                result = self.expression.read(frame_bgr, landmarks)
                if result is not None:
                    mood, confidence = result
                    logger.log_mood(session_id, mood, confidence)
                    self.hub.broadcast({"type": "mood", "mood": mood, "confidence": round(confidence, 2)})

    # ------------------------------------------------------------ enrolling a face from the webcam
    def start_enroll(self, role, user_id):
        if not self.identifier.is_ready():
            return False
        with self.lock:
            self.enroll = {"role": role, "id": user_id, "embeddings": [], "started": time.time()}
        self.hub.broadcast({"type": "enroll_status", "status": "scanning",
                            "message": "Look at the camera for a few seconds..."})
        return True

    def _finish_enroll(self):
        with self.lock:
            job, self.enroll = self.enroll, None
        if len(job["embeddings"]) < 3:
            self.hub.broadcast({"type": "enroll_status", "status": "failed",
                                "message": "Not enough face pictures. Check the light and try again."})
            return
        table = "children" if job["role"] == "child" else "admins"
        db.execute("UPDATE " + table + " SET face_embeddings = %s WHERE id = %s",
                   (json.dumps(job["embeddings"]), job["id"]))
        self.hub.broadcast({"type": "enroll_status", "status": "done", "message": "Face saved."})

    # ------------------------------------------------------------ gaze calibration
    CALIB_POINTS = [(0.1, 0.1), (0.9, 0.1), (0.5, 0.5), (0.1, 0.9), (0.9, 0.9)]

    def start_gaze_calibration(self):
        with self.lock:
            self.calib = {"index": 0, "phase_start": time.time(), "samples": [], "points": []}
        self._announce_calibration_point()

    def _announce_calibration_point(self):
        i = self.calib["index"]
        x, y = self.CALIB_POINTS[i]
        self.hub.broadcast({"type": "calibration", "status": "point", "index": i,
                            "total": len(self.CALIB_POINTS), "x": x, "y": y})

    def _calibration_step(self, landmarks, now):
        calib = self.calib
        elapsed = now - calib["phase_start"]
        if elapsed > 8 and not calib["samples"]:
            self.calib = None
            self.hub.broadcast({"type": "calibration", "status": "failed",
                                "message": "No face found. Sit in front of the camera and try again."})
            return
        if elapsed < 1.2 or landmarks is None:         # give the eyes time to move to the dot
            return
        calib["samples"].append(gaze.features(landmarks))
        if elapsed >= 2.4 and len(calib["samples"]) >= 3:
            average = [sum(s[k] for s in calib["samples"]) / len(calib["samples"]) for k in range(4)]
            calib["points"].append((average, self.CALIB_POINTS[calib["index"]]))
            calib["samples"] = []
            calib["index"] += 1
            calib["phase_start"] = now
            if calib["index"] >= len(self.CALIB_POINTS):
                self.mapper.calibrate(calib["points"])
                self.calib = None
                self.hub.broadcast({"type": "calibration", "status": "done"})
            else:
                self._announce_calibration_point()
