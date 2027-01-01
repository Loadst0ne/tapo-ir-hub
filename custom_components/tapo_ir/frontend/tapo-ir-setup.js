// Hidden admin panel. Keep drafts in this tab and bind every operation to one hub.
import {
  analyze, escape as text, icon, iconButton, normalized, renderMatch,
  resultStyles, uniqueNames, validName,
} from "./flipir-ui.js?v=2.3.1";
const glyph = (name) => `<ha-icon icon="${text(name)}" aria-hidden="true"></ha-icon>`;
const emptyButton = () => ({ label: "", icon: "", code: null });
const styles = `
  ${resultStyles}
  :host {display:block;height:100%;overflow:auto;color:var(--primary-text-color,#142d36);
    --muted:var(--secondary-text-color,#50646c);--line:var(--divider-color,#d6e1e4);
    --card:var(--card-background-color,#fff);--accent:#006d71;--tint:#e4f6f4;
    font:16px/1.45 var(--paper-font-body1_-_font-family,system-ui)}
  *{box-sizing:border-box} input,button,select{min-width:0;max-width:100%}
  button{overflow-wrap:anywhere} .flex,header{flex-wrap:wrap} header>*{min-width:0}
  #reference{--fi-ink:var(--accent);--fi-soft:var(--tint)}
  #reference .fi-name,#reference .fi-stats,#reference .fi-result{min-width:0}
  #reference .fi-name .source{display:flex;align-items:center;justify-content:center}
  #reference .use-pick{flex:none;min-width:44px;padding:0 8px;font-size:14px;
    color:var(--accent);background:var(--tint);border:0;border-radius:12px}
  #reference .fi-flow .use-pick{margin-inline-start:auto}
  #reference .fi-result{margin-top:8px}
  #reference .fi-head{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
  #reference .fi-head .fi{color:var(--accent)}
  #reference .refactions button{min-height:44px;display:flex;align-items:center;justify-content:center;gap:7px}
  #reference .pair>*{min-width:0;overflow-wrap:anywhere}
  #reference .pair{flex-wrap:wrap}
   [hidden]{display:none!important}
  main{max-width:610px;margin:auto;padding:24px 14px 40px}
  section,dialog{background:var(--card);border:1px solid var(--line);border-radius:20px;
    padding:clamp(16px,4vw,28px);color:inherit;box-shadow:0 6px 22px #12364308}
  section{margin-top:16px}
  a{color:inherit;text-decoration:none} a:hover{text-decoration:underline}
  h1,h2,h3,p{margin:0} h1{font-size:25px;line-height:1.25;margin:8px 0 22px}
  h2{font-size:21px} h3{font-size:17px}
  .flex,header,footer,.row,.steps{display:flex;align-items:center;gap:10px}
  .steps,header,.row{justify-content:space-between}
  .steps,small,#count,summary{font-size:14px;color:var(--muted)}
  .steps{flex-wrap:wrap;gap:4px}
  #hub{font-weight:650;display:flex;align-items:center;gap:8px;overflow-wrap:anywhere}
  #hub:before{content:"";width:9px;height:9px;border-radius:50%;background:var(--muted)}
  #hub.ready:before{background:#129478}
  .tabs{display:flex;gap:4px;padding:4px;border-radius:14px;background:var(--secondary-background-color,#f0f4f6);margin-bottom:18px}
  .tabs button{flex:1;border:0;padding:8px 4px;font-size:14px;border-radius:11px}
  .tabs [aria-pressed=true]{background:var(--card);box-shadow:0 2px 6px #16333820}
  label,.caption{display:block;margin:16px 0 6px;font-size:15px;font-weight:600}
  input,select,.choice{display:flex;align-items:center;width:100%;gap:10px;
    padding:12px;border:1px solid var(--line);border-radius:12px;
    font:inherit;background:var(--card);color:inherit;text-align:left}
  input,select{border-color:var(--secondary-text-color,#91a6ae)}
  .choice span{flex:1;overflow-wrap:anywhere}
  select{display:block}
  p{color:var(--muted);overflow-wrap:anywhere}
  #status{margin-top:18px;font-size:15px} #status:empty{margin:0}
  .error{color:var(--error-color,#b32828)}
  footer{margin-top:20px;flex-wrap:wrap} footer:empty{margin:0}
  button{min-height:44px;cursor:pointer;line-height:1.3;padding:10px 15px;border-radius:14px;
    font:inherit;font-weight:600;color:inherit;background:transparent;border:1px solid var(--line)}
  footer button{flex:auto} .primary{background:var(--accent);color:white;border:0}
  button:disabled{opacity:.5;cursor:default}
  button:hover:not(:disabled){box-shadow:inset 0 0 0 2px #14969175}
  :focus-visible{outline:3px solid #119497;outline-offset:2px}
  .plain{padding:6px 9px;font-size:14px;border:0}
  .tag,.badge{display:inline-flex;align-items:center;justify-content:center;
    border-radius:12px;background:var(--tint);color:#046361;padding:5px 10px;font-size:13px;font-weight:650}
  .badge{width:40px;height:40px;flex:none}
  .row{border-bottom:1px solid var(--line);padding:10px 0;flex-wrap:wrap}
  .grow{flex:1;min-width:0;overflow-wrap:anywhere}
  details{margin-top:16px} summary{cursor:pointer;min-height:44px;padding:12px 0}
  #existingButtons,.drafts{max-height:min(28dvh,220px);overflow:auto}
  dialog header button{flex:none} dialog h2{min-width:0;overflow-wrap:anywhere}
  #transfer{overflow-wrap:anywhere} #transfer p{margin-top:12px} #transfer ul{padding-left:20px;max-height:25dvh;overflow:auto}
  #existingButtons button{margin:5px 0}
  #reference{margin-top:20px;padding:8px 16px 16px;border:1px solid var(--line);border-radius:16px;
    overflow-wrap:anywhere;background:var(--secondary-background-color,#f5f9fa);font-size:15px}
  #reference .flipir-title{font-size:17px;letter-spacing:-0.025em}
  #reference p{margin:6px 0 0;font-size:14px}
  #reference .comparison{display:grid;gap:6px;margin:10px 0;font-size:14px}
  #reference .pair{display:flex;align-items:baseline;justify-content:space-between;gap:12px}
  #reference .pair span:last-child{text-align:right}
  #reference .refactions{display:flex;gap:6px;flex-wrap:wrap}
  #reference .refactions button{flex:auto;font-size:14px;padding:6px 9px;margin-top:10px;background:var(--card)}
  .editor{border-top:1px solid var(--line);padding-top:15px;margin-top:16px}
  .wide{width:100%;margin-top:14px}
  .chip{display:flex;align-items:center;gap:7px;flex-wrap:wrap}
  dialog{width:min(480px,calc(100vw - 22px));max-width:none;max-height:94dvh;overflow:auto;padding:18px;margin:auto}
  dialog::backdrop{background:#071f2b66}
  #count{padding:10px 0 8px}
  #grid{height:clamp(106px,38dvh,300px);overflow:auto;overscroll-behavior:contain;
    border:1px solid var(--line);border-radius:12px;position:relative;scrollbar-gutter:stable}
  #tiles{position:absolute;top:0;left:0;right:0;display:grid;gap:0}
  #tiles button{display:grid;place-items:center;height:48px;border:none;padding:0;border-radius:10px}
  #tiles button[aria-pressed=true]{background:var(--tint);color:#006d71}
  #tiles button:focus-visible{outline-offset:-3px}
  #preview{overflow-wrap:anywhere;font-size:14px;margin-top:10px;min-height:22px}
  ha-icon{display:inline-flex;width:24px;height:24px;vertical-align:middle;flex:none}
  @media(max-width:410px){main{padding-top:14px}h1{font-size:22px}footer button{font-size:15px;padding:10px}}
`;

// Use the same server-side index and registered frontend providers as Home Assistant.
let mdi;
function iconCatalog() {
  mdi ??= fetch("/static/mdi/iconList.json")
    .then((r) => {
      if (!r.ok) throw Error("Icon index unavailable");
      return r.json();
    })
    .catch((err) => {
      mdi = null;
      throw err;
    });
  const sources = [["mdi", mdi]];
  for (const [prefix, provider] of Object.entries(window.customIcons || {})) {
    if (typeof provider?.getIconList === "function") {
      sources.push([prefix, Promise.resolve().then(() => provider.getIconList())]);
    }
  }
  return sources;
}

class TapoIrSetup extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this.generation = 0;
  }
  set hass(value) {
    if (this.ha && this.ha.connection !== value.connection) this.reset();
    this.ha = value;
    this.start();
  }
  set route(value) {
    this.path = value?.path;
    this.start();
  }
  connectedCallback() {
    this.start();
  }
  disconnectedCallback() {
    this.reset();
  }
  reset() {
    this.generation++;
    if (this.session) this.stop();
    this.resize?.disconnect();
    this.clearEvidence();
    this.installing = false;
    this.library = null;
    this.matchEnabled = false;
    this.entry = this.session = this.device = this.changes = null;
    this.rows = [];
    this.shadowRoot.replaceChildren();
  }
  $(id) {
    return this.shadowRoot.getElementById(id);
  }
  call(type, data = {}) {
    return this.ha.connection.sendMessagePromise({
      type: "tapo_ir/" + type,
      entry_id: this.entry,
      ...data,
    });
  }
  notice(message = "", error = false) {
    this.$("status").classList.toggle("error", error);
    this.$("status").textContent = message;
  }
  async start() {
    if (!this.isConnected || !this.ha || this.path == null) return;
    const entry = /^\/([A-Za-z0-9_-]+)\/?$/.exec(this.path)?.[1];
    if (entry && this.entry === entry) return;
    this.reset();
    if (!entry) {
      this.shadowRoot.textContent = "Open this page from a Tapo IR hub.";
      return;
    }
    this.entry = entry;
    const gen = this.generation;
    this.shadowRoot.innerHTML = `
      <style>${styles}</style>
      <main>
        <a id="back" href="/config/integrations/integration/tapo_ir">‹ Tapo IR Hub</a>
        <section>
          <div class="steps"><span id="hub">Tapo IR Hub</span><span id="step"></span></div>
          <h1 id="heading">Add Connected Device</h1>
          <div id="fields"></div>
          <p id="status" role="status" aria-live="polite">Checking hub…</p>
          <footer id="actions"></footer>
          <aside id="reference" aria-label="FlipIR Auto-ID" hidden></aside>
        </section>
      </main>
      <dialog id="transfer" aria-labelledby="transferTitle"></dialog>
      <dialog id="picker" aria-labelledby="pickerTitle">
        <header><h2 id="pickerTitle"></h2><button id="close" aria-label="Close icon picker" class="plain">Close</button></header>
        <label for="search">Search icons</label>
        <input type="search" id="search" autocomplete="off" placeholder="Name, keyword or prefix" autofocus>
        <div id="count" role="status"></div>
        <div id="grid" role="group" aria-label="Matching icons"><div id="space"></div><div id="tiles"></div></div>
        <p id="preview"></p>
        <button id="automatic" class="wide">Use automatic icon</button>
      </dialog>`;
    this.$("actions").onclick = (ev) => {
      const action = ev.target.closest("button")?.id;
      if (action === "reload") {
        if (this.partial && this.rows.length) return this.checkPartial();
        this.entry = null;
        this.start();
      }
      if (action === "next") this.next();
      if (action === "learn") this.learn();
      if (action === "stop") this.stop();
      if (action === "add") this.add();
      if (action === "save") this.save();
      if (action === "icons") this.saveIcons();
      if (action === "another") {
        this.rows = [emptyButton()];
        this.edit(0);
      }
    };
    try {
      const hub = await this.call("hub");
      if (gen !== this.generation) return;
      this.$("hub").textContent = hub.name;
      if (hub.device_id) {
        this.$("back").href = "/config/devices/device/" + encodeURIComponent(hub.device_id);
        this.$("back").textContent = "‹ Back to hub";
      }
      if (!hub.ready) {
        this.notice(
          hub.paused
            ? "This hub is paused. Re-enable it in Devices & services when it is plugged in."
            : "This hub is offline. Check its power and connection before learning.",
        );
        this.actions(["reload", "Check again"]);
        return;
      }
      this.$("hub").classList.add("ready");
      this.remotes = hub.remotes || [];
      this.hairLoaded = hub.hair_loaded;
      this.library = hub.reference;
      this.matchEnabled = !!this.library?.ready;
      this.choose(null);
    } catch (err) {
      if (gen !== this.generation) return;
      this.notice(err.message || "Hub unavailable.", true);
      this.actions(["reload", "Check again"]);
    }
  }
  actions(...buttons) {
    this.renderLibrary();
    this.$("actions").innerHTML = buttons
      .filter(Boolean)
      .map(
        ([id, label, primary]) =>
          `<button id="${id}" class="${primary ? "primary" : ""}">${text(label)}</button>`,
      )
      .join("");
  }
  choice(id, label, value, fallback, caption) {
    return `<button id="${id}" class="choice" aria-label="${text(label)}">
      <b class="badge">${glyph(value || fallback)}</b>
      <span>${text(caption || value || "Automatic")}</span><small>Choose</small></button>`;
  }
  choose(remote) {
    this.clearEvidence();
    this.partial = "";
    this.device = remote
      ? { ...remote, buttons: remote.buttons.map((k) => ({ ...k })) }
      : { name: "", buttons: [], icon: "" };
    this.rows = [];
    this.changes = new Map();
    this.details();
  }
  switchTo(remote) {
    if (this.device.id === remote?.id) return;
    if (
      (this.rows.some((r) => r.label || r.code || r.icon) ||
        this.changes.size ||
        (!this.device.id && this.device.name)) &&
      !window.confirm("Discard unsaved changes and switch devices?")
    )
      return this.details();
    this.choose(remote);
  }
  details() {
    this.phase = "details";
    const d = this.device;
    this.$("heading").textContent = d.id ? "Add buttons" : "Add Connected Device";
    this.$("step").textContent = "1 of 2 · Device";
    const expanded = this.$("savedList")?.open;
    this.$("fields").innerHTML = `
      <div class="tabs">
        <button id="new" aria-pressed="${!d.id}">New device</button>
        <button id="existing" aria-pressed="${!!d.id}" ${this.remotes.length ? "" : "disabled"}>Existing device</button>
      </div>
      ${
        d.id
          ? `<label for="remote">Connected device</label>
        <select id="remote">${this.remotes.map((r) => `<option value="${text(r.id)}" ${r.id === d.id ? "selected" : ""}>${text(r.name)} · ${r.buttons.length} ${r.buttons.length === 1 ? "button" : "buttons"}</option>`).join("")}</select>`
          : `<label for="device">Device name</label><input id="device" maxlength="64" autocomplete="off" placeholder="Kitchen fan" value="${text(d.name)}">`
      }
      <div class="caption">Device icon</div>
      ${this.choice("deviceIcon", "Choose device icon", d.icon, "mdi:remote")}
      ${
        d.buttons.length
          ? `<details id="savedList" ${expanded ? "open" : ""}>
        <summary>Existing buttons (${d.buttons.length})</summary><div id="existingButtons">
        ${d.buttons.map((k, i) => this.choice("saved" + i, "Change icon for " + k.label, k.icon, k.default_icon || "mdi:gesture-tap-button", k.label)).join("")}
        </div></details>`
          : ""
      }`;
    if (d.id && d.buttons.length) this.transferButton();
    this.$("new").onclick = () => this.switchTo(null);
    this.$("existing").onclick = () => {
      if (!d.id) this.switchTo(this.remotes[0]);
    };
    if (d.id)
      this.$("remote").onchange = (e) =>
        this.switchTo(this.remotes.find((r) => r.id === e.target.value));
    else
      this.$("device").oninput = (e) => {
        d.name = e.target.value;
        this.notice();
      };
    const pick = (item, title, button) => {
      this.$(button).onclick = () =>
        this.pick(title, item.icon, (value) => {
          item.icon = value;
          this.changes.set(item.key_name, {
            ...(item.key_name ? { key_name: item.key_name } : {}),
            icon: value,
          });
          this.details();
          this.$(button).focus();
        });
    };
    pick(d, "Device icon", "deviceIcon");
    d.buttons.forEach((k, i) => pick(k, "Button icon · " + k.label, "saved" + i));
    this.notice(
      d.id
        ? "Add new buttons or change an existing icon."
        : "You can learn several buttons before saving.",
    );
    this.actions(d.id && this.changes.size && ["icons", "Save icons"], [
      "next",
      d.id ? "Add buttons" : "Next · Buttons",
      true,
    ]);
  }
  next() {
    if (this.phase !== "details") return;
    if (!this.device.name.trim() && !this.matchEnabled) {
      this.notice("Enter a device name.", true);
      this.$("device")?.focus();
      return;
    }
    if (!this.rows.length) this.rows.push(emptyButton());
    this.edit(this.rows.length - 1);
  }
  edit(index) {
    this.phase = "edit";
    this.index = index;
    const d = this.device,
      row = this.rows[index];
    this.$("heading").textContent = "Learn buttons";
    this.$("step").textContent = "2 of 2 · Buttons";
    const type = this.rows.length > 1 ? "Buttons" : "Button";
    this.$("fields").innerHTML = `
      <header><div class="flex grow"><b class="badge">${glyph(d.icon || "mdi:remote")}</b>
        <div class="grow"><strong>${text(d.name || "Unnamed device")}</strong><br><small>${d.buttons.length} saved · ${this.rows.filter((r) => r.code).length} learned</small></div></div>
        <button id="change" class="plain">Edit device</button></header>
      <div class="drafts">${this.rows
        .map((r, i) =>
          i === index
            ? ""
            : `<div class="row">
        <span class="badge">${glyph(r.icon || "mdi:gesture-tap-button")}</span>
        <div class="grow">${text(r.label || "Untitled")}<br><small>${r.code ? "Learned" : "Needs a signal"}</small></div>
        <button class="plain" data-index="${i}">Edit</button></div>`,
        )
        .join("")}</div>
      <div class="editor">
        <header><h3>Button ${index + 1}</h3>
        ${this.rows.length > 1 ? '<button class="plain" id="remove">Remove draft</button>' : ""}</header>
        <label for="label">Button name</label><input id="label" maxlength="64" autocomplete="off" placeholder="Speed" value="${text(row.label)}">
        <div class="caption">Button icon</div>
        ${this.choice("buttonIcon", "Choose button icon", row.icon, "mdi:gesture-tap-button")}
      </div>`;
    const drafts = this.shadowRoot.querySelector(".drafts");
    if (index === this.rows.length - 1) drafts.scrollTop = drafts.scrollHeight;
    this.$("change").onclick = () => this.details();
    this.$("label").oninput = (e) => {
      row.label = e.target.value;
      row.automatic = false;
      this.notice();
    };
    this.$("buttonIcon").onclick = () =>
      this.pick("Button icon", row.icon, (value) => {
        row.icon = value;
        this.edit(index);
        this.$("buttonIcon").focus();
      });
    this.$("fields")
      .querySelectorAll("[data-index]")
      .forEach((b) => (b.onclick = () => this.edit(Number(b.dataset.index))));
    if (this.$("remove"))
      this.$("remove").onclick = () => {
        if (row.code && !window.confirm("Discard this learned button draft?")) return;
        this.rows.splice(index, 1);
        this.edit(Math.min(index, this.rows.length - 1));
      };
    this.notice(
      row.code
        ? "Signal captured. Add another button or save when ready."
        : "Select Learn IR code, then point the remote at the hub and press the button once.",
    );
    this.actions(
      ["learn", row.code ? "Learn again" : "Learn IR code", !row.code],
      row.code && ["add", "+ Add another button"],
      this.rows.every((r) => r.code) && [
        "save",
        d.id ? "Save " + type.toLowerCase() : "Save device",
        true,
      ],
    );
  }
  validate(index) {
    const name = normalized(this.rows[index].label);
    let error;
    if (!name) error = "Enter a button name.";
    else if (
      this.device.buttons.some((k) => normalized(k.label) === name) ||
      this.rows.some((k, i) => i !== index && normalized(k.label) === name)
    )
      error = "That button name is already in use.";
    if (error) {
      if (index !== this.index) this.edit(index);
      this.notice(error, true);
      this.$("label").focus();
      return false;
    }
    return true;
  }
  add() {
    if (this.phase !== "edit" || !this.validate(this.index)) return;
    const missing = this.rows.findIndex((r) => !r.code);
    if (missing < 0) this.rows.push(emptyButton());
    this.edit(missing < 0 ? this.rows.length - 1 : missing);
    this.$("label").focus();
  }
  lock(phase) {
    this.phase = phase;
    this.$("fields")
      .querySelectorAll("input,button,select")
      .forEach((el) => (el.disabled = true));
    this.actions();
  }
  async learn() {
    if (this.phase !== "edit") return;
    const auto = this.matchEnabled && !this.rows[this.index].label.trim();
    if (!auto && !this.validate(this.index)) return;
    const gen = this.generation;
    const session = this.session = Array.from(crypto.getRandomValues(new Uint32Array(4))).join("-");
    this.lock("learning");
    this.actions(["stop", "Stop learning"]);
    this.notice("Starting learning…");
    let unsubscribe;
    try {
      unsubscribe = await this.ha.connection.subscribeMessage?.((event) => {
        if (gen === this.generation && this.phase === "learning" &&
            session === this.session && event.session === session && event.remaining > 0)
          this.notice(`Press the remote button now. Listening for up to ${Math.ceil(event.remaining)} seconds…`);
      }, { type: "tapo_ir/learn/ready", session });
      if (gen !== this.generation) return;
      if (this.phase !== "learning") throw Error("Learning stopped.");
      const result = await this.call("learn", { session, timeout: 30 });
      if (gen !== this.generation) return;
      if (this.phase === "stopping") throw Error("Learning stopped.");
      if (!result.verified || !result.code) throw Error("No usable signal. Try again.");
      if (auto) {
        const used = new Set([...this.device.buttons, ...this.rows].map((k) => normalized(k.label)));
        let n = this.index + 1;
        while (used.has("button " + n)) n++;
        this.rows[this.index].label = "Button " + n;
        this.rows[this.index].automatic = true;
      }
      this.rows[this.index].code = result.code;
      this.revealMatch = this.matchEnabled;
      this.edit(this.index);
    } catch (err) {
      if (gen !== this.generation) return;
      const stopped = this.phase === "stopping";
      this.edit(this.index);
      this.notice(
        (stopped ? "Learning stopped." : err.message || "Learning failed.") +
          (this.rows[this.index].code ? " Previous capture retained." : ""),
        !stopped,
      );
    } finally {
      if (gen === this.generation) this.session = null;
      try { await unsubscribe?.(); } catch { /* Already disconnected. */ }
    }
  }
  async stop() {
    if (!this.session || this.phase !== "learning") return;
    const gen = this.generation;
    this.lock("stopping");
    this.notice("Stopping…");
    try {
      await this.call("learn/stop", { session: this.session });
    } catch {
      if (gen === this.generation && this.session)
        this.notice("Waiting for learning to time out.", true);
    }
  }
  async save() {
    if (this.phase !== "edit" || !this.rows.every((r, i) => r.code && this.validate(i))) return;
    const gen = this.generation,
      d = this.device;
    if (!d.id && !d.name.trim()) {
      this.details();
      this.notice("Name this device or choose a suggestion. Your learned buttons are still here.");
      this.$("device").focus();
      return;
    }
    this.lock("saving");
    this.notice("Saving and verifying on this hub…");
    const keys = this.rows.map((r) => ({ label: r.label.trim(), code: r.code }));
    let count = 0;
    this.metadataOnly = false;
    this.partial = "";
    const keep = (key, i) => {
      if (!key?.verified || !key.key_name) throw Error("Missing button confirmation.");
      const icon = this.rows[i].icon;
      d.buttons.push({ key_name: key.key_name, label: keys[i].label, icon });
      if (icon) this.changes.set(key.key_name, { key_name: key.key_name, icon });
      if (key.waveform_verified === false) this.metadataOnly = true;
      count++;
    };
    try {
      if (!d.id) {
        const result = await this.call("remote/create", { name: d.name.trim(), keys });
        if (gen !== this.generation) return;
        if (!result.verified || !result.remote_device_id || result.keys?.length !== keys.length)
          throw Error("Missing hub confirmation.");
        d.id = result.remote_device_id;
        result.keys.forEach(keep);
      } else {
        for (const [i, key] of keys.entries()) {
          this.notice(`Saving button ${i + 1} of ${keys.length}…`);
          const result = await this.call("key/save", { remote_device_id: d.id, ...key });
          if (gen !== this.generation) return;
          if (result.remote_device_id !== d.id) throw Error("Missing device confirmation.");
          keep(result, i);
        }
      }
    } catch (err) {
      if (gen !== this.generation) return;
      this.partial = `${count} of ${keys.length} confirmed. ${err.message || "Save failed."} Check the hub before retrying.`;
      // Preserve icon choices for confirmed additions. Never retry IR writes automatically.
    }
    this.rows = this.rows.slice(count);
    this.clearEvidence();
    this.saved = count;
    if (!count) return this.showPartial();
    await this.saveIcons();
  }
  async checkPartial() {
    const gen = this.generation, d = this.device, row = this.rows[0];
    this.lock("checking");
    this.notice("Checking the hub…");
    try {
      if (!d.id) {
        const hub = await this.call("hub");
        if (gen !== this.generation) return;
        if (!hub.ready) throw Error("Hub unavailable.");
        this.remotes = hub.remotes;
        this.partial = "";
        this.details();
        this.notice("Drafts kept. Check existing devices before creating this remote again.");
        return;
      }
      // Only the first pending write could have reached the hub. The rest
      // are untouched local drafts. Never replay a request on Check hub.
      const result = await this.call("key/check", {
        remote_device_id: d.id, label: row.label.trim(), code: row.code,
      });
      if (gen !== this.generation) return;
      if (result.remote?.id !== d.id || !["verified", "absent", "conflict"].includes(result.state))
        throw Error("Missing device confirmation.");
      const fresh = result.remote;
      const key = fresh.buttons.find((k) => k.key_name === result.key_name);
      if (result.state === "verified" && (!key || d.buttons.some(k => k.key_name === key.key_name)))
        throw Error("Button identity changed.");
      this.device = fresh;
      this.remotes = this.remotes.map((r) => r.id === fresh.id ? structuredClone(fresh) : r);
      this.partial = "";
      if (result.state === "verified") {
        this.rows.shift();
        this.saved++;
        if (row.icon) {
          key.icon = row.icon;
          this.changes.set(key.key_name, { key_name: key.key_name, icon: row.icon });
        }
        return this.saveIcons();
      }
      this.edit(0);
      this.notice(result.state === "absent"
        ? "Button not found. Your drafts are ready to review and save."
        : "That name is on the hub, but the signal could not be verified. Review or rename the draft.", true);
    } catch (err) {
      if (gen !== this.generation) return;
      this.showPartial();
      this.notice((err.message || "Check failed.") + " Drafts kept. Check again.", true);
    }
  }
  showPartial() {
    this.lock("error");
    this.notice(this.partial, true);
    this.actions(["reload", "Check hub"]);
  }
  async saveIcons() {
    const gen = this.generation,
      d = this.device;
    if (this.phase === "details") this.saved = 0;
    this.lock("icons");
    if (this.changes.size) {
      try {
        const result = await this.call("icons/set", {
          remote_device_id: d.id,
          changes: [...this.changes.values()],
        });
        if (gen !== this.generation) return;
        if (result.updated !== this.changes.size) throw Error("Some icons are pending.");
        this.changes.clear();
      } catch (err) {
        if (gen !== this.generation) return;
        this.notice(
          (this.partial ? this.partial + " " : this.saved ? "Buttons saved. " : "") +
            (err.message || "Could not save icons."),
          true,
        );
        this.actions(["icons", "Retry icons", true]);
        return;
      }
    }
    if (this.partial) return this.showPartial();
    const existing = this.remotes.find((x) => x.id === d.id);
    if (existing) Object.assign(existing, structuredClone(d));
    else this.remotes.push(structuredClone(d));
    if (!this.saved) {
      this.details();
      this.notice("Icons saved in Home Assistant.");
      return;
    }
    if (this.rows.length) {
      this.edit(0);
      this.notice("Interrupted button verified. Review the remaining drafts before saving.");
      return;
    }
    this.phase = "saved";
    this.$("heading").textContent = "Saved to hub";
    this.$("step").textContent = "Complete";
    this.$("fields").innerHTML =
      `<div class="flex"><b class="badge">${glyph(d.icon || "mdi:remote")}</b>
      <strong class="grow">${text(d.name)}</strong></div>` +
      d.buttons
        .slice(-this.saved)
        .map(
          (k) =>
            `<div class="row"><span class="badge">${glyph(k.icon || "mdi:gesture-tap-button")}</span>
      <span class="grow">${text(k.label)}</span><span class="tag">Saved</span></div>`,
        )
        .join("");
    this.notice(
      this.metadataOnly
        ? "The hub confirmed each label but hid one or more waveforms."
        : "Verified on the hub.",
    );
    this.transferButton();
    this.actions(["another", "Add another button", true], ["reload", "Choose a device"]);
  }

  clearEvidence() {
    this.lookup = null;
    this.revealMatch = false;
    this.savedSamples = [];
    this.skipped = 0;
    this.refError = "";
    this.reading = null;
  }
  async enableLibrary() {
    if (this.installing) return;
    const gen = this.generation;
    this.installing = true;
    this.renderLibrary();
    try {
      const info = await this.call("reference", { action: "install" });
      if (this.generation !== gen) return;
      this.library = info;
      this.matchEnabled = true;
      this.refError = "";
    } catch (err) {
      if (this.generation === gen) this.refError = err.message || "Could not set up FlipIR Auto-ID.";
    } finally {
      if (this.generation === gen) {
        this.installing = false;
        this.renderLibrary();
      }
    }
  }
  async checkSaved() {
    if (!this.device.id || this.reading) return;
    const token = (this.reading = {});
    this.refError = "";
    this.renderLibrary();
    try {
      const response = await this.call("reference", {
        action: "saved",
        remote_device_id: this.device.id,
      });
      if (this.reading !== token) return;
      this.savedSamples = response.codes;
      this.skipped = response.omitted;
      if (!response.codes.length) this.refError = "The hub exposed no readable signals for this remote.";
      this.lookup = null;
    } catch (err) {
      if (this.reading === token) this.refError = err.message || "Unable to read this remote.";
    } finally {
      if (this.reading === token) {
        this.reading = null;
        this.renderLibrary();
      }
    }
  }
  async compare(lookup, codes) {
    try {
      lookup.result = await this.call("reference", { action: "match", codes });
    } catch (err) {
      lookup.error = err.message || "FlipIR Auto-ID is unavailable.";
    }
    if (this.lookup === lookup) this.renderLibrary();
  }
  renderLibrary() {
    const box = this.$("reference");
    if (!box) return;
    const editing = this.phase === "edit";
    box.hidden = !this.library || !(editing || this.phase === "details");
    if (box.hidden) return;
    if (!editing && box.nextElementSibling !== this.$("status")) this.$("status").before(box);
    if (editing && box.previousElementSibling !== this.$("actions")) this.$("actions").after(box);
    const heading = '<div class="fi-head">' + icon("wave") + '<b class="grow flipir-title">FlipIR Auto-ID</b>';
    const field = this.$(editing ? "label" : "device");
    if (editing)
      this.shadowRoot.querySelector('label[for="label"]').textContent = this.matchEnabled
        ? "Button name (optional while learning)"
        : "Button name";
    if (field)
      field.placeholder = this.matchEnabled
        ? editing
          ? "Leave blank for a suggestion"
          : "Name now or after learning"
        : editing
          ? "Speed"
          : "Kitchen fan";
    if (!this.library.ready) {
      box.innerHTML =
        heading +
        "</div><p>Identify your remote as you learn its buttons. Download Flipper-IRDB once from GitHub (22 MB). Matching stays on this server.</p>" +
        (this.refError ? '<p class="error">' + text(this.refError) + "</p>" : "") +
        '<button id="install" class="wide" ' +
        (this.installing ? "disabled" : "") +
        ">" +
        (this.installing ? "Building local index…" : "Enable FlipIR Auto-ID") +
        "</button>";
      this.$("install").onclick = () => this.enableLibrary();
      return;
    }
    box.innerHTML = heading + iconButton("toggleMatch",
      this.matchEnabled ? "Pause FlipIR Auto-ID" : "Enable FlipIR Auto-ID", "power",
      `aria-pressed="${this.matchEnabled}"`) + "</div>";
    this.$("toggleMatch").onclick = () => {
      this.matchEnabled = !this.matchEnabled;
      this.clearEvidence();
      this.renderLibrary();
    };
    if (!this.matchEnabled) {
      box.insertAdjacentHTML("beforeend", "<p>FlipIR Auto-ID is off for this visit.</p>");
      return;
    }
    const content = document.createElement("div");
    content.setAttribute("aria-live", "polite");
    box.append(content);
    if (this.device.id && this.device.buttons.length) {
      const check = document.createElement("button");
      check.className = "wide";
      check.id = "checkSaved";
      check.textContent = this.reading
        ? "Reading saved buttons…"
        : this.savedSamples.length
          ? "Exclude saved buttons"
          : "Compare saved buttons";
      check.disabled = !!this.reading;
      check.onclick = () => {
        if (this.savedSamples.length) {
          this.clearEvidence();
          this.renderLibrary();
        } else this.checkSaved();
      };
      box.append(check);
    }
    if (this.reading) return;
    const rows = this.rows.filter((r) => r.code);
    const codes = [],
      drafts = [];
    let budget = 1900000;
    const include = (sample) => {
      if (
        codes.length >= 128 ||
        !Number.isInteger(sample?.pwm) ||
        typeof sample.pulse !== "string" ||
        sample.pulse.length > 40960 ||
        sample.pulse.length > budget ||
        !/^[0-9,]+$/.test(sample.pulse)
      )
        return false;
      budget -= sample.pulse.length;
      codes.push(sample);
      return true;
    };
    for (const row of rows) {
      try {
        if (include(JSON.parse(row.code))) drafts.push(row);
      } catch {
        /* Unrecognized formats can still be saved on the hub. */
      }
    }
    for (const sample of this.savedSamples) include(sample);
    const more = this.skipped + rows.length + this.savedSamples.length - codes.length;
    if (this.refError) content.innerHTML = '<p class="error">' + text(this.refError) + "</p>";
    if (!codes.length) {
      this.revealMatch = false;
      if (more)
        content.insertAdjacentHTML(
          "beforeend",
          "<p>These signals cannot be compared. You can still save manually.</p>",
        );
      else if (!this.refError)
        content.innerHTML =
          "<p>" +
          this.library.profiles.toLocaleString() +
          " local profiles. " +
          (this.device.id
            ? "Compare saved buttons or learn new ones."
            : editing
              ? "Learn different buttons to narrow the list."
              : "You can leave the device name blank while learning.") +
          "</p>";
      return;
    }
    const key = JSON.stringify(codes);
    if (this.lookup?.key !== key) {
      this.lookup = { key };
      this.compare(this.lookup, codes);
    }
    if (this.revealMatch && (this.lookup.error || this.lookup.result)) {
      this.revealMatch = false;
      requestAnimationFrame(() => {
        if (this.phase === "edit" && box.isConnected && !box.hidden)
          box.scrollIntoView({ block: "nearest" });
      });
    }
    if (this.lookup.error) {
      content.innerHTML =
        '<p class="error">' +
        text(this.lookup.error) +
        '</p><button class="plain" id="retryMatch">Try again</button>';
      this.$("retryMatch").onclick = () => {
        this.lookup = null;
        this.renderLibrary();
      };
      return;
    }
    const result = this.lookup.result;
    if (!result) {
      content.textContent = "Comparing signals…";
      return;
    }
    const active = editing ? drafts.indexOf(this.rows[this.index]) : -1;
    const view = analyze(result, {
      active: active >= 0 ? active : null,
      path: this.lookup.selected,
      omitted: more,
    });
    const { selected, label, labels } = view;
    content.innerHTML += renderMatch(view, this.library.revision);
    if (this.$("profiles")) {
      this.$("profiles").onchange = (e) => {
        this.lookup.selected = e.target.value;
        this.renderLibrary();
        this.$("profiles").focus();
      };
    }
    if (selected || labels.some(Boolean)) {
      if (selected && drafts.length > 1) {
        const table = document.createElement("details");
        table.innerHTML =
          "<summary>Compare learned buttons (" +
          drafts.length +
          ')</summary><div class="comparison">' +
          drafts
            .map(
              (r, i) =>
                '<div class="pair"><span>' +
                text(r.label || "Unnamed") +
                "</span><span>" +
                text(selected.labels[i] || (selected.hits[i] ? "Multiple names" : "No match")) +
                "</span></div>",
            )
            .join("") +
          "</div>";
        table.ontoggle = () => {
          if (table.open) table.scrollIntoView({ block: "nearest" });
        };
        content.append(table);
      }
      const actions = document.createElement("div");
      actions.className = "refactions";
      const offer = (id, caption, apply) => {
        const button = document.createElement("button");
        button.id = id;
        button.title = caption;
        button.setAttribute("aria-label", caption);
        button.onclick = apply;
        if (id === "useLabels") {
          button.innerHTML = icon("list") + text(caption);
          actions.append(button);
        } else {
          button.className = "use-pick";
          button.textContent = "Use";
          const value = content.querySelector(id === "useName" ? ".profile" : ".fi-label");
          value.parentElement.append(button);
        }
      };
      if (!this.device.id && selected && validName(selected.name) && this.device.name !== selected.name)
        offer("useName", "Use device name", () => {
          this.device.name = selected.name;
          if (editing) this.edit(this.index);
          else this.details();
        });
      if (active >= 0 && validName(label) && this.rows[this.index].label !== label)
        offer("useLabel", "Use button name", () => {
          const row = this.rows[this.index];
          const old = row.label;
          row.label = label;
          if (!this.validate(this.index)) {
            row.label = old;
            return;
          }
          row.automatic = false;
          this.edit(this.index);
        });
      // Only offer bulk naming for untouched, generated placeholders. Respect
      // existing controls and manual edits, even when their names look generic.
      const suggested = uniqueNames(labels, (i) => drafts[i]?.automatic,
        [...this.device.buttons, ...this.rows].map((r) => r.label));
      const suggestions = drafts.flatMap((row, i) => suggested[i] ? [[row, suggested[i]]] : []);
      if (suggestions.length > 1)
        offer("useLabels", "Name " + suggestions.length + " unnamed buttons", () => {
          for (const [r, title] of suggestions) {
            if (!r.automatic) continue;
            if (
              [...this.device.buttons, ...this.rows].some(
                (k) => normalized(k.label) === normalized(title),
              )
            )
              continue;
            r.label = title;
            r.automatic = false;
          }
          if (editing) this.edit(this.index);
          else this.details();
        });
      if (actions.childElementCount) content.append(actions);
    }
  }

  transferButton() {
    const button = document.createElement("button");
    button.id = "export";
    button.className = "wide";
    button.textContent = this.hairLoaded ? "Share with HAIR" : "Export HAIR Wig";
    button.onclick = () => this.transfer();
    this.$("fields").append(button);
  }

  async transfer() {
    const dialog = this.$("transfer"),
      device = this.device,
      token = {};
    this.transferToken = token;
    const active = () => this.transferToken === token && dialog.isConnected && dialog.open;
    dialog.innerHTML = `<header><h2 id="transferTitle">Share with HAIR</h2>
      <button id="dismiss" class="plain">Close</button></header>
      <p id="summary" role="status">Reading saved buttons from this hub…</p>
      <div id="report"></div><footer id="options"></footer>`;
    this.$("dismiss").onclick = () => dialog.close();
    const summary = this.$("summary"),
      report = this.$("report"),
      options = this.$("options");
    dialog.showModal();
    try {
      const { wig, skipped } = await this.call("wig", { remote_device_id: device.id });
      if (!active()) return;
      const n = wig.signals.length;
      summary.textContent =
        device.name +
        " · " +
        n +
        " saved " +
        (n === 1 ? "button" : "buttons") +
        " ready. " +
        skipped.length +
        " skipped.";
      report.innerHTML = skipped.length
        ? `<ul>${skipped.map((k) => `<li>${text(k.alias)} · ${text(k.reason)}</li>`).join("")}</ul>`
        : "";
      if (!n) return;
      const json = JSON.stringify(wig);
      const filename = (wig.name.replace(/[^a-z0-9_-]+/gi, "-").slice(0, 80) || "remote") + ".json";
      report.innerHTML += `<p>${text(wig.signals.map((s) => s.alias).join(" · "))}</p>
        <p>This copies saved IR codes as a Wig. No IR is sent. Icons and unsaved drafts stay here.</p>`;
      options.innerHTML = '<button id="download">Download Wig</button>';
      this.$("download").onclick = () => {
        const link = document.createElement("a");
        link.download = filename;
        link.href = URL.createObjectURL(new Blob([json], { type: "application/json" }));
        link.click();
        setTimeout(() => URL.revokeObjectURL(link.href), 30000);
      };
      if (!this.hairLoaded) return;
      const add = document.createElement("button");
      add.id = "copy";
      add.className = "primary";
      add.textContent = "Copy to HAIR";
      options.append(add);
      add.onclick = async () => {
        add.disabled = true;
        this.$("dismiss").disabled = true;
        dialog.oncancel = (e) => e.preventDefault();
        summary.textContent = "Copying to HAIR…";
        try {
          const result = await this.ha.connection.sendMessagePromise({
            type: "hair/wigs/upload",
            filename,
            text: json,
          });
          if (!active()) return;
          if (!result.success || !result.filename)
            throw Error(result.errors?.join(" ") || "Check the HAIR Wigs library.");
          summary.textContent =
            "Saved as " +
            result.filename +
            ". In HAIR, open Wigs and choose this hub’s IR emitter when creating the device.";
          add.remove();
        } catch (err) {
          if (active())
            summary.textContent =
              (err.message || "Import unconfirmed.") +
              " Check HAIR before importing again. You can also download this Wig.";
        } finally {
          if (active()) {
            this.$("dismiss").disabled = false;
            dialog.oncancel = null;
          }
        }
      };
    } catch (err) {
      if (active()) summary.textContent = err.message || "Unable to read saved buttons.";
    }
  }

  pick(title, selected, commit) {
    const dialog = this.$("picker"),
      grid = this.$("grid"),
      tiles = this.$("tiles");
    const search = this.$("search"),
      preview = this.$("preview"),
      token = {};
    this.pickerToken = token;
    const active = () => dialog.open && this.pickerToken === token && dialog.isConnected;
    this.$("pickerTitle").textContent = title;
    preview.textContent = selected || "Automatic";
    search.value = "";
    this.$("close").onclick = () => dialog.close();
    const choose = (value) => {
      dialog.close();
      commit(value);
    };
    this.$("automatic").onclick = () => choose("");
    const names = new Map();
    let matches = [],
      cols = 1,
      focus = 0,
      first = -1;
    const draw = (force = false) => {
      const width = Math.max(grid.clientWidth, 48);
      const nextCols = Math.max(1, Math.floor(width / 48));
      const start = Math.max(0, Math.floor(grid.scrollTop / 48) - 2) * nextCols;
      if (!force && start === first && cols === nextCols) return;
      first = start;
      cols = nextCols;
      this.$("space").style.height = 48 * Math.ceil(matches.length / cols) + "px";
      tiles.style.top = (first / cols) * 48 + "px";
      tiles.style.gridTemplateColumns = `repeat(${cols},1fr)`;
      const end = Math.min(matches.length, first + (Math.ceil(grid.clientHeight / 48) + 5) * cols);
      const focused = tiles.contains(this.shadowRoot.activeElement);
      const fragment = document.createDocumentFragment();
      if (focus < first || focus >= end) focus = first;
      for (let i = first; i < end; i++) {
        const id = matches[i].id,
          b = document.createElement("button");
        b.title = id;
        b.setAttribute("aria-label", id);
        b.setAttribute("aria-pressed", String(id === selected));
        b.tabIndex = focus === i ? 0 : -1;
        const icon = document.createElement("ha-icon");
        icon.setAttribute("icon", id);
        b.append(icon);
        b.onfocus = () => {
          preview.textContent = id;
          focus = i;
        };
        b.onpointerenter = () => {
          preview.textContent = id;
        };
        b.onclick = () => choose(id);
        b.dataset.index = String(i);
        fragment.append(b);
      }
      tiles.replaceChildren(fragment);
      if (focused) tiles.children[focus - first]?.focus({ preventScroll: true });
    };
    const sources = iconCatalog();
    let loading = sources.length,
      failed = 0;
    const filter = (reset = true) => {
      const query = normalized(search.value);
      const terms = query.split(" ").filter(Boolean);
      matches = [...names.values()].filter((o) => terms.every((t) => o.search.includes(t)));
      const rank = (o) => (o.id === query || o.name === query ? 0 : o.name.startsWith(query) ? 1 : 2);
      matches.sort((a, b) => rank(a) - rank(b) || a.id.localeCompare(b.id));
      if (reset) {
        focus = 0;
        grid.scrollTop = 0;
        preview.textContent = selected || "Automatic";
      }
      this.$("count").textContent =
        (matches.length
          ? matches.length.toLocaleString() + (matches.length === 1 ? " icon" : " icons")
          : loading
            ? "Loading icons…"
            : "No icons found") + (failed ? " · Some libraries unavailable" : "");
      draw(true);
    };
    const move = (i) => {
      if (!matches.length) return;
      focus = Math.max(0, Math.min(i, matches.length - 1));
      const y = Math.floor(focus / cols) * 48;
      if (y < grid.scrollTop) grid.scrollTop = y;
      else if (y + 48 > grid.scrollTop + grid.clientHeight) grid.scrollTop = y + 48 - grid.clientHeight;
      draw(true);
      tiles.children[focus - first]?.focus({ preventScroll: true });
    };
    search.oninput = () => filter();
    search.onkeydown = (e) => {
      if (e.key === "ArrowDown" || e.key === "Enter") {
        e.preventDefault();
        move(0);
      }
    };
    grid.onkeydown = (e) => {
      const jumps = {
        ArrowDown: focus + cols,
        ArrowUp: focus - cols,
        ArrowLeft: focus - 1,
        ArrowRight: focus + 1,
        Home: 0,
        End: matches.length - 1,
      };
      if (Object.hasOwn(jumps, e.key)) {
        e.preventDefault();
        move(jumps[e.key]);
      }
    };
    grid.onscroll = () => draw();
    this.resize?.disconnect();
    const resize = (this.resize = new ResizeObserver(() => draw(true)));
    dialog.onclose = () => {
      if (!dialog.open) resize.disconnect();
    };
    dialog.showModal();
    search.focus();
    resize.observe(grid);
    filter();
    for (const [prefix, promise] of sources) {
      const timer = setTimeout(() => finish(null), 8000);
      let done = false;
      const finish = (list) => {
        if (done) return;
        done = true;
        clearTimeout(timer);
        if (!active()) return;
        loading--;
        if (!Array.isArray(list)) failed++;
        else
          for (const item of list) {
            const name = typeof item === "string" ? item : item?.name;
            if (typeof name !== "string" || !name || /[\s:]/.test(name)) continue;
            const id = prefix + ":" + name;
            const keywords = Array.isArray(item.keywords) ? item.keywords.join(" ") : "";
            names.set(id, { id, name, search: normalized(id + " " + keywords) });
          }
        filter(false);
      };
      promise.then(finish, () => finish(null));
    }
  }
}

if (!customElements.get("tapo-ir-setup")) customElements.define("tapo-ir-setup", TapoIrSetup);
