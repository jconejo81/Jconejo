# Sistema de conteo de cajas por QR

Este proyecto implementa un dashboard local para Raspberry Pi 5 (Debian 13) que detecta códigos QR (1-20) en una banda transportadora y consolida las cajas empacadas por cada operario.

## Características principales
- Detección de QR 1-20 con cámara web Microsoft y OpenCV.
- Conteo únicamente cuando la caja se mueve de izquierda a derecha y un solo QR por caja.
- Persistencia diaria en SQLite (no se pierde información tras reinicios).
- Dashboard web con video anotado (verde si el QR es válido, rojo si no) y gráfica de barras por empacador.
- Tabs para: Dashboard, cámara, descarga de CSV históricos, asignación de empacadores, y ajuste de ROI.
- Configuración de cámara (brillo, contraste, saturación, nitidez, exposición, resolución) y ROI en tiempo real.
- Exportación CSV por fecha con historial.
- Autenticación local por usuario/clave definidos en `app/data/settings.json`.

## Instalación automática
Ejecuta en la Raspberry Pi:
```bash
chmod +x install.sh
./install.sh
```
Esto instalará dependencias en `/home/jconejo/qr_dashboard`, creará un entorno virtual y registrará (si hay systemd) el servicio `qr-dashboard` en el puerto 8000.

## Ejecución manual
```bash
source /home/jconejo/qr_dashboard/venv/bin/activate
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

## Uso
1. Ingresa a `http://<ip>:8000` y autentica con las credenciales por defecto (`admin`/`admin`).
2. Ajusta la cámara y ROI en sus pestañas.
3. Asigna nombres a los empacadores por QR en la pestaña «Empacadores».
4. Consulta el dashboard en vivo; exporta CSV por fecha en la pestaña «CSV».

## Archivos relevantes
- `app/main.py`: API FastAPI, seguridad y endpoints web/MJPEG.
- `app/detector.py`: lógica de detección de QR, seguimiento y conteo.
- `app/settings.py`: persistencia de configuración (cámara, ROI, empacadores, seguridad).
- `app/storage.py`: base de datos SQLite y exportación CSV.
- `app/static/index.html`: interfaz web con tabs, video y gráfico.
- `install.sh`: instalador automático para Raspberry Pi.
