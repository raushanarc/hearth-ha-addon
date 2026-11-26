import { api } from "../api.js";
import { entitiesByDomain, escapeHtml, formatShortTime, friendlyName, showToast, store } from "../state.js";

export function renderOverview(container, ctx) {
  const lights = entitiesByDomain("light");
  const lightsOn = lights.filter((l) => l.state === "on");
  const climates = entitiesByDomain("climate").filter((c) => c.entity_id !== "climate.model_3_climate");
  const primaryClimate = climates.find((c) => c.entity_id.includes("vitodens")) || climates[0];
  const people = entitiesByDomain("person").filter((p) => p.entity_id !== "person.mqtt_user");
  const homeCount = people.filter((p) => p.state === "home").length;
  const sirens = entitiesByDomain("siren");
  const sirenActive = sirens.some((s) => s.state === "on");
  const m3Lock = store.states.find((s) => s.entity_id === "lock.model_3_lock");

  const energy = store.energy || {};
  const powerW = energy.current_power_w ?? 0;
  const evPowerW = energy.ev_power_w ?? 0;
  const solisSoc = energy.solis_soc_pct ?? 0;
  const gasToday = energy.gas_today_m3 ?? 0;

  const openDoors = store.states.filter(
    (s) =>
      s.entity_id.startsWith("binary_sensor.") &&
      s.state === "on" &&
      (["door", "window", "garage_door", "opening"].includes(s.attributes?.device_class) || s.entity_id.includes("door_sensor"))
  );

  const keySwitches = [
    "switch.model_3_charge",
    "switch.side_access_inverter_control_6031042244290069_grid_peak_shaving",
    "switch.dehumidifier",
    "switch.mini_dehumidifier",
    "switch.pump",
  ]
    .map((id) => store.states.find((s) => s.entity_id === id))
    .filter(Boolean);

  const topAnomalies = store.anomalies.slice(0, 3);
  const totalInv = store.inventory?.total_entities || store.states.length;

  container.innerHTML = `
    <section class="kpi-strip" aria-label="Home Telemetry Summary">
      <article class="kpi-card">
        <div class="kpi-label">
          <span>Active Lighting</span>
          <span class="chip primary">${lightsOn.length}/${lights.length}</span>
        </div>
        <div class="kpi-value">${lightsOn.length} On</div>
        <div class="kpi-meta">${homeCount ? `${people[0]?.attributes?.friendly_name || "Home"} present` : "Away"} &middot; ${totalInv} HAOS entities</div>
      </article>

      <article class="kpi-card">
        <div class="kpi-label">
          <span>Vitodens &amp; Heating</span>
          <span class="chip steel">${escapeHtml(primaryClimate?.state || "off").toUpperCase()}</span>
        </div>
        <div class="kpi-value">${primaryClimate?.attributes?.current_temperature ?? "--"}&deg;C</div>
        <div class="kpi-meta">Target ${primaryClimate?.attributes?.temperature ?? "--"}&deg;C &middot; Gas ${gasToday} m&sup3; today</div>
      </article>

      <article class="kpi-card">
        <div class="kpi-label">
          <span>Solis &amp; Wall Connector</span>
          <span class="chip ${solisSoc < 35 && evPowerW > 4000 ? "danger" : "sage"}">SOC ${Math.round(solisSoc)}%</span>
        </div>
        <div class="kpi-value">${(powerW / 1000).toFixed(2)} kW</div>
        <div class="kpi-meta">EV ${(evPowerW / 1000).toFixed(2)} kW &middot; Model 3 ${Math.round(energy.model3_soc_pct ?? 0)}%</div>
      </article>

      <article class="kpi-card">
        <div class="kpi-label">
          <span>Security &amp; Life Safety</span>
          <span class="chip ${store.anomalies.length ? "amber" : "sage"}">${store.anomalies.length} alerts</span>
        </div>
        <div class="kpi-value">${sirenActive ? "Siren ON" : openDoors.length ? `${openDoors.length} Open` : "Secure"}</div>
        <div class="kpi-meta">Model 3 ${escapeHtml(m3Lock?.state || "locked")} &middot; 4 Smoke/Heat units</div>
      </article>
    </section>

    <div class="grid-main-side">
      <div class="stack">
        <!-- Quick Lighting & Scenes -->
        <section class="panel">
          <div class="panel-header">
            <div>
              <h2 class="panel-title">Lighting &amp; Scenes</h2>
              <p class="panel-sub">Kitchen ceiling grid, Living Room, Driveway &amp; Bedroom controls</p>
            </div>
            <button class="btn btn-sm btn-secondary" data-jump="lighting" type="button">Circadian View &rarr;</button>
          </div>
          <div class="row-wrap" style="margin-bottom: 14px;">
            ${entitiesByDomain("scene")
              .map(
                (sc) => `
              <button class="btn btn-sm btn-secondary" data-scene="${escapeHtml(sc.entity_id)}" type="button">
                ${escapeHtml(friendlyName(sc))}
              </button>`
              )
              .join("")}
          </div>
          <div class="entity-list">
            ${lights
              .slice(0, 6)
              .map((l) => {
                const isOn = l.state === "on";
                const pct = isOn ? Math.round(((l.attributes?.brightness ?? 180) / 255) * 100) : 0;
                const kelvin = l.attributes?.color_temp_kelvin ?? 2700;
                return `
                  <div class="entity-row">
                    <div class="entity-top">
                      <div>
                        <div class="entity-name">${escapeHtml(friendlyName(l))}</div>
                        <div class="entity-id">${escapeHtml(l.entity_id)} &middot; ${isOn ? `${pct}% &middot; ${kelvin}K` : "Off"}</div>
                      </div>
                      <button class="toggle ${isOn ? "on" : ""}" data-toggle-entity="${escapeHtml(l.entity_id)}" data-toggle-domain="light" aria-label="Toggle ${escapeHtml(friendlyName(l))}" type="button"></button>
                    </div>
                    ${
                      isOn
                        ? `<div class="slider-row">
                            <span>Brightness</span>
                            <input type="range" min="5" max="100" value="${pct}" data-light-bri="${escapeHtml(l.entity_id)}" aria-label="Brightness for ${escapeHtml(friendlyName(l))}" />
                            <span class="mono" style="text-align:right">${pct}%</span>
                          </div>`
                        : ""
                    }
                  </div>`;
              })
              .join("")}
          </div>
        </section>

        <!-- Heating, Solis & EV Quick Control -->
        <section class="panel">
          <div class="panel-header">
            <div>
              <h2 class="panel-title">Vitodens Boiler, Solis &amp; EV Load Guard</h2>
              <p class="panel-sub">Direct control of heating, Tesla Model 3 charging, peak shaving &amp; dehumidifiers</p>
            </div>
            <button class="btn btn-sm btn-secondary" data-jump="climate" type="button">Solar &amp; EV Deck &rarr;</button>
          </div>
          ${
            primaryClimate
              ? `
            <div class="thermostat-box" style="margin-bottom: 14px;">
              <div>
                <div class="entity-name">${escapeHtml(friendlyName(primaryClimate))}</div>
                <div class="entity-id">Current ${primaryClimate.attributes?.current_temperature ?? "--"}&deg;C &middot; ${escapeHtml(primaryClimate.attributes?.hvac_action || primaryClimate.state)}</div>
              </div>
              <div class="step-controls">
                <button class="icon-btn" id="ov-temp-down" data-climate-step="-0.5" data-climate-id="${escapeHtml(primaryClimate.entity_id)}" type="button" aria-label="Decrease temperature">&minus;</button>
                <div class="temp-readout tabular">${Number(primaryClimate.attributes?.temperature ?? 21).toFixed(1)}&deg;</div>
                <button class="icon-btn" id="ov-temp-up" data-climate-step="0.5" data-climate-id="${escapeHtml(primaryClimate.entity_id)}" type="button" aria-label="Increase temperature">+</button>
              </div>
            </div>
            <div class="row-wrap" style="margin-bottom: 14px;">
              <div class="seg-group">
                ${(primaryClimate.attributes?.hvac_modes || ["off", "heat", "auto"])
                  .map(
                    (m) => `
                  <button class="seg-btn ${primaryClimate.state === m ? "active" : ""}" data-hvac-mode="${escapeHtml(m)}" data-climate-id="${escapeHtml(primaryClimate.entity_id)}" type="button">${escapeHtml(m)}</button>`
                  )
                  .join("")}
              </div>
            </div>`
              : `<p class="muted">No climate entities found.</p>`
          }
          <div class="entity-list">
            ${keySwitches
              .map(
                (sw) => `
              <div class="entity-row">
                <div class="entity-top">
                  <div>
                    <div class="entity-name">${escapeHtml(friendlyName(sw))}</div>
                    <div class="entity-id">${escapeHtml(sw.entity_id)} ${sw.attributes?.current_power_w ? `&middot; ${sw.attributes.current_power_w} W` : ""}</div>
                  </div>
                  <button class="toggle ${sw.state === "on" ? "on" : ""}" data-toggle-entity="${escapeHtml(sw.entity_id)}" data-toggle-domain="switch" aria-label="Toggle ${escapeHtml(friendlyName(sw))}" type="button"></button>
                </div>
              </div>`
              )
              .join("")}
          </div>
        </section>
      </div>

      <!-- Right Column: Anomalies, Active Rules, Activity Feed -->
      <div class="stack">
        <section class="panel">
          <div class="panel-header">
            <div>
              <h2 class="panel-title">Anomaly Radar</h2>
              <p class="panel-sub">Solis/EV load balance, Vitodens thermal loss &amp; X-Sense safety checks</p>
            </div>
            <button class="btn btn-sm btn-secondary" data-jump="ai" type="button">AI Studio &rarr;</button>
          </div>
          ${
            topAnomalies.length
              ? `<div class="stack" style="gap: 10px;">
                  ${topAnomalies
                    .map(
                      (a) => `
                    <div class="anomaly-item ${escapeHtml(a.severity)}">
                      <div class="row">
                        <span class="chip ${a.severity === "critical" ? "danger" : a.severity === "warning" ? "amber" : "steel"}">${escapeHtml(a.severity).toUpperCase()}</span>
                        <span class="mono" style="font-size:11.5px; color:var(--text-muted); margin-left:auto;">${escapeHtml(a.metric)}</span>
                      </div>
                      <strong style="font-size:13.5px;">${escapeHtml(a.title)}</strong>
                      <p class="muted" style="margin:0; font-size:12.5px;">${escapeHtml(a.summary)}</p>
                      <div class="row-wrap">
                        ${
                          a.quick_fix
                            ? `<button class="btn btn-sm btn-primary" data-quick-fix='${escapeHtml(JSON.stringify(a.quick_fix))}' type="button">${escapeHtml(a.quick_fix.label)}</button>`
                            : ""
                        }
                        ${
                          a.suggested_rule_prompt
                            ? `<button class="btn btn-sm btn-secondary" data-ai-prompt="${escapeHtml(a.suggested_rule_prompt)}" type="button">Build Guard Rule</button>`
                            : ""
                        }
                      </div>
                    </div>`
                    )
                    .join("")}
                </div>`
              : `<p class="muted">No active anomalies detected across ${store.states.length} monitored entities.</p>`
          }
        </section>

        <section class="panel">
          <div class="panel-header">
            <div>
              <h2 class="panel-title">HAOS Automations</h2>
              <p class="panel-sub">${store.rules.length} blueprints &amp; custom rules wired to your entities</p>
            </div>
            <button class="btn btn-sm btn-secondary" data-jump="builder" type="button">Open Builder &rarr;</button>
          </div>
          <div class="entity-list">
            ${store.rules
              .slice(0, 5)
              .map(
                (r) => `
              <div class="entity-row">
                <div class="entity-top">
                  <div>
                    <div class="entity-name">${escapeHtml(r.alias)}</div>
                    <div class="entity-id">${r.triggers.length} trigger &middot; ${r.conditions.length} cond &middot; ${r.actions.length} action ${r.deployed_to_ha ? "&middot; Deployed" : ""}</div>
                  </div>
                  <button class="btn btn-sm btn-ghost" data-edit-rule="${escapeHtml(r.id)}" type="button">Edit</button>
                </div>
              </div>`
              )
              .join("")}
          </div>
        </section>

        <section class="panel">
          <div class="panel-header">
            <div>
              <h2 class="panel-title">Live Event Feed</h2>
              <p class="panel-sub">Recent HAOS state transitions</p>
            </div>
          </div>
          <div>
            ${store.logbook
              .slice(0, 6)
              .map(
                (ev) => `
              <div class="log-row">
                <span class="log-time">${formatShortTime(ev.when)}</span>
                <div>
                  <strong>${escapeHtml(ev.name || ev.entity_id)}</strong>
                  <span class="muted"> ${escapeHtml(ev.message || ev.state || "")}</span>
                </div>
              </div>`
              )
              .join("")}
          </div>
        </section>
      </div>
    </div>
  `;

  container.querySelectorAll("[data-jump]").forEach((btn) => {
    btn.addEventListener("click", () => ctx.navigate(btn.dataset.jump));
  });
  container.querySelectorAll("[data-edit-rule]").forEach((btn) => {
    btn.addEventListener("click", () => ctx.openRuleInBuilder(btn.dataset.editRule));
  });
  container.querySelectorAll("[data-toggle-entity]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      try {
        await api.callService(btn.dataset.toggleDomain, "toggle", btn.dataset.toggleEntity);
        await ctx.refreshAll();
      } catch (err) {
        showToast(err.message, "error");
      }
    });
  });
  container.querySelectorAll("[data-light-bri]").forEach((slider) => {
    slider.addEventListener("change", async () => {
      try {
        await api.callService("light", "turn_on", slider.dataset.lightBri, { brightness_pct: Number(slider.value) });
        await ctx.refreshAll();
      } catch (err) {
        showToast(err.message, "error");
      }
    });
  });
  container.querySelectorAll("[data-scene]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      try {
        await api.callService("scene", "turn_on", btn.dataset.scene);
        showToast(`Activated ${btn.textContent.trim()}`);
        await ctx.refreshAll();
      } catch (err) {
        showToast(err.message, "error");
      }
    });
  });
  container.querySelectorAll("[data-climate-step]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const ent = store.states.find((s) => s.entity_id === btn.dataset.climateId);
      const next = Number(ent?.attributes?.temperature ?? 21) + Number(btn.dataset.climateStep);
      try {
        await api.callService("climate", "set_temperature", btn.dataset.climateId, { temperature: Math.round(next * 10) / 10 });
        await ctx.refreshAll();
      } catch (err) {
        showToast(err.message, "error");
      }
    });
  });
  container.querySelectorAll("[data-hvac-mode]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      try {
        await api.callService("climate", "set_hvac_mode", btn.dataset.climateId, { hvac_mode: btn.dataset.hvacMode });
        await ctx.refreshAll();
      } catch (err) {
        showToast(err.message, "error");
      }
    });
  });
  container.querySelectorAll("[data-quick-fix]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const fix = JSON.parse(btn.dataset.quickFix);
      try {
        await api.callService(fix.domain, fix.service, fix.entity_id, fix.data || {});
        showToast(`Applied: ${fix.label}`);
        await ctx.refreshAll();
      } catch (err) {
        showToast(err.message, "error");
      }
    });
  });
  container.querySelectorAll("[data-ai-prompt]").forEach((btn) => {
    btn.addEventListener("click", () => ctx.openAiWithPrompt(btn.dataset.aiPrompt));
  });
}
