# NachoBot WebUI + Desktop Progress Alignment

## Current scope

This branch keeps the installer/WebUI work isolated from the upstream runtime code.
The implementation currently lives in two new top-level folders:

- `NachoBot-WebUI/`: FastAPI backend, static WebUI, deployment planner, config writer, log/status APIs, tests.
- `NachoBot-Desktop/`: Electron shell, development launcher, Windows packaging scripts, backend sidecar build script.

The first version is designed as a local deployment assistant. It does not bundle
prebuilt model weights, Docker images, GPT-SoVITS runtime, or a precompiled exe.

## Completed

- Added a FastAPI backend with health, environment check, config defaults, config apply, deploy plan, start, stop, restart, service status, and log APIs.
- Added a cute anime-style WebUI for the deployment wizard, component selection, external dependency configuration, status cards, and logs.
- Reused the repository bot artwork through a local `/assets/nachobot.png` endpoint without copying the source asset.
- Added Docker and local deployment planning for core, NapCat/QQ, Bilibili adapter, Koishi app, Koishi adapter, DiscordVC adapter, TTS adapter, sqlite-web, and external GPT-SoVITS.
- Added local process tracking and runtime logs under `NachoBot-WebUI/runtime/`.
- Added config backup handling under `NachoBot-WebUI/runtime/backups/` to avoid scattering generated backup files into upstream component folders.
- Added an Electron desktop shell that can launch the WebUI backend in dev mode and package a Windows app with a PyInstaller backend sidecar.
- Added Python unit tests for path safety, env checks, config writing, secret masking, and deploy dry-run behavior.

## Validation

Validated locally on Windows with:

- `python -m compileall .\NachoBot-WebUI\nachobot_webui`
- `python -m unittest discover -s .\NachoBot-WebUI\tests`
- `node --check .\NachoBot-WebUI\nachobot_webui\static\app.js`
- `node --check .\NachoBot-Desktop\main.js`

Manual API checks covered:

- `GET /api/health`
- `GET /api/config/defaults`
- `GET /api/services/status`
- `POST /api/deploy/plan` in Docker mode
- `POST /api/deploy/plan` in local mode
- `GET /assets/nachobot.png`

The local WebUI was also opened and visually checked in a desktop viewport.

## Figma status

A Figma prototype file was created:

https://www.figma.com/design/wLxkuVBGF3S7XfLP6VlKBr

The current beautified WebUI was captured once into the file, but further cleanup
and replacement of earlier prototype pages is blocked by the Figma MCP Starter
plan tool-call limit. Once the account has a Pro/Organization/Enterprise plan
with a Full or Dev seat, the next design step is to remove the older prototype
frames and republish the complete polished UI in the same file.

## Pending work

- Finish Figma cleanup and publish the final complete design once MCP quota is available.
- Add more API tests around service lifecycle start/stop with mocked processes.
- Add Electron smoke automation for backend launch and sidecar path resolution.
- Decide whether the WebUI should be localized to Chinese before PR.
- Add GitHub Actions for WebUI tests and desktop packaging dry-run.
- Harden config preview/apply UX before exposing real writes as a one-click flow.
- Prepare a draft PR only after the UI/design direction and packaging scope are confirmed.

## Local notes

During interactive testing, the WebUI can generate local runtime state and backup
files. These should stay out of commits unless intentionally requested:

- `NachoBot-WebUI/.venv/`
- `NachoBot-WebUI/runtime/`
- generated `*.bak.*` config backups in component folders from older test runs
- local config mutations made while trying the apply-config endpoint

