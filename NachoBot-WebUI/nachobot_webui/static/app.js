const components = [
  ["core", "Core", "Brain, memory, prompt routing", "AI"],
  ["napcat_adapter", "NapCat Adapter", "QQ message bridge", "QQ"],
  ["napcat", "NapCat", "QQ login and protocol shell", "NC"],
  ["bilibili_adapter", "Bilibili", "Live comments, Live2D, screen", "BI"],
  ["koishi_app", "Koishi App", "Discord text and OneBot console", "KO"],
  ["koishi_adapter", "Koishi Adapter", "OneBot to NachoBot bridge", "KB"],
  ["discordvc_adapter", "Discord VC", "Voice channel ASR and TTS", "DC"],
  ["tts_adapter", "TTS Adapter", "GPT-SoVITS output bridge", "VO"],
  ["gpt_sovits", "GPT-SoVITS", "External voice runtime", "GS"],
  ["sqlite_web", "SQLite Web", "Local database viewer", "DB"],
];

const output = document.querySelector("#output");
const envOutput = document.querySelector("#envOutput");
const serviceOutput = document.querySelector("#serviceOutput");
const logOutput = document.querySelector("#logOutput");
const logService = document.querySelector("#logService");

function writeOutput(value) {
  output.textContent = typeof value === "string" ? value : JSON.stringify(value, null, 2);
}

async function api(path, options = {}) {
  const response = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  const data = await response.json();
  if (!response.ok) {
    throw new Error(JSON.stringify(data, null, 2));
  }
  return data;
}

function field(name) {
  return document.querySelector(`[name="${name}"]`);
}

function numberValue(name, fallback) {
  const value = Number(field(name)?.value || fallback);
  return Number.isFinite(value) ? value : fallback;
}

function stringValue(name) {
  return field(name)?.value?.trim() || "";
}

function checkedValue(name) {
  return Boolean(field(name)?.checked);
}

function collectPlan() {
  const selected = Array.from(document.querySelectorAll("[data-component]:checked")).map((item) => item.value);
  return {
    mode: document.querySelector("#mode").value,
    components: selected,
    apply_config: true,
    dry_run: false,
    llm: {
      provider_name: stringValue("llm.provider_name") || "Custom",
      client_type: field("llm.client_type").value,
      base_url: stringValue("llm.base_url"),
      api_key: field("llm.api_key").value,
      chat_model: stringValue("llm.chat_model"),
      timeout: numberValue("llm.timeout", 60),
    },
    bot: {
      platform: stringValue("bot.platform") || "qq",
      nickname: stringValue("bot.nickname") || "NachoBot",
      qq_account: stringValue("bot.qq_account"),
      personality: field("bot.personality").value.trim(),
      reply_style: field("bot.reply_style").value.trim(),
      interest: stringValue("bot.interest"),
    },
    platform: {
      napcat_host: stringValue("platform.napcat_host") || "localhost",
      napcat_port: numberValue("platform.napcat_port", 8095),
      napcat_token: field("platform.napcat_token").value,
      discord_token: field("platform.discord_token").value,
      discord_app_id: stringValue("platform.discord_app_id"),
      bilibili_bot_account: stringValue("platform.bilibili_bot_account"),
      bilibili_room_ids: parseList(stringValue("platform.bilibili_room_ids")),
      koishi_onebot_url: stringValue("platform.koishi_onebot_url") || "ws://127.0.0.1:5140/onebot/v11/ws",
    },
    tts: {
      enabled: checkedValue("tts.enabled"),
      gpt_sovits_dir: stringValue("tts.gpt_sovits_dir"),
      gpt_model: stringValue("tts.gpt_model"),
      sovits_model: stringValue("tts.sovits_model"),
      ref_audio_path: stringValue("tts.ref_audio_path"),
      prompt_text: field("tts.prompt_text").value.trim(),
      prompt_language: "zh",
      text_language: "zh",
      speaker: stringValue("tts.speaker") || "NachoChan",
    },
    live: {
      enabled: checkedValue("live.enabled"),
      live2d_enabled: checkedValue("live.live2d_enabled"),
      live2d_model_path: stringValue("live.live2d_model_path"),
      live2d_width: numberValue("live.live2d_width", 1600),
      live2d_height: numberValue("live.live2d_height", 2000),
      live2d_scale: numberValue("live.live2d_scale", 1),
    },
    napcat_shell_path: stringValue("napcat_shell_path"),
  };
}

function parseList(value) {
  if (!value) return [];
  return value
    .split(",")
    .map((item) => Number(item.trim()))
    .filter((item) => Number.isFinite(item));
}

function renderComponents(defaults = []) {
  const root = document.querySelector("#componentsGrid");
  root.textContent = "";
  for (const [value, label, description, badge] of components) {
    const item = document.createElement("label");
    item.className = "component-choice";

    const input = document.createElement("input");
    input.type = "checkbox";
    input.value = value;
    input.dataset.component = value;
    input.checked = defaults.includes(value);

    const name = document.createElement("span");
    name.className = "component-name";
    name.textContent = label;

    const desc = document.createElement("span");
    desc.className = "component-desc";
    desc.textContent = description;

    const badgeNode = document.createElement("span");
    badgeNode.className = "component-badge";
    badgeNode.textContent = badge;

    item.append(input, badgeNode, name, desc);
    root.append(item);
  }

  logService.textContent = "";
  for (const [value, label] of components) {
    const option = document.createElement("option");
    option.value = value;
    option.textContent = label;
    logService.append(option);
  }
}

function renderRows(root, rows) {
  root.textContent = "";
  for (const row of rows) {
    const line = document.createElement("div");
    line.className = "status-row";

    const name = document.createElement("span");
    name.textContent = row.name;

    const pill = document.createElement("span");
    pill.className = `pill ${row.ok ? "ok" : "warn"}`;
    pill.textContent = row.ok ? "Ready" : "Check";

    line.append(name, pill);
    root.append(line);
  }
}

function renderService(service) {
  const card = document.createElement("article");
  card.className = "service-card";

  const icon = document.createElement("span");
  icon.className = "service-icon";
  icon.textContent = service.name.slice(0, 2).toUpperCase();

  const body = document.createElement("div");
  const title = document.createElement("div");
  title.className = "service-title";
  title.textContent = service.name;

  const meta = document.createElement("div");
  meta.className = "service-meta";
  meta.textContent = [service.mode || "idle", service.port ? `:${service.port}` : "", service.pid ? `pid ${service.pid}` : ""]
    .filter(Boolean)
    .join(" ");

  body.append(title, meta);

  const pill = document.createElement("span");
  pill.className = `pill ${service.running ? "ok" : "idle"}`;
  pill.textContent = service.running ? "Running" : "Stopped";

  card.append(icon, body, pill);
  return card;
}

async function refreshEnv() {
  const data = await api("/api/env/check");
  const rootPath = data.paths.find((item) => item.name === "repo_root")?.path || "";
  document.querySelector("#repoRoot").textContent = `Repository: ${rootPath}`;
  const rows = [
    ...data.tools.map((tool) => ({ name: `${tool.name}${tool.version ? ` - ${tool.version}` : ""}`, ok: tool.ok })),
    ...data.ports.map((port) => ({ name: `${port.service}:${port.port}`, ok: port.available })),
    ...data.paths.map((path) => ({ name: path.name, ok: path.exists })),
  ];
  renderRows(envOutput, rows);
}

async function refreshStatus() {
  const data = await api("/api/services/status");
  serviceOutput.textContent = "";
  for (const service of data.services) {
    serviceOutput.append(renderService(service));
  }
}

async function refreshLogs() {
  const data = await api(`/api/logs/${logService.value}`);
  logOutput.textContent = data.content || "No logs yet.";
}

async function loadDefaults() {
  const defaults = await api("/api/config/defaults");
  renderComponents(defaults.components);
  writeOutput(defaults);
}

async function applyConfig() {
  writeOutput(await api("/api/config/apply", { method: "POST", body: JSON.stringify(collectPlan()) }));
}

async function dryRun() {
  const plan = collectPlan();
  plan.dry_run = true;
  writeOutput(await api("/api/deploy/plan", { method: "POST", body: JSON.stringify(plan) }));
}

async function startServices() {
  writeOutput(await api("/api/deploy/start", { method: "POST", body: JSON.stringify(collectPlan()) }));
  await refreshStatus();
}

async function stopServices() {
  writeOutput(await api("/api/deploy/stop", { method: "POST", body: JSON.stringify(collectPlan()) }));
  await refreshStatus();
}

function bindAction(selector, handler) {
  const node = document.querySelector(selector);
  if (!node) return;
  node.addEventListener("click", () => handler().catch((error) => writeOutput(error.message)));
}

bindAction("#refreshEnv", refreshEnv);
bindAction("#refreshStatus", refreshStatus);
bindAction("#applyConfig", applyConfig);
bindAction("#applyConfigTop", applyConfig);
bindAction("#dryRun", dryRun);
bindAction("#dryRunTop", dryRun);
bindAction("#startServices", startServices);
bindAction("#startServicesTop", startServices);
bindAction("#stopServices", stopServices);
logService.addEventListener("change", () => refreshLogs().catch((error) => writeOutput(error.message)));

loadDefaults()
  .then(refreshEnv)
  .then(refreshStatus)
  .then(refreshLogs)
  .catch((error) => writeOutput(error.message));
