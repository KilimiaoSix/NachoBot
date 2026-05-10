# NachoBot WebUI

Local WebUI and installer backend for NachoBot. This folder is intentionally isolated from the existing NachoBot core and adapter code.

## Run From Source

```powershell
cd NachoBot-WebUI
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e .
.\.venv\Scripts\python.exe -m nachobot_webui --open
```

The server binds to `127.0.0.1:8765` by default.

## Main Capabilities

- Environment checks for Python, uv, Node.js, npm, Docker, Docker Compose, ports, and component folders.
- Config generation from existing NachoBot templates with backups before overwrites.
- Docker and local dry-run deployment plans.
- Docker start/stop through existing compose files where available.
- Local process start/stop for uv, npm, NapCat Shell, and external GPT-SoVITS paths.
- Log and service status endpoints.

## Safety

- The backend only writes known config targets under the repository.
- Sensitive values are masked in API responses.
- GPT-SoVITS runtime and voice models are not bundled; users provide local paths.
- Docker images, generated executables, and large binary dependencies are not committed.

## API

```text
GET  /api/health
GET  /api/env/check
GET  /api/config/defaults
POST /api/config/apply
POST /api/deploy/plan
POST /api/deploy/start
POST /api/deploy/stop
POST /api/deploy/restart
GET  /api/services/status
GET  /api/logs/{service}
```
