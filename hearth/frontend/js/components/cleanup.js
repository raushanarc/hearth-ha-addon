import { api } from "../api.js";
import { escapeHtml, showToast, store } from "../state.js";

function initSelection(audit) {
  if (store.cleanupPlan) return;
  const disableSet = new Set(audit.duplicates.map((d) => d.disable_entity_id));
  const areaMap = {};
  for (const dev of audit.unassigned_devices) {
    areaMap[dev.id] = {
      enabled: ["Life Safety", "Energy", "Climate", "Security", "Utility"].includes(dev.category),
      device: dev.device,
      area: dev.suggested_area,
      entity_ids: dev.entity_ids,
    };
  }
  const renameMap = {};
  for (const n of audit.naming_issues) {
    renameMap[n.id] = {
      enabled: n.issue_type === "trailing_whitespace",
      current_name: n.current_name,
      suggested_name: n.suggested_name,
    };
  }
  store.cleanupPlan = {
    disableSet,
    areaMap,
    renameMap,
    lastResult: null,
  };
}

function buildPayload() {
  const plan = store.cleanupPlan;
  return {
    disable_entities: Array.from(plan.disableSet),
    area_assignments: Object.values(plan.areaMap)
      .filter((a) => a.enabled && a.area)
      .map((a) => ({ device: a.device, area: a.area, entity_ids: a.entity_ids })),
    renames: Object.values(plan.renameMap)
      .filter((r) => r.enabled && r.suggested_name)
      .map((r) => ({ current_name: r.current_name, suggested_name: r.suggested_name })),
  };
}

function buildMarkdownChecklist(payload) {
  const lines = [
    "# HAOS Device & Entity Cleanup Checklist",
    "",
    `## 1. Disable Duplicate Entities (${payload.disable_entities.length})`,
    ...payload.disable_entities.map((eid) => `- [ ] Disable \`${eid}\` (Settings → Devices & Services → Entities)`),
    "",
    `## 2. Assign Areas to Unassigned Devices (${payload.area_assignments.length})`,
    ...payload.area_assignments.map((a) => `- [ ] Assign **${a.device}** → **${a.area}** (${a.entity_ids.length} entities)`),
    "",
    `## 3. Clean Device Names & Trailing Whitespace (${payload.renames.length})`,
    ...payload.renames.map((r) => `- [ ] Rename \`"${r.current_name}"\` → \`"${r.suggested_name}"\``),
  ];
  return lines.join("\n") + "\n";
}

export function renderCleanupView(container, ctx) {
  const audit = store.cleanup;
  if (!audit) {
    container.innerHTML = `<section class="panel"><p class="muted">Loading HAOS hygiene audit...</p></section>`;
    return;
  }
  initSelection(audit);
  const plan = store.cleanupPlan;
  const tab = store.cleanupTab || "duplicates";
  const payload = buildPayload();
  const totalStaged = payload.disable_entities.length + payload.area_assignments.length + payload.renames.length;

  const areasOptions = (selected) =>
    audit.known_areas
      .map((a) => `<option value="${escapeHtml(a)}" ${a === selected ? "selected" : ""}>${escapeHtml(a)}</option>`)
      .join("");

  container.innerHTML = `
    <section class="kpi-strip" aria-label="HAOS Hygiene Summary">
      <article class="kpi-card">
        <div class="kpi-label">
          <span>Registry Hygiene Score</span>
          <span class="chip ${audit.hygiene_score >= 75 ? "sage" : audit.hygiene_score >= 45 ? "amber" : "danger"}">${audit.hygiene_score}/100</span>
        </div>
        <div class="kpi-value">${audit.hygiene_score}%</div>
        <div class="kpi-meta">${audit.total_entities} entities audited across ${audit.known_areas.length} areas</div>
      </article>

      <article class="kpi-card">
        <div class="kpi-label">
          <span>Duplicate Entities</span>
          <span class="chip danger">${audit.counts.duplicates} found</span>
        </div>
        <div class="kpi-value">${audit.counts.duplicates}</div>
        <div class="kpi-meta">Tapo + Matter splits, dual phones &amp; media</div>
      </article>

      <article class="kpi-card">
        <div class="kpi-label">
          <span>Unassigned Devices</span>
          <span class="chip amber">${audit.counts.unassigned_devices} devices</span>
        </div>
        <div class="kpi-value">${audit.counts.unassigned_devices}</div>
        <div class="kpi-meta">Includes 4 Smoke/Heat alarms &amp; Energy Site</div>
      </article>

      <article class="kpi-card">
        <div class="kpi-label">
          <span>Naming &amp; Whitespace</span>
          <span class="chip steel">${audit.counts.naming_issues} issues</span>
        </div>
        <div class="kpi-value">${audit.counts.naming_issues}</div>
        <div class="kpi-meta">Trailing spaces &amp; generic strip names</div>
      </article>
    </section>

    <!-- Sticky Cleanup Action Bar -->
    <section class="panel cleanup-action-bar" style="margin-bottom:18px;">
      <div class="row-wrap" style="width:100%;">
        <div>
          <strong style="font-size:14px;">Staged Cleanup Plan (${totalStaged} action${totalStaged === 1 ? "" : "s"})</strong>
          <div class="muted" style="font-size:12.5px;">
            ${payload.disable_entities.length} disable &middot; ${payload.area_assignments.length} area assignments &middot; ${payload.renames.length} renames
          </div>
        </div>
        <div class="spacer"></div>
        <button class="btn btn-secondary btn-sm" id="btn-cleanup-copy-md" type="button">Copy Checklist (MD)</button>
        <button class="btn btn-primary btn-sm" id="btn-cleanup-download-py" type="button">Download ha_cleanup.py</button>
        <button class="btn btn-sage btn-sm" id="btn-cleanup-apply-live" type="button">Apply to Live HAOS</button>
      </div>
      ${
        plan.lastResult
          ? `<div class="test-result ${plan.lastResult.mode === "live" ? "ok" : ""}" style="margin-top:10px; width:100%;">
              ${
                plan.lastResult.mode === "live"
                  ? `<strong>Applied to Live HAOS:</strong> ${plan.lastResult.applied.length} succeeded, ${plan.lastResult.skipped.length} skipped.`
                  : `<strong>Dry-Run Preview:</strong> ${escapeHtml(plan.lastResult.note)}`
              }
            </div>`
          : ""
      }
    </section>

    <!-- Sub-Tab Bar -->
    <div class="row-wrap" style="margin-bottom:14px;">
      <div class="seg-group" role="tablist">
        <button class="seg-btn ${tab === "duplicates" ? "active" : ""}" data-cleanup-tab="duplicates" type="button">
          Duplicates (${audit.counts.duplicates})
        </button>
        <button class="seg-btn ${tab === "unassigned" ? "active" : ""}" data-cleanup-tab="unassigned" type="button">
          Unassigned Devices (${audit.counts.unassigned_devices})
        </button>
        <button class="seg-btn ${tab === "naming" ? "active" : ""}" data-cleanup-tab="naming" type="button">
          Naming &amp; Whitespace (${audit.counts.naming_issues})
        </button>
      </div>
      <div class="spacer"></div>
      ${
        tab === "duplicates"
          ? `<button class="btn btn-sm btn-secondary" id="btn-dup-select-all" type="button">Select All</button>
             <button class="btn btn-sm btn-ghost" id="btn-dup-clear" type="button">Clear</button>`
          : tab === "unassigned"
          ? `<button class="btn btn-sm btn-secondary" id="btn-unassigned-select-all" type="button">Select All Suggested</button>
             <button class="btn btn-sm btn-ghost" id="btn-unassigned-clear" type="button">Clear</button>`
          : `<button class="btn btn-sm btn-secondary" id="btn-rename-select-all" type="button">Select All</button>
             <button class="btn btn-sm btn-ghost" id="btn-rename-clear" type="button">Clear</button>`
      }
    </div>

    ${
      tab === "duplicates"
        ? `
      <section class="panel">
        <div class="panel-header">
          <div>
            <h2 class="panel-title">Tapo + Matter Splits &amp; Duplicate Entities</h2>
            <p class="panel-sub">Checked items are staged to be disabled via Home Assistant's Entity Registry (safe &amp; reversible — never deletes history).</p>
          </div>
        </div>
        <div class="cleanup-table-wrap">
          <table class="cleanup-table">
            <thead>
              <tr>
                <th style="width:40px;">Stage</th>
                <th>Device &amp; Type</th>
                <th>Keep (Primary)</th>
                <th>Disable (Duplicate)</th>
                <th>Why</th>
              </tr>
            </thead>
            <tbody>
              ${audit.duplicates
                .map((d) => {
                  const checked = plan.disableSet.has(d.disable_entity_id);
                  return `
                    <tr>
                      <td><input type="checkbox" data-toggle-dup="${escapeHtml(d.disable_entity_id)}" ${checked ? "checked" : ""} aria-label="Stage disable ${escapeHtml(d.disable_entity_id)}" /></td>
                      <td>
                        <div class="entity-name">${escapeHtml(d.device)}</div>
                        <span class="chip ${d.kind === "tapo_matter_split" ? "amber" : "steel"}" style="margin-top:3px;">${escapeHtml(d.kind_label)}</span>
                      </td>
                      <td>
                        <div class="mono" style="font-size:12px; color:var(--accent-sage); overflow-wrap:anywhere;">${escapeHtml(d.keep_entity_id)}</div>
                        <div class="muted" style="font-size:11.5px;">${escapeHtml(d.area)}</div>
                      </td>
                      <td>
                        <div class="mono" style="font-size:12px; color:var(--accent-danger); overflow-wrap:anywhere;">${escapeHtml(d.disable_entity_id)}</div>
                      </td>
                      <td class="muted" style="font-size:12.5px;">${escapeHtml(d.reason)}</td>
                    </tr>`;
                })
                .join("")}
            </tbody>
          </table>
        </div>
      </section>`
        : ""
    }

    ${
      tab === "unassigned"
        ? `
      <section class="panel">
        <div class="panel-header">
          <div>
            <h2 class="panel-title">Unassigned Physical Devices (No Area)</h2>
            <p class="panel-sub">Life Safety &amp; Energy devices are pre-selected with recommended areas. Adjust any room dropdown before exporting or applying.</p>
          </div>
        </div>
        <div class="cleanup-table-wrap">
          <table class="cleanup-table">
            <thead>
              <tr>
                <th style="width:40px;">Stage</th>
                <th>Device</th>
                <th>Category</th>
                <th>Entities</th>
                <th style="width:190px;">Target Area</th>
              </tr>
            </thead>
            <tbody>
              ${audit.unassigned_devices
                .map((dev) => {
                  const st = plan.areaMap[dev.id] || { enabled: false, area: dev.suggested_area };
                  const chipTone =
                    dev.category === "Life Safety"
                      ? "danger"
                      : dev.category === "Energy" || dev.category === "Climate"
                      ? "sage"
                      : dev.category === "Security"
                      ? "amber"
                      : "steel";
                  return `
                    <tr>
                      <td><input type="checkbox" data-toggle-area="${escapeHtml(dev.id)}" ${st.enabled ? "checked" : ""} aria-label="Stage area assignment for ${escapeHtml(dev.device)}" /></td>
                      <td>
                        <div class="entity-name">${escapeHtml(dev.device)}</div>
                        <div class="entity-id">${escapeHtml(dev.entity_ids.slice(0, 2).join(", "))}${dev.entity_ids.length > 2 ? ` +${dev.entity_ids.length - 2} more` : ""}</div>
                      </td>
                      <td><span class="chip ${chipTone}">${escapeHtml(dev.category)}</span></td>
                      <td class="mono">${dev.entity_count}</td>
                      <td>
                        <select data-select-area="${escapeHtml(dev.id)}">
                          ${areasOptions(st.area)}
                        </select>
                      </td>
                    </tr>`;
                })
                .join("")}
            </tbody>
          </table>
        </div>
      </section>`
        : ""
    }

    ${
      tab === "naming"
        ? `
      <section class="panel">
        <div class="panel-header">
          <div>
            <h2 class="panel-title">Device Naming &amp; Trailing Whitespace Hygiene</h2>
            <p class="panel-sub">Trim trailing spaces (e.g. <code>"Tommy "</code>, <code>"Dehumidifier "</code>) and clean up generic hardware names.</p>
          </div>
        </div>
        <div class="cleanup-table-wrap">
          <table class="cleanup-table">
            <thead>
              <tr>
                <th style="width:40px;">Stage</th>
                <th>Current Name</th>
                <th>Suggested Clean Name</th>
                <th>Area</th>
                <th>Reason</th>
              </tr>
            </thead>
            <tbody>
              ${audit.naming_issues
                .map((n) => {
                  const st = plan.renameMap[n.id] || { enabled: false, suggested_name: n.suggested_name };
                  return `
                    <tr>
                      <td><input type="checkbox" data-toggle-rename="${escapeHtml(n.id)}" ${st.enabled ? "checked" : ""} aria-label="Stage rename for ${escapeHtml(n.current_name)}" /></td>
                      <td>
                        <code style="background:var(--accent-danger-soft); color:var(--accent-danger); padding:2px 6px; border-radius:4px;">"${escapeHtml(n.current_name)}"</code>
                        <div class="entity-id" style="margin-top:3px;">${n.entity_count} entities</div>
                      </td>
                      <td>
                        <input type="text" data-input-rename="${escapeHtml(n.id)}" value="${escapeHtml(st.suggested_name)}" />
                      </td>
                      <td class="muted">${escapeHtml(n.area)}</td>
                      <td class="muted" style="font-size:12.5px;">${escapeHtml(n.reason)}</td>
                    </tr>`;
                })
                .join("")}
            </tbody>
          </table>
        </div>
      </section>`
        : ""
    }
  `;

  // Sub-tab switch
  container.querySelectorAll("[data-cleanup-tab]").forEach((btn) => {
    btn.addEventListener("click", () => {
      store.cleanupTab = btn.dataset.cleanupTab;
      renderCleanupView(container, ctx);
    });
  });

  // Bulk selectors
  document.getElementById("btn-dup-select-all")?.addEventListener("click", () => {
    audit.duplicates.forEach((d) => plan.disableSet.add(d.disable_entity_id));
    renderCleanupView(container, ctx);
  });
  document.getElementById("btn-dup-clear")?.addEventListener("click", () => {
    plan.disableSet.clear();
    renderCleanupView(container, ctx);
  });
  document.getElementById("btn-unassigned-select-all")?.addEventListener("click", () => {
    Object.values(plan.areaMap).forEach((v) => { v.enabled = true; });
    renderCleanupView(container, ctx);
  });
  document.getElementById("btn-unassigned-clear")?.addEventListener("click", () => {
    Object.values(plan.areaMap).forEach((v) => { v.enabled = false; });
    renderCleanupView(container, ctx);
  });
  document.getElementById("btn-rename-select-all")?.addEventListener("click", () => {
    Object.values(plan.renameMap).forEach((v) => { v.enabled = true; });
    renderCleanupView(container, ctx);
  });
  document.getElementById("btn-rename-clear")?.addEventListener("click", () => {
    Object.values(plan.renameMap).forEach((v) => { v.enabled = false; });
    renderCleanupView(container, ctx);
  });

  // Row toggles & editors
  container.querySelectorAll("[data-toggle-dup]").forEach((cb) => {
    cb.addEventListener("change", () => {
      if (cb.checked) plan.disableSet.add(cb.dataset.toggleDup);
      else plan.disableSet.delete(cb.dataset.toggleDup);
      renderCleanupView(container, ctx);
    });
  });
  container.querySelectorAll("[data-toggle-area]").forEach((cb) => {
    cb.addEventListener("change", () => {
      if (plan.areaMap[cb.dataset.toggleArea]) {
        plan.areaMap[cb.dataset.toggleArea].enabled = cb.checked;
      }
      renderCleanupView(container, ctx);
    });
  });
  container.querySelectorAll("[data-select-area]").forEach((sel) => {
    sel.addEventListener("change", () => {
      if (plan.areaMap[sel.dataset.selectArea]) {
        plan.areaMap[sel.dataset.selectArea].area = sel.value;
        plan.areaMap[sel.dataset.selectArea].enabled = true;
      }
      renderCleanupView(container, ctx);
    });
  });
  container.querySelectorAll("[data-toggle-rename]").forEach((cb) => {
    cb.addEventListener("change", () => {
      if (plan.renameMap[cb.dataset.toggleRename]) {
        plan.renameMap[cb.dataset.toggleRename].enabled = cb.checked;
      }
      renderCleanupView(container, ctx);
    });
  });
  container.querySelectorAll("[data-input-rename]").forEach((inp) => {
    inp.addEventListener("input", () => {
      if (plan.renameMap[inp.dataset.inputRename]) {
        plan.renameMap[inp.dataset.inputRename].suggested_name = inp.value;
      }
    });
  });

  // Export & Apply Actions
  document.getElementById("btn-cleanup-copy-md")?.addEventListener("click", async () => {
    const md = buildMarkdownChecklist(buildPayload());
    try {
      await navigator.clipboard.writeText(md);
      showToast("Cleanup Markdown checklist copied to clipboard");
    } catch {
      showToast("Checklist ready — use Download ha_cleanup.py for file export");
    }
  });

  document.getElementById("btn-cleanup-download-py")?.addEventListener("click", async () => {
    try {
      const scriptText = await api.exportCleanupScript(buildPayload());
      const blob = new Blob([scriptText], { type: "text/x-python" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "ha_cleanup.py";
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
      showToast("Downloaded ha_cleanup.py (defaults to safe --dry-run mode)");
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  document.getElementById("btn-cleanup-apply-live")?.addEventListener("click", async () => {
    try {
      plan.lastResult = await api.applyCleanupLive(buildPayload());
      showToast(
        plan.lastResult.mode === "live"
          ? `Applied ${plan.lastResult.applied.length} registry updates to HAOS!`
          : "Sandbox dry-run preview generated (download ha_cleanup.py or connect live HAOS)"
      );
      renderCleanupView(container, ctx);
    } catch (err) {
      showToast(err.message, "error");
    }
  });
}
