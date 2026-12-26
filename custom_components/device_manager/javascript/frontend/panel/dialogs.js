/**
 * Dialoge: Öffnen, Schließen, Aufbau (_renderDialog).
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
  ENTRY_TYPES,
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

// Dialogtyp (this._dialog.type) → Methode, die { title, body, actions } liefert
const DIALOG_PARTS = {
  "category": "_categoryDialogParts",
  "delete": "_categoryDeleteDialogParts",
  "move": "_moveDialogParts",
  "ent-labels": "_entLabelsDialogParts",
  "labels": "_labelsDialogParts",
  "update": "_updateDialogParts",
  "device-info": "_deviceInfoDialogParts",
  "add-devices": "_addDevicesDialogParts",
  "new-device": "_newDeviceDialogParts",
  "subarea": "_subareaDialogParts",
  "area": "_areaDialogParts",
  "label": "_labelDialogParts",
  "person": "_personDialogParts",
  "label-delete": "_labelDeleteDialogParts",
  "area-delete": "_areaDeleteDialogParts",
  "subarea-delete": "_subareaDeleteDialogParts",
};

export const DialogsMixin = (Base) => class extends Base {
  // ------------------------------------------------------------ Dialoge

  _openDialog(dialog) {
    this._dialog = dialog;
    this._renderDialog();
    const first = this._dialogHost.querySelector("input, button:not([disabled])");
    if (first) first.focus();
  }

  _closeDialog() {
    this._dialog = null;
    this._dialogHost.innerHTML = "";
  }

  _renderDialog() {
    const d = this._dialog;
    const parts = d && DIALOG_PARTS[d.type];
    if (!parts) {
      this._dialogHost.innerHTML = "";
      return;
    }
    const cancel = `<button class="secondary" data-action="dlg-cancel">Abbrechen</button>`;
    const { title, body, actions } = this[parts](d, cancel);

    const hasPicker = ICON_DIALOGS.includes(d.type);
    this._dialogHost.innerHTML = `
      <div class="overlay" data-action="dlg-backdrop">
        <div class="dialog${hasPicker ? " has-picker" : ""}${d.type === "add-devices" ? " wide" : ""}" role="dialog" aria-modal="true">
          <h2>${title}</h2>
          ${body}
          <p class="error" id="dlg-error">${this._escape(d.error)}</p>
          <div class="actions">${actions}</div>
        </div>
      </div>`;

    if (hasPicker) this._renderIconField();
    if (d.type === "add-devices") this._updateAddDialog();
    if (d.type === "device-info") this._syncInfoDialog();
    if (d.type === "ent-labels") this._hydrateStateIcons(this._dialogHost);
  }

  _categoryDialogParts(d, cancel) {
    const e = (v) => this._escape(v);
    const title = d.mode === "create" ? (d.parentId ? "Neue Unterkategorie" : "Neue Kategorie") : "Kategorie bearbeiten";
    // Als Elternteil kommen alle Kategorien in Frage außer der eigenen und
    // ihren Unterkategorien (sonst entstünde ein Kreis).
    const parents = this._flatTree(d.mode === "edit" ? d.id : null);
    const options = parents
      .map(
        ({ cat, depth }) =>
          `<option value="${e(cat.id)}" ${cat.id === d.parentId ? "selected" : ""}>${"   ".repeat(depth)}${e(cat.name)}</option>`
      )
      .join("");
    const body = `
      <label class="field">
        <span>Name</span>
        <input id="dlg-name" type="text" maxlength="${NAME_MAX}" autocomplete="off" value="${e(d.name)}" />
      </label>
      <label class="field">
        <span>Übergeordnete Kategorie</span>
        <select id="dlg-parent">
          <option value="" ${d.parentId ? "" : "selected"}>— keine (Hauptkategorie) —</option>
          ${options}
        </select>
      </label>
      <div class="field" id="dlg-icon-field"></div>
      <div class="field" id="dlg-offer">${this._offerFieldsHtml(d)}</div>
      ${this._settings().category_labels ? `<div class="field" id="dlg-catlabel">${this._categoryLabelFieldsHtml(d)}</div>` : ""}`;
    const actions = cancel + `<button data-action="dlg-save">${d.mode === "create" ? "Anlegen" : "Speichern"}</button>`;
    return { title, body, actions };
  }

  _categoryDeleteDialogParts(d, cancel) {
    const e = (v) => this._escape(v);
    const c = this._cat(d.id);
    const n = this._data ? this._data.devices.filter((x) => x.category_id === d.id).length : 0;
    const kids = this._children(d.id).length;
    const parent = c && c.parent_id ? this._cat(c.parent_id) : null;
    const title = "Kategorie löschen";
    let body = `<p>Soll die Kategorie <b>${e(c ? c.name : "")}</b> gelöscht werden?</p>`;
    if (n === 1) body += `<p>Das enthaltene Gerät wird nach „${UNASSIGNED_NAME}“ verschoben.</p>`;
    if (n > 1) body += `<p>Die ${n} enthaltenen Geräte werden nach „${UNASSIGNED_NAME}“ verschoben.</p>`;
    if (kids) {
      const where = parent ? `unter „${e(parent.name)}“` : "zu Hauptkategorien";
      body +=
        kids === 1
          ? `<p>Die Unterkategorie rückt eine Ebene nach oben (${where}) und behält ihre Geräte.</p>`
          : `<p>Die ${kids} Unterkategorien rücken eine Ebene nach oben (${where}) und behalten ihre Geräte.</p>`;
    }
    const actions = cancel + `<button class="danger" data-action="dlg-delete">Löschen</button>`;
    return { title, body, actions };
  }

  _moveDialogParts(d, cancel) {
    const e = (v) => this._escape(v);
    // Kategorien (Baum) oder Bereiche (flach) – je nach Ansicht beim Öffnen
    const dev = this._device(d.deviceId);
    const v = VIEWS[d.view];
    let current = null;
    let targets;
    if (d.view === "areas") {
      // Bereiche mit eingerückten Unterbereichen (Kurzname)
      const tree = this._areaTree();
      const value = dev ? dev.area_id : null;
      current = value && tree.some((t) => !t.heading && t.id === value) ? value : UNASSIGNED;
      targets = tree.map((t) => ({ ...t, icon: t.icon || v.defaultIcon }));
    } else if (d.view === "persons") {
      const groups = (this._data ? this._data.persons || [] : []).slice();
      groups.sort((a, b) => COLLATOR.compare(a.name, b.name));
      const value = dev ? dev.person_id : null;
      current = value && groups.some((g) => g.id === value) ? value : UNASSIGNED;
      targets = groups.map((g) => ({ ...g, icon: g.icon || v.defaultIcon, depth: 0 }));
    } else {
      current = dev ? dev.category_id ?? UNASSIGNED : null;
      targets = this._flatTree().map(({ cat, depth }) => ({ ...cat, depth }));
    }
    targets.push({ id: UNASSIGNED, name: v.noneName, icon: v.noneIcon, depth: 0 });
    const title = "Verschieben nach …";
    const body = `
      <p class="hint">${e(dev ? dev.name : "")}</p>
      <div class="targets">
        ${targets
          .map((t) =>
            t.heading // Etage: nur Zwischenüberschrift, nicht anklickbar
              ? `<div class="target-head" style="--depth:${t.depth}">
                   <ha-icon icon="${e(t.icon)}"></ha-icon><span>${e(t.name)}</span>
                 </div>`
              : `
          <button class="target${t.id === current ? " current" : ""}" data-action="dlg-move"
                  data-id="${e(t.id)}" ${t.id === current ? "disabled" : ""} style="--depth:${t.depth}">
            ${
              t.id === UNASSIGNED // „Ohne …“ ist nie ein Label
                ? `${this._iconHtml(t.icon || DEFAULT_ICON, t.picture)}<span>${e(t.name)}</span>`
                : this._groupLabelHtml(d.view || "categories", { ...t, kind: VIEWS[d.view || "categories"].kind }, DEFAULT_ICON)
            }
          </button>`
          )
          .join("")}
      </div>`;
    return { title, body, actions: cancel };
  }

  _entLabelsDialogParts(d, cancel) {
    const e = (v) => this._escape(v);
    // Alle Entitäten eines Geräts mit Häkchen: gehört sie zum Label?
    const dev = this._device(d.deviceId);
    const label = (this._data ? this._data.labels || [] : []).find((l) => l.id === d.labelId);
    const ents = dev ? this._entitiesOf(dev.id) : [];
    const title = "Entitäten zuordnen";
    const groups = this._entityGroups(ents, dev).map(({ label: groupLabel, list }) => {
      return `
        <div class="check-group-title">${e(groupLabel)}</div>
        ${list
          .map(
            ({ ent, name }) => `
          <label class="check${ent.disabled ? " ent-disabled" : ""}" title="${e(ent.id)}">
            <input type="checkbox" data-ent="${e(ent.id)}" ${d.selected.has(ent.id) ? "checked" : ""} />
            ${this._entityIconHtml(ent, "check-icon")}
            <span class="check-name">${e(name)}</span>
          </label>`
          )
          .join("")}`;
    }).join("");
    const body = `
      <div class="add-target">
        <span class="hint">${e(dev ? dev.name : "")} → Label</span>
        ${label ? this._pillHtml({ icon: label.icon, name: label.name, color: label.color }) : ""}
      </div>
      ${ents.length ? `<div class="checks">${groups}</div>` : `<p>Das Gerät hat keine Entitäten.</p>`}`;
    const actions = cancel + `<button data-action="dlg-ent-labels-save">Übernehmen</button>`;
    return { title, body, actions };
  }

  _labelsDialogParts(d, cancel) {
    const e = (v) => this._escape(v);
    // Alle Labels mit Häkchen; Änderungen erst beim Übernehmen.
    // Für ein Gerät (deviceId) oder eine Entität (entityId).
    let who = "";
    if (d.entityId) {
      const ent = this._entity(d.entityId);
      const owner = ent ? this._device(ent.device_id) : null;
      who = ent && owner ? `${this._entityName(ent, owner)} · ${owner.name}` : d.entityId;
    } else {
      const dev = this._device(d.deviceId);
      who = dev ? dev.name : "";
    }
    const labels = (this._data ? this._data.labels || [] : []).slice();
    labels.sort((a, b) => COLLATOR.compare(a.name, b.name));
    const title = "Labels zuordnen";
    const body = `
      <p class="hint">${e(who)}</p>
      ${
        labels.length
          ? `<div class="checks">
              ${labels
                .map(
                  (l) => `
                <label class="check">
                  <input type="checkbox" data-label="${e(l.id)}" ${d.selected.has(l.id) ? "checked" : ""} />
                  ${this._pillHtml({ icon: l.icon, name: l.name, color: l.color })}
                </label>`
                )
                .join("")}
             </div>`
          : `<p>In Home Assistant sind noch keine Labels angelegt.</p>`
      }
      <button class="text-btn inline" data-action="dlg-label-new">
        <ha-icon icon="mdi:plus"></ha-icon> Neues Label anlegen
      </button>`;
    const actions = cancel + `<button data-action="dlg-labels-save">Übernehmen</button>`;
    return { title, body, actions };
  }

  _deviceInfoDialogParts(d, cancel) {
    const e = (v) => this._escape(v);
    const dev = this._device(d.deviceId);
    const title = "Geräteinformation bearbeiten";
    const isOwn = (key) =>
      dev && !dev.own && (key === "name" ? dev.renamed : (dev.overridden || []).includes(key));
    const body =
      `${
        dev && !dev.own
          ? `<p class="hint small">Name: eigener Name in Home Assistant. Übrige Werte gehören der Integration –
               der Device Manager überschreibt sie (⇄); ↺ stellt den Wert der Integration wieder her.</p>`
          : ""
      }` +
      INFO_FIELDS.map(([key, label]) => {
        const reset = d.reset.has(key);
        const own = isOwn(key);
        const placeholder = key === "name" ? (dev && dev.name_original) || "" : "";
        // Wert, den ↺ zurückbringen würde (Name: Name der Integration)
        let original = "unbekannt";
        if (dev && key === "name") original = dev.name_original || "leer";
        else if (dev && dev.info_original && key in dev.info_original) original = dev.info_original[key] || "leer";
        const resetTitle = reset
          ? "Doch eigenen Wert behalten"
          : `Wert der Integration wiederherstellen: ${original}`;
        // Alle Felder gleich lang bis zum rechten Rand; Knöpfe sitzen im Feld am
        // Ende (Name: Automatik aus Hersteller + Modell, dann ↺)
        const autoBtn =
          key === "name"
            ? `<button type="button" class="icon-btn auto-btn" data-action="dlg-info-auto" hidden>
                 <ha-icon icon="mdi:auto-fix"></ha-icon>
               </button>`
            : "";
        return `
          <label class="field info-field">
            <span class="info-label">${e(label)}${
              own && !reset
                ? `<span class="info-sep">·</span><ha-icon class="node-flag" icon="mdi:swap-horizontal" title="Vom Device Manager überschrieben"></ha-icon>`
                : ""
            }</span>
            <span class="info-input">
              <input type="text" maxlength="${key === "name" ? NAME_MAX : 250}" autocomplete="off" data-field="${key}"
                     value="${e(reset ? "" : d.values[key])}"
                     placeholder="${e(reset ? `Wert der Integration: ${original}` : placeholder)}"
                     ${reset ? "disabled" : ""} />
              <span class="info-btns">${autoBtn}${
                own
                  ? `<button type="button" class="icon-btn" data-action="dlg-info-reset" data-key="${key}"
                             title="${e(resetTitle)}" aria-label="${e(resetTitle)}">
                       <ha-icon icon="${reset ? "mdi:undo" : "mdi:restore"}"></ha-icon>
                     </button>`
                  : ""
              }</span>
            </span>
          </label>${
            // Unter dem Namen: eigene Beschreibung (nur im Device Manager gespeichert)
            key === "name"
              ? `
          <label class="field info-field">
            <span class="info-label">Beschreibung</span>
            <textarea rows="3" maxlength="2000" data-field="description"
                      placeholder="Eigene Notiz zum Gerät – nur im Device Manager gespeichert">${e(d.values.description || "")}</textarea>
          </label>`
              : ""
          }`;
      }).join("") +
      (dev && dev.own ? this._ownFieldsHtml(d) : "");
    const actions = cancel + `<button data-action="dlg-info-save">Speichern</button>`;
    return { title, body, actions };
  }

  /** „Verbunden über“ und Gerätetyp, nur bei eigenen Geräten. */
  _ownFieldsHtml(d) {
    const e = (v) => this._escape(v);
    const via = d.values.via_device_id;
    const devices = this._data.devices
      .filter((dev) => dev.id !== d.deviceId)
      .sort((a, b) => COLLATOR.compare(a.name, b.name));
    // Zusammengefasste Geräte fehlen in den Daten; ein bestehender Verweis darauf bleibt sichtbar
    if (via && !devices.some((dev) => dev.id === via)) devices.unshift({ id: via, name: "(zusammengefasstes Gerät)" });
    return `
          <label class="field info-field">
            <span class="info-label">Verbunden über</span>
            <select data-field="via_device_id">
              <option value="" ${via ? "" : "selected"}>— keins —</option>
              ${devices.map((dev) => `<option value="${e(dev.id)}" ${dev.id === via ? "selected" : ""}>${e(dev.name)}</option>`).join("")}
            </select>
          </label>
          <label class="field info-field">
            <span class="info-label">Gerätetyp</span>
            <select data-field="entry_type">${this._entryTypeOptionsHtml(d.values.entry_type)}</select>
          </label>`;
  }

  _entryTypeOptionsHtml(selected) {
    return ENTRY_TYPES.map(
      ([value, label]) => `<option value="${value}" ${value === (selected || "") ? "selected" : ""}>${label}</option>`
    ).join("");
  }

  _addDevicesDialogParts(d, cancel) {
    const e = (v) => this._escape(v);
    const v = VIEWS[d.view];
    const group = (this._data ? this._data[d.view] || [] : []).find((g) => g.id === d.groupId);
    const title = "Geräte hinzufügen";
    const body = `
      <div class="add-target">
        <span class="hint">zu ${e(v.one)}</span>
        ${
          group
            ? this._groupLabelHtml(
                d.view,
                { kind: VIEWS[d.view].kind, id: group.id, icon: group.icon, picture: group.picture, name: group.name, color: group.color },
                v.defaultIcon
              )
            : ""
        }
      </div>
      <input id="dlg-search" class="search" type="search" placeholder="Geräte suchen …"
             autocomplete="off" value="${e(d.query)}" />
      <div class="add-list" id="add-list">${this._addListHtml(d)}</div>`;
    const actions = cancel + `<button id="dlg-add-btn" data-action="dlg-add-devices" ${d.selected.size ? "" : "disabled"}>${this._addBtnText(d)}</button>`;
    return { title, body, actions };
  }

  _newDeviceDialogParts(d, cancel) {
    const e = (v) => this._escape(v);
    // Neues eigenes Gerät des Device Managers; landet gleich in der Gruppe
    const v = VIEWS[d.view];
    const group = (this._data ? this._data[d.view] || [] : []).find((g) => g.id === d.groupId);
    const title = "Neues Gerät";
    const body = `
      <div class="add-target">
        <span class="hint">in ${e(v.one)}</span>
        ${
          group
            ? this._groupLabelHtml(
                d.view,
                { kind: VIEWS[d.view].kind, id: group.id, icon: group.icon, picture: group.picture, name: group.name, color: group.color },
                v.defaultIcon
              )
            : ""
        }
      </div>
      <label class="field">
        <span>Name</span>
        <input id="dlg-name" type="text" maxlength="${NAME_MAX}" autocomplete="off" value="${e(d.name)}" />
      </label>
      <label class="field">
        <span>Hersteller</span>
        <input id="dlg-manufacturer" type="text" maxlength="250" autocomplete="off" value="${e(d.manufacturer)}" />
      </label>
      <label class="field">
        <span>Modell</span>
        <input id="dlg-model" type="text" maxlength="250" autocomplete="off" value="${e(d.model)}" />
      </label>
      <label class="field">
        <span>Gerätetyp</span>
        <select id="dlg-entry-type">${this._entryTypeOptionsHtml(d.entryType)}</select>
      </label>
      <p class="hint small">Das Gerät wird in Home Assistant als Gerät des Device Managers angelegt –
        zunächst ohne Entitäten.</p>`;
    const actions = cancel + `<button data-action="dlg-new-device-save">Anlegen</button>`;
    return { title, body, actions };
  }

  _subareaDialogParts(d, cancel) {
    const e = (v) => this._escape(v);
    // Unterbereich: Kurzname + Icon; in HA heißt er „<Haupt> · <Kurz>“
    const parent = this._area(d.parentId);
    const parentName = parent ? parent.name : "";
    const title = d.mode === "create" ? "Neuer Unterbereich" : "Unterbereich bearbeiten";
    const body = `
      ${d.mode === "create" ? `<p class="hint">in Bereich „${e(parentName)}“</p>` : ""}
      <label class="field">
        <span>Name</span>
        <input id="dlg-name" type="text" maxlength="${NAME_MAX}" autocomplete="off" value="${e(d.name)}" />
      </label>
      <p class="hint small" id="dlg-fullname">${e(this._subAreaHaText(parentName, d.name))}</p>
      ${d.mode === "edit" ? this._areaParentFieldHtml(d.id, d.newParent ?? d.parentId, false) : ""}
      <div class="field" id="dlg-icon-field"></div>
      ${
        this._settings().subarea_mode === "label"
          ? `<div class="field">
               <span class="field-title">Label-Farbe (keine = Standard aus den Einstellungen)</span>
               ${this._swatchesHtml(d.color)}
             </div>`
          : ""
      }`;
    const actions = cancel + `<button data-action="dlg-subarea-save">${d.mode === "create" ? "Anlegen" : "Speichern"}</button>`;
    return { title, body, actions };
  }

  _areaDialogParts(d, cancel) {
    const e = (v) => this._escape(v);
    // Hauptbereich: Name, Etage, Icon – wird direkt in HA angelegt/geändert
    const floors = this._data ? this._data.floors || [] : [];
    const subs = d.mode === "edit" && this._data ? (this._data.areas || []).filter((a) => a.parent_id === d.id) : [];
    const title = d.mode === "create" ? "Neuer Bereich" : "Bereich bearbeiten";
    const body = `
      <label class="field">
        <span>Name</span>
        <input id="dlg-name" type="text" maxlength="${NAME_MAX}" autocomplete="off" value="${e(d.name)}" />
      </label>
      ${subs.length ? `<p class="hint small">${subs.length === 1 ? "Der Unterbereich wird" : `Die ${subs.length} Unterbereiche werden`} mit umbenannt.</p>` : ""}
      ${d.mode === "edit" ? this._areaParentFieldHtml(d.id, d.newParent ?? null, subs.length > 0) : ""}
      <label class="field">
        <span>Etage</span>
        <select id="dlg-floor">
          <option value="" ${d.floorId ? "" : "selected"}>— keine —</option>
          ${floors.map((f) => `<option value="${e(f.id)}" ${f.id === d.floorId ? "selected" : ""}>${e(f.name)}</option>`).join("")}
        </select>
      </label>
      <div class="field" id="dlg-icon-field"></div>`;
    const actions = cancel + `<button data-action="dlg-area-save">${d.mode === "create" ? "Anlegen" : "Speichern"}</button>`;
    return { title, body, actions };
  }

  _labelDialogParts(d, cancel) {
    const e = (v) => this._escape(v);
    // Label: Name, Farbe (Palette wie in HA), Icon – direkt in HA
    const title = d.mode === "create" ? "Neues Label" : "Label bearbeiten";
    const body = `
      <label class="field">
        <span>Name</span>
        <input id="dlg-name" type="text" maxlength="${NAME_MAX}" autocomplete="off" value="${e(d.name)}" />
      </label>
      <div class="field">
        <span class="field-title">Farbe</span>
        ${this._swatchesHtml(d.color)}
      </div>
      <div class="field" id="dlg-icon-field"></div>
      <label class="field">
        <span>Beschreibung</span>
        <textarea id="dlg-description" rows="3" maxlength="500">${e(d.description || "")}</textarea>
      </label>`;
    const actions = cancel + `<button data-action="dlg-label-save">${d.mode === "create" ? "Anlegen" : "Speichern"}</button>`;
    return { title, body, actions };
  }

  _personDialogParts(d, cancel) {
    const e = (v) => this._escape(v);
    // Person: Name/Bild gehören HA, die Farbe speichert der Device Manager
    // und überträgt sie aufs Personen-Label
    const p = this._person(d.id);
    const creating = d.mode === "create";
    const title = creating ? "Neue Person" : "Person bearbeiten";
    let body = creating
      ? `
      <label class="field">
        <span>Name</span>
        <input id="dlg-name" type="text" maxlength="${NAME_MAX}" autocomplete="off" value="${e(d.name)}" />
      </label>
      <p class="hint small">Die Person wird in Home Assistant angelegt (ohne Benutzerkonto und
        ohne Geräte-Tracker; beides lässt sich dort unter Einstellungen → Personen ergänzen).</p>`
      : `
      <div class="person-head">
        ${this._groupLabelHtml(
          "persons",
          { kind: VIEWS.persons.kind, id: d.id, icon: p && p.icon, picture: p && p.picture, name: p ? p.name : "", color: d.color },
          VIEWS.persons.defaultIcon
        )}
      </div>
      <p class="hint small">Name und Bild änderst du in Home Assistant unter Einstellungen → Personen.</p>`;
    body += `
      <div class="field">
        <div class="field-title-row">
          <span class="field-title">Farbe</span>
          <ha-icon class="info" icon="mdi:information-outline"
                   title="Farbe und Icon erhält auch das Label dieser Person in Home Assistant. Ohne eigenes Icon: mdi:account."></ha-icon>
        </div>
        ${this._swatchesHtml(d.color)}
      </div>
      <div class="field" id="dlg-icon-field"></div>`;
    const actions = cancel + `<button data-action="dlg-person-save">${creating ? "Anlegen" : "Speichern"}</button>`;
    return { title, body, actions };
  }

  _labelDeleteDialogParts(d, cancel) {
    const e = (v) => this._escape(v);
    const l = this._label(d.id);
    const n = this._data ? this._data.devices.filter((x) => (x.labels || []).includes(d.id)).length : 0;
    const title = "Label löschen";
    let body = `<p>Soll das Label <b>${e(l ? l.name : "")}</b> gelöscht werden?
              Es wird auch in Home Assistant gelöscht.</p>`;
    if (n) body += `<p>${n === 1 ? "Ein Gerät verliert" : `${n} Geräte verlieren`} dadurch dieses Label.</p>`;
    body += `<p class="hint small">Home Assistant entfernt das Label auch von Entitäten, Automationen usw.</p>`;
    const actions = cancel + `<button class="danger" data-action="dlg-label-delete">Löschen</button>`;
    return { title, body, actions };
  }

  _areaDeleteDialogParts(d, cancel) {
    const e = (v) => this._escape(v);
    const area = this._area(d.id);
    const subs = this._data ? (this._data.areas || []).filter((a) => a.parent_id === d.id) : [];
    const n = this._data ? this._data.devices.filter((x) => x.area_id === d.id).length : 0;
    const title = "Bereich löschen";
    let body = `<p>Soll der Bereich <b>${e(area ? area.name : "")}</b> gelöscht werden?
              Er wird auch in Home Assistant gelöscht.</p>`;
    if (n) {
      body += `<p>${n === 1 ? "Das enthaltene Gerät hat" : `Die ${n} enthaltenen Geräte haben`} danach keinen Bereich mehr.</p>`;
    }
    if (subs.length) {
      body += `
        <label class="offer-row">
          <input type="checkbox" id="dlg-del-subs" ${d.deleteSubs ? "checked" : ""} />
          <span>${subs.length === 1 ? "Den Unterbereich" : `Die ${subs.length} Unterbereiche`} ebenfalls löschen</span>
        </label>
        <p class="hint small">Mit Haken haben auch die Geräte der Unterbereiche danach keinen
          Bereich mehr. Ohne Haken bleiben die Unterbereiche als eigenständige Bereiche
          bestehen (z. B. „${e(subs[0].name)}“).</p>`;
    }
    const actions = cancel + `<button class="danger" data-action="dlg-area-delete">Löschen</button>`;
    return { title, body, actions };
  }

  _subareaDeleteDialogParts(d, cancel) {
    const e = (v) => this._escape(v);
    const area = this._area(d.id);
    const parent = area ? this._area(area.parent_id) : null;
    const n = this._data ? this._data.devices.filter((x) => x.area_id === d.id).length : 0;
    const title = "Unterbereich löschen";
    let body = `<p>Soll der Unterbereich <b>${e(area ? area.short_name || area.name : "")}</b> gelöscht werden?
              Er wird auch in Home Assistant gelöscht.</p>`;
    if (n) {
      body += `<p>${n === 1 ? "Das enthaltene Gerät kommt" : `Die ${n} enthaltenen Geräte kommen`}
               in den Bereich „${e(parent ? parent.name : "")}“.</p>`;
    }
    const actions = cancel + `<button class="danger" data-action="dlg-subarea-delete">Löschen</button>`;
    return { title, body, actions };
  }

  /** Name automatisch aus „Hersteller Modell“ – möglich, wenn beide Inhalt haben. */
  _infoAutoName(d) {
    const dev = this._device(d.deviceId);
    const val = (key) => {
      if (d.reset.has(key)) return ((dev && dev.info_original) || {})[key] || "";
      return d.values[key] || "";
    };
    const mf = val("manufacturer").trim();
    const model = val("model").trim();
    return mf && model ? `${mf} ${model}` : null;
  }

  /**
   * Dialog „Geräteinformation“ nachführen, ohne neu zu zeichnen (Fokus bleibt):
   * Automatik-Knopf im Namensfeld zeigen/verstecken, bei aktiver Automatik
   * den Namen aus Hersteller + Modell bilden, Textende vor den Knöpfen.
   */
  _syncInfoDialog() {
    const d = this._dialog;
    const host = this._dialogHost;
    if (!d || d.type !== "device-info" || !host) return;
    const auto = this._infoAutoName(d);
    const autoBtn = host.querySelector('[data-action="dlg-info-auto"]');
    const nameInput = host.querySelector('input[data-field="name"]');
    const nameReset = d.reset.has("name");
    if (autoBtn) {
      autoBtn.hidden = !auto || nameReset;
      autoBtn.classList.toggle("on", !!d.auto);
      const t = d.auto
        ? "Automatischer Name ist an (Hersteller + Modell) – ausschalten"
        : "Name automatisch aus Hersteller und Modell bilden";
      autoBtn.title = t;
      autoBtn.setAttribute("aria-label", t);
    }
    const active = !!(d.auto && auto && !nameReset);
    if (nameInput && !nameReset) {
      nameInput.readOnly = active;
      nameInput.classList.toggle("auto", active);
      if (active && nameInput.value !== auto) nameInput.value = auto;
    }
    if (active) d.values.name = auto;
    // Text endet vor den sichtbaren Knöpfen im Feld
    for (const span of host.querySelectorAll(".info-input")) {
      const n = [...span.querySelectorAll(".info-btns > button")].filter((b) => !b.hidden).length;
      const input = span.querySelector("input");
      if (input) input.style.paddingRight = n ? `${8 + n * 30}px` : "";
    }
  }

  /**
   * Auswahl „Hauptbereich“ im Bereich-/Unterbereich-Dialog: keiner (= eigenständiger
   * Bereich) oder ein anderer Hauptbereich (= wird dessen Unterbereich).
   * locked: Bereich hat selbst Unterbereiche → kann kein Unterbereich werden.
   */
  _areaParentFieldHtml(areaId, selected, locked) {
    const e = (v) => this._escape(v);
    const mains = (this._data ? this._data.areas || [] : [])
      .filter((a) => !a.parent_id && a.id !== areaId)
      .sort((a, b) => COLLATOR.compare(a.name, b.name));
    return `
      <label class="field">
        <span>Hauptbereich</span>
        <select id="dlg-area-parent" ${locked ? "disabled" : ""}>
          <option value="" ${selected ? "" : "selected"}>— keiner (eigenständiger Bereich) —</option>
          ${mains.map((a) => `<option value="${e(a.id)}" ${a.id === selected ? "selected" : ""}>${e(a.name)}</option>`).join("")}
        </select>
      </label>
      ${locked ? `<p class="hint small">Ein Bereich mit Unterbereichen kann selbst kein Unterbereich werden.</p>` : ""}`;
  }

  /** Name eines Unterbereichs in HA (wie SUB_AREA_SEPARATOR in const.py). */
  _subAreaFullName(parentName, shortName) {
    return `${parentName} · ${(shortName || "").trim() || "…"}`;
  }
};
