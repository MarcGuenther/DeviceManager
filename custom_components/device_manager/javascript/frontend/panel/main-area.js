/**
 * Rechter Bereich: ⇄-Übersicht, Einstellungen, Import-Assistent, Klicks dort.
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
  DT_MIGRATION_OFFERED,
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

export const MainAreaMixin = (Base) => class extends Base {
  // ------------------------------------------------------------ Rechter Bereich: Übersicht und Einstellungen
  // Statt einer Geräteseite kann der rechte Bereich zeigen (this._mainMode):
  //   "overview"  ⇄-Knopf: eigene Sollwerte des Device Managers (Geräte-
  //               Eigenschaften, umgehängte Entitäten, Zusammenführungen) mit
  //               Original / Aktuell und dem Schalter „Überschreiben“
  //   "settings"  Zahnrad: Einstellungsbaum links – „Einstellungen“ (globale
  //               Optionen) und „Import › Device Tools“ (Assistent für den
  //               Umstieg; nur solange Device Tools installiert ist)

  _showMain(mode) {
    this._mainMode = mode;
    this._selected = null;
    // Übersicht und Einstellungen bekommen wie Geräte einen eigenen Tab
    if (mode && !this._tabs.includes(`@${mode}`)) {
      this._tabs.push(`@${mode}`);
      this._lsSet(LS_TABS, this._tabs);
    }
    this._renderTree();
    this._renderMain();
  }

  /** Gerät aus Übersicht/Assistent heraus öffnen (nur wenn es das Gerät gibt). */
  _openDeviceFromMain(id) {
    if (!this._device(id)) return;
    this._mainMode = null;
    this._selected = id;
    this._anchor = id;
    this._multi.clear();
    this._renderTree();
    this._renderMain();
  }

  // ---------------------------------------------- ⇄ Übersicht der eigenen Daten

  _openOverview() {
    this._showMain("overview");
    this._loadOverview();
  }

  async _loadOverview() {
    try {
      this._ovData = await this._hass.callWS({ type: "device_manager/overrides/overview" });
      this._ovError = null;
    } catch (err) {
      this._ovError = this._errMsg(err);
    }
    if (this._mainMode === "overview") this._renderMain();
  }

  async _setOverridesActive(active) {
    const res = await this._call({ type: "device_manager/overrides/set_active", active });
    if (res) this._toast(active ? "Überschreiben ist aktiv." : "Überschreiben ist aus, Originale zurückgeschrieben.");
    if (this._mainMode === "overview") await this._loadOverview();
    if (this._mainMode === "settings") await this._loadWizard();
    return !!res;
  }

  _confirmActivate() {
    return confirm(
      "Überschreiben einschalten?\n\nDer Device Manager setzt dann die gespeicherten Werte in HA " +
        "(Geräte-Eigenschaften, Entitäten umhängen) und merkt sich die Originalwerte. " +
        "Werte, die schon dem aktuellen Stand entsprechen, werden vorher aus den eigenen Daten entfernt."
    );
  }

  /**
   * Hilfen zum Darstellen von Werten. names: { device_id: { name, exists } }.
   * originalTitle: Tooltip, wenn ein Original (noch) nicht bekannt ist.
   */
  _fmt(names, originalTitle) {
    const e = (s) => this._escape(s);
    const devName = (id) => {
      if (!id) return "—";
      const info = names[id];
      if (!info || !info.exists) return `<span class="dt-missing" title="${e(id)}">Gerät fehlt (${e(id.slice(0, 8))}…)</span>`;
      return `<button class="dt-link" data-dt="device" data-id="${e(id)}">${e(info.name)}</button>`;
    };
    const CATEGORY = { null: "Standard", config: "Konfiguration", diagnostic: "Diagnose" };
    const ENTRY_TYPE = { null: "Gerät", service: "Dienst" };
    const value = (attr, v) => {
      if (attr === "device_id" || attr === "via_device_id") return devName(v);
      if (attr === "entity_category") return e(CATEGORY[v ?? null] || v);
      if (attr === "entry_type") return e(ENTRY_TYPE[v ?? null] || v);
      return v === null || v === undefined || v === "" ? "—" : e(v);
    };
    const unknown = `<span class="dt-sub" title="${e(originalTitle)}">unbekannt</span>`;
    const original = (attr, c) => (c.original_known === false ? unknown : value(attr, c.original));
    const status = (c) =>
      c.applied
        ? `<ha-icon class="dt-ok" icon="mdi:check" title="In HA aktiv"></ha-icon>`
        : `<ha-icon class="dt-warn" icon="mdi:alert-outline" title="In HA steht ein anderer Wert"></ha-icon>`;
    // Drei Spalten (Name | Original | Aktuell) haben feste Breiten, damit
    // Eigenschaften und Entitäten untereinander bündig stehen
    const cols3 = `<colgroup><col class="c-name" /><col class="c-val" /><col class="c-val" /><col class="c-st" /></colgroup>`;
    // Vom Device Manager gesetzter Wert; weicht HA ab, steht der Wert aus HA klein darunter
    const desiredCell = (attr, c, fmt = value) =>
      `<b>${fmt(attr, c.desired)}</b>${c.applied ? "" : `<div class="dt-sub">in HA: ${fmt(attr, c.current)}</div>`}`;
    // desiredTitle: Spalte mit dem Zielwert (z. B. „Device Tools“ im Import, mit Spalte „Aktuell in HA“);
    // null = Übersicht: Original | Device Manager
    const changesTable = (changes, desiredTitle = null) =>
      !changes.length
        ? ""
        : desiredTitle
          ? `<table class="dt-table">
              <thead><tr><th>Eigenschaft</th><th>Original</th><th>${e(desiredTitle)}</th><th>Aktuell in HA</th><th></th></tr></thead>
              <tbody>${changes
                .map(
                  (c) => `<tr>
                    <td>${e(DT_ATTR_LABELS[c.attr] || c.attr)}</td>
                    <td>${original(c.attr, c)}</td>
                    <td><b>${value(c.attr, c.desired)}</b></td>
                    <td>${value(c.attr, c.current)}</td>
                    <td>${status(c)}</td>
                  </tr>`
                )
                .join("")}</tbody>
            </table>`
          : `<table class="dt-table dt-cols3">
              ${cols3}
              <thead><tr><th>Eigenschaft</th><th>Original</th><th>Device Manager</th><th></th></tr></thead>
              <tbody>${changes
                .map(
                  (c) => `<tr>
                    <td>${e(DT_ATTR_LABELS[c.attr] || c.attr)}</td>
                    <td>${original(c.attr, c)}</td>
                    <td>${desiredCell(c.attr, c)}</td>
                    <td>${status(c)}</td>
                  </tr>`
                )
                .join("")}</tbody>
            </table>`;
    const entLabel = (r) =>
      r.exists === false
        ? `<span class="dt-missing">${e(r.entity_id || r.registry_id)}</span> <span class="dt-sub">(fehlt)</span>`
        : `${e(r.name || r.entity_id)} <span class="dt-sub">${e(r.entity_id)}</span>`;
    // Kategorie so benannt wie die Gruppe auf der Geräteseite (ohne Kategorie: nach Domäne)
    const groupName = (entityId) => (_attr, category) => {
      const kind = category || (entityId ? this._naturalGroup({ id: entityId }) : null);
      const group = ENTITY_GROUPS.find(([k]) => k === kind);
      return e(group ? group[1] : "keine Kategorie");
    };
    // Eine Eigenschaft einer Entität: „Original → vom Device Manager gesetzt“, nicht überschrieben = „—“
    const entityCell = (c, fmt, note = "") =>
      !c
        ? "—"
        : `${c.original_known === false ? unknown : fmt(c.attr, c.original)}<span class="dt-arrow">→</span>${desiredCell(c.attr, c, fmt)}${note}`;
    // rows: { entity_id, name, exists, device: Änderung | null, merged, category: Änderung | null }
    const entityTable = (rows) =>
      !rows.length
        ? ""
        : `<table class="dt-table dt-cols3">
            ${cols3}
            <thead><tr><th>Entität</th><th>Gerät</th><th>Kategorie</th><th></th></tr></thead>
            <tbody>${rows
              .map((r) => {
                const changes = [r.device, r.category].filter(Boolean);
                const merged = r.merged
                  ? ` <ha-icon class="dt-flag" icon="mdi:swap-horizontal" title="Durch Zusammenfassen der Geräte"></ha-icon>`
                  : "";
                return `<tr>
                  <td>${entLabel(r)}</td>
                  <td>${entityCell(r.device, (_attr, v) => devName(v), merged)}</td>
                  <td>${entityCell(r.category, groupName(r.entity_id))}</td>
                  <td>${status({ applied: changes.every((c) => c.applied) })}</td>
                </tr>`;
              })
              .join("")}</tbody>
          </table>`;
    return { e, devName, value, original, status, changesTable, entityTable, entLabel };
  }

  /** Kasten „Überschreiben durch den Device Manager: aus/aktiv“ mit Schalter. */
  _engineBoxHtml(st, blockReason) {
    const e = (s) => this._escape(s);
    return `
      <div class="dt-engine${st.active ? " on" : ""}">
        <ha-icon icon="${st.active ? "mdi:shield-check" : "mdi:shield-off-outline"}"></ha-icon>
        <div class="dt-engine-text">
          <b>Überschreiben durch den Device Manager: ${st.active ? "aktiv" : "aus"}</b>
          <span class="dt-sub">
            Gespeichert: ${st.devices} Geräte (davon ${st.merges} mit Zusammenführung), ${st.entities} Entitäten
            · ${st.originals} Originalwerte gemerkt
          </span>
          ${!st.active && blockReason ? `<span class="dt-sub">${e(blockReason)}</span>` : ""}
          ${
            st.given_up && st.given_up.length
              ? `<span class="dt-warn-text">Aufgegeben wegen ständigem Zurücksetzen: ${e(st.given_up.join(", "))}</span>`
              : ""
          }
        </div>
        ${
          !DT_MIGRATION_OFFERED
            ? ""
            : st.active
              ? `<button class="dt-btn dt-btn-plain" data-dt="deactivate">Ausschalten</button>`
              : `<button class="dt-btn" data-dt="activate" ${blockReason ? "disabled" : ""}>Einschalten</button>`
        }
      </div>`;
  }

  _renderOverview() {
    const e = (s) => this._escape(s);
    const head = `
      <div class="dt-head">
        <ha-icon icon="mdi:swap-horizontal-bold"></ha-icon>
        <h2>Überschriebene Geräte und Entitäten</h2>
        <span class="header-spacer"></span>
        <button class="head-btn" data-dt="reload" title="Neu laden" aria-label="Neu laden"><ha-icon icon="mdi:refresh"></ha-icon></button>
        <button class="head-btn" data-dt="close" title="Schließen" aria-label="Schließen"><ha-icon icon="mdi:close"></ha-icon></button>
      </div>
      <p class="hint">Was der Device Manager in Home Assistant überschreibt – je Wert Original
        und vom Device Manager gesetzter Wert. Weicht HA davon ab, steht der Wert aus HA darunter.</p>`;
    if (this._ovError) {
      this._main.innerHTML = `<div class="dt">${head}<p class="error">Fehler beim Laden: ${e(this._ovError)}</p></div>`;
      return;
    }
    const ov = this._ovData;
    if (!ov) {
      this._main.innerHTML = `<div class="dt">${head}<p class="hint">Lade …</p></div>`;
      return;
    }
    const st = ov.status;
    // leer = keine Sollwerte und keine eigenen Geräte
    const empty = !st.devices && !st.entities && !ov.devices.length;
    const blockReason = empty
      ? "Es sind noch keine Daten gespeichert."
      : ov.device_tools_entries
        ? "Einschalten geht erst, wenn Device Tools keine Einträge mehr hat (Assistent unter Einstellungen › Import)."
        : ov.restart_pending
          ? "Erst Home Assistant neu starten."
          : "";
    const engine = this._engineBoxHtml(st, blockReason);
    if (empty) {
      this._main.innerHTML = `<div class="dt">${head}${engine}
        <p class="hint">Noch nichts gespeichert. Daten aus Device Tools übernimmst du unter
          Einstellungen › Import › Device Tools.</p></div>`;
      return;
    }

    const f = this._fmt(ov.names, st.active ? "Noch nicht überschrieben" : "Wird beim Einschalten gemerkt");
    const deviceCard = (d) => {
      // Eigene Geräte erkennt man an ihrer Gruppe – kein eigenes Abzeichen
      const badges = [
        d.custom ? `<span class="dt-badge dt-badge-warn" title="Gerät gehört noch Device Tools – im Assistenten ein eigenes Gerät dafür anlegen">Gehört Device Tools</span>` : "",
      ].join("");
      const target = d.exists ? f.devName(d.device_id) : `<span class="dt-missing">${e(d.name || "Gerät fehlt")}</span>`;
      let body =
        f.changesTable(d.changes) +
        (d.sources.length ? `<p class="dt-line">Zusammengeführt aus: ${d.sources.map((s) => f.devName(s)).join(", ")}</p>` : "") +
        (d.entities.length ? `<p class="dt-line">Überschriebene Entitäten (${d.entities.length}):</p>` : "") +
        f.entityTable(d.entities);
      return `
        <div class="dt-card">
          <div class="dt-card-head"><span class="dt-target">${target}</span>${badges}</div>
          ${body || `<p class="dt-line dt-sub">${d.own ? "Noch keine Entitäten zugeordnet." : "Keine Werte gespeichert."}</p>`}
        </div>`;
    };
    // Überschriebene Entitäten ohne Gerät: eine gemeinsame Karte
    const entityCard = (rows) => `
      <div class="dt-card">
        <div class="dt-card-head"><span class="dt-target">Ohne Gerät</span></div>
        ${f.entityTable(rows)}
      </div>`;

    // Leeres (zusammengefasstes) Gerät: im Baum ausgeblendet → Name ohne Link
    const emptyCard = (x) => {
      const info = ov.names[x.device_id] || {};
      const name = info.exists
        ? e(info.name)
        : `<span class="dt-missing">Gerät fehlt (${e(x.device_id.slice(0, 8))}…)</span>`;
      return `
        <div class="dt-card">
          <div class="dt-card-head">
            <span class="dt-target">${name}</span>
            <span class="dt-sub">zusammengefasst in ${f.devName(x.target_id)}</span>
            <span class="header-spacer"></span>
            <button class="dt-btn dt-btn-plain" data-dt="unmerge" data-id="${e(x.device_id)}"
              title="Entitäten kehren zu diesem Gerät zurück, es erscheint wieder im Baum">Trennen</button>
          </div>
        </div>`;
    };

    const entityChanges = (r) => [r.device, r.category].filter(Boolean);
    const rows = [
      ...ov.devices.flatMap((d) => [...d.changes, ...d.entities.flatMap(entityChanges)]),
      ...ov.entities.flatMap(entityChanges),
    ];
    const notApplied = st.active ? rows.filter((r) => !r.applied).length : 0;
    // Gruppen (auf-/zuklappbar): eigene Geräte, geänderte Geräte, Entitäten
    const group = (key, icon, title, items, card, count = items.length) => {
      if (!items.length) return "";
      const open = !this._ovCollapsed.has(key);
      // Eigener Abschnitt je Gruppe: Die Überschrift bleibt beim Scrollen oben
      // stehen, solange man in ihrer Gruppe ist (sticky innerhalb des Abschnitts)
      return `
        <section class="dt-sec${open ? "" : " collapsed"}">
          <h3 class="dt-group dt-group-toggle" data-dt="group-toggle" data-group="${key}" aria-expanded="${open}">
            <ha-icon class="dt-chev" icon="mdi:chevron-${open ? "down" : "right"}"></ha-icon>
            <ha-icon icon="${icon}"></ha-icon>${title} <span class="dt-sub">${count}</span>
          </h3>
          ${open ? items.map(card).join("") : ""}
        </section>`;
    };
    const own = ov.devices.filter((d) => d.own);
    const changed = ov.devices.filter((d) => !d.own);
    const scroll = this._main.querySelector(".dt-scroll");
    const scrollTop = scroll ? scroll.scrollTop : 0;
    // Kopf, Schalter und Hinweis bleiben stehen; nur die Liste darunter scrollt
    this._main.innerHTML = `
      <div class="dt dt-ov">
        <div class="dt-fixed">
          ${head}
          ${engine}
          ${notApplied ? `<p class="dt-warn-text">${notApplied} Werte weichen in HA vom Sollwert ab.</p>` : ""}
        </div>
        <div class="dt-scroll">
          ${group("own", "mdi:plus-box-outline", "Eigene Geräte", own, deviceCard)}
          ${group("changed", "mdi:devices", "Geänderte Geräte", changed, deviceCard)}
          ${group("entities", "mdi:shape-outline", "Entitäten ohne Gerät", ov.entities.length ? [ov.entities] : [], entityCard, ov.entities.length)}
          ${group("empty", "mdi:package-variant", "Leere Geräte", ov.empty || [], emptyCard)}
        </div>
      </div>`;
    const newScroll = this._main.querySelector(".dt-scroll");
    if (newScroll) newScroll.scrollTop = scrollTop;
  }

  // ---------------------------------------------- Einstellungen (Zahnrad)

  _openSettings() {
    if (!this._data) return;
    this._set = {
      page: (this._set && this._set.page) || "general",
      step: "edit",
      s: { ...this._settings() },
      changes: [],
    };
    this._showMain("settings");
    this._loadWizard();
  }

  _renderSettingsPage() {
    const e = (s) => this._escape(s);
    const set = this._set;
    const dtInstalled = !!(this._wiz && this._wiz.installed);
    if (set.page === "import-dt" && !dtInstalled) set.page = "general";
    const node = (page, icon, label, sub) => `
      <button class="set-node${sub ? " sub" : ""}${set.page === page ? " current" : ""}" data-set="page" data-page="${page}">
        <ha-icon icon="${icon}"></ha-icon><span>${e(label)}</span>
      </button>`;
    // Allgemein | Abbildung in Home Assistant auf oberster Ebene; darunter ggf.
    // die Gruppe Import. Weitere Gruppen: set-group-Kopf + node(..., true).
    const tree = `
      <nav class="set-tree">
        ${node("general", "mdi:tune-variant", "Allgemein", false)}
        ${node("mapping", "mdi:home-export-outline", "Abbildung in Home Assistant", false)}
        ${
          dtInstalled
            ? `<div class="set-group"><ha-icon icon="mdi:database-import-outline"></ha-icon><span>Import</span></div>
               ${node("import-dt", "mdi:swap-horizontal-bold", "Device Tools", true)}`
            : ""
        }
      </nav>`;
    let content;
    if (set.page === "import-dt") {
      content = this._wizardHtml();
    } else {
      const parts = this._settingsDialogParts(set);
      content = `
        <h3 class="set-title">${parts.title}</h3>
        ${parts.body}
        <p class="error" id="set-error"></p>
        ${parts.actions ? `<div class="actions">${parts.actions}</div>` : ""}`;
    }
    this._main.innerHTML = `
      <div class="dt set-wrap">
        <div class="dt-head">
          <ha-icon icon="mdi:cog"></ha-icon>
          <h2>Einstellungen</h2>
          <span class="header-spacer"></span>
          <button class="head-btn" data-set="close" title="Schließen" aria-label="Schließen"><ha-icon icon="mdi:close"></ha-icon></button>
        </div>
        <div class="set-layout">
          ${tree}
          <section class="set-content">${content}</section>
        </div>
      </div>`;
  }

  _setError(text) {
    const el = this._main.querySelector("#set-error");
    if (el) el.textContent = text;
  }

  /** Jede Änderung sofort speichern; ändert sich dadurch etwas in HA, erst bestätigen lassen. */
  async _saveSettings() {
    const set = this._set;
    try {
      const res = await this._hass.callWS({ type: "device_manager/settings/preview", settings: set.s });
      if (res.changes && res.changes.length) {
        set.step = "confirm";
        set.changes = res.changes;
        this._renderMain();
        return;
      }
      await this._applySettings();
    } catch (err) {
      this._setError(this._errMsg(err));
    }
  }

  async _applySettings() {
    const set = this._set;
    try {
      await this._hass.callWS({ type: "device_manager/settings/save", settings: set.s });
      this._toast("Einstellungen übernommen");
      await this._load();
      set.step = "edit";
      set.changes = [];
      set.s = { ...this._settings() };
      this._renderMain();
    } catch (err) {
      this._setError(this._errMsg(err));
    }
  }

  /** Eingaben im Einstellungsformular sofort in this._set.s mitschreiben. */
  _onMainInput(ev) {
    if (this._mainMode !== "settings" || !this._set || !["general", "mapping"].includes(this._set.page)) return;
    const s = this._set.s;
    const t = ev.target;
    const before = JSON.stringify(s);
    if (t.id === "dlg-set-counts") s.show_counts = t.checked;
    else if (t.name === "dm-subarea-mode" && t.checked) s.subarea_mode = t.value;
    else if (t.id === "dlg-set-person") s.person_labels = t.checked;
    else if (t.id === "dlg-set-category") s.category_labels = t.checked;
    // Sofort speichern (input + change feuern beide → nur bei Änderung)
    if (JSON.stringify(s) !== before) this._saveSettings();
  }

  // ---------------------------------------------- Assistent „Import › Device Tools“

  async _loadWizard() {
    if (!DT_MIGRATION_OFFERED) return; // ohne Stand bleibt der Menüpunkt „Import“ weg
    try {
      this._wiz = await this._hass.callWS({ type: "device_manager/import/device_tools/status" });
      this._wizError = null;
    } catch (err) {
      this._wizError = this._errMsg(err);
    }
    await this._loadBackupInfo();
    if (this._mainMode === "settings") this._renderMain();
  }

  /**
   * Datum des letzten Backups (Backup-Integration von HA, Befehl backup/info).
   * this._backup = { last: Date|null, error: Text|null }
   */
  async _loadBackupInfo() {
    try {
      const info = await this._hass.callWS({ type: "backup/info" });
      const dates = (info.backups || []).map((b) => new Date(b.date)).filter((d) => !isNaN(d));
      const last = dates.length ? new Date(Math.max(...dates)) : null;
      this._backup = { last, error: null };
    } catch (err) {
      this._backup = { last: null, error: this._errMsg(err) };
    }
  }

  /**
   * Manuelles Backup starten. Bevorzugt mit den Einstellungen der automatischen
   * Backups von HA (Speicherorte, Inhalte); geht das nicht (ältere HA-Version,
   * nichts eingerichtet), ein lokales Komplett-Backup. Danach alle 5 s
   * nachsehen, bis ein neueres Backup da ist (höchstens 10 Minuten).
   */
  async _startBackup() {
    if (this._backupRunning) return;
    const started = new Date();
    this._backupRunning = true;
    this._renderMain();
    try {
      try {
        await this._hass.callWS({ type: "backup/generate_with_automatic_settings" });
      } catch (_err) {
        await this._hass.callWS({
          type: "backup/generate",
          agent_ids: ["backup.local"],
          include_homeassistant: true,
          include_database: true,
          name: "Device Manager – vor dem Umstieg von Device Tools",
        });
      }
      this._toast("Backup wird erstellt …");
    } catch (err) {
      this._backupRunning = false;
      this._toast(`Backup konnte nicht gestartet werden: ${this._errMsg(err)}`);
      this._renderMain();
      return;
    }
    let tries = 0;
    clearInterval(this._backupTimer);
    this._backupTimer = setInterval(async () => {
      tries += 1;
      await this._loadBackupInfo();
      const done = this._backup.last && this._backup.last >= new Date(started.getTime() - 60000);
      if (done || tries > 120) {
        clearInterval(this._backupTimer);
        this._backupRunning = false;
        this._toast(done ? "Backup erstellt." : "Backup: kein Abschluss erkannt – bitte unter Backups nachsehen.");
      }
      if (this._mainMode === "settings") this._renderMain();
    }, 5000);
  }

  async _loadDtInventory() {
    try {
      this._dt = await this._hass.callWS({ type: "device_manager/device_tools/inventory" });
    } catch (err) {
      this._dt = null;
      this._toast(this._errMsg(err));
    }
    if (this._mainMode === "settings") this._renderMain();
  }

  /** Schritt des Assistenten ausführen und danach den Stand neu holen. */
  async _wizRun(msg, done) {
    if (this._wizBusy) return;
    this._wizBusy = true;
    this._renderMain();
    const res = await this._call(msg);
    this._wizBusy = false;
    if (res) {
      const text = done(res);
      if (text) this._toast(text);
    }
    await this._loadWizard();
    if (this._wizDetails) await this._loadDtInventory();
  }

  async _onWizardAction(action) {
    const w = this._wiz;
    switch (action) {
      case "refresh":
        await this._loadWizard();
        if (this._wizDetails) await this._loadDtInventory();
        break;
      case "details":
        this._wizDetails = !this._wizDetails;
        this._renderMain();
        if (this._wizDetails) await this._loadDtInventory();
        break;
      case "import":
        await this._wizRun({ type: "device_manager/device_tools/import" }, (res) => {
          this._dtImportResult = res;
          return `Übernommen: ${res.entries} Einträge (${res.devices} Geräte, ${res.entities} Entitäten)`;
        });
        break;
      case "create-devices":
        await this._wizRun({ type: "device_manager/import/device_tools/create_devices" }, (res) =>
          `${res.created.length} eigene Geräte angelegt`
        );
        break;
      case "remove":
        if (
          !confirm(
            `Alle ${w.entries} Einträge von Device Tools löschen?\n\nDevice Tools nimmt dabei seine Änderungen zurück: ` +
              "Entitäten wandern zu ihren ursprünglichen Geräten, die von Device Tools angelegten Geräte verschwinden. " +
              "Danach muss Home Assistant neu gestartet werden."
          )
        )
          return;
        await this._wizRun({ type: "device_manager/import/device_tools/remove_entries" }, (res) =>
          `${res.removed} Einträge von Device Tools gelöscht`
        );
        break;
      case "restart":
        if (!confirm("Home Assistant jetzt neu starten?\n\nDas Panel ist danach kurz nicht erreichbar.")) return;
        try {
          // Nach dem Neustart (Verbindung wieder da) den Stand automatisch neu holen
          const conn = this._hass.connection;
          const onReady = () => {
            conn.removeEventListener("ready", onReady);
            setTimeout(() => this._loadWizard(), 2000);
          };
          conn.addEventListener("ready", onReady);
          await this._hass.callService("homeassistant", "restart");
          this._toast("Home Assistant startet neu …");
        } catch (err) {
          this._toast(this._errMsg(err));
        }
        break;
      case "activate":
        if (!this._confirmActivate()) return;
        this._wizBusy = true;
        this._renderMain();
        await this._setOverridesActive(true);
        this._wizBusy = false;
        this._renderMain();
        break;
      case "overview":
        this._openOverview();
        break;
      case "backup":
        this._navigate("/config/backup");
        break;
      case "backup-now":
        this._startBackup();
        break;
      case "hacs":
        // Startseite des Marketplace (HACS); dort Device Tools entfernen
        this._navigate(this._marketplacePath());
        break;
      default:
        break;
    }
  }

  /** Inhalt des Assistenten: Schritte mit Stand aus dem Backend (nichts wird „gemerkt“). */
  _wizardHtml() {
    const e = (s) => this._escape(s);
    const w = this._wiz;
    const intro = `
      <h3 class="set-title">Import aus Device Tools</h3>
      <p class="hint">Der Assistent führt dich Schritt für Schritt vom Add-on „Device Tools“ zur eigenen
        Verwaltung im Device Manager. Erledigte Schritte erkennt er selbst.</p>`;
    if (this._wizError) return `${intro}<p class="error">Fehler: ${e(this._wizError)}</p>`;
    if (!w) return `${intro}<p class="hint">Lade …</p>`;
    const busy = this._wizBusy ? "disabled" : "";
    const btn = (action, label, icon, enabled = true, plain = false) =>
      `<button class="dt-btn${plain ? " dt-btn-plain" : ""}" data-wiz="${action}" ${enabled ? busy : "disabled"}>
         ${icon ? `<ha-icon icon="${icon}"></ha-icon>` : ""}${e(label)}</button>`;
    const KIND = { automation: "Automation", script: "Skript", scene: "Szene" };
    const refs = w.references.length
      ? `<p class="dt-line">Diese Automationen, Skripte und Szenen verwenden ein Gerät, das Device Tools angelegt
           hat. Die neu angelegten eigenen Geräte haben eine neue ID – bitte nach dem Umstieg dort das Gerät neu auswählen:</p>
         <ul class="wiz-refs">${w.references
           .map(
             (r) => `<li><span class="dt-badge">${e(KIND[r.kind] || r.kind)}</span>
               ${
                 r.path
                   ? `<button class="dt-link" data-wiz-path="${e(r.path)}" title="${e(haLinkTitle(KIND[r.kind] || "Eintrag"))}">${e(r.name)}</button>`
                   : e(r.name)
               }
               <span class="dt-sub">${e(r.entity_id)}</span></li>`
           )
           .join("")}</ul>`
      : `<p class="dt-line dt-sub">Keine Automationen, Skripte oder Szenen verwenden diese Geräte direkt.</p>`;

    const bk = this._backup || { last: null, error: null };
    const backupFresh = !!bk.last && Date.now() - bk.last.getTime() < 24 * 3600 * 1000;
    const backupText = bk.error
      ? `<span class="dt-sub">nicht abrufbar (${e(bk.error)})</span>`
      : bk.last
        ? `<b class="${backupFresh ? "dt-ok-text" : "dt-warn-text"}">${e(bk.last.toLocaleString())}</b>` +
          (backupFresh ? "" : ` <span class="dt-sub">– älter als 24 Stunden</span>`)
        : `<b class="dt-warn-text">keins vorhanden</b>`;

    const imported = w.imported;
    const ownDevicesDone = imported && !w.custom_pending.length;
    const removedDone = imported && w.entries === 0;
    const restartDone = removedDone && !w.restart_pending;
    const activeDone = w.active;
    const checkDone = activeDone && !(w.overrides.given_up || []).length;

    const steps = [
      {
        title: "Backup erstellen",
        // Erledigt = Backup jünger als 24 Stunden; der Inhalt bleibt immer sichtbar
        done: backupFresh,
        always: true,
        body: `<p class="dt-line">Bevor etwas geändert wird: ein Backup von Home Assistant erstellen.</p>
               <p class="dt-line">Letztes Backup: ${backupText}</p>
               <div class="wiz-row">
                 <button class="dt-btn" data-wiz="backup-now" ${this._backupRunning || this._wizBusy ? "disabled" : ""}>
                   <ha-icon icon="mdi:backup-restore"></ha-icon>${this._backupRunning ? "Backup läuft …" : "Jetzt Backup erstellen"}
                 </button>
                 ${btn("backup", "Zu den Backups", "mdi:open-in-new", true, true)}
               </div>`,
      },
      {
        title: "Daten von Device Tools übernehmen",
        done: imported,
        doneText: `${w.imported_entries} Einträge übernommen (${w.devices} Geräte, ${w.entities} Entitäten).`,
        body: `<p class="dt-line">Die Sollwerte aller ${w.entries} Einträge werden im Device Manager gespeichert.
                 In Home Assistant ändert sich dabei nichts.</p>
               ${btn("import", imported ? "Erneut übernehmen" : "Daten übernehmen", "mdi:database-import-outline", w.entries > 0 && !w.dt_removed_at)}
               ${
                 this._dtImportResult && this._dtImportResult.skipped.length
                   ? `<div class="dt-skipped"><b>Nicht übernommen:</b><ul>${this._dtImportResult.skipped
                       .map((s) => `<li>${e(s)}</li>`)
                       .join("")}</ul></div>`
                   : ""
               }`,
      },
      {
        title: "Eigene Geräte anlegen",
        done: ownDevicesDone,
        doneText: w.replaced.length
          ? `${w.replaced.length} eigene Geräte angelegt.`
          : "Keine von Device Tools angelegten Geräte – nichts zu tun.",
        body: `<p class="dt-line">Diese Geräte hat Device Tools selbst angelegt; sie verschwinden mit ihm. Der Device
                 Manager legt dafür eigene Geräte an (gleicher Name, Hersteller, Modell, Bereich, Labels,
                 Kategorie, Person):</p>
               <ul class="wiz-refs">${w.custom_pending.map((d) => `<li>${e(d.name)}</li>`).join("")}</ul>
               ${btn("create-devices", `Eigene Geräte anlegen (${w.custom_pending.length})`, "mdi:plus-box-multiple-outline", imported)}`,
        extra: refs,
      },
      {
        title: "Einträge von Device Tools löschen",
        done: removedDone,
        doneText: "Device Tools hat keine Einträge mehr.",
        body: `<p class="dt-line">Device Tools nimmt dabei seine Änderungen zurück (Entitäten wandern zu ihren
                 ursprünglichen Geräten, seine eigenen Geräte verschwinden).</p>
               ${btn("remove", `Einträge löschen (${w.entries})`, "mdi:delete-outline", ownDevicesDone)}`,
      },
      {
        title: "Home Assistant neu starten",
        done: restartDone,
        doneText: "Neu gestartet.",
        body: `<p class="dt-line">Erst nach dem Neustart setzen alle Integrationen ihre echten Werte. Daran erkennt
                 der Device Manager, was er wirklich überschreiben muss.</p>
               ${btn("restart", "Jetzt neu starten", "mdi:restart", removedDone)}`,
      },
      {
        title: "Überschreiben einschalten",
        done: activeDone,
        doneText: "Der Device Manager überschreibt jetzt selbst.",
        body: `<p class="dt-line">Der Device Manager entfernt Sollwerte, die nichts ändern, merkt sich die
                 Originale und setzt die übrigen Werte.</p>
               ${btn("activate", "Überschreiben einschalten", "mdi:shield-check", restartDone)}`,
      },
      {
        title: "Ergebnis prüfen",
        done: checkDone,
        doneText: "Alles aktiv.",
        body: `<p class="dt-line">In der Übersicht sollten alle Werte grün sein.</p>
               ${
                 (w.overrides.given_up || []).length
                   ? `<p class="dt-warn-text">Aufgegeben wegen ständigem Zurücksetzen: ${e(w.overrides.given_up.join(", "))}</p>`
                   : ""
               }
               ${btn("overview", "Übersicht öffnen", "mdi:swap-horizontal-bold", activeDone, true)}`,
      },
      {
        title: "Device Tools deinstallieren",
        done: false,
        body: `<p class="dt-line">Device Tools im Marketplace (HACS) entfernen und Home Assistant neu starten.
                 Danach verschwindet dieser Import aus den Einstellungen.</p>
               ${btn("hacs", "Marketplace öffnen", "mdi:open-in-new", checkDone, true)}`,
        extra: w.references.length ? refs : "",
      },
    ];
    const current = steps.findIndex((s, i) => i > 0 && !s.done);
    const finished = checkDone;
    const html = steps
      .map((s, i) => {
        // Backup (Schritt 1) ist nur ein Hinweis: offen angezeigt, blockiert aber nicht
        const state = s.done ? "done" : i === current || i === 0 ? "current" : "todo";
        const body = state === "current" || s.always ? s.body + (s.extra || "") : state === "done" ? (s.doneText ? `<p class="dt-line dt-sub">${e(s.doneText)}</p>` : "") + (i === 2 && w.references.length ? refs : "") : "";
        return `
          <li class="wiz-step ${state}">
            <span class="wiz-num">${s.done ? '<ha-icon icon="mdi:check"></ha-icon>' : i + 1}</span>
            <div class="wiz-body"><b>${e(s.title)}</b>${body}</div>
          </li>`;
      })
      .join("");
    const details = this._wizDetails
      ? this._dt
        ? this._dtDetailsHtml(this._dt)
        : `<p class="hint">Lade …</p>`
      : "";
    return `
      ${intro}
      ${finished ? `<div class="wiz-finished"><ha-icon icon="mdi:check-decagram"></ha-icon><span><b>Abgeschlossen.</b> Der Device Manager hat Device Tools abgelöst – es fehlt nur noch das Deinstallieren.</span></div>` : ""}
      <ol class="wiz">${html}</ol>
      <div class="wiz-tools">
        ${btn("refresh", "Stand prüfen", "mdi:refresh", true, true)}
        <button class="dt-btn dt-btn-plain" data-wiz="details">
          <ha-icon icon="${this._wizDetails ? "mdi:chevron-up" : "mdi:chevron-down"}"></ha-icon>
          ${this._wizDetails ? "Daten von Device Tools ausblenden" : "Daten von Device Tools anzeigen"}
        </button>
      </div>
      ${details}`;
  }

  /** Karten mit allen Einträgen von Device Tools (Details im Assistenten). */
  _dtDetailsHtml(dt) {
    const e = (s) => this._escape(s);
    if (!dt.entries.length) return `<p class="hint">Device Tools hat keine Einträge.</p>`;
    // Gerätenamen aus der Bestandsaufnahme; Entitäten-Infos für die Zeilen ergänzen
    const f = this._fmt(dt.devices, "Device Tools 1.x speichert Originalwerte nicht");
    const entRow = (r) => ({ ...r, ...(dt.entities[r.entity_id] || {}), entity_id: r.entity_id });
    const badges = (it) =>
      [
        it.imported ? `<span class="dt-badge dt-badge-ok" title="Übernommen am ${e(new Date(it.imported).toLocaleString())}">übernommen</span>` : "",
        it.custom_device
          ? `<span class="dt-badge dt-badge-warn" title="Gerät gehört Device Tools – beim Umstieg legt der Device Manager ein eigenes Gerät dafür an (neue Geräte-ID)">selbst angelegt</span>`
          : "",
        it.disabled ? `<span class="dt-badge">deaktiviert</span>` : "",
        !it.disabled && it.state !== "loaded" ? `<span class="dt-badge">${e(it.state)}</span>` : "",
      ].join("");
    const card = (it) => {
      let target;
      let body = "";
      if (it.type === "entity") {
        target = f.entLabel(entRow({ entity_id: it.target_id }));
        body = f.changesTable(it.changes, "Device Tools");
      } else {
        target = it.target_id ? f.devName(it.target_id) : `<span class="dt-missing">${e(it.target_name || "Gerät fehlt")}</span>`;
        body =
          f.changesTable(it.changes, "Device Tools") +
          (it.sources.length
            ? `<p class="dt-line">Zusammengeführt aus: ${it.sources
                .map((s) => `${f.devName(s.device_id)}${s.entity_ids ? ` <span class="dt-sub">(${s.entity_ids.length})</span>` : ""}`)
                .join(", ")}</p>`
            : "") +
          (it.entities.length ? `<p class="dt-line">Entitäten (${it.entities.length}):</p>` : "") +
          f.entityTable(it.entities.map(entRow), it.type === "merge");
        if (!body) body = `<p class="dt-line dt-sub">Keine Änderungen gespeichert.</p>`;
      }
      return `
        <div class="dt-card">
          <div class="dt-card-head">
            <span class="dt-target">${target}</span>
            ${badges(it)}
            <span class="dt-sub dt-title">${e(it.title)}</span>
          </div>
          ${body}
        </div>`;
    };
    return `
      ${
        dt.entries.some((it) => it.legacy)
          ? `<p class="hint">Device Tools 1.x: Originalwerte hält es nur im Arbeitsspeicher, sie sind hier unbekannt.
             Bei den Geräte-Eigenschaften sind alle sechs gespeichert – auch die, die nie geändert wurden.</p>`
          : ""
      }
      ${dt.entries.map(card).join("")}`;
  }

  // ---------------------------------------------- Klicks und Eingaben im rechten Bereich

  _onMainClick(ev) {
    if (this._ownFor && this._onOwnPageClick(ev)) return;
    if (!this._mainMode) return;
    // Gerät öffnen (Übersicht und Assistent)
    const devLink = ev.target.closest('[data-dt="device"]');
    if (devLink) {
      this._openDeviceFromMain(devLink.dataset.id);
      return;
    }
    if (this._mainMode === "overview") {
      const el = ev.target.closest("[data-dt]");
      if (!el) return;
      switch (el.dataset.dt) {
        case "reload":
          this._loadOverview();
          break;
        case "close":
          this._closeTab("@overview");
          break;
        case "group-toggle": {
          // Gruppe der Übersicht auf-/zuklappen (merkt sich der Browser)
          const key = el.dataset.group;
          if (this._ovCollapsed.has(key)) this._ovCollapsed.delete(key);
          else this._ovCollapsed.add(key);
          this._lsSet(LS_OV_COLLAPSED, [...this._ovCollapsed]);
          this._renderOverview();
          break;
        }
        case "unmerge":
          this._unmergeDevice(el.dataset.id);
          break;
        case "activate":
          if (this._confirmActivate()) this._setOverridesActive(true);
          break;
        case "deactivate":
          if (
            confirm(
              "Überschreiben ausschalten?\n\nAlle gemerkten Originalwerte werden in HA zurückgeschrieben " +
                "(Entitäten wandern zurück zu ihren ursprünglichen Geräten). Die Sollwerte bleiben gespeichert."
            )
          )
            this._setOverridesActive(false);
          break;
        default:
          break;
      }
      return;
    }
    // Einstellungen
    const setEl = ev.target.closest("[data-set]");
    if (setEl) {
      if (setEl.dataset.set === "close") this._closeTab("@settings");
      else if (setEl.dataset.set === "page") {
        this._set.page = setEl.dataset.page;
        this._renderMain();
        if (this._set.page === "import-dt") this._loadWizard();
      }
      return;
    }
    const pathEl = ev.target.closest("[data-wiz-path]");
    if (pathEl) {
      this._navigate(pathEl.dataset.wizPath);
      return;
    }
    const wizEl = ev.target.closest("[data-wiz]");
    if (wizEl) {
      if (!wizEl.disabled) this._onWizardAction(wizEl.dataset.wiz);
      return;
    }
    const a = ev.target.closest("[data-action]");
    if (!a || !this._set) return;
    switch (a.dataset.action) {
      case "dlg-color": {
        const group = a.closest(".swatches");
        const target = (group && group.dataset.target) || "color";
        if (this._set.s[target] === (a.dataset.color || null)) break;
        this._set.s[target] = a.dataset.color || null;
        this._saveSettings();
        break;
      }
      case "dlg-settings-apply":
        this._applySettings();
        break;
      case "dlg-settings-back":
        // Abbrechen: gespeicherte Einstellungen wieder anzeigen
        this._set.step = "edit";
        this._set.s = { ...this._settings() };
        this._renderMain();
        break;
      default:
        break;
    }
  }
};
