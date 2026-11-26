async function request(url, options = {}) {
  const res = await fetch(url, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });
  const text = await res.text();
  let data = {};
  if (text) {
    try {
      data = JSON.parse(text);
    } catch {
      data = { raw: text };
    }
  }
  if (!res.ok) {
    throw new Error(data.detail || data.message || `HTTP ${res.status}`);
  }
  return data;
}

export const api = {
  health: () => request("./api/health"),
  getSettings: () => request("./api/settings"),
  updateSettings: (payload) => request("./api/settings", { method: "PUT", body: JSON.stringify(payload) }),
  testConnection: (payload) => request("./api/connection/test", { method: "POST", body: JSON.stringify(payload) }),
  getStates: (refresh = false) => request(`./api/states${refresh ? "?refresh=true" : ""}`),
  getLogbook: () => request("./api/logbook"),
  getEnergy: () => request("./api/energy"),
  getInventory: () => request("./api/inventory"),
  callService: (domain, service, entity_id = null, data = {}) =>
    request("./api/services/call", {
      method: "POST",
      body: JSON.stringify({ domain, service, entity_id, data }),
    }),
  getRules: () => request("./api/rules"),
  getBlueprints: () => request("./api/blueprints"),
  saveRule: (rule) => request("./api/rules", { method: "POST", body: JSON.stringify(rule) }),
  deleteRule: (id, deleteFromHa = false) =>
    request(`./api/rules/${encodeURIComponent(id)}?delete_from_ha=${deleteFromHa}`, { method: "DELETE" }),
  compileYaml: (rule) => request("./api/rules/yaml", { method: "POST", body: JSON.stringify(rule) }),
  dryRunRule: (rule) => request("./api/rules/dry-run", { method: "POST", body: JSON.stringify(rule) }),
  deployRule: (id) => request(`./api/rules/${encodeURIComponent(id)}/deploy`, { method: "POST" }),
  syncHaRules: () => request("./api/rules/sync-ha", { method: "POST" }),
  compileNaturalLanguage: (prompt) =>
    request("./api/ai/compile", { method: "POST", body: JSON.stringify({ prompt }) }),
  getAnomalies: () => request("./api/anomalies"),
  getCleanupAudit: () => request("./api/cleanup/audit"),
  exportCleanupScript: async (plan) => {
    const res = await fetch("./api/cleanup/export-script", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(plan),
    });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    return res.text();
  },
  applyCleanupLive: (plan) =>
    request("./api/cleanup/apply-live", { method: "POST", body: JSON.stringify(plan) }),
};

export function subscribeEvents(onMessage, onStatusChange) {
  const source = new EventSource("./api/stream");
  source.onopen = () => onStatusChange?.(true);
  source.onerror = () => onStatusChange?.(false);
  source.onmessage = (ev) => {
    try {
      const payload = JSON.parse(ev.data);
      onMessage?.(payload);
    } catch {
      // ignore keepalive comments
    }
  };
  return source;
}
