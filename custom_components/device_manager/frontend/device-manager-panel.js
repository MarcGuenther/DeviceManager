/**
 * Device Manager Panel (Stufe 1)
 *
 * Eine "Webkomponente": Home Assistant erzeugt dieses Element, sobald du in
 * der Seitenleiste auf "Device Manager" klickst, und übergibt ihm die Eigenschaften
 * `hass` (Verbindung zu Home Assistant), `narrow` (Handy-Ansicht) und `panel`.
 *
 * Kein Build-Schritt nötig: Diese Datei wird direkt im Browser ausgeführt.
 */
class DeviceManagerPanel extends HTMLElement {
  constructor() {
    super();
    this._hass = null;
    this._narrow = false;
    this._loaded = false;
    this._info = null;
    this._error = null;
    this.attachShadow({ mode: "open" });
  }

  set hass(hass) {
    this._hass = hass;
    const menu = this.shadowRoot.querySelector("ha-menu-button");
    if (menu) menu.hass = hass;
    if (!this._loaded) {
      this._loaded = true;
      this._render();
      this._load();
    }
  }

  set narrow(narrow) {
    this._narrow = narrow;
    const menu = this.shadowRoot.querySelector("ha-menu-button");
    if (menu) menu.narrow = narrow;
  }

  set panel(_panel) {}

  async _load() {
    try {
      // Spricht mit dem Python-Backend (ws_info in __init__.py)
      this._info = await this._hass.callWS({ type: "device_manager/info" });
      this._error = null;
    } catch (err) {
      this._error = err && err.message ? err.message : String(err);
    }
    this._render();
  }

  _render() {
    const root = this.shadowRoot;
    let body;
    if (this._error) {
      body = `<p class="error">Fehler bei der Verbindung zum Backend: ${this._escape(
        this._error
      )}</p>`;
    } else if (!this._info) {
      body = `<p>Lade …</p>`;
    } else {
      body = `
        <p>Die Verbindung zwischen Oberfläche und Backend funktioniert.</p>
        <table>
          <tr><td>Version</td><td>${this._escape(this._info.version)}</td></tr>
          <tr><td>Geräte in Home Assistant</td><td>${this._info.device_count}</td></tr>
          <tr><td>Entitäten in Home Assistant</td><td>${this._info.entity_count}</td></tr>
        </table>
        <p class="hint">Stufe 1: Das Gerüst steht. Eigene Geräte, Entitäten-Zuordnung und Bilder folgen in Stufe 2.</p>
      `;
    }

    root.innerHTML = `
      <style>
        :host {
          display: block;
          background: var(--primary-background-color);
          color: var(--primary-text-color);
          min-height: 100vh;
          font-family: var(--paper-font-body1_-_font-family, Roboto, sans-serif);
        }
        header {
          display: flex;
          align-items: center;
          gap: 8px;
          height: 56px;
          padding: 0 12px;
          background: var(--app-header-background-color, var(--primary-color));
          color: var(--app-header-text-color, #fff);
          font-size: 20px;
        }
        .logo { height: 32px; width: 32px; flex: none; margin-left: 4px; }
        .brand { display: flex; align-items: baseline; gap: 8px; }
        .version { font-size: 12px; opacity: 0.75; }
        main { padding: 16px; max-width: 800px; }
        .card {
          background: var(--card-background-color);
          border-radius: var(--ha-card-border-radius, 12px);
          box-shadow: var(--ha-card-box-shadow, 0 1px 3px rgba(0, 0, 0, 0.2));
          padding: 16px;
        }
        table { border-collapse: collapse; margin: 12px 0; }
        td { padding: 4px 24px 4px 0; }
        .hint { color: var(--secondary-text-color); }
        .error { color: var(--error-color, #db4437); }
        button {
          margin-top: 8px;
          padding: 8px 16px;
          border: none;
          border-radius: 8px;
          background: var(--primary-color);
          color: var(--text-primary-color, #fff);
          cursor: pointer;
          font-size: 14px;
        }
      </style>
      <header>
        <ha-menu-button></ha-menu-button>
        <img class="logo" src="/device_manager_brand/icon.png" alt="" />
        <span class="brand">
          <span>Device Manager</span>
          <span class="version">${this._info ? "v" + this._escape(this._info.version) : ""}</span>
        </span>
      </header>
      <main>
        <div class="card">
          ${body}
          <button id="reload">Neu laden</button>
        </div>
      </main>
    `;

    const menu = root.querySelector("ha-menu-button");
    if (menu) {
      menu.hass = this._hass;
      menu.narrow = this._narrow;
    }
    const reload = root.querySelector("#reload");
    if (reload) {
      reload.addEventListener("click", () => {
        this._info = null;
        this._error = null;
        this._render();
        this._load();
      });
    }
  }

  _escape(value) {
    return String(value).replace(
      /[&<>"']/g,
      (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c])
    );
  }
}

customElements.define("device-manager-panel", DeviceManagerPanel);
