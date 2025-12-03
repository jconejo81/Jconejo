#!/usr/bin/env bash
set -euo pipefail

BASE_DIR="/home/jconejo/qr_dashboard"
SERVICE_NAME="qr-dashboard.service"
PYTHON="python3"

mkdir -p "$BASE_DIR"
cd "$BASE_DIR"

if [ ! -d .git ]; then
  echo "Inicializando carpeta en $BASE_DIR"
  cp -r /workspace/Jconejo/* "$BASE_DIR" || true
fi

if [ ! -d venv ]; then
  "$PYTHON" -m venv venv
fi
source venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt

cat > "$SERVICE_NAME" <<SERVICE
[Unit]
Description=QR Dashboard
After=network.target

[Service]
Type=simple
WorkingDirectory=$BASE_DIR
Environment=PYTHONUNBUFFERED=1
ExecStart=$BASE_DIR/venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000
Restart=always

[Install]
WantedBy=multi-user.target
SERVICE

if command -v systemctl >/dev/null 2>&1; then
  sudo mv "$SERVICE_NAME" /etc/systemd/system/$SERVICE_NAME
  sudo systemctl daemon-reload
  sudo systemctl enable $SERVICE_NAME
  sudo systemctl restart $SERVICE_NAME
  echo "Servicio instalado y arrancado en puerto 8000"
else
  echo "Systemd no disponible, puede ejecutar manualmente: source venv/bin/activate && uvicorn app.main:app --host 0.0.0.0 --port 8000"
fi
