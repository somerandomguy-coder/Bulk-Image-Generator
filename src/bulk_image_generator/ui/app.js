const state = {
  settings: {
    warning_enabled: true,
    warning_threshold: 20,
    recent_batches: [],
  },
  key: { has_key: false, remembered: false },
  csvMode: false,
  csvContent: "",
  csvPrompts: [],
  running: false,
  pollId: null,
  pendingStartPayload: null,
  lastOutputFolder: "",
  imagePriceUsd: 0.039,
};

const $ = (id) => document.getElementById(id);

window.addEventListener("pywebviewready", init);

window.addEventListener("beforeunload", (event) => {
  if (!state.running) return;
  event.preventDefault();
  event.returnValue = "Current job is not finished. Closing will stop unfinished images.";
});

async function init() {
  bindTabs();
  bindInputs();
  const initial = await window.pywebview.api.get_initial_state();
  state.settings = initial.settings;
  state.key = initial.key;
  state.imagePriceUsd = initial.imagePriceUsd;
  $("batchName").value = initial.defaultBatchName;
  $("modelName").textContent = initial.model;
  $("outputRootText").textContent = `Images save to ${initial.outputRoot}`;
  $("outputPath").textContent = initial.outputRoot;
  $("logsPath").textContent = initial.logsDir;
  $("warningEnabled").checked = state.settings.warning_enabled;
  $("warningThreshold").value = state.settings.warning_threshold;
  updateKeyStatus();
  updateSummary();
  loadRecentBatches();
}

function bindTabs() {
  document.querySelectorAll(".nav-tab").forEach((button) => {
    button.addEventListener("click", () => {
      document.querySelectorAll(".nav-tab").forEach((item) => item.classList.remove("active"));
      document.querySelectorAll(".tab-page").forEach((item) => item.classList.remove("active"));
      button.classList.add("active");
      $(`tab-${button.dataset.tab}`).classList.add("active");
      if (button.dataset.tab === "recent") loadRecentBatches();
    });
  });
}

function bindInputs() {
  $("promptText").addEventListener("input", updateSummary);
  $("imagesPerPrompt").addEventListener("input", () => {
    clampImagesPerPrompt();
    updateSummary();
  });
  $("decreaseImages").addEventListener("click", () => adjustImages(-1));
  $("increaseImages").addEventListener("click", () => adjustImages(1));
  $("generateButton").addEventListener("click", onGenerate);
  $("cancelButton").addEventListener("click", onCancelBatch);
  $("importButton").addEventListener("click", () => $("fileInput").click());
  $("fileInput").addEventListener("change", (event) => {
    const file = event.target.files[0];
    if (file) handleImportFile(file);
    event.target.value = "";
  });
  $("clearImportButton").addEventListener("click", clearImport);
  $("csvColumn").addEventListener("change", updateCsvColumn);
  $("refreshRecent").addEventListener("click", loadRecentBatches);
  $("saveSettingsButton").addEventListener("click", saveSettings);
  $("saveKeyButton").addEventListener("click", () => saveApiKey($("settingsApiKey").value, $("settingsKeyMessage")));
  $("testSavedKeyButton").addEventListener("click", testSavedKey);
  $("forgetKeyButton").addEventListener("click", forgetApiKey);
  $("openLogsButton").addEventListener("click", () => window.pywebview.api.open_logs_folder());
  $("closeApiModal").addEventListener("click", closeApiModal);
  $("modalSaveKey").addEventListener("click", onModalSaveKey);
  $("cancelLargeBatch").addEventListener("click", closeLargeBatchModal);
  $("confirmLargeBatch").addEventListener("click", confirmLargeBatch);
  $("closeCompleteModal").addEventListener("click", closeCompleteModal);
  $("openCompleteFolder").addEventListener("click", openCompleteFolder);

  const dropZone = $("dropZone");
  ["dragenter", "dragover"].forEach((eventName) => {
    dropZone.addEventListener(eventName, (event) => {
      event.preventDefault();
      dropZone.classList.add("dragging");
    });
  });
  ["dragleave", "drop"].forEach((eventName) => {
    dropZone.addEventListener(eventName, (event) => {
      event.preventDefault();
      dropZone.classList.remove("dragging");
    });
  });
  dropZone.addEventListener("drop", (event) => {
    const files = Array.from(event.dataTransfer.files || []);
    if (files.length !== 1) {
      setStatus("Please import one TXT or CSV file at a time.", "error");
      return;
    }
    handleImportFile(files[0]);
  });
}

function setStatus(message, type = "") {
  const element = $("globalStatus");
  element.textContent = message || "";
  element.className = `global-status ${type}`.trim();
}

function setInlineMessage(element, message, type = "") {
  element.textContent = message || "";
  element.className = `inline-message ${type}`.trim();
}

function clampImagesPerPrompt() {
  const input = $("imagesPerPrompt");
  let value = parseInt(input.value, 10);
  if (Number.isNaN(value)) value = 1;
  input.value = Math.min(10, Math.max(1, value));
}

function adjustImages(delta) {
  clampImagesPerPrompt();
  $("imagesPerPrompt").value = Math.min(10, Math.max(1, parseInt($("imagesPerPrompt").value, 10) + delta));
  updateSummary();
}

function textPrompts() {
  return $("promptText").value
    .split(/\r?\n/)
    .map((line) => line.trim())
    .filter(Boolean);
}

function activePrompts() {
  return state.csvMode ? state.csvPrompts : textPrompts();
}

function updateSummary() {
  clampImagesPerPrompt();
  const promptCount = activePrompts().length;
  const imagesPerPrompt = parseInt($("imagesPerPrompt").value, 10);
  const totalImages = promptCount * imagesPerPrompt;
  const estimatedCost = totalImages * state.imagePriceUsd;
  $("promptCount").textContent = String(promptCount);
  $("totalImages").textContent = String(totalImages);
  $("estimatedCost").textContent = `$${estimatedCost.toFixed(2)}`;
}

async function handleImportFile(file) {
  const lowerName = file.name.toLowerCase();
  if (!lowerName.endsWith(".txt") && !lowerName.endsWith(".csv")) {
    setStatus("Import a TXT or CSV file.", "error");
    return;
  }
  const content = await file.text();
  if (lowerName.endsWith(".txt")) {
    state.csvMode = false;
    state.csvContent = "";
    state.csvPrompts = [];
    $("promptText").disabled = false;
    $("promptText").value = content;
    $("csvPanel").classList.add("hidden");
    $("clearImportButton").classList.remove("hidden");
    setStatus(`Imported ${file.name}. You can edit the prompts before generating.`, "ok");
    updateSummary();
    return;
  }

  const result = await window.pywebview.api.parse_csv(content);
  if (!result.ok) {
    setStatus(result.message, "error");
    return;
  }
  state.csvMode = true;
  state.csvContent = content;
  state.csvPrompts = result.prompts;
  $("promptText").disabled = true;
  $("promptText").value = "";
  $("csvPanel").classList.remove("hidden");
  $("clearImportButton").classList.remove("hidden");
  $("csvFileName").textContent = file.name;
  renderColumnOptions(result.columns, result.selectedColumn);
  renderCsvPreview(result.preview, result.count);
  setStatus(`Imported ${file.name}. Choose the prompt column before generating.`, "ok");
  updateSummary();
}

function renderColumnOptions(columns, selected) {
  $("csvColumn").innerHTML = "";
  columns.forEach((column) => {
    const option = document.createElement("option");
    option.value = column;
    option.textContent = column;
    option.selected = column === selected;
    $("csvColumn").appendChild(option);
  });
}

async function updateCsvColumn() {
  const result = await window.pywebview.api.parse_csv_column(state.csvContent, $("csvColumn").value);
  if (!result.ok) {
    setStatus(result.message, "error");
    return;
  }
  state.csvPrompts = result.prompts;
  renderCsvPreview(result.preview, result.count);
  updateSummary();
}

function renderCsvPreview(preview, count) {
  $("csvCount").textContent = `${count} prompts found`;
  $("csvPreview").innerHTML = "";
  preview.forEach((prompt) => {
    const item = document.createElement("li");
    item.textContent = prompt;
    $("csvPreview").appendChild(item);
  });
}

function clearImport() {
  state.csvMode = false;
  state.csvContent = "";
  state.csvPrompts = [];
  $("promptText").disabled = false;
  $("csvPanel").classList.add("hidden");
  $("clearImportButton").classList.add("hidden");
  setStatus("", "");
  updateSummary();
}

async function onGenerate() {
  setStatus("", "");
  const prompts = activePrompts();
  if (!prompts.length) {
    setStatus("Add at least one prompt to generate images.", "error");
    return;
  }
  if (!state.key.has_key) {
    state.pendingStartPayload = makeStartPayload(prompts);
    openApiModal("Gemini API key required.");
    return;
  }
  const payload = makeStartPayload(prompts);
  const totalImages = prompts.length * payload.imagesPerPrompt;
  if (state.settings.warning_enabled && totalImages > state.settings.warning_threshold) {
    state.pendingStartPayload = payload;
    openLargeBatchModal(totalImages);
    return;
  }
  await startBatch(payload);
}

function makeStartPayload(prompts) {
  return {
    batchName: $("batchName").value,
    prompts,
    imagesPerPrompt: parseInt($("imagesPerPrompt").value, 10),
  };
}

async function startBatch(payload) {
  $("generateButton").disabled = true;
  setStatus("Checking Gemini API key and connection...", "");
  const result = await window.pywebview.api.start_batch(payload);
  $("generateButton").disabled = false;
  if (!result.ok) {
    if (result.code === "missing_api_key") {
      state.pendingStartPayload = payload;
      openApiModal(result.message);
      return;
    }
    setStatus(result.message, "error");
    return;
  }
  state.running = true;
  $("progressPanel").classList.remove("hidden");
  setStatus("Batch started.", "ok");
  startPolling();
}

function openLargeBatchModal(totalImages) {
  const estimatedCost = totalImages * state.imagePriceUsd;
  $("largeBatchText").textContent =
    `This batch will generate ${totalImages} images, above your warning threshold of ${state.settings.warning_threshold}. Estimated image output cost is about $${estimatedCost.toFixed(2)} USD. Input token costs may also apply.`;
  $("dontWarnAgain").checked = false;
  $("confirmLargeBatch").textContent = `Generate ${totalImages} images`;
  $("largeBatchModal").classList.remove("hidden");
}

function closeLargeBatchModal() {
  $("largeBatchModal").classList.add("hidden");
  state.pendingStartPayload = null;
}

async function confirmLargeBatch() {
  if ($("dontWarnAgain").checked) {
    state.settings.warning_enabled = false;
    $("warningEnabled").checked = false;
    await saveSettings(false);
  }
  const payload = state.pendingStartPayload;
  $("largeBatchModal").classList.add("hidden");
  state.pendingStartPayload = null;
  if (payload) await startBatch(payload);
}

function startPolling() {
  clearInterval(state.pollId);
  state.pollId = setInterval(refreshBatchStatus, 700);
  refreshBatchStatus();
}

async function refreshBatchStatus() {
  const result = await window.pywebview.api.get_batch_status();
  if (!result.ok || !result.batch) return;
  renderBatchStatus(result.batch);
  if (!result.batch.running && state.running) {
    state.running = false;
    clearInterval(state.pollId);
    state.lastOutputFolder = result.batch.outputFolder;
    $("generateButton").disabled = false;
    await loadRecentBatches();
    showCompleteModal(result.batch);
  }
}

function renderBatchStatus(batch) {
  $("batchStatusTitle").textContent = batch.status;
  $("batchStatusMessage").textContent = batch.message || "";
  $("progressBar").style.width = `${batch.progress || 0}%`;
  $("batchStats").innerHTML = `
    <span>${batch.completedImages}/${batch.totalImages} processed</span>
    <span>${batch.succeededImages} saved</span>
    <span>${batch.failedImages} failed</span>
    <span>${batch.cancelledImages} cancelled</span>
  `;
  $("promptRows").innerHTML = "";
  batch.prompts.forEach((prompt) => {
    const row = document.createElement("div");
    row.className = "prompt-row";
    const errors = Array.isArray(prompt.errors) && prompt.errors.length ? ` - ${prompt.errors[prompt.errors.length - 1]}` : "";
    row.innerHTML = `
      <div>
        <p title="${escapeHtml(prompt.prompt)}">${escapeHtml(prompt.prompt)}</p>
        <span>${prompt.succeeded}/${prompt.requested} saved${errors ? escapeHtml(errors) : ""}</span>
      </div>
      <strong>${escapeHtml(prompt.status)}</strong>
    `;
    $("promptRows").appendChild(row);
  });
}

async function onCancelBatch() {
  const confirmed = window.confirm("Cancel this batch? Finished images will stay saved. Unfinished prompts will be marked cancelled.");
  if (!confirmed) return;
  await window.pywebview.api.cancel_batch();
  setStatus("Cancelling batch after running requests finish.", "");
}

function showCompleteModal(batch) {
  $("completeTitle").textContent = batch.status;
  $("completeText").textContent = `${batch.succeededImages} images saved to ${batch.outputFolder}.`;
  $("completeModal").classList.remove("hidden");
}

function closeCompleteModal() {
  $("completeModal").classList.add("hidden");
}

async function openCompleteFolder() {
  if (state.lastOutputFolder) {
    await window.pywebview.api.open_folder(state.lastOutputFolder);
  }
  closeCompleteModal();
}

async function loadRecentBatches() {
  const result = await window.pywebview.api.get_recent_batches();
  if (!result.ok) return;
  renderRecent(result.recent || []);
}

function renderRecent(items) {
  const list = $("recentList");
  list.innerHTML = "";
  if (!items.length) {
    list.innerHTML = `<div class="panel"><p class="muted">No recent batches yet.</p></div>`;
    return;
  }
  items.forEach((item) => {
    const row = document.createElement("div");
    row.className = "recent-item";
    row.innerHTML = `
      <div>
        <h3>${escapeHtml(item.name || "Batch")}</h3>
        <p>${escapeHtml(item.status || "")} - ${item.images_saved || 0}/${item.total_images || 0} images saved</p>
        <p>${escapeHtml(item.path || "")}</p>
      </div>
      <button class="secondary-button" type="button">Open folder</button>
    `;
    row.querySelector("button").addEventListener("click", () => window.pywebview.api.open_folder(item.path));
    list.appendChild(row);
  });
}

function openApiModal(message) {
  $("modalApiKey").value = "";
  setInlineMessage($("modalApiMessage"), message || "", message ? "error" : "");
  $("apiModal").classList.remove("hidden");
  $("modalApiKey").focus();
}

function closeApiModal() {
  $("apiModal").classList.add("hidden");
  state.pendingStartPayload = null;
}

async function onModalSaveKey() {
  const result = await saveApiKey($("modalApiKey").value, $("modalApiMessage"));
  if (!result || !result.ok) return;
  $("apiModal").classList.add("hidden");
  const payload = state.pendingStartPayload;
  state.pendingStartPayload = null;
  if (payload) await onGenerate();
}

async function saveApiKey(key, messageElement) {
  setInlineMessage(messageElement, "Testing key...");
  const result = await window.pywebview.api.save_api_key(key);
  if (!result.ok) {
    setInlineMessage(messageElement, result.message, "error");
    return result;
  }
  state.key = result.key;
  updateKeyStatus();
  $("settingsApiKey").value = "";
  setInlineMessage(messageElement, result.message, result.remembered ? "ok" : "");
  return result;
}

async function testSavedKey() {
  setInlineMessage($("settingsKeyMessage"), "Testing saved key...");
  const result = await window.pywebview.api.test_api_key(null);
  setInlineMessage($("settingsKeyMessage"), result.message, result.ok ? "ok" : "error");
}

async function forgetApiKey() {
  const result = await window.pywebview.api.forget_api_key();
  if (result.ok) {
    state.key = result.key;
    updateKeyStatus();
    setInlineMessage($("settingsKeyMessage"), "API key forgotten.", "ok");
  }
}

function updateKeyStatus() {
  $("keyStatus").textContent = state.key.has_key
    ? state.key.remembered
      ? "API key saved locally"
      : "API key available for this session"
    : "No API key saved";
}

async function saveSettings(showMessage = true) {
  const threshold = parseInt($("warningThreshold").value, 10);
  const result = await window.pywebview.api.save_settings({
    warning_enabled: $("warningEnabled").checked,
    warning_threshold: Number.isNaN(threshold) ? 20 : threshold,
  });
  if (result.ok) {
    state.settings = result.settings;
    $("warningEnabled").checked = state.settings.warning_enabled;
    $("warningThreshold").value = state.settings.warning_threshold;
    if (showMessage) setInlineMessage($("settingsMessage"), "Settings saved.", "ok");
  }
}

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}
