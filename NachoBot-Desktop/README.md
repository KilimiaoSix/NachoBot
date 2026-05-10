# NachoBot Desktop

Electron shell for the local NachoBot WebUI.

## Development

```powershell
cd NachoBot-Desktop
npm install
npm run dev
```

The development shell starts the backend from `../NachoBot-WebUI` with:

```powershell
uv run python -m nachobot_webui
```

## Windows Package

```powershell
cd NachoBot-Desktop
npm install
npm run package:win
```

`npm run build:backend` creates a PyInstaller sidecar at `NachoBot-Desktop/backend/nachobot-webui.exe`.

Set `NACHOBOT_REPO_ROOT` when the desktop executable is not launched from the repository root.
