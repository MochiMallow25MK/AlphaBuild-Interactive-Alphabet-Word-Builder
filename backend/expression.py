# Facial expression: happy, neutral or sad.
# A small neural network (EfficientNet-B0 from the HSEmotion project) gives a score for
# 8 expressions. We only keep three: Happiness, Neutral and Sadness.

import os

import cv2
import numpy as np

import config

MODEL_FILE = os.path.join(config.MODEL_DIR, "enet_b0_8_best_afew.onnx")
CLASSES = ["Anger", "Contempt", "Disgust", "Fear", "Happiness", "Neutral", "Sadness", "Surprise"]
MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32)
STD = np.array([0.229, 0.224, 0.225], dtype=np.float32)
MIN_PROBABILITY = 0.25        # a happy or sad face must be at least this sure, otherwise neutral


class ExpressionReader:
    def __init__(self):
        self.session = None
        self.input_name = None

    def is_ready(self):
        return os.path.exists(MODEL_FILE)

    def _load(self):
        if self.session is None:
            import onnxruntime
            self.session = onnxruntime.InferenceSession(MODEL_FILE, providers=["CPUExecutionProvider"])
            self.input_name = self.session.get_inputs()[0].name

    def face_crop(self, frame_bgr, landmarks):
        height, width = frame_bgr.shape[:2]
        xs = [p.x * width for p in landmarks]
        ys = [p.y * height for p in landmarks]
        x1, x2, y1, y2 = min(xs), max(xs), min(ys), max(ys)
        size = max(x2 - x1, y2 - y1) * 1.15            # a little extra around the face
        cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
        left, top = int(max(cx - size / 2, 0)), int(max(cy - size / 2, 0))
        right, bottom = int(min(cx + size / 2, width)), int(min(cy + size / 2, height))
        crop = frame_bgr[top:bottom, left:right]
        return crop if crop.size > 0 else None

    def read(self, frame_bgr, landmarks):
        """Returns (mood, confidence) where mood is 'happy', 'neutral' or 'sad'."""
        self._load()
        crop = self.face_crop(frame_bgr, landmarks)
        if crop is None:
            return None
        rgb = cv2.cvtColor(cv2.resize(crop, (224, 224)), cv2.COLOR_BGR2RGB).astype(np.float32) / 255.0
        blob = ((rgb - MEAN) / STD).transpose(2, 0, 1)[np.newaxis].astype(np.float32)
        logits = self.session.run(None, {self.input_name: blob})[0][0]
        exp = np.exp(logits - np.max(logits))
        probs = exp / exp.sum()
        happy = float(probs[CLASSES.index("Happiness")])
        neutral = float(probs[CLASSES.index("Neutral")])
        sad = float(probs[CLASSES.index("Sadness")])
        best = max(happy, neutral, sad)
        total = happy + neutral + sad
        if best == happy and happy >= MIN_PROBABILITY:
            return "happy", happy / total
        if best == sad and sad >= MIN_PROBABILITY:
            return "sad", sad / total
        return "neutral", neutral / total
