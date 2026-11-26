import { api } from "../api.js";
import { entitiesByDomain, escapeHtml, friendlyName, showToast, store } from "../state.js";

function circadianSvg() {
  const nowHour = new Date().getHours() + new Date().getMinutes() / 60;
  const w = 680;
  const h = 190;
  const padL = 44;
  const padR = 16;
  const padT = 18;
  const padB = 30;
  const plotW = w - padL - padR;
  const plotH = h - padT - padB;

  const points = [];
  for (let hr = 0; hr <= 24; hr++) {
    const dayFactor = Math.max(0, Math.sin(((hr - 6) * Math.PI) / 14));
    const kelvin = hr >= 6 && hr <= 20 ? 2300 + dayFactor * 2900 : 2200;
    const x = padL + (hr / 24) * plotW;
    const y = padT + plotH - ((kelvin - 2000) / 3600) * plotH;
    points.push({ hr, kelvin: Math.round(kelvin), x, y });
  }
  const lineD = points.map((p, i) => `${i === 0 ? "M" : "L"}${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(" ");
  const areaD = `${lineD} L${(padL + plotW).toFixed(1)},${(padT + plotH).toFixed(1)} L${padL},${(padT + plotH).toFixed(1)} Z`;
  const nowX = padL + (nowHour / 24) * plotW;

  return `
    <svg class="chart-svg" viewBox="0 0 ${w} ${h}" role="img" aria-label="24-hour Circadian Color Temperature Curve">
      <defs>
        <linearGradient id="circadianFill" x1="0" y1="0" x2="1" y2="0">
          <stop offset="0%" stop-color="hsl(24, 78%, 50%)" stop-opacity="0.22" />
          <stop offset="50%" stop-color="hsl(204, 65%, 52%)" stop-opacity="0.24" />
          <stop offset="100%" stop-color="hsl(24, 78%, 50%)" stop-opacity="0.22" />
        </linearGradient>
      </defs>
      ${[2500, 3500, 4500, 5500]
        .map((k) => {
          const y = padT + plotH - ((k - 2000) / 3600) * plotH;
          return `<line x1="${padL}" y1="${y}" x2="${w - padR}" y2="${y}" stroke="var(--border-hairline)" stroke-dasharray="3 3" />
                  <text x="${padL - 8}" y="${y + 4}" text-anchor="end" font-size="10.5" fill="var(--text-muted)" font-family="var(--font-mono)">${k}K</text>`;
        })
        .join("")}
      <path d="${areaD}" fill="url(#circadianFill)" />
      <path d="${lineD}" fill="none" stroke="var(--accent-primary)" stroke-width="2.4" stroke-linecap="round" />
      <line x1="${nowX.toFixed(1)}" y1="${padT}" x2="${nowX.toFixed(1)}" y2="${padT + plotH}" stroke="var(--text-primary)" stroke-width="1.4" stroke-dasharray="3 3" />
      <circle cx="${nowX.toFixed(1)}" cy="${(padT + 8).toFixed(1)}" r="3.5" fill="var(--text-primary)" />
      ${[0, 6, 12, 18, 24]
        .map((hr) => {
          const x = padL + (hr / 24) * plotW;
          return `<text x="${x}" y="${h - 8}" text-anchor="middle" font-size="10.5" fill="var(--text-muted)" font-family="var(--font-mono)">${String(hr).padStart(2, "0")}:00</text>`;
        })
        .join("")}
    </svg>
  `;
}

export function renderLightingView(container, ctx) {
  const lights = entitiesByDomain("light");
  const decoSwitches = ["switch.front_deco_light", "switch.hut_deco_light", "switch.studio_deco_light"]
    .map((id) => store.states.find((s) => s.entity_id === id))
    .filter(Boolean);
  const people = entitiesByDomain("person", "device_tracker");
  const scenes = entitiesByDomain("scene");

  container.innerHTML = `
    <div class="grid-main-side">
      <div class="stack">
        <section class="panel">
          <div class="panel-header">
            <div>
              <h2 class="panel-title">Circadian Color Temperature Schedule</h2>
              <p class="panel-sub">Automatic daylight alignment from 2200K warm amber to 5200K solar noon</p>
            </div>
            <button class="btn btn-sm btn-primary" id="btn-apply-circadian" type="button">Apply Now to Active Lights</button>
          </div>
          <div class="chart-wrap">${circadianSvg()}</div>
        </section>

        <section class="panel">
          <div class="panel-header">
            <div>
              <h2 class="panel-title">Room &amp; Exterior Lighting</h2>
              <p class="panel-sub">${lights.length} dimmable bulbs &amp; downlights + ${decoSwitches.length} exterior deco switches</p>
            </div>
          </div>
          <div class="entity-list">
            ${lights
              .map((l) => {
                const isOn = l.state === "on";
                const pct = isOn ? Math.round(((l.attributes?.brightness ?? 180) / 255) * 100) : 0;
                const kelvin = l.attributes?.color_temp_kelvin ?? 2700;
                return `
                  <div class="entity-row">
                    <div class="entity-top">
                      <div>
                        <div class="entity-name">${escapeHtml(friendlyName(l))}</div>
                        <div class="entity-id">${escapeHtml(l.entity_id)} ${l.attributes?.area ? `&middot; ${escapeHtml(l.attributes.area)}` : ""}</div>
                      </div>
                      <button class="toggle ${isOn ? "on" : ""}" data-toggle-light="${escapeHtml(l.entity_id)}" type="button" aria-label="Toggle ${escapeHtml(friendlyName(l))}"></button>
                    </div>
                    <div class="slider-row">
                      <span>Brightness</span>
                      <input type="range" min="1" max="100" value="${pct || 50}" data-bri-light="${escapeHtml(l.entity_id)}" />
                      <span class="mono" style="text-align:right">${pct}%</span>
                    </div>
                    <div class="slider-row">
                      <span>Warmth</span>
                      <input type="range" min="2200" max="5500" step="100" value="${kelvin}" data-kelvin-light="${escapeHtml(l.entity_id)}" />
                      <span class="mono" style="text-align:right">${kelvin}K</span>
                    </div>
                  </div>`;
              })
              .join("")}
            ${decoSwitches
              .map(
                (sw) => `
              <div class="entity-row">
                <div class="entity-top">
                  <div>
                    <div class="entity-name">${escapeHtml(friendlyName(sw))}</div>
                    <div class="entity-id">${escapeHtml(sw.entity_id)} ${sw.attributes?.current_power_w ? `&middot; ${sw.attributes.current_power_w} W` : ""}</div>
                  </div>
                  <button class="toggle ${sw.state === "on" ? "on" : ""}" data-toggle-deco="${escapeHtml(sw.entity_id)}" type="button" aria-label="Toggle ${escapeHtml(friendlyName(sw))}"></button>
                </div>
              </div>`
              )
              .join("")}
          </div>
        </section>
      </div>

      <div class="stack">
        <section class="panel">
          <div class="panel-header">
            <div>
              <h2 class="panel-title">Presence &amp; Device Trackers</h2>
              <p class="panel-sub">Used for arrival, departure &amp; away-mode lighting guards</p>
            </div>
          </div>
          <div class="entity-list">
            ${people
              .map(
                (p) => `
              <div class="entity-row">
                <div class="entity-top">
                  <div>
                    <div class="entity-name">${escapeHtml(friendlyName(p))}</div>
                    <div class="entity-id">${escapeHtml(p.entity_id)}</div>
                  </div>
                  <span class="chip ${p.state === "home" ? "sage" : "amber"}">${escapeHtml(p.state)}</span>
                </div>
              </div>`
              )
              .join("")}
          </div>
        </section>

        <section class="panel">
          <div class="panel-header">
            <div>
              <h2 class="panel-title">Scenes</h2>
              <p class="panel-sub">Instant Kitchen, Exterior &amp; Goodnight presets</p>
            </div>
          </div>
          <div class="stack" style="gap:8px;">
            ${scenes
              .map(
                (s) => `
              <button class="btn btn-secondary" data-scene-run="${escapeHtml(s.entity_id)}" type="button" style="justify-content:space-between;">
                <span>${escapeHtml(friendlyName(s))}</span>
                <span class="mono" style="font-size:11px; color:var(--text-muted);">Activate &rarr;</span>
              </button>`
              )
              .join("")}
          </div>
        </section>
      </div>
    </div>
  `;

  document.getElementById("btn-apply-circadian")?.addEventListener("click", async () => {
    const hr = new Date().getHours();
    const dayFactor = Math.max(0, Math.sin(((hr - 6) * Math.PI) / 14));
    const targetK = hr >= 6 && hr <= 20 ? Math.round(2300 + dayFactor * 2900) : 2200;
    const targetPct = hr >= 7 && hr <= 19 ? 85 : 45;
    const active = lights.filter((l) => l.state === "on");
    for (const l of active) {
      await api.callService("light", "turn_on", l.entity_id, {
        brightness_pct: targetPct,
        color_temp_kelvin: targetK,
      });
    }
    showToast(`Applied ${targetK}K @ ${targetPct}% to ${active.length} active light(s)`);
    await ctx.refreshAll();
  });

  container.querySelectorAll("[data-toggle-light]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      await api.callService("light", "toggle", btn.dataset.toggleLight);
      await ctx.refreshAll();
    });
  });

  container.querySelectorAll("[data-toggle-deco]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      await api.callService("switch", "toggle", btn.dataset.toggleDeco);
      await ctx.refreshAll();
    });
  });

  container.querySelectorAll("[data-bri-light]").forEach((el) => {
    el.addEventListener("change", async () => {
      await api.callService("light", "turn_on", el.dataset.briLight, { brightness_pct: Number(el.value) });
      await ctx.refreshAll();
    });
  });

  container.querySelectorAll("[data-kelvin-light]").forEach((el) => {
    el.addEventListener("change", async () => {
      await api.callService("light", "turn_on", el.dataset.kelvinLight, { color_temp_kelvin: Number(el.value) });
      await ctx.refreshAll();
    });
  });

  container.querySelectorAll("[data-scene-run]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      await api.callService("scene", "turn_on", btn.dataset.sceneRun);
      showToast(`Scene activated: ${btn.dataset.sceneRun}`);
      await ctx.refreshAll();
    });
  });
}

function energy24hSvg(series) {
  if (!series?.length) return `<p class="muted">Energy telemetry unavailable.</p>`;
  const w = 720;
  const h = 220;
  const padL = 42;
  const padR = 16;
  const padT = 20;
  const padB = 32;
  const plotW = w - padL - padR;
  const plotH = h - padT - padB;
  const maxKw = Math.max(6.0, ...series.map((d) => Math.max(d.load_kw, d.solar_kw)));
  const barW = plotW / series.length - 4;

  const solarPath = series
    .map((d, i) => {
      const x = padL + (i + 0.5) * (plotW / series.length);
      const y = padT + plotH - (d.solar_kw / maxKw) * plotH;
      return `${i === 0 ? "M" : "L"}${x.toFixed(1)},${y.toFixed(1)}`;
    })
    .join(" ");

  return `
    <svg class="chart-svg" viewBox="0 0 ${w} ${h}" role="img" aria-label="24-hour Power Load, Solis Solar Generation, and Tariff Bands">
      ${series
        .map((d, i) => {
          if (d.tariff !== "peak") return "";
          const x = padL + i * (plotW / series.length);
          return `<rect x="${x.toFixed(1)}" y="${padT}" width="${(plotW / series.length).toFixed(1)}" height="${plotH}" fill="var(--accent-danger)" opacity="0.09" />`;
        })
        .join("")}
      ${[0, 2, 4, 6]
        .filter((v) => v <= maxKw + 0.5)
        .map((v) => {
          const y = padT + plotH - (v / maxKw) * plotH;
          return `<line x1="${padL}" y1="${y}" x2="${w - padR}" y2="${y}" stroke="var(--border-hairline)" stroke-dasharray="3 3" />
                  <text x="${padL - 8}" y="${y + 4}" text-anchor="end" font-size="10.5" fill="var(--text-muted)" font-family="var(--font-mono)">${v}kW</text>`;
        })
        .join("")}
      ${series
        .map((d, i) => {
          const x = padL + i * (plotW / series.length) + 2;
          const bh = (d.load_kw / maxKw) * plotH;
          const y = padT + plotH - bh;
          const fill = d.tariff === "peak" ? "var(--accent-danger)" : d.tariff === "mid" ? "var(--accent-primary)" : "var(--accent-steel)";
          return `<rect x="${x.toFixed(1)}" y="${y.toFixed(1)}" width="${Math.max(4, barW).toFixed(1)}" height="${bh.toFixed(1)}" rx="2" fill="${fill}" opacity="0.86"><title>${d.hour}: ${d.load_kw} kW load (${d.tariff} @ ${d.rate}/kWh), ${d.solar_kw} kW solar</title></rect>`;
        })
        .join("")}
      <path d="${solarPath}" fill="none" stroke="var(--accent-sage)" stroke-width="2.4" stroke-linecap="round" />
      ${series
        .filter((_, i) => i % 3 === 0)
        .map((d, idx) => {
          const i = idx * 3;
          const x = padL + (i + 0.5) * (plotW / series.length);
          return `<text x="${x.toFixed(1)}" y="${h - 8}" text-anchor="middle" font-size="10.5" fill="var(--text-muted)" font-family="var(--font-mono)">${d.hour}</text>`;
        })
        .join("")}
    </svg>
  `;
}

export function renderClimateView(container, ctx) {
  const climates = entitiesByDomain("climate").filter((c) => c.entity_id !== "climate.model_3_climate");
  const dhw = store.states.find((s) => s.entity_id.startsWith("water_heater."));
  const energy = store.energy || { current_power_w: 0, ev_power_w: 0, solis_soc_pct: 0, model3_soc_pct: 0, gas_today_m3: 0, series_24h: [] };

  const solisMode = store.states.find((s) => s.entity_id === "select.inverter_control_6031042244290069_storage_mode");
  const solisSwitches = [
    "switch.side_access_inverter_control_6031042244290069_grid_peak_shaving",
    "switch.inverter_control_6031042244290069_allow_grid_charging",
    "switch.inverter_control_6031042244290069_allow_export",
  ]
    .map((id) => store.states.find((s) => s.entity_id === id))
    .filter(Boolean);

  const m3Charge = store.states.find((s) => s.entity_id === "switch.model_3_charge");
  const m3Amps = store.states.find((s) => s.entity_id === "number.model_3_charge_current");
  const m3Limit = store.states.find((s) => s.entity_id === "number.model_3_charge_limit");

  const applianceSwitches = [
    "switch.dehumidifier",
    "switch.mini_dehumidifier",
    "switch.pump",
    "switch.tp_link_p110_uk",
    "switch.bedroom_unnamed_p304m_projector",
    "switch.bedroom_unnamed_p304m_printer",
  ]
    .map((id) => store.states.find((s) => s.entity_id === id))
    .filter(Boolean);

  container.innerHTML = `
    <div class="stack">
      <section class="panel">
        <div class="panel-header">
          <div>
            <h2 class="panel-title">Solis Solar, Home Battery &amp; Tesla EV 24-Hour Profile</h2>
            <p class="panel-sub">Shaded zone marks Peak Tariff window (17:00–19:00) &middot; Green curve = Solis solar output &middot; Vitodens gas today: ${energy.gas_today_m3} m&sup3;</p>
          </div>
          <div class="row-wrap">
            <span class="chip sage">Solis SOC ${Math.round(energy.solis_soc_pct)}%</span>
            <span class="chip danger">EV ${(energy.ev_power_w / 1000).toFixed(2)} kW</span>
            <span class="chip steel">Model 3 ${Math.round(energy.model3_soc_pct)}%</span>
          </div>
        </div>
        <div class="chart-wrap">${energy24hSvg(energy.series_24h)}</div>
      </section>

      <div class="grid-2">
        <!-- Solis Hybrid Inverter + Tesla Model 3 & Wall Connector -->
        <section class="panel stack" style="gap:14px;">
          <div>
            <h2 class="panel-title">Solis Inverter &amp; Tesla Model 3 Charging</h2>
            <p class="panel-sub">Side Access inverter control + Parking Model 3 charge current</p>
          </div>

          ${
            solisMode
              ? `<div class="field">
                  <label for="solis-storage-mode">Solis Storage Mode</label>
                  <select id="solis-storage-mode" data-select-entity="${escapeHtml(solisMode.entity_id)}">
                    ${(solisMode.attributes?.options || ["Self-Use", "Feed-in Priority", "Backup Mode", "Off-Grid"])
                      .map((opt) => `<option value="${escapeHtml(opt)}" ${solisMode.state === opt ? "selected" : ""}>${escapeHtml(opt)}</option>`)
                      .join("")}
                  </select>
                </div>`
              : ""
          }

          <div class="entity-list">
            ${solisSwitches
              .map(
                (sw) => `
              <div class="entity-row">
                <div class="entity-top">
                  <div>
                    <div class="entity-name">${escapeHtml(friendlyName(sw))}</div>
                    <div class="entity-id">${escapeHtml(sw.entity_id)}</div>
                  </div>
                  <button class="toggle ${sw.state === "on" ? "on" : ""}" data-sw-toggle="${escapeHtml(sw.entity_id)}" type="button"></button>
                </div>
              </div>`
              )
              .join("")}

            ${
              m3Charge
                ? `<div class="entity-row">
                    <div class="entity-top">
                      <div>
                        <div class="entity-name">${escapeHtml(friendlyName(m3Charge))}</div>
                        <div class="entity-id">switch.model_3_charge &middot; ${(energy.ev_power_w / 1000).toFixed(2)} kW &middot; Limit ${m3Limit?.state || 80}%</div>
                      </div>
                      <button class="toggle ${m3Charge.state === "on" ? "on" : ""}" data-sw-toggle="switch.model_3_charge" type="button"></button>
                    </div>
                    ${
                      m3Amps
                        ? `<div class="slider-row">
                            <span>Current</span>
                            <input type="range" min="5" max="32" step="1" value="${Number(m3Amps.state)}" data-num-entity="number.model_3_charge_current" />
                            <span class="mono" style="text-align:right">${Number(m3Amps.state)} A</span>
                          </div>`
                        : ""
                    }
                  </div>`
                : ""
            }
          </div>
        </section>

        <!-- Viessmann Vitodens 050-W Boiler & Multi-Zone Thermostats -->
        <section class="panel stack" style="gap:12px;">
          <div>
            <h2 class="panel-title">Viessmann Vitodens &amp; Zone Thermostats</h2>
            <p class="panel-sub">Boiler, Domestic Hot Water, Living Room, Kitchen, Corridor &amp; Attic</p>
          </div>
          ${
            dhw
              ? `<div class="thermostat-box">
                  <div>
                    <div class="entity-name">${escapeHtml(friendlyName(dhw))}</div>
                    <div class="entity-id">Current ${dhw.attributes?.current_temperature ?? "--"}&deg;C &middot; Target ${dhw.attributes?.temperature ?? 55}&deg;C</div>
                  </div>
                  <span class="chip ${dhw.state === "on" ? "primary" : ""}">${escapeHtml(dhw.state).toUpperCase()}</span>
                </div>`
              : ""
          }
          <div class="stack" style="gap: 10px;">
            ${climates
              .map(
                (c) => `
              <div class="thermostat-box" style="flex-direction:column; align-items:stretch; gap:10px;">
                <div class="row">
                  <div>
                    <div class="entity-name">${escapeHtml(friendlyName(c))}</div>
                    <div class="entity-id">${escapeHtml(c.entity_id)} &middot; ${c.attributes?.current_temperature ?? "--"}&deg;C</div>
                  </div>
                  <div class="spacer"></div>
                  <div class="step-controls">
                    <button class="icon-btn" data-cl-step="-0.5" data-cl-id="${escapeHtml(c.entity_id)}" type="button">&minus;</button>
                    <div class="temp-readout tabular" style="font-size:24px;">${Number(c.attributes?.temperature ?? 20).toFixed(1)}&deg;</div>
                    <button class="icon-btn" data-cl-step="0.5" data-cl-id="${escapeHtml(c.entity_id)}" type="button">+</button>
                  </div>
                </div>
                <div class="seg-group">
                  ${(c.attributes?.hvac_modes || ["off", "heat", "auto"])
                    .map(
                      (m) => `
                    <button class="seg-btn ${c.state === m ? "active" : ""}" data-cl-mode="${escapeHtml(m)}" data-cl-id="${escapeHtml(c.entity_id)}" type="button">${escapeHtml(m)}</button>`
                    )
                    .join("")}
                </div>
              </div>`
              )
              .join("")}
          </div>
        </section>
      </div>

      <!-- Dehumidifiers, Hot Press Pump & Energy Plugs -->
      <section class="panel">
        <div class="panel-header">
          <div>
            <h2 class="panel-title">Dehumidifiers, Hot Press Pump &amp; Smart Plugs</h2>
            <p class="panel-sub">Master Bedroom, Ensuite, Hot press, TP-Link P110 &amp; Bedroom Tapo P304M strip</p>
          </div>
        </div>
        <div class="grid-2">
          ${applianceSwitches
            .map(
              (sw) => `
            <div class="entity-row" style="border:1px solid var(--border-hairline); border-radius:var(--radius-sm); padding:12px;">
              <div class="entity-top">
                <div>
                  <div class="entity-name">${escapeHtml(friendlyName(sw))}</div>
                  <div class="entity-id">${escapeHtml(sw.entity_id)} ${sw.attributes?.current_power_w ? `&middot; ${sw.attributes.current_power_w} W` : ""}</div>
                </div>
                <button class="toggle ${sw.state === "on" ? "on" : ""}" data-sw-toggle="${escapeHtml(sw.entity_id)}" type="button"></button>
              </div>
            </div>`
            )
            .join("")}
        </div>
      </section>
    </div>
  `;

  document.getElementById("solis-storage-mode")?.addEventListener("change", async (e) => {
    await api.callService("select", "select_option", e.target.dataset.selectEntity, { option: e.target.value });
    showToast(`Solis storage mode -> ${e.target.value}`);
    await ctx.refreshAll();
  });

  container.querySelectorAll("[data-num-entity]").forEach((el) => {
    el.addEventListener("change", async () => {
      await api.callService("number", "set_value", el.dataset.numEntity, { value: Number(el.value) });
      showToast(`Model 3 charge current set to ${el.value} A`);
      await ctx.refreshAll();
    });
  });

  container.querySelectorAll("[data-cl-step]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const ent = store.states.find((s) => s.entity_id === btn.dataset.clId);
      const next = Number(ent?.attributes?.temperature ?? 20) + Number(btn.dataset.clStep);
      await api.callService("climate", "set_temperature", btn.dataset.clId, { temperature: Math.round(next * 10) / 10 });
      await ctx.refreshAll();
    });
  });

  container.querySelectorAll("[data-cl-mode]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      await api.callService("climate", "set_hvac_mode", btn.dataset.clId, { hvac_mode: btn.dataset.clMode });
      await ctx.refreshAll();
    });
  });

  container.querySelectorAll("[data-sw-toggle]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      await api.callService("switch", "toggle", btn.dataset.swToggle);
      await ctx.refreshAll();
    });
  });
}

export function renderSecurityView(container, ctx) {
  const sirens = entitiesByDomain("siren");
  const m3Lock = store.states.find((s) => s.entity_id === "lock.model_3_lock");
  const m3Sentry = store.states.find((s) => s.entity_id === "switch.model_3_sentry_mode");
  const camDetections = store.states.filter((s) => s.entity_id.startsWith("switch.") && s.entity_id.endsWith("_person_detection"));
  const sensors = entitiesByDomain("binary_sensor").filter(
    (s) => !s.entity_id.includes("burner") && !s.entity_id.includes("vehicle_connected") && !s.entity_id.includes("wan_status")
  );
  const isSandbox = store.mode !== "live";

  container.innerHTML = `
    <div class="grid-main-side">
      <div class="stack">
        <!-- Smart Hub Sirens + Tesla Model 3 Security -->
        <section class="panel stack" style="gap:14px;">
          <div class="panel-header" style="margin-bottom:0;">
            <div>
              <h2 class="panel-title">Smart Hub Sirens &amp; Vehicle Security</h2>
              <p class="panel-sub">Hallway &amp; Kitchen Smart Hubs + Parking Tesla Model 3 Lock &amp; Sentry</p>
            </div>
          </div>
          <div class="grid-2">
            ${sirens
              .map(
                (sr) => `
              <div class="thermostat-box">
                <div>
                  <div class="entity-name">${escapeHtml(friendlyName(sr))}</div>
                  <div class="entity-id">${escapeHtml(sr.entity_id)}</div>
                </div>
                <button class="btn btn-sm ${sr.state === "on" ? "btn-danger" : "btn-secondary"}" data-siren-toggle="${escapeHtml(sr.entity_id)}" type="button">
                  ${sr.state === "on" ? "Silence Siren" : "Test Siren"}
                </button>
              </div>`
              )
              .join("")}
            ${
              m3Lock
                ? `<div class="thermostat-box">
                    <div>
                      <div class="entity-name">${escapeHtml(friendlyName(m3Lock))}</div>
                      <div class="entity-id">${escapeHtml(m3Lock.entity_id)} &middot; ${escapeHtml(m3Lock.state)}</div>
                    </div>
                    <button class="btn btn-sm ${m3Lock.state === "locked" ? "btn-secondary" : "btn-primary"}" data-lock-toggle="${escapeHtml(m3Lock.entity_id)}" data-lock-state="${escapeHtml(m3Lock.state)}" type="button">
                      ${m3Lock.state === "locked" ? "Unlock" : "Lock"}
                    </button>
                  </div>`
                : ""
            }
            ${
              m3Sentry
                ? `<div class="thermostat-box">
                    <div>
                      <div class="entity-name">${escapeHtml(friendlyName(m3Sentry))}</div>
                      <div class="entity-id">${escapeHtml(m3Sentry.entity_id)}</div>
                    </div>
                    <button class="toggle ${m3Sentry.state === "on" ? "on" : ""}" data-sec-sw="${escapeHtml(m3Sentry.entity_id)}" type="button"></button>
                  </div>`
                : ""
            }
          </div>
        </section>

        <!-- Perimeter, Motion & X-Sense Smoke/Heat Alarms -->
        <section class="panel">
          <div class="panel-header">
            <div>
              <h2 class="panel-title">X-Sense Fire/Heat Alarms &amp; Perimeter Sensors</h2>
              <p class="panel-sub">${isSandbox ? "Click Simulate on any Smoke/Heat or Door sensor to test emergency escalation and Anomaly Radar." : "Live binary_sensor states from your HAOS instance."}</p>
            </div>
          </div>
          <div class="entity-list">
            ${sensors
              .map((s) => {
                const isOnlineSensor = s.entity_id.endsWith("_online_status");
                const alertActive = isOnlineSensor ? s.state !== "on" : s.state === "on";
                const dclass = s.attributes?.device_class || "sensor";
                const stateLabel = isOnlineSensor
                  ? s.state === "on"
                    ? "ONLINE"
                    : "OFFLINE"
                  : dclass === "door"
                  ? s.state === "on"
                    ? "OPEN"
                    : "CLOSED"
                  : dclass === "smoke"
                  ? s.state === "on"
                    ? "SMOKE!"
                    : "CLEAR"
                  : dclass === "heat"
                  ? s.state === "on"
                    ? "HEAT!"
                    : "CLEAR"
                  : s.state === "on"
                  ? "DETECTED"
                  : "CLEAR";
                return `
                  <div class="entity-row">
                    <div class="entity-top">
                      <div>
                        <div class="entity-name">${escapeHtml(friendlyName(s))}</div>
                        <div class="entity-id">${escapeHtml(s.entity_id)}</div>
                      </div>
                      <div class="row">
                        <span class="chip ${alertActive ? "danger" : "sage"}">${stateLabel}</span>
                        ${
                          isSandbox
                            ? `<button class="btn btn-sm btn-secondary" data-sim-sensor="${escapeHtml(s.entity_id)}" data-next-state="${s.state === "on" ? "off" : "on"}" type="button">Simulate</button>`
                            : ""
                        }
                      </div>
                    </div>
                  </div>`;
              })
              .join("")}
          </div>
        </section>
      </div>

      <!-- Right Column: Tapo Camera Detection & Galaxy S24 Ultra / iPad Notifier -->
      <div class="stack">
        <section class="panel">
          <div class="panel-header">
            <div>
              <h2 class="panel-title">Tapo Camera Person Detection</h2>
              <p class="panel-sub">Porch, Front Yard, Backyard &amp; Hallway cameras</p>
            </div>
          </div>
          <div class="entity-list">
            ${camDetections
              .map(
                (sw) => `
              <div class="entity-row">
                <div class="entity-top">
                  <div>
                    <div class="entity-name">${escapeHtml(friendlyName(sw))}</div>
                    <div class="entity-id">${escapeHtml(sw.entity_id)}</div>
                  </div>
                  <button class="toggle ${sw.state === "on" ? "on" : ""}" data-sec-sw="${escapeHtml(sw.entity_id)}" type="button"></button>
                </div>
              </div>`
              )
              .join("")}
          </div>
        </section>

        <aside class="panel stack" style="gap:12px;">
          <div>
            <h2 class="panel-title">Actionable Notification Tester</h2>
            <p class="panel-sub">Targets discovered on your HAOS: <code>notify.galaxy_s24_ultra</code>, <code>notify.ipad</code></p>
          </div>
          <div class="field">
            <label for="sec-notify-service">Notify Target Service</label>
            <select id="sec-notify-service">
              <option value="notify.galaxy_s24_ultra">notify.galaxy_s24_ultra (Galaxy S24 Ultra)</option>
              <option value="notify.sm_s928b">notify.sm_s928b (SM-S928B)</option>
              <option value="notify.ipad">notify.ipad (iPad)</option>
              <option value="notify.persistent_notification">notify.persistent_notification (HA UI)</option>
            </select>
          </div>
          <div class="field">
            <label for="sec-notify-title">Title</label>
            <input id="sec-notify-title" type="text" value="Hearth HAOS Security Check" />
          </div>
          <div class="field">
            <label for="sec-notify-msg">Message</label>
            <textarea id="sec-notify-msg" rows="3">Porch, Front Yard & X-Sense safety check completed.</textarea>
          </div>
          <button class="btn btn-primary" id="btn-send-test-notify" type="button">Send Test Notification</button>
        </aside>
      </div>
    </div>
  `;

  container.querySelectorAll("[data-siren-toggle]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      await api.callService("siren", "toggle", btn.dataset.sirenToggle);
      await ctx.refreshAll();
    });
  });

  container.querySelectorAll("[data-lock-toggle]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const svc = btn.dataset.lockState === "locked" ? "unlock" : "lock";
      await api.callService("lock", svc, btn.dataset.lockToggle);
      showToast(`Model 3 ${svc} command sent`);
      await ctx.refreshAll();
    });
  });

  container.querySelectorAll("[data-sec-sw]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      await api.callService("switch", "toggle", btn.dataset.secSw);
      await ctx.refreshAll();
    });
  });

  container.querySelectorAll("[data-sim-sensor]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      await api.callService("binary_sensor", "simulate_state", btn.dataset.simSensor, {
        state: btn.dataset.nextState,
      });
      await ctx.refreshAll();
    });
  });

  document.getElementById("btn-send-test-notify")?.addEventListener("click", async () => {
    const rawSvc = document.getElementById("sec-notify-service").value.trim() || "notify.galaxy_s24_ultra";
    const [domain, svc] = rawSvc.includes(".") ? rawSvc.split(".", 2) : ["notify", rawSvc];
    const title = document.getElementById("sec-notify-title").value.trim();
    const message = document.getElementById("sec-notify-msg").value.trim();
    try {
      await api.callService(domain, svc, null, { title, message });
      showToast(`Notification dispatched via ${domain}.${svc}`);
      await ctx.refreshAll();
    } catch (err) {
      showToast(err.message, "error");
    }
  });
}
