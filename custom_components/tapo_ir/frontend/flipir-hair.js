// A Tapo-owned companion for the Home Assistant /hair route.
// Never enter the HAIR component tree, intercept a request or change a HAIR form.
(() => {
  const tag = "tapo-flipir-hair";
  if (customElements.get(tag)) return;

  const esc = (s) =>
    String(s ?? "").replace(/[&<>"']/g, (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c],
    );
  const wave = `<svg width="26" height="26" viewBox="0 0 26 26" fill="none" aria-hidden="true">
    <path d="M3 11v4m5-9v14m5-17v20m5-15v10m5-7v4" stroke="currentColor"
      stroke-width="2.6" stroke-linecap="round"/></svg>`;
  const arrow = `<svg width="18" height="18" viewBox="0 0 18 18" aria-hidden="true">
    <path d="m4 11 5-5 5 5" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"
      fill="none" stroke-linejoin="round"/></svg>`;
  const css = `
    :host {
      color:var(--primary-text-color,#132f38);--muted:var(--secondary-text-color,#455f67);
      --bg:var(--card-background-color,#fff);--line:var(--divider-color,#d6e4e6);
      --accent:light-dark(#006c66,#80e3d4);--soft:light-dark(#e6f6f2,#123d39);
      color-scheme:light dark;position:fixed;inset:auto max(12px,env(safe-area-inset-right))
        max(12px,env(safe-area-inset-bottom)) auto;
      font:14px/1.45 var(--paper-font-body1_-_font-family,system-ui);
      width:min(350px,calc(100vw - 24px));box-sizing:border-box;padding:0;margin:0;
      max-height:calc(100dvh - 36px);overflow:auto;overscroll-behavior:contain;
      border:1px solid var(--line);border-radius:18px;background:var(--bg);
      box-shadow:0 10px 38px #05232c26,0 2px 9px #05232c14;
      z-index:1000;overflow-wrap:anywhere;
    }
    :host([dark]) {color-scheme:dark;--bg:var(--card-background-color,#17262c);
      color:var(--primary-text-color,#eef8f8);--line:var(--divider-color,#355158);
      --muted:var(--secondary-text-color,#becfd2)}
    :host(:not([dark])) {color-scheme:light}
    :host([small]) {width:auto;max-width:calc(100vw - 24px);border-radius:24px}
    :host([small]) #toggle {padding:9px 14px;min-height:44px}
    :host([small]) #brief,:host([small]) #hub {display:none}
    :host([small]) .mark {background:none;width:21px;height:24px}
    :host([small]) .mark svg {width:19px}
    :host([notice]) {inset:max(10px,env(safe-area-inset-top)) 12px auto auto}
    :host([notice]) #toggle > svg {visibility:hidden}
    * {box-sizing:border-box}
    button,select {font:inherit;color:inherit;cursor:pointer;background:none;border:0;min-height:40px;
      font-weight:600;border-radius:10px;line-height:1.3}
    button:disabled {cursor:default;opacity:.7}
    button:hover,select:hover {background:var(--soft);color:var(--accent)}
    button:focus-visible,select:focus-visible,a:focus-visible,summary:focus-visible {
      outline:2px solid var(--accent);outline-offset:-3px}
    #toggle {display:flex;align-items:center;text-align:left;gap:11px;width:100%;padding:13px 15px;
      background:transparent;color:inherit}
    #toggle[aria-expanded=true] > svg {transform:rotate(180deg)}
    #toggle > svg {color:var(--muted);flex:none}
    .mark {width:40px;height:40px;display:grid;place-items:center;border-radius:13px;
      color:var(--accent);background:var(--soft);flex:none}
    .title {display:block;font-weight:700;line-height:1.5;font-size:13px;color:var(--accent)}
    #hub {color:var(--muted);font-weight:500}
    .label {flex:auto;min-width:0}
    #brief,.title {display:block;overflow:hidden;white-space:nowrap;text-overflow:ellipsis}
    #brief {font-size:15px;letter-spacing:-.015em;font-weight:650;margin-top:2px}
    main {border-top:1px solid var(--line);padding:14px 16px 10px}
    p {margin:0 0 9px;color:var(--muted)}
    h3 {font-size:18px;line-height:1.25;margin:0 0 5px;letter-spacing:-.02em}
    .hint {padding:10px 12px;background:var(--soft);color:var(--accent);border-radius:10px}
    .stat {color:var(--muted);font-size:13px}
    select {width:100%;background:var(--bg);padding:6px 8px;margin-bottom:10px;border:1px solid var(--line)}
    a {color:var(--accent);font-size:13px;text-underline-offset:3px}
    #install {display:block;width:100%;background:var(--accent);color:var(--bg)}
    .row,footer {display:flex;align-items:center;justify-content:space-between;gap:8px}
    .row {border-bottom:1px solid var(--line);padding:3px 0}
    .row span {font-size:13px;color:var(--muted)}
    .row button {padding:5px 9px;color:var(--accent);flex:none}
    .names {margin:8px 0 4px;max-height:215px;overflow:auto}
    footer {padding:4px 10px;border-top:1px solid var(--line)}
    footer button {font-size:13px;padding:5px 7px;color:var(--muted)}
    .error {color:var(--error-color,#c04238)}
    input {width:100%;margin-top:6px;background:var(--bg);color:inherit;border:1px solid var(--line);
      padding:8px;border-radius:8px;font-size:16px}
    @media(max-height:440px){:host{max-height:calc(100dvh - 22px);bottom:10px}
      #toggle{padding:8px 12px;position:sticky;top:0;background:var(--bg)}}
  `;

  class FlipIR extends HTMLElement {
    constructor() {
      super();
      this.attachShadow({ mode: "open" });
      this.shadowRoot.addEventListener("click", (e) => this.clicked(e));
      this.shadowRoot.addEventListener("change", (e) => {
        if (e.target.id === "profiles") {
          this.selected = e.target.value;
          this.render();
          this.el("profiles").focus();
        }
      });
      this.shadowRoot.addEventListener("keydown", (e) => {
        if (e.key === "Escape" && this.expanded) {
          e.stopPropagation();
          this.toggle();
        }
      });
    }
    el(id) { return this.shadowRoot.getElementById(id); }

    update(message) {
      this.data = message;
      this.selected = "";
      this.error = "";
      this.busy = false;
      clearTimeout(this.timer);
      this.removeAttribute("small");
      this.removeAttribute("notice");
      this.toggleAttribute("dark", !!this.hass.themes?.darkMode);
      this.render();
      // A manual popover can show a result above a native editor dialog.
      // Keep the editor's focus and leave the entire form interactive.
      if (this.showPopover) {
        if (this.matches(":popover-open")) this.hidePopover();
        this.setAttribute("popover", "manual");
        this.showPopover();
        const box = this.getBoundingClientRect();
        if (document.elementFromPoint(box.left + 20, box.top + 20) !== this) {
          this.expanded = false;
          this.setAttribute("notice", "");
          this.render();
        }
      }
      this.shrink();
    }
    shrink() {
      clearTimeout(this.timer);
      if (this.expanded) return;
      this.timer = setTimeout(() => {
        // Move behind a still-open modal once its transient hint has been shown.
        if (this.hasAttribute("notice")) {
          this.removeAttribute("popover");
          this.removeAttribute("notice");
        }
        this.setAttribute("small", "");
      }, 7000);
    }
    disconnectedCallback() { clearTimeout(this.timer); }
    toggle() {
      this.expanded = !this.expanded;
      this.removeAttribute("small");
      this.removeAttribute("notice");
      this.render();
      this.el("toggle").focus({ preventScroll: true });
      this.shrink();
    }
    async clicked(event) {
      const button = event.target.closest("button");
      if (!button) return;
      if (button.id === "toggle") this.toggle();
      if (button.id === "reset") restart(false);
      if (button.id === "pause") restart(true);
      if (button.id === "install" && !this.busy) {
        const sample = this.data;
        this.busy = true;
        this.error = "";
        this.render();
        try {
          await this.hass.callWS({
            type: "tapo_ir/reference", entry_id: sample.entry_id, action: "install",
          });
          // The server rechecks the last capture after the index is built.
        } catch (error) {
          if (!this.isConnected || sample !== this.data) return;
          this.error = error.message || "Could not set up the reference. Try again.";
          this.busy = false;
          this.render();
        }
      }
      if (button.dataset.copy) {
        const value = button.dataset.copy;
        try {
          await navigator.clipboard.writeText(value);
          button.textContent = "Copied";
        } catch {
          // Clipboard access can be unavailable on a local HTTP address.
          this.el("copy-field")?.remove();
          const input = document.createElement("input");
          input.id = "copy-field";
          input.value = value;
          input.readOnly = true;
          input.setAttribute("aria-label", "Select and copy this name");
          button.closest(".row").after(input);
          input.focus();
          input.select();
        }
      }
    }
    row(title, name, fallback = "Unmatched") {
      const copy = name
        ? `<button data-copy="${esc(name)}" aria-label="Copy ${esc(title)}">Copy</button>`
        : "";
      return `<div class="row"><div><span>${esc(title)}</span><br><b>${esc(name || fallback)}</b></div>${copy}</div>`;
    }
    render() {
      const { hub, state, result: r, revision, presses, trimmed } = this.data;
      let brief, content;
      if (state === "setup") {
        brief = this.busy ? "Building the local index…" : "Identify this remote";
        content = `<h3>Recognize buttons as you learn</h3>
          <p>Download Flipper-IRDB once from GitHub (22 MB). Matching runs on this server. Your first capture is included.</p>
          ${this.error ? '<p class="error" role="alert">' + esc(this.error) + '</p>' : ""}
          <button id="install" ${this.busy ? "disabled" : ""}>${this.busy ? "Building index…" : "Enable FlipIR Auto-ID"}</button>`;
      } else if (state === "error") {
        brief = "Reference unavailable";
        content = "<p>Check the local FlipIR index and try another button. HAIR can still learn normally.</p>";
      } else {
        const { leaders, candidates, matched, distinct, ignored, raw, suggestion } = r;
        const partial = matched < distinct || ignored > 0;
        const pick = leaders === 1 ? candidates[0] : candidates.find((c) => c.path === this.selected);
        // The list can be capped. Only claim agreement when every leader
        // is present and each one has a single name for the latest button.
        const last = candidates[0]?.labels.at(-1);
        const common = leaders > 1 && leaders === candidates.length && last &&
          candidates.every((c) => c.labels.at(-1) === last) ? last : null;
        const hint = pick?.labels.at(-1);
        const title = !leaders ? "No match yet" : partial ? "Partial match" :
          leaders > 1 ? "Shared codes" : distinct === 1 ? "Possible match" : "Closest match";
        brief = !leaders ? "No match · Try a different button" :
          leaders > 1 ? `${leaders} profiles · ${common || (suggestion ? "Try " + suggestion : "Try another button")}` :
          `${partial ? "Partial · " : distinct === 1 ? "Possible · " : ""}${pick.name}${hint ? " · " + hint : ""}`;
        const counts = `${matched} of ${distinct} distinct signals matched`;
        const notes = [];
        const repeats = presses - distinct - ignored;
        if (!trimmed && repeats > 0) notes.push(`${repeats} repeat${repeats === 1 ? "" : "s"} counted once`);
        if (ignored) notes.push(`${ignored} skipped`);
        if (raw) notes.push(`${raw} compared by timing`);
        if (trimmed) notes.push("Oldest samples omitted");
        content = `<h3>${title}</h3>
          <p class="stat">${counts}${notes.length ? " · " + notes.join(" · ") : ""}</p>`;
        if (suggestion || !leaders || leaders > 1 || distinct < 2 || partial) {
          content += `<p class="hint">${suggestion
            ? "Try <b>" + esc(suggestion) + "</b> next to narrow the list."
            : "Learn a different button on this remote to compare more signals."}</p>`;
        }
        if (leaders > 1) {
          if (!pick && common) content += this.row("Latest button · All profiles agree", common);
          content += `<select id="profiles" aria-label="Matching profiles">
            <option value="">${leaders} tied profiles${leaders > candidates.length ? " · first " + candidates.length : ""}</option>
            ${candidates.map((c) => `<option value="${esc(c.path)}" ${c === pick ? "selected" : ""}>${esc(c.name)} · ${esc(c.category)}</option>`).join("")}
          </select>`;
        }
        if (pick) {
          const url = "https://github.com/Lucaslhm/Flipper-IRDB/blob/" +
            encodeURIComponent(revision) + "/" + pick.path.split("/").map(encodeURIComponent).join("/");
          content += this.row("Remote", pick.name);
          const buttons = pick.labels.map((name, i) =>
            this.row(i === pick.labels.length - 1 ? "Latest button" : "Button " + (i + 1),
              name, pick.hits[i] ? "Multiple names" : "No match"));
          content += `<div class="names">${buttons.reverse().join("")}</div>
            <a target="_blank" rel="noopener noreferrer" href="${esc(url)}">${esc(pick.category)} · View on Flipper-IRDB ↗</a>`;
        }
      }
      this.shadowRoot.innerHTML = `<style>${css}</style>
        <button id="toggle" aria-expanded="${!!this.expanded}" aria-label="FlipIR Auto-ID · ${esc(hub)} · ${esc(brief)}">
          <span class="mark">${wave}</span>
          <span class="label" role="status" aria-live="polite">
            <span class="title">FlipIR Auto-ID<span id="hub"> · ${esc(hub)}</span></span>
            <span id="brief">${esc(brief)}</span>
          </span>${arrow}
        </button>
        ${this.expanded ? `<main>${content}</main><footer>
          <button id="reset" title="Clear all FlipIR samples in this tab">Start over</button>
          <button id="pause" title="Pause FlipIR until you leave HAIR">Pause for this visit</button>
        </footer>` : ""}`;
    }
  }
  customElements.define(tag, FlipIR);

  let visit, paused = false, retry;
  const onPanel = () => /^\/hair(?:\/|$)/.test(location.pathname);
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
          active.card.setAttribute("aria-label", "FlipIR Auto-ID");
          document.body.append(active.card);
        }
        active.card.hass = current;
        active.card.update(message);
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
})();
