"""
camera_tracker.py - webcam + MediaPipe FaceLandmarker -> face distance in cm.

The (3D) distance between the outer corners of both eyes is measured in pixels:
    distance = focal_px * EYE_OUTER_WIDTH_MM / eye_px
Using x, y and z keeps the error small even if the head is turned a little.
"""
import math
import platform

import cv2
import numpy as np

import config


class FaceTracker:
    def __init__(self, index=0, width=1280, height=720, mirror=True, focal_px=None):
        import mediapipe as mp
        from mediapipe.tasks import python as mp_python
        from mediapipe.tasks.python import vision

        self._mp = mp
        self.index = index
        self.mirror = mirror
        self.focal_px = focal_px
        self.last_eye_px = None

        if platform.system() == "Windows":
            self.cap = cv2.VideoCapture(index, cv2.CAP_DSHOW)
        else:
            self.cap = cv2.VideoCapture(index)
        if not self.cap.isOpened():
            raise RuntimeError(f"Camera {index} could not be opened. Check the camera number.")
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)

        opts = vision.FaceLandmarkerOptions(
            base_options=mp_python.BaseOptions(model_asset_path=str(config.MODEL_PATH)),
            running_mode=vision.RunningMode.IMAGE,
            num_faces=1,
        )
        self.landmarker = vision.FaceLandmarker.create_from_options(opts)

    def read(self):
        """Return (frame_bgr, info). info is None when no face is found."""
        ok, frame = self.cap.read()
        if not ok or frame is None:
            return None, None
        if self.mirror:
            frame = cv2.flip(frame, 1)
        h, w = frame.shape[:2]
        rgb = np.ascontiguousarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
        res = self.landmarker.detect(
            self._mp.Image(image_format=self._mp.ImageFormat.SRGB, data=rgb))
        if not res.face_landmarks:
            return frame, None

        pts = res.face_landmarks[0]
        a, b = pts[config.LM_RIGHT_EYE_OUTER], pts[config.LM_LEFT_EYE_OUTER]
        dx, dy, dz = (a.x - b.x) * w, (a.y - b.y) * h, (a.z - b.z) * w
        eye_px = math.sqrt(dx * dx + dy * dy + dz * dz)
        if eye_px < 5:
            return frame, None
        self.last_eye_px = eye_px

        f = self.focal_px or 0.8 * w          # no calibration yet: typical webcam guess
        dist_cm = f * config.EYE_OUTER_WIDTH_MM / eye_px / 10.0
        return frame, {
            "distance_cm": dist_cm,
            "eye_px": eye_px,
            "pts": ((a.x * w, a.y * h), (b.x * w, b.y * h)),
        }

    def close(self):
        try:
            self.cap.release()
            self.landmarker.close()
        except Exception:
            pass
