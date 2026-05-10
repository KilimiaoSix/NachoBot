const { app, BrowserWindow, dialog } = require("electron");
const { spawn } = require("node:child_process");
const fs = require("node:fs");
const http = require("node:http");
const path = require("node:path");

const port = Number(process.env.NACHOBOT_WEBUI_PORT || 8765);
const host = "127.0.0.1";
let backendProcess = null;
let backendError = null;

function repoRoot() {
  if (process.env.NACHOBOT_REPO_ROOT) {
    return path.resolve(process.env.NACHOBOT_REPO_ROOT);
  }
  if (app.isPackaged) {
    return path.dirname(process.execPath);
  }
  return path.resolve(__dirname, "..");
}

function backendExecutable() {
  if (process.env.NACHOBOT_WEBUI_BACKEND) {
    return { command: process.env.NACHOBOT_WEBUI_BACKEND, args: [] };
  }

  if (app.isPackaged) {
    const exe = path.join(process.resourcesPath, "backend", "nachobot-webui.exe");
    if (fs.existsSync(exe)) {
      return { command: exe, args: [] };
    }
  }

  const webuiDir = path.resolve(__dirname, "..", "NachoBot-WebUI");
  const venvPython = path.join(webuiDir, ".venv", "Scripts", "python.exe");
  if (fs.existsSync(venvPython)) {
    return {
      command: venvPython,
      args: ["-m", "nachobot_webui"],
      cwd: webuiDir,
    };
  }

  return {
    command: "uv",
    args: ["run", "python", "-m", "nachobot_webui"],
    cwd: webuiDir,
  };
}

function startBackend() {
  const backend = backendExecutable();
  const args = [
    ...backend.args,
    "--host",
    host,
    "--port",
    String(port),
    "--repo-root",
    repoRoot(),
  ];

  backendProcess = spawn(backend.command, args, {
    cwd: backend.cwd || repoRoot(),
    env: {
      ...process.env,
      NACHOBOT_REPO_ROOT: repoRoot(),
      PYTHONUTF8: "1",
    },
    windowsHide: true,
    stdio: "ignore",
  });

  backendProcess.on("exit", () => {
    backendProcess = null;
  });
  backendProcess.on("error", (error) => {
    backendError = error;
  });
}

function waitForBackend(timeoutMs = 20000) {
  const started = Date.now();
  return new Promise((resolve, reject) => {
    const check = () => {
      const request = http.get(`http://${host}:${port}/api/health`, (response) => {
        response.resume();
        if (response.statusCode === 200) {
          resolve();
        } else {
          retry();
        }
      });
      request.on("error", retry);
    };

    const retry = () => {
      if (Date.now() - started > timeoutMs) {
        reject(backendError || new Error("NachoBot WebUI backend did not start."));
        return;
      }
      setTimeout(check, 500);
    };

    check();
  });
}

async function createWindow() {
  startBackend();
  try {
    await waitForBackend();
  } catch (error) {
    dialog.showErrorBox("NachoBot Desktop", error.message);
  }

  const window = new BrowserWindow({
    width: 1280,
    height: 860,
    minWidth: 980,
    minHeight: 680,
    title: "NachoBot Desktop",
    autoHideMenuBar: true,
  });
  await window.loadURL(`http://${host}:${port}`);
}

app.whenReady().then(createWindow);

app.on("window-all-closed", () => {
  if (backendProcess) {
    backendProcess.kill();
  }
  app.quit();
});
