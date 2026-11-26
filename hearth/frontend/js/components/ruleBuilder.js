import { api } from "../api.js";
import { escapeHtml, showToast, store } from "../state.js";

function cloneRule(rule) {
  return JSON.parse(JSON.stringify(rule));
}

export function createBlankRule() {
  return {
    id: `rule_${Date.now().toString(36)}`,
    alias: "New HAOS Automation",
    description: "",
    category: "lighting",
    enabled: true,
    mode: "single",
    deployed_to_ha: false,
    source: "studio",
    triggers: [{ id: "tr_1", platform: "state", entity_id: "binary_sensor.motion_sensor_motion", to: "on" }],
    conditions: [],
    actions: [
      {
        id: "ac_1",
        action_type: "service",
        service: "light.turn_on",
        entity_id: "light.smart_bulb_3",
        data: { brightness_pct: 65 },
      },
    ],
  };
}

function entityDatalistHtml() {
  const seen = new Set();
  const options = [];
  for (const s of store.states) {
    seen.add(s.entity_id);
    options.push(
      `<option value="${escapeHtml(s.entity_id)}">${escapeHtml(s.attributes?.friendly_name || s.entity_id)} (${escapeHtml(s.state)})</option>`
    );
  }
  for (const item of store.inventory?.entities || []) {
    if (seen.has(item.entity_id)) continue;
    seen.add(item.entity_id);
    const label = [item.device, item.name, item.area ? `[${item.area}]` : ""].filter(Boolean).join(" · ") || item.entity_id;
    options.push(`<option value="${escapeHtml(item.entity_id)}">${escapeHtml(label)}</option>`);
  }
  return `
    <datalist id="ha-entity-datalist">
      ${options.join("")}
    </datalist>
    <datalist id="ha-service-datalist">
      <option value="light.turn_on"></option>
      <option value="light.turn_off"></option>
      <option value="switch.turn_on"></option>
      <option value="switch.turn_off"></option>
      <option value="climate.set_temperature"></option>
      <option value="climate.set_hvac_mode"></option>
      <option value="water_heater.set_temperature"></option>
      <option value="number.set_value"></option>
      <option value="select.select_option"></option>
      <option value="siren.turn_on"></option>
      <option value="siren.turn_off"></option>
      <option value="lock.lock"></option>
      <option value="lock.unlock"></option>
      <option value="vacuum.start"></option>
      <option value="vacuum.return_to_base"></option>
      <option value="scene.turn_on"></option>
      <option value="notify.galaxy_s24_ultra"></option>
      <option value="notify.ipad"></option>
      <option value="notify.persistent_notification"></option>
    </datalist>
  `;
}

function renderTriggerBlock(t, idx) {
  return `
    <div class="block-row" data-trigger-idx="${idx}">
      <div class="row">
        <strong style="font-size:12.5px;">Trigger #${idx + 1}</strong>
        <div class="spacer"></div>
        <button class="btn btn-sm btn-ghost" data-remove-trigger="${idx}" type="button">Remove</button>
      </div>
      <div class="block-grid">
        <div class="block-field">
          <label>Platform</label>
          <select data-t-field="platform" data-idx="${idx}">
            ${["state", "numeric_state", "sun", "time", "zone", "event"]
              .map((p) => `<option value="${p}" ${t.platform === p ? "selected" : ""}>${p}</option>`)
              .join("")}
          </select>
        </div>
        ${
          ["state", "numeric_state", "zone"].includes(t.platform)
            ? `<div class="block-field">
                <label>Entity ID</label>
                <input type="text" list="ha-entity-datalist" data-t-field="entity_id" data-idx="${idx}" value="${escapeHtml(t.entity_id || "")}" placeholder="binary_sensor.motion" />
              </div>`
            : ""
        }
        ${
          t.platform === "state"
            ? `<div class="block-field">
                <label>To State</label>
                <input type="text" data-t-field="to" data-idx="${idx}" value="${escapeHtml(t.to || "")}" placeholder="on / home / peak" />
              </div>
              <div class="block-field">
                <label>For Duration</label>
                <input type="text" data-t-field="for_duration" data-idx="${idx}" value="${escapeHtml(t.for_duration || "")}" placeholder="00:03:00" />
              </div>`
            : ""
        }
        ${
          t.platform === "numeric_state"
            ? `<div class="block-field">
                <label>Above</label>
                <input type="number" step="any" data-t-field="above" data-idx="${idx}" value="${t.above ?? ""}" placeholder="e.g. 4000" />
              </div>
              <div class="block-field">
                <label>Below</label>
                <input type="number" step="any" data-t-field="below" data-idx="${idx}" value="${t.below ?? ""}" placeholder="e.g. 18" />
              </div>
              <div class="block-field">
                <label>For Duration</label>
                <input type="text" data-t-field="for_duration" data-idx="${idx}" value="${escapeHtml(t.for_duration || "")}" placeholder="00:02:00" />
              </div>`
            : ""
        }
        ${
          t.platform === "sun"
            ? `<div class="block-field">
                <label>Sun Event</label>
                <select data-t-field="event" data-idx="${idx}">
                  <option value="sunset" ${(t.event || "sunset") === "sunset" ? "selected" : ""}>sunset</option>
                  <option value="sunrise" ${t.event === "sunrise" ? "selected" : ""}>sunrise</option>
                </select>
              </div>
              <div class="block-field">
                <label>Offset</label>
                <input type="text" data-t-field="offset" data-idx="${idx}" value="${escapeHtml(t.offset || "")}" placeholder="-00:20:00" />
              </div>`
            : ""
        }
        ${
          t.platform === "time"
            ? `<div class="block-field">
                <label>At Time (HH:MM:SS)</label>
                <input type="text" data-t-field="at" data-idx="${idx}" value="${escapeHtml(t.at || "22:00:00")}" placeholder="22:00:00" />
              </div>`
            : ""
        }
      </div>
    </div>
  `;
}

function renderConditionBlock(c, idx) {
  return `
    <div class="block-row" data-condition-idx="${idx}">
      <div class="row">
        <strong style="font-size:12.5px;">Condition #${idx + 1}</strong>
        <div class="spacer"></div>
        <button class="btn btn-sm btn-ghost" data-remove-condition="${idx}" type="button">Remove</button>
      </div>
      <div class="block-grid">
        <div class="block-field">
          <label>Condition Type</label>
          <select data-c-field="condition" data-idx="${idx}">
            ${["state", "numeric_state", "time", "sun", "template"]
              .map((p) => `<option value="${p}" ${c.condition === p ? "selected" : ""}>${p}</option>`)
              .join("")}
          </select>
        </div>
        ${
          ["state", "numeric_state"].includes(c.condition)
            ? `<div class="block-field">
                <label>Entity ID</label>
                <input type="text" list="ha-entity-datalist" data-c-field="entity_id" data-idx="${idx}" value="${escapeHtml(c.entity_id || "")}" />
              </div>`
            : ""
        }
        ${
          c.condition === "state"
            ? `<div class="block-field">
                <label>Required State</label>
                <input type="text" data-c-field="state" data-idx="${idx}" value="${escapeHtml(c.state || "")}" placeholder="home / on / armed_away" />
              </div>`
            : ""
        }
        ${
          c.condition === "numeric_state"
            ? `<div class="block-field">
                <label>Above</label>
                <input type="number" step="any" data-c-field="above" data-idx="${idx}" value="${c.above ?? ""}" />
              </div>
              <div class="block-field">
                <label>Below</label>
                <input type="number" step="any" data-c-field="below" data-idx="${idx}" value="${c.below ?? ""}" />
              </div>`
            : ""
        }
        ${
          ["time", "sun"].includes(c.condition)
            ? `<div class="block-field">
                <label>After</label>
                <input type="text" data-c-field="after" data-idx="${idx}" value="${escapeHtml(c.after || "")}" placeholder="${c.condition === "sun" ? "sunset" : "22:00:00"}" />
              </div>
              <div class="block-field">
                <label>Before</label>
                <input type="text" data-c-field="before" data-idx="${idx}" value="${escapeHtml(c.before || "")}" placeholder="${c.condition === "sun" ? "sunrise" : "06:30:00"}" />
              </div>`
            : ""
        }
        ${
          c.condition === "template"
            ? `<div class="block-field">
                <label>Jinja2 Value Template</label>
                <input type="text" data-c-field="value_template" data-idx="${idx}" value="${escapeHtml(c.value_template || "{{ true }}")}" />
              </div>`
            : ""
        }
      </div>
    </div>
  `;
}

function renderActionBlock(a, idx) {
  const dataJson = a.data && Object.keys(a.data).length ? JSON.stringify(a.data) : "";
  return `
    <div class="block-row" data-action-idx="${idx}">
      <div class="row">
        <strong style="font-size:12.5px;">Action #${idx + 1}</strong>
        <div class="spacer"></div>
        <button class="btn btn-sm btn-ghost" data-remove-action="${idx}" type="button">Remove</button>
      </div>
      <div class="block-grid">
        <div class="block-field">
          <label>Step Type</label>
          <select data-a-field="action_type" data-idx="${idx}">
            ${["service", "notify", "delay"]
              .map((p) => `<option value="${p}" ${a.action_type === p ? "selected" : ""}>${p}</option>`)
              .join("")}
          </select>
        </div>
        ${
          a.action_type === "delay"
            ? `<div class="block-field">
                <label>Delay Duration</label>
                <input type="text" data-a-field="delay" data-idx="${idx}" value="${escapeHtml(a.delay || "00:02:00")}" placeholder="00:02:00" />
              </div>`
            : `<div class="block-field">
                <label>HA Service / Action</label>
                <input type="text" list="ha-service-datalist" data-a-field="service" data-idx="${idx}" value="${escapeHtml(a.service || "")}" placeholder="light.turn_on" />
              </div>
              <div class="block-field">
                <label>Target Entity (Optional)</label>
                <input type="text" list="ha-entity-datalist" data-a-field="entity_id" data-idx="${idx}" value="${escapeHtml(a.entity_id || "")}" placeholder="light.living_room_main" />
              </div>
              <div class="block-field">
                <label>Service Data (JSON)</label>
                <input type="text" class="mono" data-a-field="data_json" data-idx="${idx}" value="${escapeHtml(dataJson)}" placeholder='{"brightness_pct": 60}' />
              </div>`
        }
      </div>
    </div>
  `;
}

export function renderRuleBuilder(container, ctx) {
  if (!store.draftRule) {
    const first = store.rules.find((r) => r.id === store.activeRuleId) || store.rules[0] || createBlankRule();
    store.draftRule = cloneRule(first);
    store.activeRuleId = store.draftRule.id;
  }
  const rule = store.draftRule;

  container.innerHTML = `
    ${entityDatalistHtml()}
    <div class="builder-layout">
      <!-- Left Column: Saved Rules & Blueprints -->
      <aside class="panel stack" style="gap: 12px;">
        <div class="row">
          <h2 class="panel-title">Automations</h2>
          <div class="spacer"></div>
          <button class="btn btn-sm btn-primary" id="btn-rb-new" type="button">+ New</button>
        </div>
        <button class="btn btn-sm btn-secondary" id="btn-rb-sync-ha" type="button" style="width:100%;">
          Import from Live HA
        </button>

        <div class="stack" style="gap: 4px; max-height: 360px; overflow-y: auto;">
          ${store.rules
            .map(
              (r) => `
            <button class="rule-list-item ${r.id === rule.id ? "active" : ""}" data-select-rule="${escapeHtml(r.id)}" type="button">
              <div class="row" style="gap:6px;">
                <strong style="font-size:13px; overflow:hidden; text-overflow:ellipsis; white-space:nowrap;">${escapeHtml(r.alias)}</strong>
              </div>
              <div class="row" style="gap:6px; font-size:11px; color:var(--text-muted);">
                <span>${escapeHtml(r.category.replace("_", " / "))}</span>
                ${r.deployed_to_ha ? `<span class="chip sage" style="padding:0 5px; font-size:10px;">Live</span>` : ""}
              </div>
            </button>`
            )
            .join("")}
        </div>

        <hr class="divider" />
        <div class="section-mini-title">Quick Blueprints</div>
        <div class="stack" style="gap: 6px;">
          ${store.blueprints
            .map(
              (bp) => `
            <button class="example-chip" data-load-blueprint="${escapeHtml(bp.id)}" type="button">
              ${escapeHtml(bp.alias)}
            </button>`
            )
            .join("")}
        </div>
      </aside>

      <!-- Middle Column: Visual Trigger -> Condition -> Action Pipeline -->
      <section class="flow-canvas">
        <div class="panel">
          <div class="form-grid" style="margin-bottom: 10px;">
            <div class="field">
              <label for="rb-alias">Automation Alias</label>
              <input id="rb-alias" type="text" value="${escapeHtml(rule.alias)}" />
            </div>
            <div class="field">
              <label for="rb-category">Domain Category</label>
              <select id="rb-category">
                <option value="lighting" ${rule.category === "lighting" ? "selected" : ""}>Lighting &amp; Presence</option>
                <option value="climate_energy" ${rule.category === "climate_energy" ? "selected" : ""}>Climate &amp; Energy</option>
                <option value="security" ${rule.category === "security" ? "selected" : ""}>Security &amp; Alerts</option>
                <option value="ai_other" ${rule.category === "ai_other" ? "selected" : ""}>AI / General</option>
              </select>
            </div>
          </div>
          <div class="form-grid">
            <div class="field">
              <label for="rb-desc">Description</label>
              <input id="rb-desc" type="text" value="${escapeHtml(rule.description || "")}" placeholder="What does this automation accomplish?" />
            </div>
            <div class="field">
              <label for="rb-mode">Execution Mode</label>
              <select id="rb-mode">
                ${["single", "restart", "queued", "parallel"]
                  .map((m) => `<option value="${m}" ${rule.mode === m ? "selected" : ""}>${m}</option>`)
                  .join("")}
              </select>
            </div>
          </div>
        </div>

        <!-- Stage 1: Triggers -->
        <div class="flow-stage">
          <div class="flow-stage-head">
            <div class="row">
              <span class="stage-tag when">WHEN</span>
              <strong>Triggers (${rule.triggers.length})</strong>
            </div>
            <button class="btn btn-sm btn-secondary" id="btn-add-trigger" type="button">+ Add Trigger</button>
          </div>
          <div class="flow-blocks">
            ${
              rule.triggers.length
                ? rule.triggers.map(renderTriggerBlock).join("")
                : `<p class="muted" style="margin:0;">Add at least one trigger to initiate this automation.</p>`
            }
          </div>
        </div>

        <div class="flow-connector" aria-hidden="true"></div>

        <!-- Stage 2: Conditions -->
        <div class="flow-stage">
          <div class="flow-stage-head">
            <div class="row">
              <span class="stage-tag if">IF</span>
              <strong>Conditions (${rule.conditions.length})</strong>
            </div>
            <button class="btn btn-sm btn-secondary" id="btn-add-condition" type="button">+ Add Condition</button>
          </div>
          <div class="flow-blocks">
            ${
              rule.conditions.length
                ? rule.conditions.map(renderConditionBlock).join("")
                : `<p class="muted" style="margin:0;">No guards configured — actions run whenever any trigger fires.</p>`
            }
          </div>
        </div>

        <div class="flow-connector" aria-hidden="true"></div>

        <!-- Stage 3: Actions -->
        <div class="flow-stage">
          <div class="flow-stage-head">
            <div class="row">
              <span class="stage-tag then">THEN</span>
              <strong>Actions (${rule.actions.length})</strong>
            </div>
            <button class="btn btn-sm btn-secondary" id="btn-add-action" type="button">+ Add Action</button>
          </div>
          <div class="flow-blocks">
            ${
              rule.actions.length
                ? rule.actions.map(renderActionBlock).join("")
                : `<p class="muted" style="margin:0;">Add one or more Home Assistant services, delays, or notifications.</p>`
            }
          </div>
        </div>
      </section>

      <!-- Right Column: Live HA YAML + Dry-Run + Deploy -->
      <aside class="panel stack builder-yaml-col" style="gap: 12px;">
        <div class="row">
          <div>
            <h2 class="panel-title">Home Assistant YAML</h2>
            <p class="panel-sub mono">${escapeHtml(rule.id)}</p>
          </div>
          <div class="spacer"></div>
          <button class="btn btn-sm btn-secondary" id="btn-copy-yaml" type="button">Copy</button>
        </div>

        <pre class="yaml-box" id="rb-yaml-preview">Compiling YAML...</pre>

        <div class="row-wrap">
          <button class="btn btn-secondary" id="btn-rb-dryrun" type="button">Dry-Run Test</button>
          <button class="btn btn-primary" id="btn-rb-save" type="button">Save Rule</button>
          <button class="btn btn-sage" id="btn-rb-deploy" type="button">Deploy to HA</button>
          <button class="btn btn-danger btn-sm" id="btn-rb-delete" type="button" style="margin-left:auto;">Delete</button>
        </div>

        ${
          store.dryRunResult
            ? `
          <div class="dry-run-box" id="rb-dryrun-result">
            <div class="row">
              <strong>Dry-Run Evaluation</strong>
              <span class="chip ${store.dryRunResult.would_execute ? "sage" : "amber"}" style="margin-left:auto;">
                ${store.dryRunResult.would_execute ? "Conditions Pass" : "Blocked by Condition"}
              </span>
            </div>
            ${store.dryRunResult.triggers_matched
              .map(
                (t) =>
                  `<div><strong>Trigger:</strong> ${escapeHtml(t.reason)} ${t.matched ? '<span class="chip sage">Active</span>' : ""}</div>`
              )
              .join("")}
            ${store.dryRunResult.conditions_evaluated
              .map(
                (c) =>
                  `<div><strong>Guard:</strong> ${escapeHtml(c.reason)} <span class="chip ${c.passed ? "sage" : "danger"}">${c.passed ? "PASS" : "FAIL"}</span></div>`
              )
              .join("")}
            <div class="muted">Planned actions: ${store.dryRunResult.planned_actions.length} step(s) ready.</div>
          </div>`
            : ""
        }
      </aside>
    </div>
  `;

  // Live YAML fetch
  const refreshYaml = async () => {
    const pre = document.getElementById("rb-yaml-preview");
    if (!pre) return;
    try {
      const res = await api.compileYaml(store.draftRule);
      pre.textContent = res.yaml;
    } catch (err) {
      pre.textContent = `# YAML preview error: ${err.message}`;
    }
  };
  refreshYaml();

  // Sidebar selections
  container.querySelectorAll("[data-select-rule]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const found = store.rules.find((r) => r.id === btn.dataset.selectRule);
      if (found) {
        store.draftRule = cloneRule(found);
        store.activeRuleId = found.id;
        store.dryRunResult = null;
        renderRuleBuilder(container, ctx);
      }
    });
  });

  container.querySelectorAll("[data-load-blueprint]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const bp = store.blueprints.find((b) => b.id === btn.dataset.loadBlueprint);
      if (bp) {
        const copy = cloneRule(bp);
        copy.id = `bp_${Date.now().toString(36)}`;
        copy.deployed_to_ha = false;
        store.draftRule = copy;
        store.activeRuleId = copy.id;
        store.dryRunResult = null;
        showToast(`Loaded blueprint: ${bp.alias}`);
        renderRuleBuilder(container, ctx);
      }
    });
  });

  document.getElementById("btn-rb-new")?.addEventListener("click", () => {
    store.draftRule = createBlankRule();
    store.activeRuleId = store.draftRule.id;
    store.dryRunResult = null;
    renderRuleBuilder(container, ctx);
  });

  document.getElementById("btn-rb-sync-ha")?.addEventListener("click", async () => {
    try {
      const res = await api.syncHaRules();
      showToast(`Imported ${res.added} new automation(s) from Home Assistant.`);
      await ctx.refreshAll();
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  // Meta bindings
  document.getElementById("rb-alias")?.addEventListener("input", (e) => {
    store.draftRule.alias = e.target.value;
    refreshYaml();
  });
  document.getElementById("rb-desc")?.addEventListener("input", (e) => {
    store.draftRule.description = e.target.value;
    refreshYaml();
  });
  document.getElementById("rb-category")?.addEventListener("change", (e) => {
    store.draftRule.category = e.target.value;
  });
  document.getElementById("rb-mode")?.addEventListener("change", (e) => {
    store.draftRule.mode = e.target.value;
    refreshYaml();
  });

  // Add / Remove blocks
  document.getElementById("btn-add-trigger")?.addEventListener("click", () => {
    store.draftRule.triggers.push({
      id: `tr_${Date.now().toString(36)}`,
      platform: "state",
      entity_id: store.states[0]?.entity_id || "binary_sensor.hallway_motion",
      to: "on",
    });
    renderRuleBuilder(container, ctx);
  });
  document.getElementById("btn-add-condition")?.addEventListener("click", () => {
    store.draftRule.conditions.push({
      id: `cd_${Date.now().toString(36)}`,
      condition: "sun",
      after: "sunset",
    });
    renderRuleBuilder(container, ctx);
  });
  document.getElementById("btn-add-action")?.addEventListener("click", () => {
    store.draftRule.actions.push({
      id: `ac_${Date.now().toString(36)}`,
      action_type: "service",
      service: "light.turn_on",
      entity_id: "light.living_room_main",
      data: {},
    });
    renderRuleBuilder(container, ctx);
  });

  container.querySelectorAll("[data-remove-trigger]").forEach((btn) => {
    btn.addEventListener("click", () => {
      store.draftRule.triggers.splice(Number(btn.dataset.removeTrigger), 1);
      renderRuleBuilder(container, ctx);
    });
  });
  container.querySelectorAll("[data-remove-condition]").forEach((btn) => {
    btn.addEventListener("click", () => {
      store.draftRule.conditions.splice(Number(btn.dataset.removeCondition), 1);
      renderRuleBuilder(container, ctx);
    });
  });
  container.querySelectorAll("[data-remove-action]").forEach((btn) => {
    btn.addEventListener("click", () => {
      store.draftRule.actions.splice(Number(btn.dataset.removeAction), 1);
      renderRuleBuilder(container, ctx);
    });
  });

  // Block field updates
  container.querySelectorAll("[data-t-field]").forEach((el) => {
    const evt = el.tagName === "SELECT" ? "change" : "input";
    el.addEventListener(evt, () => {
      const idx = Number(el.dataset.idx);
      const field = el.dataset.tField;
      const val = el.value === "" ? null : ["above", "below"].includes(field) ? Number(el.value) : el.value;
      store.draftRule.triggers[idx][field] = val;
      if (field === "platform") {
        renderRuleBuilder(container, ctx);
      } else {
        refreshYaml();
      }
    });
  });

  container.querySelectorAll("[data-c-field]").forEach((el) => {
    const evt = el.tagName === "SELECT" ? "change" : "input";
    el.addEventListener(evt, () => {
      const idx = Number(el.dataset.idx);
      const field = el.dataset.cField;
      const val = el.value === "" ? null : ["above", "below"].includes(field) ? Number(el.value) : el.value;
      store.draftRule.conditions[idx][field] = val;
      if (field === "condition") {
        renderRuleBuilder(container, ctx);
      } else {
        refreshYaml();
      }
    });
  });

  container.querySelectorAll("[data-a-field]").forEach((el) => {
    const evt = el.tagName === "SELECT" ? "change" : "input";
    el.addEventListener(evt, () => {
      const idx = Number(el.dataset.idx);
      const field = el.dataset.aField;
      if (field === "data_json") {
        try {
          store.draftRule.actions[idx].data = el.value.trim() ? JSON.parse(el.value) : {};
          el.style.borderColor = "";
        } catch {
          el.style.borderColor = "var(--accent-danger)";
          return;
        }
      } else {
        store.draftRule.actions[idx][field] = el.value || null;
      }
      if (field === "action_type") {
        renderRuleBuilder(container, ctx);
      } else {
        refreshYaml();
      }
    });
  });

  // Actions: Copy, Dry-Run, Save, Deploy, Delete
  document.getElementById("btn-copy-yaml")?.addEventListener("click", async () => {
    const txt = document.getElementById("rb-yaml-preview")?.textContent || "";
    try {
      await navigator.clipboard.writeText(txt);
      showToast("YAML copied to clipboard");
    } catch {
      showToast("Select and copy YAML from the preview panel");
    }
  });

  document.getElementById("btn-rb-dryrun")?.addEventListener("click", async () => {
    try {
      store.dryRunResult = await api.dryRunRule(store.draftRule);
      renderRuleBuilder(container, ctx);
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  document.getElementById("btn-rb-save")?.addEventListener("click", async () => {
    try {
      await api.saveRule(store.draftRule);
      showToast(`Saved "${store.draftRule.alias}"`);
      await ctx.refreshAll();
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  document.getElementById("btn-rb-deploy")?.addEventListener("click", async () => {
    try {
      await api.saveRule(store.draftRule);
      const res = await api.deployRule(store.draftRule.id);
      store.draftRule.deployed_to_ha = true;
      showToast(res.mode === "live" ? "Deployed directly to Home Assistant & reloaded!" : res.note);
      await ctx.refreshAll();
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  document.getElementById("btn-rb-delete")?.addEventListener("click", async () => {
    try {
      await api.deleteRule(store.draftRule.id, false);
      showToast(`Deleted "${store.draftRule.alias}"`);
      store.draftRule = null;
      store.activeRuleId = null;
      await ctx.refreshAll();
    } catch (err) {
      showToast(err.message, "error");
    }
  });
}
