from __future__ import annotations

import threading
import time
from collections import deque
from dataclasses import dataclass
from datetime import datetime, date
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import cv2
import numpy as np

from .settings import AppSettings, ROISettings
from .storage import Storage


@dataclass
class DetectionBox:
    qr: int
    points: List[Tuple[int, int]]
    center: Tuple[int, int]
    valid: bool


class QRTracker:
    def __init__(self, storage: Storage, settings: AppSettings, fps: int = 15):
        self.storage = storage
        self.settings = settings
        self.fps = fps
        self.detector = cv2.QRCodeDetector()
        self.running = False
        self.frame: Optional[np.ndarray] = None
        self.boxes: List[DetectionBox] = []
        self._last_centers: Dict[int, deque] = {i: deque(maxlen=5) for i in range(1, 21)}
        self._last_recorded: Dict[int, datetime] = {}
        self._thread: Optional[threading.Thread] = None
        self._cap: Optional[cv2.VideoCapture] = None

    def start(self) -> None:
        if self.running:
            return
        self.running = True
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self.running = False
        if self._thread:
            self._thread.join(timeout=2)
        if self._cap:
            self._cap.release()

    def _configure_camera(self) -> None:
        cam_index = self.settings.camera.device_index
        self._cap = cv2.VideoCapture(cam_index)
        width, height = self.settings.camera.resolution or [1280, 720]
        self._cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
        self._cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
        self._cap.set(cv2.CAP_PROP_BRIGHTNESS, self.settings.camera.brightness)
        self._cap.set(cv2.CAP_PROP_CONTRAST, self.settings.camera.contrast)
        self._cap.set(cv2.CAP_PROP_SATURATION, self.settings.camera.saturation)
        self._cap.set(cv2.CAP_PROP_SHARPNESS, self.settings.camera.sharpness)
        self._cap.set(cv2.CAP_PROP_EXPOSURE, self.settings.camera.exposure)

    def _loop(self) -> None:
        self._configure_camera()
        if not self._cap or not self._cap.isOpened():
            self.running = False
            return

        while self.running:
            ok, frame = self._cap.read()
            if not ok:
                time.sleep(0.1)
                continue
            processed = self._process_frame(frame)
            self.frame = processed
            time.sleep(1 / self.fps)

    def _crop_roi(self, frame: np.ndarray, roi: ROISettings) -> Tuple[np.ndarray, Tuple[int, int]]:
        h, w = frame.shape[:2]
        x1 = int(roi.x * w)
        y1 = int(roi.y * h)
        x2 = int(min(w, (roi.x + roi.width) * w))
        y2 = int(min(h, (roi.y + roi.height) * h))
        return frame[y1:y2, x1:x2], (x1, y1)

    def _process_frame(self, frame: np.ndarray) -> np.ndarray:
        roi_frame, offset = self._crop_roi(frame, self.settings.roi)
        retval, decoded_info, points, _ = self.detector.detectAndDecodeMulti(roi_frame)
        detected_boxes: List[DetectionBox] = []
        if retval and points is not None:
            for data, box_points in zip(decoded_info, points):
                if not data.isdigit():
                    continue
                qr_value = int(data)
                valid = 1 <= qr_value <= 20
                pts = [(int(p[0] + offset[0]), int(p[1] + offset[1])) for p in box_points]
                center = (
                    int(sum(p[0] for p in pts) / len(pts)),
                    int(sum(p[1] for p in pts) / len(pts)),
                )
                detected_boxes.append(DetectionBox(qr=qr_value, points=pts, center=center, valid=valid))
                if valid:
                    self._evaluate_movement(qr_value, center)
        self.boxes = detected_boxes
        annotated = frame.copy()
        for box in detected_boxes:
            color = (0, 255, 0) if box.valid else (0, 0, 255)
            cv2.polylines(annotated, [np.array(box.points)], True, color, 2)
            cv2.putText(
                annotated,
                f"QR {box.qr}",
                box.points[0],
                cv2.FONT_HERSHEY_SIMPLEX,
                0.7,
                color,
                2,
                cv2.LINE_AA,
            )
        return annotated

    def _evaluate_movement(self, qr_value: int, center: Tuple[int, int]) -> None:
        centers = self._last_centers[qr_value]
        if centers:
            movement = center[0] - centers[-1][0]
        else:
            movement = 0
        centers.append(center)
        now = datetime.utcnow()
        if movement <= 5:
            return
        last_event = self._last_recorded.get(qr_value)
        if last_event and (now - last_event).total_seconds() < 2:
            return
        self._last_recorded[qr_value] = now
        worker_name = self.settings.workers.get(qr_value, f"Empacador {qr_value}")
        self.storage.add_event(qr_value, worker_name)

    def latest_frame(self) -> Optional[np.ndarray]:
        return self.frame

    def todays_counts(self) -> Dict[str, int]:
        return self.storage.counts_for_date(date.today())

