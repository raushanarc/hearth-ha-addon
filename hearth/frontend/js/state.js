export const store = {
  view: "overview",
  mode: "sandbox",
  wsConnected: true,
  fallbackError: null,
  settings: null,
  states: [],
  logbook: [],
  energy: null,
  rules: [],
  blueprints: [],
  anomalies: [],
  inventory: null,
  cleanup: null,
  cleanupTab: "duplicates",
  cleanupPlan: null,
  activeRuleId: null,
  draftRule: null,
  dryRunResult: null,
  aiCompiled: null,
};

export function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

export function entitiesByDomain(...domains) {
  return store.states.filter((s) => domains.includes(s.entity_id.split(".")[0]));
}

export function friendlyName(entity) {
  return entity?.attributes?.friendly_name || entity?.entity_id || "";
}

export function formatShortTime(iso) {
  if (!iso) return "--:--";
  try {
    const d = new Date(iso);
    return d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", hour12: false });
  } catch {
    return "--:--";
  }
}

export function showToast(message, type = "info") {
  const stack = document.getElementById("toast-stack");
  if (!stack) return;
  const el = document.createElement("div");
  el.className = `toast ${type === "error" ? "error" : ""}`;
  el.textContent = message;
  stack.appendChild(el);
  setTimeout(() => el.remove(), 3800);
}
