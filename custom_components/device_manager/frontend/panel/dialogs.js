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
  ENTITY_GROUPS,
  SENSOR_DOMAINS,
  RELATED_GROUPS,
  haLinkTitle,
  DOMAIN_ICONS,
  COLLATOR,
} from "./constants.js";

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
    if (!d) {
      this._dialogHost.innerHTML = "";
      return;
    }
    const e = (v) => this._escape(v);
    const cancel = `<button class="secondary" data-action="dlg-cancel">Abbrechen</button>`;
    let title = "";
    let body = "";
    let actions = cancel;

    if (d.type === "category") {
      title = d.mode === "create" ? (d.parentId ? "Neue Unterkategorie" : "Neue Kategorie") : "Kategorie bearbeiten";
      // Als Elternteil kommen alle Kategorien in Frage außer der eigenen und
      // ihren Unterkategorien (sonst entstünde ein Kreis).
      const parents = this._flatTree(d.mode === "edit" ? d.id : null);
      const options = parents
        .map(
          ({ cat, depth }) =>
            `<option value="${e(cat.id)}" ${cat.id === d.parentId ? "selected" : ""}>${"   ".repeat(depth)}${e(cat.name)}</option>`
        )
        .join("");
      body = `
        <label class="field">
          <span>Name</span>
          <input id="dlg-name" type="text" maxlength="50" autocomplete="off" value="${e(d.name)}" />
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
      actions += `<button data-action="dlg-save">${d.mode === "create" ? "Anlegen" : "Speichern"}</button>`;
    } else if (d.type === "delete") {
      const c = this._cat(d.id);
      const n = this._data ? this._data.devices.filter((x) => x.category_id === d.id).length : 0;
      const kids = this._children(d.id).length;
      const parent = c && c.parent_id ? this._cat(c.parent_id) : null;
      title = "Kategorie löschen";
      body = `<p>Soll die Kategorie <b>${e(c ? c.name : "")}</b> gelöscht werden?</p>`;
      if (n === 1) body += `<p>Das enthaltene Gerät wird nach „${UNASSIGNED_NAME}“ verschoben.</p>`;
      if (n > 1) body += `<p>Die ${n} enthaltenen Geräte werden nach „${UNASSIGNED_NAME}“ verschoben.</p>`;
      if (kids) {
        const where = parent ? `unter „${e(parent.name)}“` : "zu Hauptkategorien";
        body +=
          kids === 1
            ? `<p>Die Unterkategorie rückt eine Ebene nach oben (${where}) und behält ihre Geräte.</p>`
            : `<p>Die ${kids} Unterkategorien rücken eine Ebene nach oben (${where}) und behalten ihre Geräte.</p>`;
      }
      actions += `<button class="danger" data-action="dlg-delete">Löschen</button>`;
    } else if (d.type === "move") {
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
      title = "Verschieben nach …";
      body = `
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
                  : this._groupLabelHtml(d.view || "categories", { ...t, kind: d.view === "areas" ? "area" : d.view }, DEFAULT_ICON)
              }
            </button>`
            )
            .join("")}
        </div>`;
    } else if (d.type === "ent-labels") {
      // Alle Entitäten eines Geräts mit Häkchen: gehört sie zum Label?
      const dev = this._device(d.deviceId);
      const label = (this._data ? this._data.labels || [] : []).find((l) => l.id === d.labelId);
      const ents = dev ? this._entitiesOf(dev.id) : [];
      title = "Entitäten zuordnen";
      const groups = ENTITY_GROUPS.map(([kind, groupLabel]) => {
        const list = ents
          .filter((x) => this._entityGroup(x) === kind)
          .map((ent) => ({ ent, name: this._entityName(ent, dev) }))
          .sort((a, b) => a.ent.disabled - b.ent.disabled || COLLATOR.compare(a.name, b.name));
        if (!list.length) return "";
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
      body = `
        <div class="add-target">
          <span class="hint">${e(dev ? dev.name : "")} → Label</span>
          ${label ? this._pillHtml({ icon: label.icon, name: label.name, color: label.color }) : ""}
        </div>
        ${ents.length ? `<div class="checks">${groups}</div>` : `<p>Das Gerät hat keine Entitäten.</p>`}`;
      actions += `<button data-action="dlg-ent-labels-save">Übernehmen</button>`;
    } else if (d.type === "labels") {
      // Alle Labels mit Häkchen; Änderungen erst beim Übernehmen.
      // Für ein Gerät (deviceId) oder eine Entität (entityId).
      let who = "";
      if (d.entityId) {
        const ent = ((this._data && this._data.entities) || []).find((x) => x.id === d.entityId);
        const owner = ent ? this._device(ent.device_id) : null;
        who = ent && owner ? `${this._entityName(ent, owner)} · ${owner.name}` : d.entityId;
      } else {
        const dev = this._device(d.deviceId);
        who = dev ? dev.name : "";
      }
      const labels = (this._data ? this._data.labels || [] : []).slice();
      labels.sort((a, b) => COLLATOR.compare(a.name, b.name));
      title = "Labels zuordnen";
      body = `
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
      actions += `<button data-action="dlg-labels-save">Übernehmen</button>`;
    } else if (d.type === "update") {
      ({ title, body, actions } = this._updateDialogParts(d, cancel));
    } else if (d.type === "device-info") {
      const dev = this._device(d.deviceId);
      title = "Geräteinformation bearbeiten";
      const isOwn = (key) =>
        dev && !dev.own && (key === "name" ? dev.renamed : (dev.overridden || []).includes(key));
      body =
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
                <input type="text" maxlength="250" autocomplete="off" data-field="${key}"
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
        }).join("");
      actions += `<button data-action="dlg-info-save">Speichern</button>`;
    } else if (d.type === "add-devices") {
      const v = VIEWS[d.view];
      const group = (this._data ? this._data[d.view] || [] : []).find((g) => g.id === d.groupId);
      title = "Geräte hinzufügen";
      body = `
        <div class="add-target">
          <span class="hint">zu ${e(v.one)}</span>
          ${
            group
              ? this._groupLabelHtml(
                  d.view,
                  { kind: d.view === "areas" ? "area" : d.view, id: group.id, icon: group.icon, picture: group.picture, name: group.name, color: group.color },
                  v.defaultIcon
                )
              : ""
          }
        </div>
        <input id="dlg-search" class="search" type="search" placeholder="Geräte suchen …"
               autocomplete="off" value="${e(d.query)}" />
        <div class="add-list" id="add-list">${this._addListHtml(d)}</div>`;
      actions += `<button id="dlg-add-btn" data-action="dlg-add-devices" ${d.selected.size ? "" : "disabled"}>${this._addBtnText(d)}</button>`;
    } else if (d.type === "new-device") {
      // Neues eigenes Gerät des Device Managers; landet gleich in der Gruppe
      const v = VIEWS[d.view];
      const group = (this._data ? this._data[d.view] || [] : []).find((g) => g.id === d.groupId);
      title = "Neues Gerät";
      body = `
        <div class="add-target">
          <span class="hint">in ${e(v.one)}</span>
          ${
            group
              ? this._groupLabelHtml(
                  d.view,
                  { kind: d.view === "areas" ? "area" : d.view, id: group.id, icon: group.icon, picture: group.picture, name: group.name, color: group.color },
                  v.defaultIcon
                )
              : ""
          }
        </div>
        <label class="field">
          <span>Name</span>
          <input id="dlg-name" type="text" maxlength="250" autocomplete="off" value="${e(d.name)}" />
        </label>
        <label class="field">
          <span>Hersteller</span>
          <input id="dlg-manufacturer" type="text" maxlength="250" autocomplete="off" value="${e(d.manufacturer)}" />
        </label>
        <label class="field">
          <span>Modell</span>
          <input id="dlg-model" type="text" maxlength="250" autocomplete="off" value="${e(d.model)}" />
        </label>
        <p class="hint small">Das Gerät wird in Home Assistant als Gerät des Device Managers angelegt –
          zunächst ohne Entitäten.</p>`;
      actions += `<button data-action="dlg-new-device-save">Anlegen</button>`;
    } else if (d.type === "subarea") {
      // Unterbereich: Kurzname + Icon; in HA heißt er „<Haupt> · <Kurz>“
      const parent = this._area(d.parentId);
      const parentName = parent ? parent.name : "";
      title = d.mode === "create" ? "Neuer Unterbereich" : "Unterbereich bearbeiten";
      body = `
        ${d.mode === "create" ? `<p class="hint">in Bereich „${e(parentName)}“</p>` : ""}
        <label class="field">
          <span>Name</span>
          <input id="dlg-name" type="text" maxlength="50" autocomplete="off" value="${e(d.name)}" />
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
      actions += `<button data-action="dlg-subarea-save">${d.mode === "create" ? "Anlegen" : "Speichern"}</button>`;
    } else if (d.type === "area") {
      // Hauptbereich: Name, Etage, Icon – wird direkt in HA angelegt/geändert
      const floors = this._data ? this._data.floors || [] : [];
      const subs = d.mode === "edit" && this._data ? (this._data.areas || []).filter((a) => a.parent_id === d.id) : [];
      title = d.mode === "create" ? "Neuer Bereich" : "Bereich bearbeiten";
      body = `
        <label class="field">
          <span>Name</span>
          <input id="dlg-name" type="text" maxlength="50" autocomplete="off" value="${e(d.name)}" />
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
      actions += `<button data-action="dlg-area-save">${d.mode === "create" ? "Anlegen" : "Speichern"}</button>`;
    } else if (d.type === "label") {
      // Label: Name, Farbe (Palette wie in HA), Icon – direkt in HA
      title = d.mode === "create" ? "Neues Label" : "Label bearbeiten";
      body = `
        <label class="field">
          <span>Name</span>
          <input id="dlg-name" type="text" maxlength="50" autocomplete="off" value="${e(d.name)}" />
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
      actions += `<button data-action="dlg-label-save">${d.mode === "create" ? "Anlegen" : "Speichern"}</button>`;
    } else if (d.type === "person") {
      // Person: Name/Bild gehören HA, die Farbe speichert der Device Manager
      // und überträgt sie aufs Personen-Label
      const p = this._person(d.id);
      const creating = d.mode === "create";
      title = creating ? "Neue Person" : "Person bearbeiten";
      body = creating
        ? `
        <label class="field">
          <span>Name</span>
          <input id="dlg-name" type="text" maxlength="50" autocomplete="off" value="${e(d.name)}" />
        </label>
        <p class="hint small">Die Person wird in Home Assistant angelegt (ohne Benutzerkonto und
          ohne Geräte-Tracker; beides lässt sich dort unter Einstellungen → Personen ergänzen).</p>`
        : `
        <div class="person-head">
          ${this._groupLabelHtml(
            "persons",
            { kind: "persons", id: d.id, icon: p && p.icon, picture: p && p.picture, name: p ? p.name : "", color: d.color },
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
      actions += `<button data-action="dlg-person-save">${creating ? "Anlegen" : "Speichern"}</button>`;
    } else if (d.type === "label-delete") {
      const l = this._label(d.id);
      const n = this._data ? this._data.devices.filter((x) => (x.labels || []).includes(d.id)).length : 0;
      title = "Label löschen";
      body = `<p>Soll das Label <b>${e(l ? l.name : "")}</b> gelöscht werden?
                Es wird auch in Home Assistant gelöscht.</p>`;
      if (n) body += `<p>${n === 1 ? "Ein Gerät verliert" : `${n} Geräte verlieren`} dadurch dieses Label.</p>`;
      body += `<p class="hint small">Home Assistant entfernt das Label auch von Entitäten, Automationen usw.</p>`;
      actions += `<button class="danger" data-action="dlg-label-delete">Löschen</button>`;
    } else if (d.type === "area-delete") {
      const area = this._area(d.id);
      const subs = this._data ? (this._data.areas || []).filter((a) => a.parent_id === d.id) : [];
      const n = this._data ? this._data.devices.filter((x) => x.area_id === d.id).length : 0;
      title = "Bereich löschen";
      body = `<p>Soll der Bereich <b>${e(area ? area.name : "")}</b> gelöscht werden?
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
      actions += `<button class="danger" data-action="dlg-area-delete">Löschen</button>`;
    } else if (d.type === "subarea-delete") {
      const area = this._area(d.id);
      const parent = area ? this._area(area.parent_id) : null;
      const n = this._data ? this._data.devices.filter((x) => x.area_id === d.id).length : 0;
      title = "Unterbereich löschen";
      body = `<p>Soll der Unterbereich <b>${e(area ? area.short_name || area.name : "")}</b> gelöscht werden?
                Er wird auch in Home Assistant gelöscht.</p>`;
      if (n) {
        body += `<p>${n === 1 ? "Das enthaltene Gerät kommt" : `Die ${n} enthaltenen Geräte kommen`}
                 in den Bereich „${e(parent ? parent.name : "")}“.</p>`;
      }
      actions += `<button class="danger" data-action="dlg-subarea-delete">Löschen</button>`;
    }

    const hasPicker = ["category", "subarea", "area", "label", "person"].includes(d.type);
    this._dialogHost.innerHTML = `
      <div class="overlay" data-action="dlg-backdrop">
        <div class="dialog${hasPicker ? " has-picker" : ""}${d.type === "add-devices" ? " wide" : ""}" role="dialog" aria-modal="true">
          <h2>${title}</h2>
          ${body}
          <p class="error" id="dlg-error"></p>
          <div class="actions">${actions}</div>
        </div>
      </div>`;

    if (hasPicker) this._renderIconField();
    if (d.type === "add-devices") this._updateAddDialog();
    if (d.type === "device-info") this._syncInfoDialog();
    if (d.type === "ent-labels") this._hydrateStateIcons(this._dialogHost);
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
