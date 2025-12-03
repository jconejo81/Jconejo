from __future__ import annotations

import json
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Dict, List


DATA_DIR = Path(__file__).resolve().parent / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)
SETTINGS_FILE = DATA_DIR / "settings.json"


@dataclass
class CameraSettings:
    device_index: int = 0
    brightness: float = 0.5
    contrast: float = 0.5
    saturation: float = 0.5
    sharpness: float = 0.5
    exposure: float = 0.5
    resolution: List[int] = None  # [width, height]

    def to_dict(self) -> Dict:
        payload = asdict(self)
        if self.resolution is None:
            payload["resolution"] = [1280, 720]
        return payload


@dataclass
class ROISettings:
    x: int = 0
    y: int = 0
    width: int = 1
    height: int = 1

    def to_dict(self) -> Dict:
        return asdict(self)


@dataclass
class SecuritySettings:
    username: str = "admin"
    password: str = "admin"
    secret_key: str = "change-me"

    def to_dict(self) -> Dict:
        return asdict(self)


@dataclass
class AppSettings:
    camera: CameraSettings
    roi: ROISettings
    workers: Dict[int, str]
    security: SecuritySettings

    def to_dict(self) -> Dict:
        return {
            "camera": self.camera.to_dict(),
            "roi": self.roi.to_dict(),
            "workers": self.workers,
            "security": self.security.to_dict(),
        }

    def save(self, path: Path = SETTINGS_FILE) -> None:
        path.write_text(json.dumps(self.to_dict(), indent=2), encoding="utf-8")


DEFAULT_WORKERS = {i: f"Empacador {i}" for i in range(1, 21)}


def load_settings(path: Path = SETTINGS_FILE) -> AppSettings:
    if not path.exists():
        settings = AppSettings(
            camera=CameraSettings(),
            roi=ROISettings(),
            workers=DEFAULT_WORKERS,
            security=SecuritySettings(),
        )
        settings.save(path)
        return settings

    raw = json.loads(path.read_text("utf-8"))
    camera = CameraSettings(**raw.get("camera", {}))
    roi = ROISettings(**raw.get("roi", {}))
    workers = {int(k): v for k, v in raw.get("workers", DEFAULT_WORKERS).items()}
    security = SecuritySettings(**raw.get("security", {}))
    return AppSettings(camera=camera, roi=roi, workers=workers, security=security)
