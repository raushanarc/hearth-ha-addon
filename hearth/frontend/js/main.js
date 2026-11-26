import { api, subscribeEvents } from "./api.js";
import { renderAiStudio } from "./components/aiStudio.js";
import { renderCleanupView } from "./components/cleanup.js";
import { renderClimateView, renderLightingView, renderSecurityView } from "./components/domains.js";
import { renderOverview } from "./components/overview.js";
import { createBlankRule, renderRuleBuilder } from "./components/ruleBuilder.js";
import { setupSettingsModal } from "./components/settingsModal.js";
import { showToast, store } from "./state.js";

const VIEW_META = {
  overview: {
    title: "Control Deck",
    subtitle: "Real-time Home Assistant telemetry, quick controls, and active automations",
  },
  builder: {
    title: "Visual Rule Builder",
    subtitle: "Design Trigger → Condition → Action pipelines with live Home Assistant YAML & dry-run testing",
  },
  ai: {
    title: "AI Studio & Anomaly Radar",
    subtitle: "Compile plain-English automation rules and resolve energy, climate, or sensor anomalies",
  },
  cleanup: {
    title: "Device Cleanup & Hygiene Inspector",
    subtitle: "Resolve Tapo + Matter duplicates, assign areas to unassigned devices, and fix naming issues",
  },
  lighting: {
    title: "Lighting & Presence",
    subtitle: "Circadian Kelvin schedule, per-room dimming, presence guards, and multi-room scenes",
  },
  climate: {
    title: "Climate & Energy",
    subtitle: "24-hour power load, solar production, peak tariff windows, and HVAC zone setpoints",
  },
  security: {
    title: "Security & Alerts",
    subtitle: "Alarm control panel, perimeter contact/moisture sensors, and notification testing",
  },
};

function updateChrome() {
  const meta = VIEW_META[store.view] || VIEW_META.overview;
  document.getElementById("page-title").textContent = meta.title;
  document.getElementById("page-subtitle").textContent = meta.subtitle;

  document.querySelectorAll(".nav-item").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.view === store.view);
  });

  document.getElementById("nav-rule-count").textContent = String(store.rules.length);
  const cleanupCountEl = document.getElementById("nav-cleanup-count");
  if (cleanupCountEl && store.cleanup?.counts) {
    cleanupCountEl.textContent = String(store.cleanup.counts.total_issues);
  }

  const anomBadge = document.getElementById("nav-anomaly-count");
  if (store.anomalies.length > 0) {
    anomBadge.hidden = false;
    anomBadge.textContent = String(store.anomalies.length);
  } else {
    anomBadge.hidden = true;
  }

  const dot = document.getElementById("conn-dot");
  const modeLabel = document.getElementById("conn-mode-label");
  const urlLabel = document.getElementById("conn-url-label");
  const banner = document.getElementById("fallback-banner");

  if (store.mode === "live") {
    dot.className = "conn-dot live";
    modeLabel.textContent = "Live Home Assistant";
    urlLabel.textContent = store.settings?.ha_url || "Connected";
    banner.hidden = true;
  } else if (store.mode === "sandbox_fallback") {
    dot.className = "conn-dot error";
    modeLabel.textContent = "Live HA Unreachable";
    urlLabel.textContent = store.settings?.ha_url || "Check settings";
    banner.hidden = false;
    document.getElementById("fallback-banner-text").textContent =
      `Live Home Assistant error (${store.fallbackError}) — showing Preview Sandbox until reconnected.`;
  } else {
    dot.className = "conn-dot";
    modeLabel.textContent = "Preview Sandbox";
    urlLabel.textContent = "Connect live HA instance →";
    banner.hidden = true;
  }

  const streamEl = document.getElementById("stream-indicator");
  const streamLbl = document.getElementById("stream-label");
  streamEl.classList.toggle("offline", !store.wsConnected);
  streamLbl.textContent = store.mode === "live" ? (store.wsConnected ? "HA WebSocket" : "Reconnecting") : "Sandbox Live";
}

function renderActiveView() {
  updateChrome();
  const container = document.getElementById("view-container");
  if (!container) return;

  const ctx = {
    navigate,
    refreshAll,
    openRuleInBuilder: (ruleId) => {
      const found = store.rules.find((r) => r.id === ruleId);
      if (found) {
        store.draftRule = JSON.parse(JSON.stringify(found));
        store.activeRuleId = found.id;
        store.dryRunResult = null;
      }
      navigate("builder");
    },
    openAiWithPrompt: (prompt) => {
      store._pendingAiPrompt = prompt;
      navigate("ai");
    },
  };

  if (store.view === "overview") renderOverview(container, ctx);
  else if (store.view === "builder") renderRuleBuilder(container, ctx);
  else if (store.view === "ai") renderAiStudio(container, ctx);
  else if (store.view === "cleanup") renderCleanupView(container, ctx);
  else if (store.view === "lighting") renderLightingView(container, ctx);
  else if (store.view === "climate") renderClimateView(container, ctx);
  else if (store.view === "security") renderSecurityView(container, ctx);
}

function navigate(view) {
  store.view = view;
  document.getElementById("sidebar")?.classList.remove("open");
  renderActiveView();
}

async function refreshAll(forceRefresh = false) {
  try {
    const [settings, statesRes, rulesRes, bpRes, anomRes, logRes, energyRes, inventoryRes, cleanupRes] = await Promise.all([
      api.getSettings(),
      api.getStates(forceRefresh),
      api.getRules(),
      api.getBlueprints(),
      api.getAnomalies(),
      api.getLogbook(),
      api.getEnergy(),
      api.getInventory(),
      api.getCleanupAudit(),
    ]);
    store.settings = settings;
    store.mode = statesRes.mode;
    store.wsConnected = statesRes.ws_connected;
    store.fallbackError = statesRes.error;
    store.states = statesRes.states;
    store.rules = rulesRes.rules;
    store.blueprints = bpRes.blueprints;
    store.anomalies = anomRes.anomalies;
    store.logbook = logRes.entries;
    store.energy = energyRes;
    store.inventory = inventoryRes;
    store.cleanup = cleanupRes;
    renderActiveView();
  } catch (err) {
    showToast(`Failed to sync state: ${err.message}`, "error");
  }
}

function setupTheme() {
  const saved = localStorage.getItem("hearth_theme") || "light";
  document.documentElement.setAttribute("data-theme", saved);
  document.getElementById("btn-theme-toggle")?.addEventListener("click", () => {
    const next = document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark";
    document.documentElement.setAttribute("data-theme", next);
    localStorage.setItem("hearth_theme", next);
  });
}

async function init() {
  setupTheme();
  setupSettingsModal(() => refreshAll(true));

  document.querySelectorAll(".nav-item").forEach((btn) => {
    btn.addEventListener("click", () => navigate(btn.dataset.view));
  });

  document.getElementById("btn-mobile-menu")?.addEventListener("click", () => {
    document.getElementById("sidebar")?.classList.toggle("open");
  });

  document.getElementById("btn-top-new-rule")?.addEventListener("click", () => {
    store.draftRule = createBlankRule();
    store.activeRuleId = store.draftRule.id;
    store.dryRunResult = null;
    navigate("builder");
  });

  document.getElementById("btn-refresh-states")?.addEventListener("click", async () => {
    await refreshAll(true);
    showToast("Home Assistant states refreshed");
  });

  await refreshAll();

  // Subscribe to real-time SSE stream bridged from HA WebSocket / Sandbox
  let refreshTimer = null;
  subscribeEvents(
    (event) => {
      if (event.type === "state_changed" && event.new_state) {
        const idx = store.states.findIndex((s) => s.entity_id === event.entity_id);
        if (idx >= 0) store.states[idx] = event.new_state;
        else store.states.push(event.new_state);

        // Debounce UI re-render when rapid state_changed events arrive (avoid clobbering active typing in builder)
        if (store.view !== "builder") {
          clearTimeout(refreshTimer);
          refreshTimer = setTimeout(() => refreshAll(false), 350);
        }
      } else if (event.type === "ws_status") {
        store.wsConnected = Boolean(event.connected);
        updateChrome();
      }
    },
    (connected) => {
      if (!connected) {
        store.wsConnected = false;
        updateChrome();
      }
    }
  );
}

init();
