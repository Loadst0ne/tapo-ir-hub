// One presentation and naming policy for the setup wizard and HAIR.
export const escape = (s) => String(s ?? "").replace(/[&<>"']/g, (c) =>
  ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
export const normalized = (s) => String(s ?? "").normalize("NFKC").trim().replace(/\s+/g, " ").toLowerCase();
export const validName = (s) => typeof s === "string" && s.trim() && s.length <= 64;

const paths = {
  wave: "M2 10v4m5-9v14m5-17v20m5-15v10m5-7v4",
  copy: "M9 8h11v13H9zM5 16H3V3h11v2",
  remote: "M8 2h8q2 0 2 2v16q0 2-2 2H8q-2 0-2-2V4q0-2 2-2M10 6h4m-4 5h.1m3.9 0h.1M10 15h.1m3.9 0h.1",
  key: "M4 5h16v14H4zM9 12h6",
  profiles: "M2 7l10-5 10 5-10 5zM2 12l10 5 10-5M2 17l10 5 10-5",
  down: "M5 9l7 7 7-7",
  up: "M5 15l7-7 7 7",
  pause: "M8 5v14m8-14v14",
  reset: "M3 4v6h6M3 10a9 9 0 1 1 1 7",
  match: "M3 12l6 6L21 6",
  partial: "M12 3a9 9 0 1 0 .1 0M12 7v6m0 4v.1",
  next: "M4 12h15m-6-6 6 6-6 6",
  saved: "M4 6c0-5 16-5 16 0S4 11 4 6v12c0 5 16 5 16 0V6M4 12c0 5 16 5 16 0",
  edit: "M4 16 16 4l4 4L8 20H4zM13 7l4 4",
  list: "M4 6h2m4 0h10M4 12h2m4 0h10M4 18h2m4 0h10",
  close: "M6 6l12 12M6 18 18 6",
  source: "M13 4h7v7m0-7L9 15M9 5H4v15h15v-5",
  repeat: "M3 9q0-4 4-4h13m-3-3 3 3-3 3m4 7q0 4-4 4H4m3 3-3-3 3-3",
  power: "M12 3v9M6 6a9 9 0 1 0 12 0",
};
export const icon = (name) => `<svg class="fi" viewBox="0 0 24 24" width="20" height="20"
  fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round"
  stroke-linejoin="round" aria-hidden="true"><path d="${paths[name]}"/></svg>`;

export function iconButton(id, label, symbol, attrs = "") {
  return `<button type="button" class="fi-button" ${id ? 'id="' + id + '"' : ""} title="${escape(label)}"
    aria-label="${escape(label)}" ${attrs}>${icon(symbol)}</button>`;
}

export const copyButton = (title, value) =>
  iconButton("", "Copy " + title, "copy", `data-copy="${escape(value)}"`);

export function analyze(result, { path = "", active = -1, omitted = 0, trimmed = false } = {}) {
  const { candidates, leaders, matched, distinct, ignored } = result;
  const selected = leaders === 1 ? candidates[0] : candidates.find((c) => c.path === path);
  const partial = matched < distinct || ignored + omitted > 0 || trimmed;
  const badge = !leaders ? "No match" : partial ? "Partial match" :
    leaders > 1 ? "Shared codes" : distinct === 1 ? "Possible match" : "Closest match";
  // A capped candidate list cannot establish consensus.
  const labels = selected?.labels ?? (candidates[0]?.labels ?? []).map((s, i) =>
    s && candidates.length === leaders && candidates.every((c) => c.labels[i] === s) ? s : null);
  const index = active < 0 ? labels.length + active : active;
  return { ...result, selected, labels, index, label: labels[index], badge, partial, trimmed, omitted };
}

export function uniqueNames(labels, eligible, existing) {
  const used = new Set(existing.map(normalized));
  return labels.map((title, i) => {
    if (!eligible(i) || !validName(title) || used.has(normalized(title))) return null;
    used.add(normalized(title));
    return title;
  });
}

export const resultStyles = `
  .fi {display:block;flex:none;width:20px;height:20px}
  button.fi-button, a.fi-button {
    box-sizing:border-box;display:inline-flex;align-items:center;justify-content:center;
    width:44px;height:44px;min-width:44px;flex:none;border:0;padding:0;cursor:pointer;
    border-radius:12px;background:transparent;color:var(--fi-ink,#006c66)}
  .fi-button:is(:hover,:focus-visible,[aria-pressed=true]){background:var(--fi-soft,#def4ef)}
  .fi-result {min-width:0;overflow-wrap:anywhere;font-size:14px;line-height:1.45}
  .fi-stats,.fi-flow,.fi-result .fi-name,.fi-stat{display:flex;align-items:center;gap:7px}
  .fi-stats,.fi-flow{flex-wrap:wrap;min-width:0}
  .fi-name>strong {flex:1;min-width:0;font-size:17px;line-height:1.25}
  .fi-stat {font-size:13px;font-weight:650;min-height:30px;padding:3px 9px;
    border-radius:10px;color:var(--fi-ink,#006c66);background:var(--fi-soft,#def4ef)}
  .fi-stat .fi {width:16px;height:16px}
  .fi-flow {gap:6px;align-items:center;line-height:1.4;margin-block:6px}
  .fi-flow b {min-width:0;overflow-wrap:anywhere}
  .fi-result select {display:block;width:100%;max-width:100%;min-width:0;min-height:44px;
    overflow:hidden;text-overflow:ellipsis;box-sizing:border-box;font:inherit;
    background:var(--card-background-color,#fff);color:var(--primary-text-color,#123139);
    border:1px solid var(--fi-border,#74858a);border-radius:10px;padding:8px;margin-block:8px}
  .fi-button:focus-visible,.fi-result select:focus-visible{outline:2px solid var(--fi-ink,#006c66);outline-offset:-3px}
  .fi-note{color:var(--muted,#53676e);font-size:13px}
`;

export function renderMatch(view, revision, withCopy = false) {
  const {leaders, matched, distinct, duplicates, ignored, raw, candidates, selected,
    badge, partial, trimmed, omitted, suggestion, label} = view;
  const stat = (symbol, caption, title) => `<span class="fi-stat" title="${escape(title)}"
    aria-label="${escape(title)}">${icon(symbol)}${escape(caption)}</span>`;
  let html = `<div class="fi-result" data-outcome="${badge}"><div class="fi-stats">
    ${stat(partial || !leaders ? "partial" : leaders > 1 ? "profiles" : "match", badge, badge)}
    ${stat("wave", matched + "/" + distinct, matched + " of " + distinct + " distinct signals matched")}
    ${leaders > 1 ? stat("profiles", leaders, leaders + " tied profiles") : ""}
    </div>`;
  const notes = [];
  if (duplicates) notes.push(duplicates + (duplicates === 1 ? " repeat" : " repeats") + " counted once");
  if (ignored + omitted) notes.push((ignored + omitted) + " skipped");
  if (raw) notes.push(raw + " compared by timing");
  if (trimmed) notes.push("Older samples omitted");
  if (notes.length) html += `<div class="fi-note">${escape(notes.join(" · "))}</div>`;
  if (suggestion || leaders !== 1 || distinct < 2 || partial)
    html += `<div class="fi-flow">${icon("next")}${suggestion
      ? "Try <b>" + escape(suggestion) + "</b> next"
      : "Try a different button"}</div>`;
  if (leaders > 1) {
    html += `<select id="profiles" aria-label="Matching profiles">
      <option value="">${leaders} tied profiles${leaders > candidates.length ? " · first " + candidates.length : ""}</option>
      ${candidates.map((c) => `<option value="${escape(c.path)}" ${c === selected ? "selected" : ""}>${escape(c.name)} · ${escape(c.category)}</option>`).join("")}
      </select>`;
  }
  if (selected) {
    const url = "https://github.com/Lucaslhm/Flipper-IRDB/blob/" +
      encodeURIComponent(revision) + "/" + selected.path.split("/").map(encodeURIComponent).join("/");
    html += `<div class="fi-name">${icon("remote")}<strong class="profile">${escape(selected.name)}</strong>
      ${withCopy ? copyButton("Remote", selected.name) : ""}
      <a class="source fi-button" href="${escape(url)}" target="_blank" rel="noopener noreferrer"
      title="View on Flipper-IRDB" aria-label="View on Flipper-IRDB">${icon("source")}</a></div>`;
  }
  if (label) html += `<div class="fi-flow">${icon("key")}<b class="fi-label">${escape(label)}</b>
      ${selected ? "" : '<span class="fi-note">All profiles agree</span>'}
      ${withCopy ? copyButton("Latest button", label) : ""}</div>`;
  return html + "</div>";
}
