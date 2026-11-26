import { api } from "../api.js";
import { showToast, store } from "../state.js";

export function setupSettingsModal(onUpdated) {
  const modal = document.getElementById("settings-modal");
  const form = document.getElementById("settings-form");
  const resultEl = document.getElementById("conn-test-result");

  const open = async () => {
    try {
      store.settings = await api.getSettings();
    } catch {
      // use existing store.settings
    }
    const s = store.settings || {};
    document.getElementById("mode-live").checked = s.mode === "live";
    document.getElementById("mode-sandbox").checked = s.mode !== "live";
    document.getElementById("input-ha-url").value = s.ha_url || "";
    document.getElementById("input-ha-token").value = s.ha_token || "";
    document.getElementById("input-verify-ssl").checked = s.verify_ssl !== false;
    document.getElementById("input-llm-provider").value = s.llm_provider || "local";
    document.getElementById("input-llm-model").value = s.llm_model || "gpt-4o-mini";
    document.getElementById("input-llm-url").value = s.llm_base_url || "";
    document.getElementById("input-llm-key").value = s.llm_api_key || "";
    resultEl.hidden = true;
    modal.hidden = false;
  };

  const close = () => {
    modal.hidden = true;
  };

  const readForm = () => ({
    mode: document.getElementById("mode-live").checked ? "live" : "sandbox",
    ha_url: document.getElementById("input-ha-url").value.trim(),
    ha_token: document.getElementById("input-ha-token").value.trim(),
    verify_ssl: document.getElementById("input-verify-ssl").checked,
    llm_provider: document.getElementById("input-llm-provider").value,
    llm_model: document.getElementById("input-llm-model").value.trim(),
    llm_base_url: document.getElementById("input-llm-url").value.trim(),
    llm_api_key: document.getElementById("input-llm-key").value.trim(),
  });

  document.getElementById("btn-open-settings")?.addEventListener("click", open);
  document.getElementById("btn-top-connect")?.addEventListener("click", open);
  document.getElementById("btn-banner-settings")?.addEventListener("click", open);
  document.getElementById("btn-close-settings")?.addEventListener("click", close);
  document.getElementById("btn-cancel-settings")?.addEventListener("click", close);

  modal?.addEventListener("click", (ev) => {
    if (ev.target === modal) close();
  });

  document.getElementById("btn-test-connection")?.addEventListener("click", async () => {
    resultEl.hidden = false;
    resultEl.className = "test-result";
    resultEl.textContent = "Testing connection to Home Assistant...";
    try {
      const res = await api.testConnection(readForm());
      resultEl.className = "test-result ok";
      resultEl.textContent = `Connected: ${res.location_name} (HA ${res.version}) — ${res.latency_ms} ms`;
    } catch (err) {
      resultEl.className = "test-result err";
      resultEl.textContent = `Connection failed: ${err.message}`;
    }
  });

  form?.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    try {
      const payload = readForm();
      store.settings = await api.updateSettings(payload);
      showToast(
        payload.mode === "live"
          ? "Saved live Home Assistant settings"
          : "Switched to Preview Sandbox mode"
      );
      close();
      await onUpdated?.();
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  return { open, close };
}
