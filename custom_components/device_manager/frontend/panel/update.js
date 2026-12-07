/**
 * Marketplace-Link und Update-Knopf in der Kopfzeile.
 * Teil der Klasse DeviceManagerPanel (siehe ../device-manager-panel.js).
 */

import {
  UNASSIGNED,
  UNASSIGNED_NAME,
  UNASSIGNED_ICON,
  DEFAULT_ICON,
  EVENT_UPDATED,
  ICON_FORMAT,
  VIEWS,
  LABEL_COLORS,
  HA_PAGES,
  FLOOR_NONE,
  floorNodeId,
  OFFER_VIEWS,
  LS_VIEW,
  LS_COLLAPSED,
  LS_ASIDE_WIDTH,
  LS_SELECTED,
  LS_TABS,
  LS_ACTIVE_TAB,
  ASIDE_DEFAULT,
  ASIDE_MIN,
  ASIDE_MAX,
  DT_ATTR_LABELS,
  LS_TREE_OPEN,
  LS_OV_COLLAPSED,
  INFO_FIELDS,
  ENTITY_GROUPS,
  SENSOR_DOMAINS,
  RELATED_GROUPS,
  haLinkTitle,
  DOMAIN_ICONS,
  COLLATOR,
  NAME_MAX,
  BRAND_ICON,
  ICON_DIALOGS,
  withTimeout,
} from "./constants.js";

export const UpdateMixin = (Base) => class extends Base {
  // ------------------------------------------------------------ Marketplace (Klick auf Logo/Name)

  // Die Update-Entität, die HACS bzw. der Marketplace für den Device Manager
  // anlegt (update.*, Titel „Device Manager“), liefert die Repository-ID für
  // den Link zur Marketplace-Seite.

  /**
   * Update-Entität des Device Managers suchen (Ergebnis gemerkt). Nicht
   * gefunden: höchstens einmal pro Minute erneut alle Zustände durchsuchen
   * (läuft bei jeder Zustandsänderung in HA); force = sofort suchen.
   */
  _updateEntityId(force = false) {
    const states = this._hass ? this._hass.states : {};
    if (this._updateEid && states[this._updateEid]) return this._updateEid;
    if (!force && this._updateSearchedAt && Date.now() - this._updateSearchedAt < 60000) return null;
    this._updateSearchedAt = Date.now();
    const isOurs = (s) => {
      const title = String(s.attributes.title || "").toLowerCase();
      const name = String(s.attributes.friendly_name || "").toLowerCase();
      return title === "device manager" || name.includes("device manager");
    };
    const found = Object.values(states).find((s) => s.entity_id.startsWith("update.") && isOurs(s));
    this._updateEid = found ? found.entity_id : null;
    return this._updateEid;
  }

  // ------------------------------------------------------------ Update-Knopf (Kopfzeile)
  //
  // Macht nacheinander, was man sonst im Marketplace von Hand tut:
  //   1. „Informationen aktualisieren“  (HACS: <plattform>/repository/refresh)
  //   2. Update installieren            (HACS: <plattform>/repository/download,
  //                                      Rückfall: Dienst update.install)
  //   3. Home Assistant neu starten     (Dienst homeassistant.restart)
  // <plattform> und Repository-ID stammen aus dem Registry-Eintrag der
  // Update-Entität (platform = "hacs", unique_id = Repository-ID).
  // Achtung: Die HACS-Befehle sind intern und nicht offiziell dokumentiert.

  /** Punkt am Update-Knopf, wenn eine neue Version bereitsteht. */
  _refreshUpdateBadge() {
    const btn = this.shadowRoot && this.shadowRoot.getElementById("update-btn");
    if (!btn) return;
    const eid = this._updateEntityId();
    const on = !!(eid && this._hass.states[eid].state === "on");
    btn.classList.toggle("has-update", on);
    const text = on ? "Update verfügbar – installieren" : "Update suchen und installieren";
    btn.title = text;
    btn.setAttribute("aria-label", text);
  }

  _openUpdate() {
    const eid = this._updateEntityId(true);
    if (!eid) {
      this._toast(
        "Keine Update-Quelle gefunden – Updates gibt es, wenn die Integration über den Marketplace (HACS) installiert ist."
      );
      return;
    }
    // Kein eigener Start-Knopf: der Dialog öffnet und legt gleich los
    this._openDialog({ type: "update", step: "confirm", eid });
    this._runUpdate();
  }

  /**
   * Beim Suchen lässt sich noch abbrechen (dann wird nichts installiert);
   * ab dem Installieren lässt sich der Dialog nicht mehr schließen.
   */
  _dialogLocked() {
    const d = this._dialog;
    return !!d && d.type === "update" && ["installing", "restarting"].includes(d.step);
  }

  /** Die drei Schritte nacheinander; der Dialog zeigt jeweils den Stand. */
  async _runUpdate() {
    const d = this._dialog;
    if (!d || d.type !== "update" || d.running) return;
    d.running = true;
    const show = (step, extra = {}) => {
      Object.assign(d, { step }, extra);
      if (this._dialog === d) this._renderDialog();
    };
    const attrs = () => ((this._hass.states[d.eid] || {}).attributes || {});
    show("refreshing");
    let prefix;
    let repo;
    try {
      const entry = await this._hass.callWS({ type: "config/entity_registry/get", entity_id: d.eid });
      prefix = entry.platform || "hacs";
      repo = entry.unique_id;
    } catch (err) {
      show("error", { error: this._errMsg(err) });
      return;
    }

    // 1. Informationen aktualisieren, dann auf die neue Version warten
    try {
      await this._hass.callWS({ type: `${prefix}/repository/refresh`, repository: repo });
    } catch (err) {
      console.warn(`Device Manager: ${prefix}/repository/refresh fehlgeschlagen, versuche update_entity`, err);
      try {
        await this._hass.callService("homeassistant", "update_entity", { entity_id: d.eid });
      } catch (_e) {
        /* dann zählt, was die Entität ohnehin meldet */
      }
    }
    const found = await this._waitForUpdate(d.eid, 20000);
    if (this._dialog !== d) return; // abgebrochen – nichts installieren
    if (!found) {
      show("uptodate", { installed: attrs().installed_version });
      return;
    }

    // 2. Installieren (wie „Herunterladen“ im Marketplace, neueste Version)
    show("installing", { installed: attrs().installed_version, latest: attrs().latest_version });
    try {
      try {
        await this._hass.callWS({ type: `${prefix}/repository/download`, repository: repo });
      } catch (err) {
        console.warn(`Device Manager: ${prefix}/repository/download fehlgeschlagen, versuche update.install`, err);
        await this._hass.callService("update", "install", { entity_id: d.eid });
      }
    } catch (err) {
      show("error", { error: this._errMsg(err) });
      return;
    }

    // 3. Neustart; nach dem Wiederverbinden die Seite neu laden, damit gleich
    // die neue Version des Panels aktiv ist
    show("restarting");
    this._reloadWhenBack();
    try {
      await this._hass.callService("homeassistant", "restart", {});
    } catch (_e) {
      /* beim Neustart bricht die Verbindung ab – normal */
    }
  }

  /**
   * Nach dem Neustart die Seite neu laden – aber erst, wenn HA ganz gestartet
   * ist (Zustand RUNNING) und dieses Panel wieder angemeldet ist. Lädt man
   * schon beim ersten Wiederverbinden, steht HA noch mitten im Start und
   * zeigt für das Panel „404“. Spätestens nach 3 Minuten wird trotzdem geladen.
   */
  _reloadWhenBack() {
    let conn;
    try {
      conn = this._hass.connection;
    } catch (_e) {
      return; // dann lädt man die Seite selbst neu
    }
    const panelPath = window.location.pathname.split("/")[1] || "";
    const deadline = Date.now() + 180000;
    let waiting = false;
    const check = async () => {
      if (Date.now() > deadline) {
        window.location.reload();
        return;
      }
      try {
        const cfg = await conn.sendMessagePromise({ type: "get_config" });
        const panels = await conn.sendMessagePromise({ type: "get_panels" });
        const ours = Object.values(panels || {}).some((p) => p.url_path === panelPath);
        if (cfg && cfg.state === "RUNNING" && ours) {
          window.location.reload();
          return;
        }
      } catch (_e) {
        /* Verbindung noch nicht bereit – gleich nochmal */
      }
      setTimeout(check, 2000);
    };
    conn.addEventListener("ready", () => {
      if (waiting) return;
      waiting = true;
      setTimeout(check, 1000);
    });
  }

  /** Warten, bis die Update-Entität „Update verfügbar“ meldet (true) oder die Zeit um ist. */
  _waitForUpdate(eid, ms) {
    const start = Date.now();
    return new Promise((resolve) => {
      const tick = () => {
        const st = this._hass.states[eid];
        if (st && st.state === "on") resolve(true);
        else if (Date.now() - start > ms) resolve(false);
        else setTimeout(tick, 500);
      };
      tick();
    });
  }

  _updateDialogParts(d, cancel) {
    const e = (v) => this._escape(v);
    const a = (this._hass.states[d.eid] || {}).attributes || {};
    const close = `<button class="secondary" data-action="dlg-cancel">Schließen</button>`;
    const steps = (current) => {
      const list = ["Informationen aktualisieren", "Update installieren", "Home Assistant neu starten"];
      return `<ol class="update-steps">${list
        .map((text, i) => {
          const cls = i < current ? "done" : i === current ? "now" : "";
          const icon = i < current ? "mdi:check" : i === current ? "mdi:progress-clock" : "mdi:circle-small";
          return `<li class="${cls}"><ha-icon icon="${icon}"></ha-icon>${text}</li>`;
        })
        .join("")}</ol>`;
    };
    switch (d.step) {
      case "confirm":
      case "refreshing":
        return {
          title: "Update",
          body: `<p>Installiert: <b>${e(a.installed_version || "?")}</b></p>
                 ${steps(0)}
                 <p class="hint small">Suche nach einer neuen Version … Gibt es keine, endet es hier.</p>`,
          actions: cancel,
        };
      case "uptodate":
        return {
          title: "Kein Update",
          body: `<p>Die installierte Version <b>${e(d.installed || a.installed_version || "?")}</b> ist aktuell.</p>`,
          actions: close,
        };
      case "installing":
        return {
          title: "Update",
          body: `${steps(1)}<p class="hint small">Installiere ${e(d.latest || "?")} (bisher ${e(d.installed || "?")}) …</p>`,
          actions: "",
        };
      case "restarting":
        return {
          title: "Update",
          body: `${steps(2)}<p class="hint small">Home Assistant startet neu. Die Seite lädt danach von selbst neu –
                   falls nicht: Strg + F5.</p>`,
          actions: "",
        };
      default:
        return {
          title: "Update fehlgeschlagen",
          body: `<p>Home Assistant meldet:</p><p class="error">${e(d.error || "")}</p>`,
          actions: close,
        };
    }
  }

  /** Pfad der Startseite des Marketplace (HACS-Panel, ggf. unter anderem Namen). */
  _marketplacePath() {
    const panels = Object.values((this._hass && this._hass.panels) || {});
    const hacs = panels.find(
      (p) =>
        p.url_path === "hacs" ||
        (p.config && p.config._panel_custom && p.config._panel_custom.name === "hacs-frontend")
    );
    return `/${hacs ? hacs.url_path : "hacs"}`;
  }

  /**
   * Klick auf Logo/Name: Seite des Device Managers im Marketplace (HACS)
   * öffnen, also /<hacs-panel>/repository/<Repository-ID>. Die ID ist die
   * interne Kennung der Update-Entität. Ohne sie: Startseite des Marketplace.
   * Navigation innerhalb von HA wie dessen eigene navigate()-Funktion.
   */
  async _openMarketplacePage() {
    const base = this._marketplacePath();
    let path = base;
    const eid = this._updateEntityId(true);
    if (eid) {
      try {
        const entry = await this._hass.callWS({ type: "config/entity_registry/get", entity_id: eid });
        if (entry && entry.unique_id) path = `${base}/repository/${entry.unique_id}`;
      } catch (_e) {
        /* dann eben die Startseite des Marketplace */
      }
    }
    this._navigate(path);
  }
};
