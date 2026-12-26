/**
 * Dialoge: Einstellungen, Speichern/Löschen, 'Geräte hinzufügen', Eingaben.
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
  OWN_FIELDS,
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

export const DialogActionsMixin = (Base) => class extends Base {
  // ------------------------------------------------------------ Einstellungen (Zahnrad)

  /**
   * Einstellungsformular (Seite „Einstellungen“ im rechten Bereich, siehe
   * _renderSettingsPage). Schritt „edit“: Optionen. Schritt „confirm“: Vorschau,
   * was sich in HA ändern würde (Unterbereiche umwandeln, Labels anlegen/
   * entfernen) – erst „Übernehmen“ ändert etwas.
   */
  _settingsDialogParts(d) {
    const e = (v) => this._escape(v);
    const s = d.s;
    if (d.step === "confirm") {
      return {
        title: "Einstellungen übernehmen?",
        body: `
          <p>Dadurch ändert sich in Home Assistant:</p>
          <ul class="changes">${d.changes.map((c) => `<li>${e(c)}</li>`).join("")}</ul>`,
        actions: `<button class="secondary" data-action="dlg-settings-back">Abbrechen</button>
                  <button data-action="dlg-settings-apply">Übernehmen</button>`,
      };
    }
    const actions = ""; // jede Änderung wird sofort gespeichert
    if (d.page === "general") {
      return {
        title: "Allgemein",
        body: `
          <p class="hint">Darstellung des Device Managers.</p>
          <div class="settings-group">
            <label class="offer-row" title="Die Zahlen hinter Überschriften („· 12“) – im Baum, auf der Geräteseite und überall sonst im Device Manager.">
              <input type="checkbox" id="dlg-set-counts" ${s.show_counts !== false ? "checked" : ""} />
              <span>Anzahlen anzeigen</span>
            </label>
          </div>`,
        actions,
      };
    }
    const mode = (value, label, hint) => `
      <label class="radio-row" title="${hint}">
        <input type="radio" name="dm-subarea-mode" value="${value}" ${s.subarea_mode === value ? "checked" : ""} />
        <span><b>${label}</b></span>
      </label>`;
    return {
      title: "Abbildung in Home Assistant",
      // Reihenfolge wie im Umschalter links: Kategorien, Bereiche, (Labels), Personen
      body: `
        <div class="settings-group">
          <h3>Kategorien</h3>
          <label class="offer-row">
            <input type="checkbox" id="dlg-set-category" ${s.category_labels ? "checked" : ""} />
            <span>Kategorien als Labels an den Geräten in Home Assistant</span>
          </label>
          ${
            s.category_labels
              ? `<p class="hint small">Welche Kategorien: Häkchen „Als Label in Home Assistant“ im
                   Kategorie-Dialog. Ein Gerät trägt die Labels seiner ganzen Kategorie-Kette.</p>
                 <span class="field-title">Standard-Labelfarbe der Kategorien</span>
                 ${this._swatchesHtml(s.category_color, "category_color")}`
              : ""
          }
        </div>
        <div class="settings-group">
          <h3>Bereiche: Unterbereiche in Home Assistant</h3>
          ${mode("none", "Ohne Zuordnung", "Gerät steht im Bereich „Wohnzimmer“; den Unterbereich gibt es nur im Device Manager")}
          ${mode("prefixed", "Eigener Bereich mit Hauptbereich im Namen", "z. B. Bereich „Wohnzimmer · Arbeitsplatz“")}
          ${mode("own_name", "Eigener Bereich nur mit eigenem Namen", "z. B. Bereich „Arbeitsplatz“ (gleiche Namen bekommen einen Zähler)")}
          ${mode("label", "Als Label", "Gerät steht im Bereich „Wohnzimmer“ und trägt das Label „Arbeitsplatz“")}          ${
            s.subarea_mode === "label"
              ? `<span class="field-title">Standard-Labelfarbe der Unterbereiche</span>
                 ${this._swatchesHtml(s.subarea_color, "subarea_color")}`
              : ""
          }
        </div>
        <div class="settings-group">
          <h3>Personen</h3>
          <label class="offer-row">
            <input type="checkbox" id="dlg-set-person" ${s.person_labels ? "checked" : ""} />
            <span>Personen als Labels an den Geräten in Home Assistant</span>
          </label>
        </div>`,
      actions,
    };
  }

  /** Vorschau im Unterbereich-Dialog: So erscheint er in HA (je nach Einstellung). */
  _subAreaHaText(parentName, shortName) {
    const short = (shortName || "").trim() || "…";
    switch (this._settings().subarea_mode) {
      case "own_name":
        return `In Home Assistant: Bereich „${short}“ (bei gleichen Namen mit Zähler)`;
      case "label":
        return `In Home Assistant: Bereich „${parentName}“ mit Label „${short}“`;
      case "none":
        return `In Home Assistant: Bereich „${parentName}“ (den Unterbereich gibt es nur im Device Manager)`;
      default:
        return `In Home Assistant: Bereich „${this._subAreaFullName(parentName, shortName)}“`;
    }
  }

  // ------------------------------------------------------------ Dialoge speichern/löschen

  /**
   * Name und Icon des offenen Dialogs prüfen (gemeinsam für alle
   * Bearbeiten-Dialoge). Liefert { name, icon } – oder null, dann steht der
   * Fehler schon im Dialog.
   */
  _dialogNameIcon({ nameRequired = true } = {}) {
    const d = this._dialog;
    const name = (d.name || "").trim();
    const icon = (d.icon || "").trim();
    if (nameRequired && !name) {
      this._dialogError("Bitte einen Namen eingeben.");
      return null;
    }
    if (icon && !ICON_FORMAT.test(icon)) {
      this._dialogError("Das Icon bitte im Format mdi:name angeben.");
      return null;
    }
    return { name, icon };
  }

  /**
   * Speichern/Löschen eines Dialogs: `work` ausführen (ruft das Backend);
   * klappt es, Dialog schließen und neu laden, sonst den Fehler im Dialog
   * zeigen. Liefert das Ergebnis von `work` bzw. undefined bei Fehler.
   */
  async _runDialog(work) {
    try {
      const result = await work();
      this._closeDialog();
      await this._load();
      return result ?? null;
    } catch (err) {
      this._dialogError(this._errMsg(err));
      return undefined;
    }
  }

  async _saveSubArea() {
    const d = this._dialog;
    const checked = this._dialogNameIcon();
    if (!checked) return;
    const msg =
      d.mode === "create"
        ? { type: "device_manager/area/create_sub", parent_id: d.parentId, ...checked }
        : { type: "device_manager/area/update_sub", area_id: d.id, ...checked };
    if (this._settings().subarea_mode === "label") msg.color = d.color || "";
    await this._runDialog(async () => {
      await this._hass.callWS(msg);
      // Hauptbereich geändert → umhängen (null = eigenständiger Bereich)
      if (d.mode === "edit" && d.newParent !== undefined && d.newParent !== d.parentId) {
        await this._hass.callWS({ type: "device_manager/area/move", area_id: d.id, parent_id: d.newParent });
      }
      // Hauptbereich aufklappen, damit man den Unterbereich sieht
      this._localCollapsed.areas.delete(d.newParent ?? d.parentId);
      this._saveLocalCollapsed();
    });
  }

  async _saveArea() {
    const d = this._dialog;
    const checked = this._dialogNameIcon();
    if (!checked) return;
    const floor_id = d.floorId || null;
    const msg =
      d.mode === "create"
        ? { type: "device_manager/area/create", ...checked, floor_id }
        : { type: "device_manager/area/update", area_id: d.id, ...checked, floor_id };
    await this._runDialog(async () => {
      await this._hass.callWS(msg);
      // Hauptbereich gewählt → wird dessen Unterbereich (Name „Haupt · <Name>“)
      if (d.mode === "edit" && d.newParent) {
        await this._hass.callWS({ type: "device_manager/area/move", area_id: d.id, parent_id: d.newParent });
        this._localCollapsed.areas.delete(d.newParent);
        this._saveLocalCollapsed();
      }
    });
  }

  /** Runde Farbfelder (HA-Palette + „keine Farbe“; eine eigene #rrggbb-Farbe bleibt wählbar). */
  _swatchesHtml(current, target = "color") {
    // target: wohin die gewählte Farbe geschrieben wird (Dialog-Feld bzw. im
    // Einstellungsdialog der Schlüssel der Einstellung)
    const e = (v) => this._escape(v);
    const custom = current && !LABEL_COLORS.includes(current) ? [current] : [];
    const swatch = (c) => `
      <button class="swatch${(current || "") === c ? " selected" : ""}" data-action="dlg-color" data-color="${e(c)}"
              title="${c ? e(c) : "Keine Farbe"}" aria-label="${c ? e(c) : "Keine Farbe"}"
              style="${c ? `background: ${e(this._colorCss(c))}` : ""}">${c ? "" : '<ha-icon icon="mdi:cancel"></ha-icon>'}</button>`;
    return `<div class="swatches" data-target="${e(target)}">${["", ...LABEL_COLORS, ...custom].map(swatch).join("")}</div>`;
  }

  async _savePerson() {
    const d = this._dialog;
    // Name nur beim Anlegen (sonst gehört er HA und wird hier nicht geändert)
    const checked = this._dialogNameIcon({ nameRequired: d.mode === "create" });
    if (!checked) return;
    await this._runDialog(async () => {
      let personId = d.id;
      if (d.mode === "create") {
        // Offizieller Befehl von HA (derselbe wie unter Einstellungen → Personen)
        const person = await this._hass.callWS({ type: "person/create", name: checked.name, device_trackers: [] });
        personId = person.id;
      }
      await this._hass.callWS({
        type: "device_manager/person/update",
        person_id: personId,
        color: d.color || "",
        icon: checked.icon,
      });
    });
  }

  async _saveLabel() {
    const d = this._dialog;
    const checked = this._dialogNameIcon();
    if (!checked) return;
    const fields = { ...checked, color: d.color || "", description: (d.description || "").trim() };
    const msg =
      d.mode === "create"
        ? { type: "device_manager/label/create", ...fields }
        : { type: "device_manager/label/update", label_id: d.id, ...fields };
    const back = d.returnTo;
    const res = await this._runDialog(() => this._hass.callWS(msg));
    if (back && res && res.label_id) {
      // Zurück zu „Labels zuordnen …“, das neue Label schon abgehakt
      back.selected.add(res.label_id);
      this._openDialog(back);
    }
  }

  _deleteLabel() {
    return this._runDialog(() =>
      this._hass.callWS({ type: "device_manager/label/delete", label_id: this._dialog.id })
    );
  }

  _deleteArea() {
    const d = this._dialog;
    return this._runDialog(() =>
      this._hass.callWS({ type: "device_manager/area/delete", area_id: d.id, delete_subs: !!d.deleteSubs })
    );
  }

  _deleteSubArea() {
    return this._runDialog(() =>
      this._hass.callWS({ type: "device_manager/area/delete_sub", area_id: this._dialog.id })
    );
  }

  // ------------------------------------------------------------ Fenster „Geräte hinzufügen“

  /**
   * Angebotene Geräte für das Hinzufügen-Fenster, nach Kategorie gruppiert (in
   * Baum-Reihenfolge). Nur Kategorien, die für d.view Geräte anbieten; Geräte
   * ohne Kategorie nie. Jedes Gerät mit Status:
   *   done  hat diese Gruppe schon (ausgegraut, abgehakt)
   *   note  graue Zusatzinfo, z. B. „derzeit: Küche“ (wird beim Hinzufügen umgehängt)
   */
  _addCandidates(d) {
    if (!this._data) return [];
    const q = (d.query || "").trim().toLocaleLowerCase("de");
    const groups = this._data[d.view] || [];
    const nameOf = (id) => (groups.find((g) => g.id === id) || {}).name;
    const out = [];
    for (const { cat } of this._flatTree()) {
      if (!this._offers(cat.id, d.view)) continue;
      const devices = this._data.devices
        .filter((dev) => dev.category_id === cat.id)
        .filter((dev) => !q || dev.name.toLocaleLowerCase("de").includes(q))
        .sort((a, b) => COLLATOR.compare(a.name, b.name))
        .map((dev) => {
          if (d.view === "labels") {
            return { dev, done: (dev.labels || []).includes(d.groupId), note: "" };
          }
          const value = d.view === "areas" ? dev.area_id : dev.person_id;
          const current = value ? nameOf(value) : null;
          return {
            dev,
            done: value === d.groupId,
            note: current && value !== d.groupId ? `derzeit: ${current}` : "",
          };
        });
      if (devices.length) out.push({ cat, path: this._catPath(cat.id), devices });
    }
    return out;
  }

  /** „Eltern › Kind“ für Zwischenüberschriften. */
  _catPath(id) {
    const names = [];
    let cat = this._cat(id);
    const seen = new Set();
    while (cat && !seen.has(cat.id)) {
      names.unshift(cat.name);
      seen.add(cat.id);
      cat = cat.parent_id ? this._cat(cat.parent_id) : null;
    }
    return names.join(" › ");
  }

  _addListHtml(d) {
    const e = (v) => this._escape(v);
    const groups = this._addCandidates(d);
    if (!groups.length) {
      return `<p class="hint">${d.query ? "Keine passenden Geräte gefunden." : "Die freigegebenen Kategorien enthalten keine Geräte."}</p>`;
    }
    return groups
      .map(({ cat, path, devices }) => {
        const open = devices.filter((x) => !x.done);
        const picked = open.filter((x) => d.selected.has(x.dev.id)).length;
        const all = open.length > 0 && picked === open.length;
        return `
          <div class="add-group">
            <label class="check group-head">
              <input type="checkbox" data-group="${e(cat.id)}" ${all ? "checked" : ""}
                     ${open.length ? "" : "disabled"} data-partial="${picked > 0 && !all ? 1 : 0}" />
              <span>${e(path)}</span>
            </label>
            ${devices
              .map(
                ({ dev, done, note }) => `
              <label class="check dev-row${done ? " done" : ""}">
                <input type="checkbox" data-dev="${e(dev.id)}"
                       ${done || d.selected.has(dev.id) ? "checked" : ""} ${done ? "disabled" : ""} />
                <span class="dev-name">${e(dev.name)}</span>
                ${done ? `<span class="note">bereits zugeordnet</span>` : note ? `<span class="note">${e(note)}</span>` : ""}
              </label>`
              )
              .join("")}
          </div>`;
      })
      .join("");
  }

  _addBtnText(d) {
    return d.selected.size ? `Hinzufügen (${d.selected.size})` : "Hinzufügen";
  }

  /** Nach Änderungen: Liste neu zeichnen (Suchfeld behält den Fokus), Knopf anpassen. */
  _updateAddDialog(redrawList = false) {
    const d = this._dialog;
    const list = this._dialogHost.querySelector("#add-list");
    if (!d || !list) return;
    if (redrawList) list.innerHTML = this._addListHtml(d);
    // „Teilweise ausgewählt“ geht nur per Property, nicht per HTML-Attribut
    list.querySelectorAll("[data-group]").forEach((cb) => (cb.indeterminate = cb.dataset.partial === "1"));
    const btn = this._dialogHost.querySelector("#dlg-add-btn");
    if (btn) {
      btn.disabled = d.selected.size === 0;
      btn.textContent = this._addBtnText(d);
    }
  }

  /** „Neues Gerät anlegen …“: Gerät in HA anlegen, der Gruppe zuordnen und öffnen. */
  async _createDevice() {
    const d = this._dialog;
    if (!d || d.type !== "new-device" || d.saving) return;
    const checked = this._dialogNameIcon();
    if (!checked) return;
    const field = { categories: "category_id", areas: "area_id", persons: "person_id", labels: "label_id" }[d.view];
    const msg = {
      type: "device_manager/device/create",
      name: checked.name,
      manufacturer: (d.manufacturer || "").trim() || null,
      model: (d.model || "").trim() || null,
      entry_type: d.entryType || null,
    };
    if (field && d.groupId) msg[field] = d.groupId;
    d.saving = true; // kein doppeltes Anlegen bei schnellem Doppelklick
    const res = await this._runDialog(() => this._hass.callWS(msg));
    if (res === undefined) d.saving = false;
    else if (res && res.device_id) this._openDeviceFromMain(res.device_id);
  }

  /** „Hinzufügen“ im Fenster: Personen, Bereiche und Labels werden gespeichert. */
  _addSelectedDevices() {
    const d = this._dialog;
    const ids = [...d.selected];
    this._closeDialog();
    if (ids.length) this._assignToGroup(d.view, ids, d.groupId);
  }

  /**
   * „Geräte anbieten für …“ im Kategorie-Dialog: eine Checkbox je Ansicht.
   * Sie zeigt den wirksamen Wert. Bei Unterkategorien gilt: Stimmt er mit dem
   * der übergeordneten Kategorie überein, wird nichts Eigenes gespeichert
   * (null = erben) und hinter dem Namen steht „geerbt“. So folgt die
   * Unterkategorie späteren Änderungen am Elternteil automatisch.
   */
  _offerFieldsHtml(d) {
    const rows = OFFER_VIEWS.map((view) => {
      const own = d.offer[view] ?? null;
      const checked = own ?? this._offerInherited(d, view);
      const inheritedNote = d.parentId && own === null ? `<span class="note">geerbt</span>` : "";
      return `
        <label class="offer-row">
          <input type="checkbox" data-offer="${view}" ${checked ? "checked" : ""} />
          <span>${VIEWS[view].title}</span>
          ${inheritedNote}
        </label>`;
    }).join("");
    const info =
      "Ist ein Haken gesetzt, stehen die Geräte dieser Kategorie im Fenster " +
      "„Geräte hinzufügen“ des Bereichs, Labels bzw. der Person zur Auswahl. " +
      "Unterkategorien übernehmen die Einstellung, solange sie nicht abweichend gesetzt ist.";
    return `
      <div class="field-title-row">
        <span class="field-title">Geräte anbieten für …</span>
        <ha-icon class="info" icon="mdi:information-outline" title="${this._escape(info)}"></ha-icon>
      </div>
      ${rows}`;
  }

  /** Globale Einstellungen (vom Backend; Standardwerte, solange nichts geladen ist). */
  _settings() {
    return (
      (this._data && this._data.settings) || {
        subarea_mode: "prefixed",
        subarea_color: null,
        person_labels: true,
        category_labels: false,
        category_color: null,
        show_counts: true,
      }
    );
  }

  /** Häkchen „Als Label in HA“ einer Kategorie samt Erben (vom Backend: labeled). */
  _catLabeled(catId) {
    const cat = this._cat(catId);
    return cat ? cat.labeled !== false : true;
  }

  /**
   * Abschnitt „Als Label in HA“ im Kategorie-Dialog (nur wenn Kategorien als
   * Labels eingeschaltet sind): Häkchen mit Erben wie bei „Geräte anbieten für“,
   * dazu die Label-Farbe (keine Farbe = geerbt bzw. Standardfarbe).
   */
  _categoryLabelFieldsHtml(d) {
    const own = d.haLabel ?? null;
    const inherited = d.parentId ? this._catLabeled(d.parentId) : true;
    const checked = own ?? inherited;
    return `
      <div class="field-title-row">
        <span class="field-title">Home Assistant</span>
        <ha-icon class="info" icon="mdi:information-outline"
                 title="Ist der Haken gesetzt, tragen die Geräte dieser Kategorie (und ihrer Unterkategorien) in Home Assistant ein Label mit dem Kategorienamen. Ohne eigene Farbe gilt die der übergeordneten Kategorie bzw. die Standardfarbe aus den Einstellungen."></ha-icon>
      </div>
      <label class="offer-row">
        <input type="checkbox" id="dlg-ha-label" ${checked ? "checked" : ""} />
        <span>Als Label in Home Assistant</span>
        ${d.parentId && own === null ? `<span class="note">geerbt</span>` : ""}
      </label>
      <span class="field-title">Label-Farbe (keine = geerbt/Standard)</span>
      ${this._swatchesHtml(d.color)}`;
  }

  /** Wert, den die Kategorie im Dialog für `view` erben würde (Hauptkategorie: nein). */
  _offerInherited(d, view) {
    return d.parentId ? this._offers(d.parentId, view) : false;
  }

  /** Bietet Kategorie `catId` ihre Geräte für `view` an? (null = vom Elternteil erben) */
  _offers(catId, view) {
    let cat = this._cat(catId);
    const seen = new Set();
    while (cat && !seen.has(cat.id)) {
      const v = cat.offer ? cat.offer[view] : null;
      if (v === true || v === false) return v;
      seen.add(cat.id);
      cat = cat.parent_id ? this._cat(cat.parent_id) : null;
    }
    return false;
  }

  /** Gibt es für `view` überhaupt eine Kategorie, die Geräte anbietet? */
  _anyOffers(view) {
    return !!this._data && this._data.categories.some((c) => this._offers(c.id, view));
  }

  /**
   * Icon-Feld im Kategorie-Dialog. Bevorzugt den Icon-Picker von Home Assistant
   * (<ha-icon-picker>: Dropdown mit Suche, Icon und Namen). Ist der (noch) nicht
   * geladen, gibt es vorübergehend ein Textfeld mit Vorschau.
   */
  _renderIconField() {
    const field = this._dialogHost.querySelector("#dlg-icon-field");
    if (!field) return;
    const d = this._dialog;

    if (customElements.get("ha-icon-picker")) {
      // Properties lassen sich nicht per innerHTML setzen → Element per Code bauen
      const picker = document.createElement("ha-icon-picker");
      picker.id = "dlg-icon";
      picker.hass = this._hass;
      picker.label = "Icon";
      picker.placeholder =
        d.type === "label"
          ? VIEWS.labels.defaultIcon
          : d.type === "person"
            ? VIEWS.persons.defaultIcon
            : d.type === "category"
              ? DEFAULT_ICON
              : VIEWS.areas.defaultIcon;
      picker.value = d.icon || "";
      picker.addEventListener("value-changed", (ev) => {
        if (this._dialog) this._dialog.icon = (ev.detail && ev.detail.value) || "";
      });
      field.appendChild(picker);
      return;
    }

    field.innerHTML = `
      <label>
        <span>Icon</span>
        <div class="icon-row">
          <ha-icon id="dlg-icon-preview" icon="${this._escape(d.icon || DEFAULT_ICON)}"></ha-icon>
          <input id="dlg-icon-text" type="text" autocomplete="off" placeholder="${DEFAULT_ICON}"
                 value="${this._escape(d.icon)}" />
        </div>
      </label>
      <p class="hint">Icon-Auswahl wird geladen … Du kannst den Namen auch direkt eingeben,
        z. B. <code>mdi:lightbulb</code>. Leer lassen für das Standard-Icon.</p>`;

    // Picker nachladen und das Feld austauschen, sobald er da ist
    this._loadIconPicker().then((ok) => {
      if (!ok || !this._dialog || !ICON_DIALOGS.includes(this._dialog.type)) return;
      const f = this._dialogHost.querySelector("#dlg-icon-field");
      if (!f) return;
      f.innerHTML = "";
      this._renderIconField();
    });
  }

  /**
   * Eine Unterseite der HA-Einstellungen laden (z. B. "automation", "devices"),
   * damit ihre Bausteine (Custom Elements) definiert sind. Wartet, bis `tag`
   * verfügbar ist (max. 5 s). Nutzt interne Wege von HA (wie viele
   * Community-Panels); wirft bei Fehlern, der Aufrufer fängt das ab.
   */
  async _loadConfigRoute(route, tag) {
    if (customElements.get(tag)) return;
    if (!customElements.get("ha-panel-config")) {
      await withTimeout(customElements.whenDefined("partial-panel-resolver"), 5000);
      const ppr = document.createElement("partial-panel-resolver");
      ppr.hass = { panels: [{ url_path: "tmp", component_name: "config" }] };
      ppr._updateRoutes();
      await ppr.routerOptions.routes.tmp.load();
      await withTimeout(customElements.whenDefined("ha-panel-config"), 5000);
    }
    const cpr = document.createElement("ha-panel-config");
    await cpr.routerOptions.routes[route].load();
    await withTimeout(customElements.whenDefined(tag), 5000);
  }

  /**
   * <ha-icon-picker> laden. Home Assistant lädt seine Bausteine erst, wenn eine
   * Seite sie braucht. Ein eigenes Panel kommt an sie nur über einen Umweg:
   * Wir lassen HA intern die Einstellungsseite (Panel "config") und deren
   * Automationseditor laden; der bringt <ha-selector> mit. Ein unsichtbarer
   * Icon-Selector lädt dann <ha-icon-picker> nach.
   * Liefert true, wenn der Picker danach verfügbar ist. Schlägt das fehl (z. B.
   * nach einer HA-Änderung), bleibt es beim Textfeld.
   */
  _loadIconPicker() {
    if (customElements.get("ha-icon-picker")) return Promise.resolve(true);
    if (this._iconPickerLoading) return this._iconPickerLoading;

    this._iconPickerLoading = (async () => {
      try {
        if (!customElements.get("ha-selector")) {
          await this._loadConfigRoute("automation", "ha-selector");
        }
        if (!customElements.get("ha-icon-picker") && customElements.get("ha-selector")) {
          // Ein Icon-Selector importiert beim ersten Anzeigen <ha-icon-picker>
          const sel = document.createElement("ha-selector");
          sel.hass = this._hass;
          sel.selector = { icon: {} };
          sel.style.display = "none";
          this.shadowRoot.appendChild(sel);
          await withTimeout(customElements.whenDefined("ha-icon-picker"), 5000);
          sel.remove();
        }
      } catch (err) {
        console.warn("Device Manager: Icon-Picker konnte nicht geladen werden", err);
      }
      const ok = !!customElements.get("ha-icon-picker");
      if (!ok) this._iconPickerLoading = null; // beim nächsten Dialog erneut versuchen
      return ok;
    })();
    return this._iconPickerLoading;
  }

  _onDialogClick(ev) {
    const a = ev.target.closest("[data-action]");
    if (!a) return;
    switch (a.dataset.action) {
      case "dlg-backdrop":
        // nur Klick neben den Dialog; nicht während Update/Neustart
        if (ev.target === a && !this._dialogLocked()) this._closeDialog();
        return;
      case "dlg-info-save":
        this._saveDeviceInfo();
        return;
      case "dlg-info-reset": {
        const key = a.dataset.key;
        if (this._dialog.reset.has(key)) this._dialog.reset.delete(key);
        else this._dialog.reset.add(key);
        this._renderDialog();
        return;
      }
      case "dlg-info-auto": {
        const d = this._dialog;
        d.auto = !d.auto;
        // Aus: wieder den Namen von vorher zum Bearbeiten
        if (!d.auto) d.values.name = d.initial.name;
        this._renderDialog();
        return;
      }
      case "dlg-cancel": {
        // Kam der Dialog aus einem anderen (z. B. „Neues Label“ aus „Labels hinzufügen“), dorthin zurück
        const back = this._dialog.returnTo;
        this._closeDialog();
        if (back) this._openDialog(back);
        return;
      }
      case "dlg-save":
        this._saveCategory();
        return;
      case "dlg-delete":
        this._deleteCategory();
        return;
      case "dlg-move": {
        const { deviceId, view } = this._dialog;
        const id = a.dataset.id === UNASSIGNED ? null : a.dataset.id;
        this._closeDialog();
        this._assignToGroup(view, [deviceId], id);
        return;
      }
      case "dlg-ent-labels-save": {
        // Angehakt = Label dazu, abgehakt = Label weg (nur was sich ändert)
        const { deviceId, labelId, selected } = this._dialog;
        this._closeDialog();
        const ents = this._entitiesOf(deviceId);
        const has = (x) => (x.labels || []).includes(labelId);
        const add = ents.filter((x) => selected.has(x.id) && !has(x)).map((x) => x.id);
        const remove = ents.filter((x) => !selected.has(x.id) && has(x)).map((x) => x.id);
        // Beides auf einmal: eine gemeinsame Meldung mit einem „Rückgängig“
        const both = add.length > 0 && remove.length > 0;
        if (add.length) this._applyEntityLabels(add, [labelId], [], !both);
        if (remove.length) this._applyEntityLabels(remove, [], [labelId], !both);
        if (both) {
          const dev = this._device(deviceId);
          this._toast(`Entitäten von „${dev ? dev.name : "?"}“ im Label „${this._labelName(labelId)}“ geändert`, {
            label: "Rückgängig",
            run: () => {
              this._applyEntityLabels(add, [], [labelId], false);
              this._applyEntityLabels(remove, [labelId], [], false);
            },
          });
        }
        return;
      }
      case "dlg-labels-save": {
        const { deviceId, entityId, selected } = this._dialog;
        if (entityId) {
          const ent = this._entity(entityId);
          this._closeDialog();
          if (!ent) return;
          const had = new Set(ent.labels || []);
          this._applyEntityLabels(
            [entityId],
            [...selected].filter((id) => !had.has(id)),
            [...had].filter((id) => !selected.has(id))
          );
          return;
        }
        const dev = this._device(deviceId);
        this._closeDialog();
        if (!dev) return;
        const before = new Set(dev.labels || []);
        this._applyLabelsMany(
          [deviceId],
          [...selected].filter((id) => !before.has(id)),
          [...before].filter((id) => !selected.has(id))
        );
        return;
      }
      case "dlg-add-devices":
        this._addSelectedDevices();
        return;
      case "dlg-new-device-save":
        this._createDevice();
        return;
      case "dlg-subarea-save":
        this._saveSubArea();
        return;
      case "dlg-subarea-delete":
        this._deleteSubArea();
        return;
      case "dlg-area-save":
        this._saveArea();
        return;
      case "dlg-area-delete":
        this._deleteArea();
        return;
      case "dlg-label-new":
        // Aus „Labels zuordnen …“ heraus: danach dorthin zurück, neues Label abgehakt
        this._openDialog({ type: "label", mode: "create", name: "", icon: "", color: "", returnTo: this._dialog });
        return;
      case "dlg-color": {
        const group = a.closest(".swatches");
        const target = (group && group.dataset.target) || "color";
        this._dialog[target] = a.dataset.color;
        if (group) group.querySelectorAll(".swatch").forEach((s) => s.classList.toggle("selected", s === a));
        return;
      }
      case "dlg-label-save":
        this._saveLabel();
        return;
      case "dlg-person-save":
        this._savePerson();
        return;
      case "dlg-label-delete":
        this._deleteLabel();
        return;
    }
  }

  /**
   * Eingaben sofort in this._dialog mitschreiben. So gehen sie nicht verloren,
   * wenn der Dialog neu gezeichnet wird (z. B. nach einem Update-Event).
   */
  _onDialogInput(ev) {
    const d = this._dialog;
    if (!d) return;
    if (d.type === "device-info") {
      const key = ev.target.dataset && ev.target.dataset.field;
      if (key) d.values[key] = ev.target.value;
      if (key === "manufacturer" || key === "model") this._syncInfoDialog();
      return;
    }
    if (d.type === "add-devices") {
      const t = ev.target;
      if (t.id === "dlg-search") {
        if (t.value === d.query) return;
        d.query = t.value;
        this._updateAddDialog(true);
      } else if (t.dataset && t.dataset.dev) {
        if (t.checked) d.selected.add(t.dataset.dev);
        else d.selected.delete(t.dataset.dev);
        this._updateAddDialog(true);
      } else if (t.dataset && t.dataset.group) {
        // Alle (sichtbaren, noch nicht zugeordneten) Geräte der Gruppe an/aus
        const group = this._addCandidates(d).find((g) => g.cat.id === t.dataset.group);
        if (group) {
          for (const { dev, done } of group.devices) {
            if (done) continue;
            if (t.checked) d.selected.add(dev.id);
            else d.selected.delete(dev.id);
          }
        }
        this._updateAddDialog(true);
      }
      return;
    }
    if (d.type === "category" && ev.target.dataset && ev.target.dataset.offer) {
      const view = ev.target.dataset.offer;
      const value = ev.target.checked;
      // Gleich dem geerbten Wert → nichts Eigenes speichern (erben)
      const next = value === this._offerInherited(d, view) ? null : value;
      if (next === (d.offer[view] ?? null)) return; // input + change feuern beide
      d.offer[view] = next;
      const offer = this._dialogHost.querySelector("#dlg-offer");
      if (offer) offer.innerHTML = this._offerFieldsHtml(d); // „geerbt“ aktualisieren
      return;
    }
    if (d.type === "ent-labels" && ev.target.dataset && ev.target.dataset.ent) {
      if (ev.target.checked) d.selected.add(ev.target.dataset.ent);
      else d.selected.delete(ev.target.dataset.ent);
      return;
    }
    if (d.type === "labels" && ev.target.dataset && ev.target.dataset.label) {
      if (ev.target.checked) d.selected.add(ev.target.dataset.label);
      else d.selected.delete(ev.target.dataset.label);
      return;
    }
    switch (ev.target.id) {
      case "dlg-name": {
        d.name = ev.target.value;
        // Unterbereich: Vorschau des Namens in HA mitführen
        const full = this._dialogHost.querySelector("#dlg-fullname");
        if (full && d.type === "subarea") {
          const parent = this._area(d.parentId);
          const parentName = d.newParent ? (this._area(d.newParent) || {}).name : parent ? parent.name : "";
          full.textContent = this._subAreaHaText(parentName || "", d.name);
        }
        break;
      }
      case "dlg-floor":
        d.floorId = ev.target.value;
        break;
      case "dlg-manufacturer":
        d.manufacturer = ev.target.value;
        break;
      case "dlg-model":
        d.model = ev.target.value;
        break;
      case "dlg-entry-type":
        d.entryType = ev.target.value;
        break;
      case "dlg-description":
        d.description = ev.target.value;
        break;
      case "dlg-area-parent": {
        d.newParent = ev.target.value || null;
        // Unterbereich-Dialog: Vorschau des HA-Namens anpassen
        const full = this._dialogHost.querySelector("#dlg-fullname");
        if (full && d.type === "subarea") {
          const p = d.newParent ? this._area(d.newParent) : null;
          full.textContent = p
            ? this._subAreaHaText(p.name, d.name)
            : `In Home Assistant: Bereich „${(d.name || "").trim() || "…"}“ (eigenständiger Bereich)`;
        }
        break;
      }
      case "dlg-del-subs":
        d.deleteSubs = ev.target.checked;
        break;
      case "dlg-parent": {
        d.parentId = ev.target.value || null;
        // „Wie übergeordnet (ja/nein)“ hängt vom Elternteil ab → neu zeichnen
        const offer = this._dialogHost.querySelector("#dlg-offer");
        if (offer) offer.innerHTML = this._offerFieldsHtml(d);
        const catLabel = this._dialogHost.querySelector("#dlg-catlabel");
        if (catLabel) catLabel.innerHTML = this._categoryLabelFieldsHtml(d);
        break;
      }
      case "dlg-ha-label": {
        // Wie bei „Geräte anbieten“: gleich dem geerbten Wert → erben (null)
        const inherited = d.parentId ? this._catLabeled(d.parentId) : true;
        const next = ev.target.checked === inherited ? null : ev.target.checked;
        if (next === (d.haLabel ?? null)) break;
        d.haLabel = next;
        const catLabel = this._dialogHost.querySelector("#dlg-catlabel");
        if (catLabel) catLabel.innerHTML = this._categoryLabelFieldsHtml(d);
        break;
      }
      case "dlg-icon-text": {
        d.icon = ev.target.value.trim();
        const preview = this._dialogHost.querySelector("#dlg-icon-preview");
        if (preview) preview.setAttribute("icon", d.icon || DEFAULT_ICON);
        break;
      }
    }
  }

  _onDialogKey(ev) {
    // Tasten im Icon-Picker gehören dem Picker (Enter wählt ein Icon, Escape
    // schließt seine Liste) und dürfen nicht den Dialog speichern/schließen.
    if (ev.composedPath().some((n) => n.localName === "ha-icon-picker")) return;
    if (ev.key === "Escape") {
      if (!this._dialogLocked()) this._closeDialog();
    } else if (ev.key === "Enter" && !["select", "textarea"].includes(ev.target.localName) && this._dialog) {
      if (this._dialog.type === "category") this._saveCategory();
      else if (this._dialog.type === "subarea") this._saveSubArea();
      else if (this._dialog.type === "area") this._saveArea();
      else if (this._dialog.type === "label") this._saveLabel();
      else if (this._dialog.type === "person" && this._dialog.mode === "create") this._savePerson();
      else if (this._dialog.type === "device-info") this._saveDeviceInfo();
    }
  }

  /** Dialog „Geräteinformation bearbeiten“ (Stift auf der eigenen Geräteseite). */
  _openDeviceInfoDialog(deviceId) {
    const dev = this._device(deviceId);
    if (!dev) return;
    const values = {};
    for (const [key] of INFO_FIELDS) values[key] = key === "name" ? dev.name : (dev.info || {})[key] || "";
    if (dev.own) for (const key of OWN_FIELDS) values[key] = dev[key] || "";
    values.description = dev.description || "";
    const d = { type: "device-info", deviceId, values, initial: { ...values }, reset: new Set() };
    // Automatik gilt als an, wenn der Name schon genau „Hersteller Modell“ ist
    const auto = this._infoAutoName(d);
    d.auto = !!auto && (values.name || "").trim() === auto;
    this._openDialog(d);
  }

  /** Geänderte Felder nacheinander speichern (je Feld ein Befehl, wie beim Bearbeiten im Baum). */
  async _saveDeviceInfo() {
    const d = this._dialog;
    if (!d || d.type !== "device-info" || d.saving) return;
    const dev = this._device(d.deviceId);
    if (!dev) {
      this._closeDialog();
      return;
    }
    const jobs = [];
    for (const [key] of INFO_FIELDS) {
      if (d.reset.has(key)) {
        jobs.push({ key, reset: true });
        continue;
      }
      const value = (d.values[key] || "").trim();
      if (value === (d.initial[key] || "").trim()) continue;
      if (key === "name" && dev.own && !value) {
        this._dialogError("Der Name darf nicht leer sein.");
        return;
      }
      jobs.push({ key, value: value || null });
    }
    if (dev.own) {
      for (const key of OWN_FIELDS) {
        if (d.values[key] !== d.initial[key]) jobs.push({ key, value: d.values[key] || null });
      }
    }
    // Beschreibung: eigener Befehl, nur in den Daten des Device Managers
    const desc = (d.values.description || "").trim();
    if (desc !== (d.initial.description || "").trim()) {
      jobs.push({ msg: { type: "device_manager/device/set_description", device_id: dev.id, description: desc } });
    }
    if (!jobs.length) {
      this._closeDialog();
      return;
    }
    // Was das Backend ablehnen kann, zuerst: Dann ist noch nichts anderes gespeichert
    const isChecked = (job) => job.key === "configuration_url" || OWN_FIELDS.includes(job.key);
    jobs.sort((a, b) => isChecked(b) - isChecked(a));
    d.saving = true;
    for (const job of jobs) {
      try {
        await this._hass.callWS(
          job.msg || { type: "device_manager/device/update_info", device_id: dev.id, ...job }
        );
      } catch (err) {
        d.saving = false;
        this._dialogError(this._errMsg(err));
        this._load();
        return;
      }
    }
    this._closeDialog();
    this._load();
  }

  /** Meldung im Dialog; am Dialog gemerkt, damit sie ein Neuzeichnen übersteht (z. B. nach einem Update-Event). */
  _dialogError(text) {
    if (this._dialog) this._dialog.error = text;
    const el = this._dialogHost.querySelector("#dlg-error");
    if (el) el.textContent = text;
  }

  async _saveCategory() {
    const d = this._dialog;
    const checked = this._dialogNameIcon();
    if (!checked) return;
    const parent_id = d.parentId || null;
    // Hauptkategorien: „nein“ als null speichern, damit eine spätere
    // Unterordnung wieder vom neuen Elternteil erbt
    const offer = {};
    for (const view of OFFER_VIEWS) {
      const v = d.offer[view] ?? null;
      offer[view] = !parent_id && v === false ? null : v;
    }
    const msg =
      d.mode === "create"
        ? { type: "device_manager/category/create", ...checked, parent_id, offer }
        : { type: "device_manager/category/update", category_id: d.id, ...checked, parent_id, offer };
    // Label-Einstellungen nur senden, wenn sie im Dialog zu sehen waren
    if (this._settings().category_labels) {
      msg.ha_label = d.haLabel ?? null;
      msg.color = d.color || "";
    }
    await this._runDialog(() => this._hass.callWS(msg));
  }

  _deleteCategory() {
    return this._runDialog(() =>
      this._hass.callWS({ type: "device_manager/category/delete", category_id: this._dialog.id })
    );
  }
};
