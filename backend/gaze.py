# Gaze estimation with MediaPipe face points (including the iris).
# It is a rough estimate: it tells which part of the screen the child looks at.
# Run the gaze calibration in the admin page for better results.

import numpy as np

import settings_store


def features(lm):
    """Returns [gx, gy, hx, hy]:
    gx, gy = where the iris is inside the eye (0 to 1)
    hx, hy = where the nose is inside the face (head turn and tilt)"""
    def eye(corner_a, corner_b, iris, upper, lower):
        left, right = sorted([lm[corner_a].x, lm[corner_b].x])
        gx = (lm[iris].x - left) / max(right - left, 1e-6)
        gy = (lm[iris].y - lm[upper].y) / max(lm[lower].y - lm[upper].y, 1e-6)
        return gx, gy

    a = eye(33, 133, 468, 159, 145)
    b = eye(362, 263, 473, 386, 374)
    gx = (a[0] + b[0]) / 2
    gy = (a[1] + b[1]) / 2
    left, right = sorted([lm[234].x, lm[454].x])
    hx = (lm[1].x - left) / max(right - left, 1e-6)
    hy = (lm[1].y - lm[10].y) / max(lm[152].y - lm[10].y, 1e-6)
    return [gx, gy, hx, hy]


class GazeMapper:
    """Turns the features into a screen position (x, y between 0 and 1)."""

    def __init__(self):
        saved = settings_store.get("gaze_calibration")
        if saved:
            self.coef_x, self.coef_y = saved["x"], saved["y"]
        else:                                  # a rough guess until the calibration is done
            self.coef_x = [4.0, 2.0, 0.5 - 4.0 * 0.5 - 2.0 * 0.5]
            self.coef_y = [5.0, 2.0, 0.5 - 5.0 * 0.5 - 2.0 * 0.6]
        self.smooth = None

    def calibrate(self, samples):
        """samples: list of (features, (target_x, target_y)). Fits two straight-line formulas."""
        rows_x = np.array([[f[0], f[2], 1.0] for f, t in samples])
        rows_y = np.array([[f[1], f[3], 1.0] for f, t in samples])
        target_x = np.array([t[0] for f, t in samples])
        target_y = np.array([t[1] for f, t in samples])
        self.coef_x = np.linalg.lstsq(rows_x, target_x, rcond=None)[0].tolist()
        self.coef_y = np.linalg.lstsq(rows_y, target_y, rcond=None)[0].tolist()
        settings_store.put("gaze_calibration", {"x": self.coef_x, "y": self.coef_y})
        self.smooth = None

    def map(self, f):
        x = self.coef_x[0] * f[0] + self.coef_x[1] * f[2] + self.coef_x[2]
        y = self.coef_y[0] * f[1] + self.coef_y[1] * f[3] + self.coef_y[2]
        x = float(min(max(x, 0.0), 1.0))
        y = float(min(max(y, 0.0), 1.0))
        if self.smooth is None:
            self.smooth = (x, y)
        else:
            self.smooth = (self.smooth[0] * 0.6 + x * 0.4, self.smooth[1] * 0.6 + y * 0.4)
        return self.smooth
