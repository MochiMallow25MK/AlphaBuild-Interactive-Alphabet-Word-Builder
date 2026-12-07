# Face identification. It uses the face points of MediaPipe to straighten the face,
# then a small neural network (MobileFaceNet, run with onnxruntime) turns the face into
# 512 numbers. Two pictures of the same person give similar numbers.
# Only these numbers are stored in the database, never the pictures.

import os

import cv2
import numpy as np

import config

MODEL_FILE = os.path.join(config.MODEL_DIR, "w600k_mbf.onnx")

# Where the eyes, nose and mouth corners must be in a 112 x 112 face picture.
TARGET_POINTS = np.array([[38.2946, 51.6963], [73.5318, 51.5014], [56.0252, 71.7366],
                          [41.5493, 92.3655], [70.7299, 92.2041]], dtype=np.float32)


class FaceIdentifier:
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

    def embed(self, frame_bgr, landmarks):
        """Returns a list of 512 numbers for the face, or None if the face could not be used."""
        self._load()
        height, width = frame_bgr.shape[:2]

        def point(index):
            return (landmarks[index].x * width, landmarks[index].y * height)

        if len(landmarks) > 473:                       # iris points exist
            eyes = sorted([point(468), point(473)])
        else:
            eyes = sorted([point(133), point(362)])
        mouth = sorted([point(61), point(291)])
        source = np.array([eyes[0], eyes[1], point(1), mouth[0], mouth[1]], dtype=np.float32)
        matrix, _ = cv2.estimateAffinePartial2D(source, TARGET_POINTS, method=cv2.LMEDS)
        if matrix is None:
            return None
        face = cv2.warpAffine(frame_bgr, matrix, (112, 112), borderValue=0)
        rgb = cv2.cvtColor(face, cv2.COLOR_BGR2RGB).astype(np.float32)
        blob = ((rgb - 127.5) / 127.5).transpose(2, 0, 1)[np.newaxis]
        output = self.session.run(None, {self.input_name: blob})[0][0]
        return (output / np.linalg.norm(output)).tolist()

    def embeddings_from_picture(self, frame_bgr):
        """Finds the face in a still picture. Returns a list of embeddings
        (the picture and its mirror image, because the webcam image is mirrored)."""
        import mediapipe as mp
        found = []
        with mp.solutions.face_mesh.FaceMesh(static_image_mode=True, max_num_faces=1,
                                             refine_landmarks=True, min_detection_confidence=0.5) as mesh:
            for picture in (frame_bgr, cv2.flip(frame_bgr, 1)):
                result = mesh.process(cv2.cvtColor(picture, cv2.COLOR_BGR2RGB))
                if result.multi_face_landmarks:
                    value = self.embed(picture, result.multi_face_landmarks[0].landmark)
                    if value is not None:
                        found.append(value)
        return found


def best_match(samples, users):
    """samples: embeddings collected during the login.
    users: list of {"role", "id", "name", "embeddings"}.
    Returns (user or None, best score, second best score)."""
    if not samples or not users:
        return None, 0.0, 0.0
    mean = np.mean(np.array(samples), axis=0)
    mean = mean / np.linalg.norm(mean)
    scores = []
    for user in users:
        similarity = np.dot(np.array(user["embeddings"]), mean)     # cosine similarity
        scores.append((float(similarity.max()), user))
    scores.sort(key=lambda item: -item[0])
    best_score, best_user = scores[0]
    second = scores[1][0] if len(scores) > 1 else -1.0
    if best_score >= config.FACE_THRESHOLD and best_score - second >= config.FACE_MARGIN:
        return best_user, best_score, second
    return None, best_score, second
