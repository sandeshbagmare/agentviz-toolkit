/* The workbench uses the same validated chart contract as the Python API. */
"use strict";

(() => {
  const byId = (id) => document.getElementById(id);
  const state = { datasets: [], selected: null, result: null, busy: false, tab: "preview", dirty: false, previousAggregation: null, filenames: new Map() };
  const numberFormat = new Intl.NumberFormat();
  const fields = {
    chart_type: byId("chart-type"), x: byId("x-column"), y: byId("y-column"),
    color: byId("color-column"), aggregation: byId("aggregation"),
    max_points: byId("max-points"), top_k: byId("top-k"), bins: byId("bins"), title: byId("chart-title")
  };
  const hints = {
    auto: "A sensible starting point, chosen from your columns.",
    bar: "Compare grouped values. Count ignores the Y column.",
    line: "Follow a numeric or temporal X axis. Repeated X values are aggregated.",
    scatter: "Explore the relationship between two numeric columns.",
    histogram: "See exact bin counts for one numeric column.",
    heatmap: "Compare counts across a pair of columns. Count only.",
    box: "Explore a numeric Y distribution, with optional groups.",
    pie: "Compare category shares. Keep the number of groups small."
  };

  function announce(message) { byId("status-message").textContent = message; }
  function clearError() { byId("error-banner").hidden = true; }
  function showError(title, error) {
    byId("error-title").textContent = title;
    byId("error-message").textContent = error instanceof Error ? error.message : String(error);
    byId("error-banner").hidden = false;
  }
  function friendlyError(body, fallback) {
    if (typeof body.detail === "string") return body.detail;
    if (Array.isArray(body.detail)) {
      return body.detail.map((item) => {
        const location = Array.isArray(item.loc) ? item.loc.filter((part) => part !== "body" && part !== "request").join(" → ") : "Request";
        return `${location}: ${typeof item.msg === "string" ? item.msg : "Invalid value"}`;
      }).join("\n");
    }
    return typeof body.message === "string" ? body.message : fallback;
  }
  async function api(path, options = {}) {
    let response;
    try { response = await fetch(path, { ...options, credentials: "same-origin", headers: { Accept: "application/json", ...options.headers } }); }
    catch { throw new Error("The local server could not be reached. Check that AgentViz is running, then try again."); }
    const body = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(friendlyError(body, `The server could not complete this request (${response.status}).`));
    return body;
  }
  function connected(isConnected) {
    byId("connection-dot").className = `status-dot ${isConnected ? "connected" : "disconnected"}`;
    byId("connection-label").textContent = isConnected ? "Local server connected" : "Local server unavailable";
  }
  function setBusy(busy, operation = "") {
    state.busy = busy;
    byId("chart-fields").disabled = busy || !state.selected;
    byId("upload-input").disabled = busy;
    byId("drop-zone").setAttribute("aria-disabled", String(busy));
    byId("refresh-datasets").disabled = busy;
    byId("empty-upload").disabled = busy;
    byId("chart-panel").setAttribute("aria-busy", String(busy && operation === "chart"));
    byId("chart-loading").hidden = !busy || operation !== "chart";
    byId("create-label").textContent = busy && operation === "chart" ? "Creating chart…" : state.result ? "Update chart" : "Create chart";
    document.querySelectorAll(".dataset-button").forEach((button) => { button.disabled = busy; });
    updateControlHints();
  }
  function warningList(id, warnings, label) {
    const container = byId(id);
    container.replaceChildren();
    const unique = [...new Set((warnings || []).filter((warning) => typeof warning === "string" && warning))];
    container.hidden = unique.length === 0;
    if (!unique.length) return;
    const heading = document.createElement("strong");
    heading.textContent = label;
    const list = document.createElement("ul");
    unique.forEach((warning) => { const item = document.createElement("li"); item.textContent = warning; list.append(item); });
    container.append(heading, list);
  }
  function datasetName(profile) { return state.filenames.get(profile.dataset_id) || profile.dataset_id; }
  function renderDatasetList() {
    const list = byId("dataset-list");
    list.replaceChildren();
    byId("dataset-count").textContent = String(state.datasets.length);
    if (!state.datasets.length) {
      const empty = document.createElement("p");
      empty.className = "sidebar-empty";
      empty.textContent = "No datasets yet. Add a file to get started.";
      list.append(empty);
      return;
    }
    state.datasets.forEach((profile) => {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "dataset-button";
      button.setAttribute("aria-pressed", String(state.selected?.dataset_id === profile.dataset_id));
      button.disabled = state.busy;
      button.title = datasetName(profile);
      const icon = document.createElementNS("http://www.w3.org/2000/svg", "svg");
      icon.setAttribute("viewBox", "0 0 20 20");
      icon.setAttribute("fill", "none");
      icon.setAttribute("aria-hidden", "true");
      const outline = document.createElementNS("http://www.w3.org/2000/svg", "path");
      outline.setAttribute("d", "M5 2.5h6l4 4v11H5zM11 2.5v4h4M8 10h4M8 13h4");
      outline.setAttribute("stroke", "currentColor");
      outline.setAttribute("stroke-width", "1.3");
      outline.setAttribute("stroke-linejoin", "round");
      icon.append(outline);
      const info = document.createElement("span");
      info.className = "dataset-info";
      const name = document.createElement("span");
      name.className = "dataset-name";
      name.textContent = datasetName(profile);
      const meta = document.createElement("span");
      meta.className = "dataset-meta";
      meta.textContent = `${numberFormat.format(profile.row_count)} rows · ${profile.columns.length} columns`;
      info.append(name, meta);
      button.append(icon, info);
      button.addEventListener("click", () => selectDataset(profile.dataset_id));
      list.append(button);
    });
  }
  function clearChart() {
    state.result = null;
    state.dirty = false;
    byId("chart").hidden = true;
    byId("chart").style.removeProperty("height");
    if (window.Plotly) window.Plotly.purge(byId("chart"));
    byId("chart-empty").hidden = false;
    byId("chart-kind").hidden = true;
    byId("chart-heading").textContent = "Chart canvas";
    byId("chart-subtitle").textContent = state.selected ? `Ready to explore ${datasetName(state.selected)}` : "Your data. A fresh perspective.";
    byId("empty-heading").textContent = state.selected ? "A new perspective is one click away." : "Every insight starts with data.";
    byId("empty-description").textContent = state.selected ? "Choose your settings, or let Auto find a starting point. Then create your chart." : "Add a dataset, choose what matters, and let the picture take shape.";
    byId("empty-upload").hidden = Boolean(state.selected);
    byId("empty-caption").textContent = state.selected ? `${numberFormat.format(state.selected.row_count)} source rows · Results are bounded before rendering.` : "Interactive charts. Clear choices. Entirely local.";
    ["source-count", "filtered-count", "plotted-count"].forEach((id) => { byId(id).textContent = "—"; });
    byId("strategy").textContent = "Create a chart to see its query strategy.";
    ["download-html", "download-json"].forEach((id) => { byId(id).hidden = true; byId(id).removeAttribute("href"); });
    warningList("warnings", [], "About this view");
    document.querySelector(".settings-panel").classList.remove("is-dirty");
  }
  function clearSelection() {
    state.selected = null;
    state.previousAggregation = null;
    byId("chart-form").reset();
    [fields.x, fields.y, fields.color].forEach((select) => {
      select.replaceChildren(new Option(select === fields.color ? "No grouping" : "Auto-select column", ""));
    });
    clearChart();
    ["preview-head", "preview-body", "schema-list"].forEach((id) => byId(id).replaceChildren());
    byId("profile-subtitle").textContent = "Understand the structure before you explore.";
    byId("preview-note").textContent = "";
    byId("data-empty").hidden = false;
    byId("form-note").textContent = "Add or select a dataset to begin.";
    byId("upload-status").hidden = true;
    warningList("profile-warnings", [], "Dataset notes");
    switchTab("preview");
  }
  function fillColumns() {
    [fields.x, fields.y, fields.color].forEach((select) => {
      select.replaceChildren(new Option(select === fields.color ? "No grouping" : "Auto-select column", ""));
      state.selected.columns.forEach((column) => select.add(new Option(`${column.name} · ${column.kind}`, column.name)));
    });
  }
  function valueText(value) {
    if (value === null || value === undefined) return "null";
    if (typeof value === "object") return JSON.stringify(value);
    return String(value);
  }
  function cell(text, tag = "td", className = "") {
    const element = document.createElement(tag);
    element.textContent = text;
    if (className) element.className = className;
    if (tag === "th") element.scope = "col";
    return element;
  }
  function renderProfile() {
    const profile = state.selected;
    byId("data-empty").hidden = Boolean(profile);
    byId("profile-subtitle").textContent = `${datasetName(profile)} · ${numberFormat.format(profile.row_count)} rows · ${profile.columns.length} columns`;
    const header = document.createElement("tr");
    header.append(cell("#", "th", "row-number"));
    profile.columns.forEach((column) => header.append(cell(column.name, "th")));
    byId("preview-head").replaceChildren(header);
    const body = byId("preview-body");
    body.replaceChildren();
    profile.preview.slice(0, 5).forEach((row, index) => {
      const tr = document.createElement("tr");
      tr.append(cell(String(index + 1), "td", "row-number"));
      profile.columns.forEach((column) => {
        const value = row[column.name];
        const td = cell(valueText(value), "td", value == null ? "null-cell" : "");
        td.title = valueText(value);
        tr.append(td);
      });
      body.append(tr);
    });
    byId("preview-note").textContent = profile.preview.length ? `Showing ${Math.min(profile.preview.length, 5)} preview rows. Preview strings may be truncated; charts query the registered source.` : "This dataset has no preview rows.";
    const schema = byId("schema-list");
    schema.replaceChildren();
    profile.columns.forEach((column) => {
      const tr = document.createElement("tr");
      tr.append(cell(column.name, "td", "schema-name"), cell(column.dtype), cell(column.kind), cell(numberFormat.format(column.null_count)), cell(numberFormat.format(column.distinct_count)));
      schema.append(tr);
    });
    warningList("profile-warnings", profile.warnings, "Dataset notes");
    switchTab(state.tab);
  }
  function switchTab(tab, focus = false) {
    state.tab = tab;
    ["preview", "schema"].forEach((name) => {
      const selected = name === tab;
      byId(`${name}-tab`).setAttribute("aria-selected", String(selected));
      byId(`${name}-tab`).tabIndex = selected ? 0 : -1;
      byId(`${name}-panel`).hidden = !selected || !state.selected;
    });
    if (focus) byId(`${tab}-tab`).focus();
  }
  function updateControlHints() {
    const type = fields.chart_type.value;
    const countOnly = type === "histogram" || type === "heatmap";
    if (countOnly) {
      if (state.previousAggregation === null) state.previousAggregation = fields.aggregation.value;
      fields.aggregation.value = "count";
    } else if (state.previousAggregation !== null) {
      fields.aggregation.value = state.previousAggregation;
      state.previousAggregation = null;
    }
    byId("chart-type-hint").textContent = hints[type];
    byId("y-label").textContent = type === "heatmap" ? "Y axis · second category" : type === "histogram" ? "Y axis · exact bin count" : "Y axis";
    fields.y.disabled = type === "histogram";
    fields.color.disabled = type === "heatmap" || type === "histogram";
    fields.aggregation.disabled = ["histogram", "heatmap", "scatter", "box"].includes(type);
    fields.bins.disabled = type !== "histogram" && type !== "auto";
    fields.top_k.disabled = ["line", "scatter", "histogram", "box"].includes(type);
  }
  async function selectDataset(id) {
    if (state.busy || state.selected?.dataset_id === id) return;
    clearError();
    setBusy(true);
    try {
      const profile = await api(`/api/datasets/${encodeURIComponent(id)}`);
      state.selected = profile;
      state.previousAggregation = null;
      byId("chart-form").reset();
      fillColumns();
      clearChart();
      renderDatasetList();
      renderProfile();
      byId("form-note").textContent = "Auto is a good place to start.";
      connected(true);
      announce(`Selected ${datasetName(profile)}. ${numberFormat.format(profile.row_count)} rows, ${profile.columns.length} columns.`);
    } catch (error) { showError("Could not open this dataset", error); }
    finally { setBusy(false); }
  }
  async function refreshDatasets() {
    if (state.busy) return;
    clearError();
    setBusy(true);
    try {
      const datasets = await api("/api/datasets");
      if (!Array.isArray(datasets)) throw new Error("The server returned an unexpected dataset list.");
      state.datasets = datasets;
      if (state.selected && !datasets.some((profile) => profile.dataset_id === state.selected.dataset_id)) clearSelection();
      connected(true);
      renderDatasetList();
      announce(`${datasets.length} datasets available.`);
    } catch (error) { connected(false); showError("Could not load datasets", error); }
    finally { setBusy(false); }
    if (!state.selected && state.datasets.length) await selectDataset(state.datasets[0].dataset_id);
  }
  async function upload(file) {
    if (!file || state.busy) return;
    clearError();
    if (!/\.(csv|tsv|parquet|json|jsonl|ndjson|xlsx)$/i.test(file.name)) {
      showError("Choose a supported file", new Error("Use CSV, TSV, Parquet, JSON, JSONL, NDJSON, or XLSX (with the optional Excel extra installed)."));
      return;
    }
    setBusy(true, "upload");
    const status = byId("upload-status");
    status.hidden = false;
    status.textContent = `Uploading and profiling ${file.name}…`;
    announce(status.textContent);
    const form = new FormData();
    form.append("file", file);
    try {
      const profile = await api("/api/datasets", { method: "POST", body: form });
      state.filenames.set(profile.dataset_id, file.name);
      state.datasets = [...state.datasets.filter((item) => item.dataset_id !== profile.dataset_id), profile];
      state.selected = profile;
      state.previousAggregation = null;
      byId("chart-form").reset();
      fillColumns();
      clearChart();
      renderDatasetList();
      renderProfile();
      byId("form-note").textContent = "Auto is a good place to start.";
      connected(true);
      status.textContent = `${file.name} is ready.`;
      announce(`Dataset ready. ${numberFormat.format(profile.row_count)} rows. Choose settings and create a chart.`);
    } catch (error) { status.hidden = true; showError("Could not add this dataset", error); }
    finally { byId("upload-input").value = ""; setBusy(false); }
  }
  function requestFromForm() {
    const type = fields.chart_type.value;
    const request = {
      chart_type: type, x: fields.x.value || null, y: type === "histogram" ? null : fields.y.value || null,
      color: fields.color.disabled ? null : fields.color.value || null,
      aggregation: ["histogram", "heatmap"].includes(type) ? "count" : fields.aggregation.value,
      max_points: Number(fields.max_points.value),
      title: fields.title.value.trim() || null, filters: []
    };
    if (!fields.top_k.disabled) request.top_k = Number(fields.top_k.value);
    if (!fields.bins.disabled) request.bins = Number(fields.bins.value);
    return request;
  }
  function artifactLink(id, url, chartId, kind) {
    const link = byId(id);
    link.hidden = true;
    link.removeAttribute("href");
    if (typeof url !== "string") return;
    try {
      const target = new URL(url, window.location.origin);
      if (target.origin !== window.location.origin || !/^\/api\/artifacts\/[a-f0-9]{32}\/(html|json)$/.test(target.pathname) || target.pathname !== `/api/artifacts/${chartId}/${kind}` || target.search || target.hash) return;
      link.href = target.pathname;
      link.download = `agentviz-${chartId}.${kind}`;
      link.hidden = false;
    } catch { /* Only same-origin, registered artifacts are downloadable. */ }
  }
  async function createChart(event) {
    event.preventDefault();
    if (state.busy || !state.selected) return;
    clearError();
    if (!byId("chart-form").reportValidity()) return;
    if (!window.Plotly) { showError("Chart renderer unavailable", new Error("The local Plotly script did not load. Refresh this page after checking the server installation.")); return; }
    const request = requestFromForm();
    setBusy(true, "chart");
    announce("Creating chart. The dataset is being queried locally.");
    let rendering = false;
    try {
      const result = await api("/api/charts", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ dataset_id: state.selected.dataset_id, request }) });
      if (!result.figure || !Array.isArray(result.figure.data) || !result.figure.layout) throw new Error("The server returned an incomplete chart figure.");
      byId("chart").hidden = false;
      byId("chart-empty").hidden = true;
      const layout = { ...result.figure.layout, autosize: true, height: Math.max(560, Number(result.figure.layout.height) || 560) };
      delete layout.width;
      byId("chart").style.height = `${layout.height}px`;
      rendering = true;
      await window.Plotly.react(byId("chart"), result.figure.data, layout, { responsive: true, displaylogo: false, modeBarButtonsToRemove: ["sendDataToCloud"] });
      rendering = false;
      state.result = result;
      state.dirty = false;
      document.querySelector(".settings-panel").classList.remove("is-dirty");
      byId("chart-heading").textContent = "Chart canvas";
      byId("chart").setAttribute("aria-label", request.title || `${result.chart_type} chart of ${datasetName(state.selected)}`);
      byId("chart-subtitle").textContent = `Latest result · ${datasetName(state.selected)}`;
      byId("chart-kind").textContent = result.chart_type;
      byId("chart-kind").hidden = false;
      byId("source-count").textContent = numberFormat.format(result.source_rows);
      byId("filtered-count").textContent = numberFormat.format(result.filtered_rows);
      byId("plotted-count").textContent = numberFormat.format(result.plotted_rows);
      byId("strategy").textContent = result.strategy;
      warningList("warnings", result.warnings, "About this view");
      artifactLink("download-html", result.html_url, result.chart_id, "html");
      artifactLink("download-json", result.json_url, result.chart_id, "json");
      byId("form-note").textContent = "Plotted rows are result rows, not source rows represented.";
      connected(true);
      announce(`Chart ready. ${numberFormat.format(result.source_rows)} source rows, ${numberFormat.format(result.filtered_rows)} after filters, ${numberFormat.format(result.plotted_rows)} plotted rows. ${result.strategy}`);
    } catch (error) {
      showError("Could not create this chart", error);
      if (rendering) clearChart();
      if (!state.result) { byId("chart").hidden = true; byId("chart-empty").hidden = false; }
      byId("form-note").textContent = state.result ? "The previous result is still shown. Adjust the settings and try again." : "Adjust the settings and try again.";
    } finally { setBusy(false); }
  }
  function settingsChanged() {
    updateControlHints();
    if (state.result) {
      state.dirty = true;
      document.querySelector(".settings-panel").classList.add("is-dirty");
      byId("chart-subtitle").textContent = `Previous result · ${datasetName(state.selected)}`;
      byId("form-note").textContent = "Settings changed. Update the chart to apply them.";
    }
  }
  function chooseFile() { if (!state.busy) byId("upload-input").click(); }
  const dropZone = byId("drop-zone");
  dropZone.addEventListener("click", chooseFile);
  dropZone.addEventListener("keydown", (event) => { if (event.key === "Enter" || event.key === " ") { event.preventDefault(); chooseFile(); } });
  dropZone.addEventListener("dragover", (event) => { event.preventDefault(); if (!state.busy) dropZone.classList.add("drag-over"); });
  dropZone.addEventListener("dragleave", () => dropZone.classList.remove("drag-over"));
  dropZone.addEventListener("drop", (event) => {
    event.preventDefault();
    dropZone.classList.remove("drag-over");
    if (state.busy) return;
    const files = event.dataTransfer?.files;
    if (files?.length > 1) { showError("One file at a time", new Error("Drop a single dataset. You can add more files after it finishes.")); return; }
    upload(files?.[0]);
  });
  window.addEventListener("dragover", (event) => { if ([...(event.dataTransfer?.types || [])].includes("Files")) event.preventDefault(); });
  window.addEventListener("drop", (event) => { if ([...(event.dataTransfer?.types || [])].includes("Files")) event.preventDefault(); });
  byId("upload-input").addEventListener("change", (event) => upload(event.target.files?.[0]));
  byId("empty-upload").addEventListener("click", chooseFile);
  byId("refresh-datasets").addEventListener("click", refreshDatasets);
  byId("dismiss-error").addEventListener("click", clearError);
  byId("chart-form").addEventListener("submit", createChart);
  byId("chart-form").addEventListener("change", settingsChanged);
  byId("chart-title").addEventListener("input", settingsChanged);
  ["preview", "schema"].forEach((tab) => {
    byId(`${tab}-tab`).addEventListener("click", () => switchTab(tab));
    byId(`${tab}-tab`).addEventListener("keydown", (event) => {
      if (["ArrowLeft", "ArrowRight", "Home", "End"].includes(event.key)) {
        event.preventDefault();
        switchTab(event.key === "Home" ? "preview" : event.key === "End" ? "schema" : tab === "preview" ? "schema" : "preview", true);
      }
    });
  });
  if (window.ResizeObserver) new ResizeObserver(() => { if (state.result && window.Plotly) window.Plotly.Plots.resize(byId("chart")); }).observe(byId("chart-stage"));
  refreshDatasets();
})();
