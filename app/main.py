from __future__ import annotations

import io
import json
import threading
from datetime import date
from pathlib import Path
from typing import Dict

import cv2
import numpy as np
from fastapi import Depends, FastAPI, HTTPException, Request, Response, status
from fastapi.responses import HTMLResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from itsdangerous import URLSafeSerializer

from .detector import QRTracker
from .settings import AppSettings, DEFAULT_WORKERS, SETTINGS_FILE, load_settings
from .storage import Storage


security_scheme = HTTPBearer(auto_error=False)

def get_settings() -> AppSettings:
    return load_settings()


def get_token_serializer(settings: AppSettings) -> URLSafeSerializer:
    return URLSafeSerializer(settings.security.secret_key)


def require_token(
    credentials: HTTPAuthorizationCredentials = Depends(security_scheme),
    settings: AppSettings = Depends(get_settings),
):
    serializer = get_token_serializer(settings)
    if not credentials:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token requerido")
    try:
        data = serializer.loads(credentials.credentials)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token inválido") from exc
    if data.get("username") != settings.security.username:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token inválido")
    return data


app = FastAPI(title="Dashboard de Empaque")

storage = Storage()
settings = load_settings()
tracker = QRTracker(storage=storage, settings=settings)
tracker.start()


@app.on_event("shutdown")
def shutdown_event():
    tracker.stop()


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    index_path = Path(__file__).resolve().parent / "static" / "index.html"
    return index_path.read_text(encoding="utf-8")


@app.post("/api/login")
def login(payload: Dict[str, str], settings: AppSettings = Depends(get_settings)):
    username = payload.get("username")
    password = payload.get("password")
    if username != settings.security.username or password != settings.security.password:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Credenciales inválidas")
    serializer = get_token_serializer(settings)
    token = serializer.dumps({"username": username})
    return {"token": token}


@app.get("/api/dashboard", dependencies=[Depends(require_token)])
def dashboard():
    counts = tracker.todays_counts()
    total = sum(counts.values())
    return {"counts": counts, "total": total}


@app.get("/api/packers", dependencies=[Depends(require_token)])
def get_packers():
    return settings.workers


@app.put("/api/packers", dependencies=[Depends(require_token)])
def update_packers(payload: Dict[int, str]):
    settings.workers.update({int(k): v for k, v in payload.items()})
    settings.save()
    return settings.workers


@app.get("/api/camera", dependencies=[Depends(require_token)])
def camera_settings():
    return settings.camera.to_dict()


@app.put("/api/camera", dependencies=[Depends(require_token)])
def update_camera(payload: Dict):
    for field in ["device_index", "brightness", "contrast", "saturation", "sharpness", "exposure", "resolution"]:
        if field in payload:
            setattr(settings.camera, field, payload[field])
    settings.save()
    return settings.camera.to_dict()


@app.get("/api/roi", dependencies=[Depends(require_token)])
def roi_settings():
    return settings.roi.to_dict()


@app.put("/api/roi", dependencies=[Depends(require_token)])
def update_roi(payload: Dict[str, float]):
    for field in ["x", "y", "width", "height"]:
        if field in payload:
            setattr(settings.roi, field, float(payload[field]))
    settings.save()
    return settings.roi.to_dict()


@app.get("/api/exports", dependencies=[Depends(require_token)])
def list_exports():
    return storage.available_dates()


@app.get("/api/export/{target_date}", dependencies=[Depends(require_token)])
def export(target_date: str):
    try:
        parsed = date.fromisoformat(target_date)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Fecha inválida") from exc
    export_dir = Path(__file__).resolve().parent / "exports"
    export_dir.mkdir(parents=True, exist_ok=True)
    path = storage.export_csv(parsed, export_dir / f"detecciones-{target_date}.csv")
    return Response(path.read_bytes(), media_type="text/csv", headers={"Content-Disposition": f"attachment; filename={path.name}"})


@app.get("/api/health")
def health():
    return {"status": "ok"}


def _frame_stream():
    while True:
        frame = tracker.latest_frame()
        if frame is None:
            blank = np.zeros((480, 640, 3), dtype=np.uint8)
            ret, buffer = cv2.imencode('.jpg', blank)
        else:
            ret, buffer = cv2.imencode('.jpg', frame)
        if not ret:
            continue
        yield (b"--frame\r\n"
               b"Content-Type: image/jpeg\r\n\r\n" + buffer.tobytes() + b"\r\n")


@app.get('/api/video')
def video_feed():
    return StreamingResponse(_frame_stream(), media_type='multipart/x-mixed-replace; boundary=frame')


static_dir = Path(__file__).resolve().parent / "static"
app.mount("/static", StaticFiles(directory=static_dir), name="static")
