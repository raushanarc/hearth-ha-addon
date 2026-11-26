import { api } from "../api.js";
import { escapeHtml, showToast, store } from "../state.js";

const EXAMPLES = [
  "When Solis battery exceeds 85% and Tesla Wall Connector is connected, set Model 3 charge current to 16A, start charging Model 3, and notify Galaxy S24 Ultra",
  "When Porch door stays open for 3 minutes, pause Living Room thermostat and notify Galaxy S24 Ultra",
  "When motion is detected in the Kitchen after sunset, turn on Kitchen Smart Bulb 3 to 20% warm white and turn off after 3 minutes",
  "When Smoke Alarm 1 triggers, sound Hallway and Kitchen sirens, turn on Kitchen lights to 100%, and send a critical alert to Galaxy S24 Ultra",
];

export function renderAiStudio(container, ctx, initialPrompt = "") {
  const compiled = store.aiCompiled;

  container.innerHTML = `
    <div class="grid-main-side">
      <!-- Left: Natural Language Compiler -->
      <section class="panel stack" style="gap: 14px;">
        <div>
          <h2 class="panel-title">Natural-Language Automation Compiler</h2>
          <p class="panel-sub">Describe an automation in plain English. Hearth grounds entities across all ${store.inventory?.total_entities || store.states.length} HAOS entities and compiles editable rules + valid YAML.</p>
        </div>

        <div class="prompt-bar">
          <textarea id="ai-prompt-input" class="prompt-textarea" placeholder="e.g., When Solis battery drops below 35% while Wall Connector exceeds 6500W, enable Solis peak shaving and throttle Model 3 to 10A...">${escapeHtml(initialPrompt || store._pendingAiPrompt || "")}</textarea>
          <div class="row-wrap">
            <button class="btn btn-primary" id="btn-ai-compile" type="button">Compile to Visual Rule &amp; YAML</button>
            <span class="muted" style="font-size:12px;">Engine: ${escapeHtml(store.settings?.llm_provider === "openai_compatible" ? `LLM (${store.settings.llm_model})` : "Built-in Local Entity Parser")}</span>
          </div>
        </div>

        <div>
          <div class="section-mini-title" style="margin-bottom:8px;">Try a Domain Prompt</div>
          <div class="example-chips">
            ${EXAMPLES.map(
              (ex) => `<button class="example-chip" data-ex-prompt="${escapeHtml(ex)}" type="button">${escapeHtml(ex)}</button>`
            ).join("")}
          </div>
        </div>

        ${
          compiled
            ? `
          <hr class="divider" />
          <div class="stack" style="gap: 10px;">
            <div class="row">
              <div>
                <h3 class="panel-title">${escapeHtml(compiled.rule.alias)}</h3>
                <p class="panel-sub">${escapeHtml(compiled.rule.description)}</p>
              </div>
              <span class="chip steel" style="margin-left:auto;">${escapeHtml(compiled.engine)}</span>
            </div>
            <div class="row-wrap">
              ${compiled.notes.map((n) => `<span class="chip">${escapeHtml(n)}</span>`).join("")}
            </div>
            <pre class="yaml-box">${escapeHtml(compiled.yaml)}</pre>
            <div class="row-wrap">
              <button class="btn btn-primary" id="btn-ai-open-builder" type="button">Edit in Visual Builder &rarr;</button>
              <button class="btn btn-sage" id="btn-ai-save-deploy" type="button">Save &amp; Deploy to HA</button>
            </div>
          </div>`
            : ""
        }
      </section>

      <!-- Right: Anomaly Detection Radar -->
      <section class="panel stack" style="gap: 12px;">
        <div class="row">
          <div>
            <h2 class="panel-title">Anomaly Detection Radar</h2>
            <p class="panel-sub">${store.anomalies.length} active finding(s) across ${store.states.length} entities</p>
          </div>
          <div class="spacer"></div>
          <button class="btn btn-sm btn-secondary" id="btn-rescan-anomalies" type="button">Rescan</button>
        </div>

        ${
          store.anomalies.length
            ? store.anomalies
                .map(
                  (a) => `
              <article class="anomaly-item ${escapeHtml(a.severity)}">
                <div class="row">
                  <span class="chip ${a.severity === "critical" ? "danger" : a.severity === "warning" ? "amber" : "steel"}">${escapeHtml(a.severity).toUpperCase()}</span>
                  <span class="mono" style="font-size:11.5px; color:var(--text-muted); margin-left:auto;">${escapeHtml(a.metric)}</span>
                </div>
                <strong style="font-size:14px;">${escapeHtml(a.title)}</strong>
                <p class="muted" style="margin:0;">${escapeHtml(a.summary)}</p>
                <div class="entity-id">${escapeHtml(a.entity_id)}</div>
                <div class="row-wrap" style="margin-top:4px;">
                  ${
                    a.quick_fix
                      ? `<button class="btn btn-sm btn-primary" data-anom-fix='${escapeHtml(JSON.stringify(a.quick_fix))}' type="button">${escapeHtml(a.quick_fix.label)}</button>`
                      : ""
                  }
                  ${
                    a.suggested_rule_prompt
                      ? `<button class="btn btn-sm btn-secondary" data-anom-rule="${escapeHtml(a.suggested_rule_prompt)}" type="button">Compile Prevention Rule</button>`
                      : ""
                  }
                </div>
              </article>`
                )
                .join("")
            : `<p class="muted">All systems nominal. No thermal conflicts, power spikes, leaks, or offline sensors detected.</p>`
        }
      </section>
    </div>
  `;

  store._pendingAiPrompt = "";

  const runCompile = async (text) => {
    const prompt = (text ?? document.getElementById("ai-prompt-input")?.value ?? "").trim();
    if (!prompt) {
      showToast("Enter a natural-language automation description first.", "error");
      return;
    }
    try {
      store.aiCompiled = await api.compileNaturalLanguage(prompt);
      renderAiStudio(container, ctx, prompt);
    } catch (err) {
      showToast(err.message, "error");
    }
  };

  document.getElementById("btn-ai-compile")?.addEventListener("click", () => runCompile());

  container.querySelectorAll("[data-ex-prompt]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const el = document.getElementById("ai-prompt-input");
      if (el) el.value = btn.dataset.exPrompt;
      runCompile(btn.dataset.exPrompt);
    });
  });

  document.getElementById("btn-ai-open-builder")?.addEventListener("click", () => {
    if (!store.aiCompiled) return;
    store.draftRule = JSON.parse(JSON.stringify(store.aiCompiled.rule));
    store.activeRuleId = store.draftRule.id;
    store.dryRunResult = null;
    ctx.navigate("builder");
  });

  document.getElementById("btn-ai-save-deploy")?.addEventListener("click", async () => {
    if (!store.aiCompiled) return;
    try {
      await api.saveRule(store.aiCompiled.rule);
      const res = await api.deployRule(store.aiCompiled.rule.id);
      showToast(res.mode === "live" ? "Compiled rule deployed to Home Assistant!" : res.note);
      await ctx.refreshAll();
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  document.getElementById("btn-rescan-anomalies")?.addEventListener("click", async () => {
    await ctx.refreshAll();
    showToast("Anomaly radar rescanned");
  });

  container.querySelectorAll("[data-anom-fix]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const fix = JSON.parse(btn.dataset.anomFix);
      try {
        await api.callService(fix.domain, fix.service, fix.entity_id, fix.data || {});
        showToast(`Executed: ${fix.label}`);
        await ctx.refreshAll();
      } catch (err) {
        showToast(err.message, "error");
      }
    });
  });

  container.querySelectorAll("[data-anom-rule]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const el = document.getElementById("ai-prompt-input");
      if (el) el.value = btn.dataset.anomRule;
      runCompile(btn.dataset.anomRule);
    });
  });
}
