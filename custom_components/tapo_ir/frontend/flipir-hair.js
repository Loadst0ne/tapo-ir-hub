// A Tapo-owned row in Home Assistant's standard app bar. No floating window.
import { analyze, copyButton, escape as esc, icon, iconButton, renderMatch, resultStyles } from "./flipir-ui.js?v=2.3.1";
import { applyNames, compareSaved, planNames, readCatalog } from "./flipir-catalog.js?v=2.3.1";

const tag = "tapo-flipir-hair";
const onPanel = () => /^\/hair(?:\/|$)/.test(location.pathname);
const css = `
  ${resultStyles}
  :host {
    display:block;min-width:0;box-sizing:border-box;container-type:inline-size;
    color:var(--primary-text-color,#142f36);background:var(--card-background-color,#fff);
    --muted:var(--secondary-text-color,#4c626a);--line:var(--divider-color,#d4e3e5);
    --fi-ink:#006c66;--fi-soft:#e1f5ef;
    font:14px/1.4 var(--paper-font-body1_-_font-family,system-ui);
    overflow-wrap:anywhere;white-space:normal;letter-spacing:normal;
    border-bottom:1px solid var(--line)
  }
  :host([dark]) {color-scheme:dark;--fi-ink:#88eedb;--fi-soft:#163e3a;
    --card-background-color:var(--ha-card-background,#19272d);
    --primary-text-color:#f1f8f9;--muted:#bed1d4;--line:#3b5458;--fi-border:#829da2}
  *{box-sizing:border-box;min-width:0}
  header,button,.actions,.bar,.pick,.field,.status {display:flex;align-items:center;gap:8px}
  header,main {margin-inline:auto;max-width:1132px;padding-inline:16px}
  header {gap:4px;padding-block:4px}
  button {font:inherit;line-height:1.3;font-weight:650;min-height:44px;border:0;padding:0 10px;
    border-radius:11px;cursor:pointer;color:var(--fi-ink);justify-content:center;background:transparent}
  button:disabled {cursor:default;opacity:.65}
  button:hover:not(:disabled),.pick:hover{background:var(--fi-soft)}
  button:focus-visible,.pick:focus-within,input:focus-visible{outline:2px solid var(--fi-ink);outline-offset:-3px}
  #toggle {text-align:start;flex:1;justify-content:flex-start;padding:3px 8px;gap:10px}
  .mark{color:var(--fi-ink);background:var(--fi-soft);width:38px;height:38px;border-radius:12px;
    display:grid;place-items:center;flex:none}
  #brief,.title,.hub,.current-hub{overflow:hidden;white-space:nowrap;text-overflow:ellipsis}
  .current-hub{display:none}
  #brief{flex:1;color:var(--primary-text-color,#142f36);font-size:15px}
  .brand {display:grid;text-align:left;flex:0 1 170px}
  .hub {font-weight:500;color:var(--muted);font-size:12px}
  .score{flex:none;font-size:13px;font-variant-numeric:tabular-nums}
  main{overflow:auto;overscroll-behavior:contain;max-height:min(40dvh,380px);
    border-top:1px solid var(--line);padding-block:10px 14px;scroll-padding:12px}
  .layout{display:grid;gap:12px;align-items:start;grid-template-columns:minmax(0,1fr) minmax(0,1fr)}
  p{margin:4px 0 8px;color:var(--muted)}
  .actions {flex-wrap:wrap;gap:6px;margin-top:6px}
  .primary{background:var(--fi-ink);color:var(--card-background-color,#fff);padding-inline:14px}
  .primary:hover:not(:disabled){background:var(--fi-ink);filter:brightness(.94)}
  .field,.pick{display:flex;min-height:46px;gap:10px;border-bottom:1px solid var(--line)}
  .field .fi:not(button *),.pick .fi {color:var(--muted)}
  .field strong,.pick strong{flex:1}
  .fi-flow .fi-button {margin-inline-start:auto}
  summary {cursor:pointer;color:var(--fi-ink);padding:12px 4px;min-height:44px;font-weight:600}
  summary:focus-visible {outline:2px solid var(--fi-ink);outline-offset:-2px}
  small{color:var(--muted);font-size:13px}
  .choices{display:grid;gap:2px 6px;grid-template-columns:repeat(auto-fit,minmax(min(142px,100%),1fr))}
  .pick{cursor:pointer;padding:3px 6px;border-radius:6px;gap:6px}
  .pick.remote{grid-column:1/-1}
  .pick input{accent-color:var(--fi-ink);width:20px;height:20px;flex:none;margin:0}
  .pick small{font-size:12px}
  .pick:not(.remote) .fi{width:16px;height:16px}
  .pick span{display:grid;gap:2px}
  .status {color:var(--fi-ink);font-weight:600;margin:8px 0 0}
  .error{color:var(--error-color,#ab3124)}
  #copy-field{width:100%;min-height:44px;background:transparent;border:1px solid var(--line);
    font:inherit;font-size:16px;color:inherit;border-radius:9px;padding-inline:8px}
  @container(max-width:680px){
    header,main{padding-inline:8px}
    header{gap:0}
    #toggle{padding:2px 5px;display:grid;grid-template-columns:32px minmax(0,1fr) auto 20px;
      column-gap:7px;row-gap:1px}
    .mark{grid-row:1/3;width:32px;height:34px;border-radius:10px}
    .brand{grid-column:2;display:flex;align-items:baseline;gap:6px}
    .title{font-size:12px;flex:none}
    .hub{font-size:12px}
    .score{grid-row:1;grid-column:3;font-size:12px}
    #brief{grid-row:2;grid-column:2/4;font-size:14px}
    #toggle>.fi{grid-row:1/3;grid-column:4}
    .layout{grid-template-columns:minmax(0,1fr);gap:6px}
    .actions{margin-top:4px}
  }
  @container(max-width:410px){
    .hub,#toggle[aria-expanded=true] #brief{display:none}
    #toggle[aria-expanded=true] .current-hub{display:block;grid-row:2;grid-column:2/4;
      color:var(--primary-text-color,#142f36);font-size:14px}
  }
  @container(max-width:290px){
    header{flex-wrap:wrap} #toggle{flex-basis:100%}
    header .fi-button:first-of-type{margin-left:auto}
  }
  @media(max-height:470px){main{max-height:32dvh}header{padding-block:1px}}
  @media(max-height:600px){
    @container(max-width:680px){
      .review .intro{display:flex;align-items:center;gap:6px}
      .review .intro p{display:none}
      .review .actions{margin:0;flex:none}
    }
    @container(min-width:780px){
      .review{grid-template-columns:minmax(210px,1fr) minmax(0,2fr)}
      .pick.remote{grid-column:span 2}
    }
  }
`;

class FlipIR extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this.shadowRoot.addEventListener("click", (event) => this.clicked(event));
    this.shadowRoot.addEventListener("change", ({ target }) => {
      if (target.id === "profiles") {
        this.selected = target.value;
        this.notice = "";
        this.render("profiles");
      } else if (target.type === "checkbox") {
        this.review[Number(target.value)].checked = target.checked;
        this.el("apply").disabled = !this.review.some((c) => c.checked);
      }
    });
    this.shadowRoot.addEventListener("keydown", (event) => {
      if (event.key === "Escape" && this.expanded && !this.busy) {
        event.stopPropagation();
        if (this.review) this.cancel();
        else this.toggle();
      }
    });
  }
  el(id) { return this.shadowRoot.getElementById(id); }
  update(message) {
    if (this.savingNames) {
      this.nextCapture = message;
      return;
    }
    this.last = this.data = message;
    this.review = null;
    this.notice = this.error = this.selected = "";
    this.busy = false;
    this.toggleAttribute("dark", !!this.hass.themes?.darkMode);
    this.render();
  }
  toggle() {
    this.expanded = !this.expanded;
    this.render("toggle");
  }
  cancel() {
    this.review = null;
    this.notice = this.error = "";
    this.render("review");
  }
  async clicked(event) {
    const btn = event.target.closest("button");
    if (!btn || this.busy) return;
    const id = btn.id;
    if (id === "toggle") return this.toggle();
    if (id === "reset" || id === "pause") return this.restart(id === "pause");
    if (id === "cancel") return this.cancel();
    if (btn.dataset.copy) {
      const value = btn.dataset.copy;
      try {
        await navigator.clipboard.writeText(value);
        btn.innerHTML = icon("match");
        btn.setAttribute("aria-label", "Copied");
      } catch {
        // Local HTTP sessions may only support manual selection.
        this.el("copy-field")?.remove();
        const input = document.createElement("input");
        input.id = "copy-field";
        input.value = value;
        input.readOnly = true;
        input.setAttribute("aria-label", "Select and copy this name");
        btn.closest(".field,.fi-name,.fi-flow").after(input);
        input.focus();
        input.select();
      }
      return;
    }

    const data = this.data;
    const current = () => {
      const hass = document.querySelector("home-assistant")?.hass;
      return this.isConnected && data === this.data && onPanel() && !document.hidden &&
        hass?.user?.is_admin && hass.connection === this.hass.connection;
    };
    const send = (request) => this.hass.connection.sendMessagePromise(request);
    this.error = this.notice = "";
    this.busy = true;
    this.render();
    let focus = id;
    try {
      if (id === "install") {
        await this.hass.callWS({ type:"tapo_ir/reference", entry_id:data.entry_id, action:"install" });
        // The server rechecks this tab's current capture after installation.
      } else if (id === "saved") {
        const next = data.savedCount ? this.last : await compareSaved(send, data);
        if (!current()) return;
        this.data = next;
        this.selected = "";
      } else if (id === "review") {
        const catalog = await readCatalog(send, data);
        if (!current()) return;
        const plan = planNames(catalog, this.view);
        if (plan.length) {
          this.review = plan;
          this.reviewLabel = catalog.remote.label || "Unnamed remote";
          focus = "choice0";
        } else this.notice = "No unnamed buttons or default remote name to update.";
      } else if (id === "apply" && this.review) {
        const changes = this.review.filter((c) => c.checked);
        if (!changes.length) return;
        this.savingNames = true;
        const { done, error } = await applyNames(
          send, data, this.view, changes, current, () => !!this.nextCapture,
        );
        this.savingNames = false;
        if (!current()) return;
        if (this.nextCapture) {
          const next = this.nextCapture;
          this.nextCapture = null;
          this.update(next);
          this.notice = `${done}/${changes.length} verified in HAIR · ${data.hub} · ${this.reviewLabel}.`;
          this.error = error || "";
          this.render();
          this.el("status")?.scrollIntoView({ block:"nearest" });
          return;
        }
        this.review = null;
        this.notice = `${done}/${changes.length} verified in HAIR.`;
        if (error) this.error = error;
        else this.notice += " Reopen Sniffer if its list still shows the old names.";
        focus = "review";
      }
    } catch (err) {
      if (current()) this.error = err.message || "This action is unavailable in HAIR.";
    } finally {
      if (this.data === data || (id === "saved" && this.data?.result && this.busy)) {
        this.busy = false;
        this.render(focus);
        this.el("status")?.scrollIntoView({ block:"nearest" });
      }
    }
  }
  field(title, name, symbol) {
    return `<div class="field">${icon(symbol)}<small>${esc(title)}</small><strong>${esc(name)}</strong>
      ${copyButton(title, name)}</div>`;
  }
  reviewMarkup() {
    return `<div class="layout review"><div class="intro">
        <strong>Save names in HAIR Sniffer</strong>
        <p>Only checked names will change.</p>
        <div class="actions"><button class="primary" id="apply" ${this.review.some(c => c.checked) ? "" : "disabled"}>
          ${icon("match")} Save names</button>
          ${iconButton("cancel","Cancel review","close")}</div>
      </div><div class="choices">${this.review.map((c, i) => `<label class="pick${c.id ? "" : " remote"}">
        <input id="choice${i}" type="checkbox" value="${i}" ${c.checked ? "checked" : ""}>
        ${icon(c.id ? "key" : "remote")}<span><small>${esc(c.id ? this.buttonTitle(c.index) : c.old || "Remote")}</small>
        <strong>${esc(c.value)}</strong></span></label>`).join("")}</div></div>`;
  }
  buttonTitle(i) {
    return i === this.view.index ? "Latest button" : i > this.view.index
      ? "Saved " + (i - this.view.index) : "Button " + (i + 1);
  }
  matchMarkup() {
    if (this.review) return this.reviewMarkup();
    const { selected, labels, index } = this.view;
    const rows = labels.flatMap((name, i) => name && i !== index ?
      [this.field(this.buttonTitle(i), name, "key")] : []);
    const saved = this.data.savedCount;
    return `<div class="layout"><div>${renderMatch(this.view, this.data.revision, true)}
      <div class="actions">${this.data.catalog ? `${selected || labels.some(Boolean)
        ? `<button id="review" class="primary">${icon("edit")} Review names</button>` : ""}
        ${iconButton("saved", saved ? "Exclude saved HAIR buttons" : "Compare saved HAIR buttons",
          "saved", `aria-pressed="${!!saved}"`)}${saved ? `<small>+${saved} saved</small>` : ""}` : ""}
      </div></div>
      ${rows.length ? `<details ${this.clientWidth > 680 ? "open" : ""}>
        <summary>Other buttons (${rows.length})</summary>${rows.reverse().join("")}</details>` : ""}</div>`;
  }
  render(focus) {
    const { hub, state, result, presses, trimmed, omitted, active } = this.data;
    const previous = this.shadowRoot.activeElement?.id;
    let brief, content, score = "";
    if (state === "setup") {
      brief = this.busy ? "Building the local index…" : "Identify this remote";
      content = `<p>Download Flipper-IRDB once (22 MB). Matching runs locally, including this capture.</p>
        <button id="install" class="primary">${icon("saved")} Enable FlipIR Auto-ID</button>`;
    } else if (state === "error") {
      brief = "Reference unavailable";
      content = "<p>Check the local index and try another button. HAIR can still learn normally.</p>";
    } else {
      this.view = analyze(result, {path:this.selected, active, trimmed, omitted});
      if (!trimmed && !this.data.savedCount)
        this.view.duplicates = Math.max(result.duplicates, presses-result.distinct-result.ignored);
      const {leaders, selected, label, suggestion, badge, matched, distinct} = this.view;
      score = `${matched}/${distinct}`;
      const model = leaders === 1 ? (badge === "Closest match" ? "" : badge + " · ") + selected.name :
        leaders ? `${leaders} profiles` : "No match";
      brief = [model, label || (suggestion ? "Try " + suggestion : "")].filter(Boolean).join(" · ");
      if (this.expanded) content = this.matchMarkup();
    }
    this.shadowRoot.innerHTML = `<style>${css}</style><header>
      <button id="toggle" aria-expanded="${!!this.expanded}" aria-label="FlipIR Auto-ID · ${esc(hub)} · ${esc(brief)}"
        title="${esc(hub)} · ${esc(brief)}">
        <span class="mark">${icon("wave")}</span>
        <span class="brand"><span class="title">FlipIR Auto-ID</span><span class="hub">${esc(hub)}</span></span>
        <span id="brief" role="status" aria-live="polite">${esc(brief)}</span>
        <span class="current-hub" aria-hidden="true">${esc(hub)}</span>
        <span class="score">${score}</span>${icon(this.expanded ? "up" : "down")}
      </button>
      ${iconButton("reset","Clear this tab’s FlipIR samples","reset")}
      ${iconButton("pause","Pause FlipIR for this visit","pause")}
    </header>
    ${this.expanded ? `<main aria-busy="${this.busy}">
      ${content}
      ${this.error || this.notice ? `<div class="status ${this.error ? "error" : ""}" id="status" role="status">
        ${icon(this.error ? "partial" : "match")}<span>${esc([this.notice,this.error].join(" "))}</span></div>` : ""}
      </main>` : ""}`;
    if (this.busy) {
      this.shadowRoot.querySelectorAll("button,input,select").forEach((e) => { e.disabled = true; });
    } else if (focus || previous) {
      const target = this.el(focus || previous);
      target?.focus({ preventScroll:true });
      target?.scrollIntoView({block:"nearest"});
    }
  }
}

// Use HA's own measured second header row. The row is outside HAIR's
// tab strip and scroll surface. Never patch the panel or touch an editor.
function appBar() {
  const root = document.querySelector("home-assistant");
  if (!root) return null;
  const roots = [root];
  for (const node of roots) {
    if (node.shadowRoot) roots.push(node.shadowRoot);
    const panel = node.querySelector("ha-panel-ir-devices");
    const bar = panel?.shadowRoot?.querySelector("ha-top-app-bar-fixed");
    if (bar) return bar;
    for (const host of node.querySelectorAll(
      "home-assistant-main,ha-drawer,partial-panel-resolver,ha-panel-custom,ha-panel-resolver"
    )) if (host.shadowRoot && !roots.includes(host.shadowRoot)) roots.push(host.shadowRoot);
  }
  return null;
}

function mount(card) {
  const bar = appBar();
  if (!bar) return false;
  if (card.parentElement === bar) return true;
  if (bar.shadowRoot?.querySelector('slot[name="subRow"]') && !bar.querySelector('[slot="subRow"]')) {
    card.slot = "subRow";
    bar.append(card);
  } else {
    // Older HA shells: participate in normal document flow, never float.
    card.removeAttribute("slot");
    bar.prepend(card);
  }
  return true;
}

if (!customElements.get(tag)) {
  customElements.define(tag, FlipIR);
  let visit, paused = false, retry;
  const unsubscribe = async (stop) => {
    try { await stop?.(); } catch { /* Already disconnected. */ }
  };
  function end() {
    clearTimeout(retry);
    const previous = visit;
    visit = null;
    if (!previous) return;
    previous.card?.remove();
    previous.conn.removeEventListener?.("disconnected", previous.detach);
    unsubscribe(previous.stop);
  }
  function restart(pause) {
    paused = pause;
    end();
    refresh();
  }
  async function refresh(attempt = 0) {
    clearTimeout(retry);
    if (!onPanel()) paused = false;
    if (!onPanel() || document.hidden || paused) return end();
    const hass = document.querySelector("home-assistant")?.hass;
    if (!hass?.connection || !hass.user || !hass.config?.components) {
      end();
      // The extra module may load before Home Assistant has hydrated its root.
      if (attempt < 60) retry = setTimeout(() => refresh(attempt + 1), 500);
      return;
    }
    if (!hass.user.is_admin || !hass.config.components.includes("hair")) return end();
    const conn = hass.connection;
    if (visit?.conn === conn) return;
    end();
    const active = { conn };
    visit = active;
    active.detach = () => {
      active.card?.remove();
      active.card = null;
    };
    conn.addEventListener?.("disconnected", active.detach);
    try {
      const stop = await conn.subscribeMessage((message) => {
        if (active !== visit) return;
        const current = document.querySelector("home-assistant")?.hass;
        if (!onPanel() || document.hidden || !current?.user?.is_admin || current.connection !== conn) {
          end();
          return;
        }
        if (message.state === "cleared") return active.detach();
        if (!["match", "setup", "error"].includes(message.state)) return;
        if (!active.card) {
          active.card = document.createElement(tag);
          active.card.restart = restart;
          active.card.setAttribute("aria-label", "FlipIR Auto-ID");
        }
        active.card.hass = current;
        active.card.update(message);
        if (!mount(active.card)) {
          let count = 0;
          const card = active.card;
          const place = () => {
            if (active === visit && active.card === card && onPanel() && !mount(card) && ++count < 40)
              setTimeout(place, 125);
          };
          setTimeout(place, 125);
        }
      }, { type: "tapo_ir/flipir/subscribe" });
      if (active === visit) active.stop = stop;
      else await unsubscribe(stop);
    } catch {
      if (active === visit) end();
    }
  }
  for (const name of ["location-changed", "popstate", "pageshow"]) {
    window.addEventListener(name, () => queueMicrotask(refresh));
  }
  window.addEventListener("pagehide", end);
  document.addEventListener("visibilitychange", () => refresh());
  refresh();
}
