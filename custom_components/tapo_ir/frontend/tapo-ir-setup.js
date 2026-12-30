// Hidden, admin-only Home Assistant panel. Never select a fallback hub.
class TapoIrSetup extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({mode: "open"});
    this.generation = 0;
  }

  set hass(value) { if (this.ha && this.ha.connection !== value.connection) this.reset(); this.ha = value; this.start(); }
  set route(value) { this.path = value?.path; this.start(); }
  connectedCallback() { this.start(); }
  disconnectedCallback() { this.reset(); }

  reset() {
    this.generation++;
    if (this.session) this.stop();
    this.session = this.entry = this.code = this.remote = null;
    this.shadowRoot.replaceChildren();
  }

  $(id) { return this.shadowRoot.getElementById(id); }

  call(type, data = {}) {
    return this.ha.connection.sendMessagePromise({type: "tapo_ir/" + type, entry_id: this.entry, ...data});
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
      <style>
        :host {display:block; height:100%; overflow:auto; color:var(--primary-text-color,#20272b); font:16px/1.5 var(--paper-font-body1_-_font-family,system-ui)}
        * {box-sizing:border-box} [hidden] {display:none!important}
        main {max-width:560px; margin:auto; padding:24px 16px}
        section {background:var(--card-background-color,white); border:1px solid var(--divider-color,#dce3e5); border-radius:20px; padding:clamp(18px,4vw,30px); margin-top:16px}
        a {color:var(--primary-text-color,#273740); text-decoration:none}
        h1 {font-size:24px; line-height:1.2; margin:8px 0 16px}
        #hub {font-size:14px; font-weight:600; overflow-wrap:anywhere; display:flex; align-items:center; gap:8px}
        #hub::before {content:""; width:9px; height:9px; border-radius:50%; background:var(--disabled-text-color,#808b90)}
        #hub.ready::before {background:#119477}
        label {display:block; margin:16px 0; font-weight:500}
        input {display:block; width:100%; font:inherit; margin-top:5px; padding:11px; border:1px solid var(--secondary-text-color,#7c858a); border-radius:9px; background:transparent; color:inherit}
        p {color:var(--secondary-text-color,#505c60); overflow-wrap:anywhere}
        #status {min-height:3em} #status.error {color:var(--error-color,#b32828)}
        footer {display:flex; gap:10px; flex-wrap:wrap}
        button {min-height:46px; flex:auto; padding:10px 16px; cursor:pointer; border-radius:24px; font:inherit; font-weight:600; color:inherit; background:transparent; border:1px solid var(--divider-color,#b7c4c8)}
        button.primary {background:#006d78; color:white; border:0}
        button:disabled {opacity:.46; cursor:default}
      </style>
      <main>
        <a id="back" href="/config/integrations/integration/tapo_ir">‹ Tapo IR Hub</a>
        <section>
          <div id="hub">Tapo IR Hub</div>
          <h1 id="heading">Add Connected Device</h1>
          <div id="fields" hidden>
            <label>Device name<input id="device" maxlength="64" autocomplete="off" placeholder="Living room fan"></label>
            <label>Button name<input id="label" maxlength="64" autocomplete="off" placeholder="Speed"></label>
          </div>
          <p id="status" role="status" aria-live="polite">Checking hub…</p>
          <footer>
            <button id="reload" hidden>Check again</button>
            <button id="learn" class="primary" hidden>Learn IR code</button>
            <button id="stop" hidden>Stop learning</button>
            <button id="save" class="primary" hidden>Save device</button>
            <button id="another" hidden>Learn another button</button>
          </footer>
        </section>
      </main>`;
    this.$("reload").onclick = () => { this.entry = null; this.start(); };
    try {
      const hub = await this.call("hub");
      if (gen !== this.generation) return;
      this.$("hub").textContent = hub.name;
      if (hub.device_id) {
        this.$("back").href = "/config/devices/device/" + encodeURIComponent(hub.device_id);
        this.$("back").textContent = "‹ Back to hub";
      }
      if (!hub.ready) {
        this.$("reload").hidden = false;
        this.notice(hub.paused ? "This hub is paused. Re-enable it in Devices & services when it is plugged in." :
          "This hub is offline. Check its power and connection before learning.");
        return;
      }
      this.$("hub").classList.add("ready");
      this.$("fields").hidden = false;
      this.$("fields").oninput = () => {
        if (this.step === "ready" && this.$("status").classList.contains("error")) {
          if (this.code) this.notice("Signal captured. Check the names before saving.");
          else this.ready();
        }
      };
      this.$("learn").onclick = () => this.learn();
      this.$("stop").onclick = () => this.stop();
      this.$("save").onclick = () => this.save();
      this.$("another").onclick = () => {
        this.$("heading").textContent = "Add a button";
        this.$("label").value = "";
        this.$("save").textContent = "Save button";
        this.ready();
        this.$("label").focus();
      };
      this.ready();
    } catch (err) {
      if (gen !== this.generation) return;
      this.notice(err.message || "Hub unavailable.", true);
      this.$("reload").hidden = false;
    }
  }

  notice(text, error = false) {
    this.$("status").classList.toggle("error", error);
    this.$("status").textContent = text;
  }

  ready() {
    this.controls("ready");
    this.notice("Select Learn IR code, then point the remote at the hub and press the button once.");
  }

  controls(step) {
    this.step = step;
    const locked = step !== "ready";
    this.$("device").disabled = locked || !!this.remote;
    this.$("label").disabled = locked;
    this.$("learn").hidden = locked;
    this.$("learn").textContent = this.code ? "Learn again" : "Learn IR code";
    this.$("learn").classList.toggle("primary", !this.code);
    this.$("stop").hidden = step !== "learning";
    this.$("save").hidden = locked || !this.code;
    this.$("another").hidden = step !== "saved";
  }

  valid() {
    for (const id of ["device", "label"]) {
      if (!this.$(id).value.trim()) {
        this.notice(id === "device" ? "Enter a device name." : "Enter a button name.", true);
        this.$(id).focus();
        return false;
      }
    }
    return true;
  }

  async learn() {
    if (this.step !== "ready" || !this.valid()) return;
    const gen = this.generation;
    this.code = null;
    this.session = Array.from(crypto.getRandomValues(new Uint32Array(4))).join("-");
    this.controls("learning");
    this.notice("Press the remote button now. Listening for up to 30 seconds…");
    try {
      const result = await this.call("learn", {session: this.session, timeout: 30});
      if (gen !== this.generation) return;
      if (this.step === "stopping") return this.notice("Learning stopped.");
      if (!result.verified || !result.code) throw Error("No usable signal. Try again.");
      this.code = result.code;
      this.notice("Signal captured. Save to write it to this hub, or learn again.");
    } catch (err) {
      if (gen === this.generation) {
        if (this.step === "stopping" && err.message === "IR learning was stopped") this.notice("Learning stopped.");
        else this.notice(err.message || "Learning failed.", true);
      }
    } finally {
      if (gen === this.generation) {
        this.session = null;
        this.controls("ready");
      }
    }
  }

  async stop() {
    if (!this.session || this.step !== "learning") return;
    const gen = this.generation;
    this.controls("stopping");
    this.notice("Stopping…");
    try {
      await this.call("learn/stop", {session: this.session});
    } catch (err) {
      if (gen === this.generation && this.session) this.notice("Waiting for learning to time out.", true);
    }
  }

  async save() {
    if (this.step !== "ready" || !this.code || !this.valid()) return;
    const gen = this.generation;
    const name = this.$("device").value.trim();
    const key = {label: this.$("label").value.trim(), code: this.code};
    this.controls("saving");
    this.notice("Saving and checking the hub…");
    try {
      const result = this.remote
        ? await this.call("key/save", {remote_device_id: this.remote, ...key})
        : await this.call("remote/create", {name, keys: [key]});
      if (gen !== this.generation) return;
      if (!result.verified || !result.remote_device_id) throw Error("Missing hub confirmation.");
      this.remote = result.remote_device_id;
      this.code = null;
      this.controls("saved");
      const readback = result.keys?.[0] || result;
      this.notice(name + " · " + key.label + " saved. " + (readback.waveform_verified === false
        ? "The hub confirmed the label but hid the waveform." : "Verified on the hub."));
    } catch (err) {
      if (gen === this.generation) {
        this.controls("error");
        this.notice((err.message || "Save could not be verified.") + " Check the hub before trying again.", true);
        this.$("reload").hidden = false;
      }
    }
  }
}

if (!customElements.get("tapo-ir-setup")) customElements.define("tapo-ir-setup", TapoIrSetup);
