# The webcam loop. One thread reads each picture once and shares it between:
#   - hand tracking and gestures (every picture)
#   - face analysis: login, gaze and expression (every 3rd picture, and only when needed)
# It also prepares a small preview picture for the web page.

import threading
import time

import cv2
import mediapipe as mp

import config
import gestures
from state import state


class VisionLoop(threading.Thread):
    def __init__(self, capture, controller):
        super().__init__(daemon=True)
        self.capture = capture
        self.controller = controller
        self.running = True
        self.latest_jpeg = None
        self.message = ""
        self.message_until = 0.0

    def run(self):
        templates = gestures.load_templates()
        if not templates:
            print("No gesture templates found. Run record_gestures.py (gestures are off until then).")
        hands = gestures.create_hands()
        face_mesh = mp.solutions.face_mesh.FaceMesh(static_image_mode=False, max_num_faces=1,
                                                    refine_landmarks=True,
                                                    min_detection_confidence=0.5,
                                                    min_tracking_confidence=0.5)
        segmenter = gestures.Segmenter()
        count = 0
        failures = 0
        print("Webcam loop started.")

        while self.running:
            ok, frame = self.capture.read()
            if not ok:
                failures += 1
                state.camera_ok = False
                if failures > 50:
                    print("The webcam stopped giving pictures.")
                    break
                time.sleep(0.05)
                continue
            failures = 0
            state.camera_ok = True
            count += 1
            frame = cv2.flip(frame, 1)                      # mirror image, like a mirror
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

            # ----- hand and gestures (every picture)
            point = gestures.find_hand_point(frame, rgb, hands)
            finished = segmenter.update(point)
            if finished is not None and templates:
                name, score = gestures.classify(finished, templates)
                if name is not None:
                    self.controller.on_gesture(name, score)
                    self.message = "Gesture: " + name
                else:
                    self.message = "Gesture not recognized"
                self.message_until = time.time() + 2.0
            elif finished is not None:
                self.message = "No templates: record gestures"
                self.message_until = time.time() + 2.0

            # ----- face (only when needed, every 3rd picture)
            if count % config.FACE_EVERY_N_FRAMES == 0 and self.controller.face_needed():
                result = face_mesh.process(rgb)
                landmarks = result.multi_face_landmarks[0].landmark if result.multi_face_landmarks else None
                self.controller.on_face_frame(frame, landmarks)

            # ----- preview for the web page
            if count % 2 == 0:
                self.make_preview(frame, segmenter)

        hands.close()
        face_mesh.close()

    def make_preview(self, frame, segmenter):
        if segmenter.recording:
            gestures.draw_trail(frame, segmenter.points)
            gestures.draw_text(frame, "Recording movement...", 30, (0, 255, 255))
        elif time.time() < self.message_until:
            gestures.draw_text(frame, self.message, 30, (0, 255, 0))
        height, width = frame.shape[:2]
        small = cv2.resize(frame, (config.PREVIEW_WIDTH, int(height * config.PREVIEW_WIDTH / width)))
        ok, jpeg = cv2.imencode(".jpg", small, [cv2.IMWRITE_JPEG_QUALITY, 70])
        if ok:
            self.latest_jpeg = jpeg.tobytes()

    def stop(self):
        self.running = False
