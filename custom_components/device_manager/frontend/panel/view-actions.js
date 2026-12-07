/**
 * Ansicht umschalten und Aktionen (Zuordnen, Labels, Kategorien verschieben).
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

export const ViewActionsMixin = (Base) => class extends Base {
  // ------------------------------------------------------------ Ansicht umschalten

  _setView(view) {
    if (!VIEWS[view]) return;
    this._view = view;
    this._lsSet(LS_VIEW, view);
    this._showViewMenu(false);
    this._applyViewDefaults();
    this._renderHead();
    this._renderTree();
  }

  /**
   * Feste Vorgabe beim Betreten einer Ansicht: Der Abschnitt ohne Zuordnung
   * („Nicht zugeordnet“, „Ohne Bereich“, „Ohne Label“, „Ohne Person“) ist
   * immer zugeklappt.
   */
  _applyViewDefaults() {
    if (this._view === "categories") {
      // Kategorien merken sich den Zustand im Backend
      if (this._data && !this._data.unassigned_collapsed) {
        this._data.unassigned_collapsed = true;
        this._call({ type: "device_manager/category/collapse", category_id: UNASSIGNED, collapsed: true });
      }
      return;
    }
    const set = this._localCollapsed[this._view];
    if (set && !set.has(UNASSIGNED)) {
      set.add(UNASSIGNED);
      this._saveLocalCollapsed();
    }
  }

  _showViewMenu(show) {
    const menu = this.shadowRoot.getElementById("view-menu");
    const btn = this.shadowRoot.getElementById("view-switch");
    if (!menu) return;
    menu.hidden = !show;
    if (btn) btn.setAttribute("aria-expanded", String(show));
  }

  /** Überschrift und „+“-Knopf an die Ansicht anpassen. */
  _renderHead() {
    const v = VIEWS[this._view];
    const root = this.shadowRoot;
    const title = root.getElementById("view-title");
    if (!title) return;
    title.textContent = v.title;
    root.getElementById("add-text").textContent = v.one;
    root.getElementById("add-btn").title = `Neu: ${v.one}`;
    root.querySelectorAll("#view-menu [data-view]").forEach((b) => {
      b.classList.toggle("current", b.dataset.view === this._view);
    });
    // Knopf zur passenden Verwaltungsseite von HA (nicht bei Kategorien – die gibt es nur hier)
    const page = HA_PAGES[this._view];
    const pageBtn = root.getElementById("ha-page-btn");
    pageBtn.hidden = !page;
    if (page) {
      pageBtn.title = haLinkTitle(v.title);
      pageBtn.setAttribute("aria-label", pageBtn.title);
    }
  }

  /** Zu einer Seite innerhalb von HA wechseln (wie dessen navigate()). */
  _navigate(path) {
    window.history.pushState(null, "", path);
    window.dispatchEvent(new CustomEvent("location-changed", { detail: { replace: false } }));
  }

  /**
   * Hinweis für Aktionen, die es (noch) nicht gibt – derzeit nur Personen
   * anlegen/löschen. Die Aktion wird ignoriert.
   */
  _notSupported(what) {
    this._toast(`Noch nicht unterstützt: ${what}`);
  }

  /** „+“-Knopf oben: neue Gruppe in der aktuellen Ansicht anlegen. */
  _createGroup() {
    if (this._view === "categories") {
      this._openDialog({ type: "category", mode: "create", name: "", icon: "", parentId: null, offer: {}, haLabel: null, color: "" });
    } else if (this._view === "areas") {
      this._openDialog({ type: "area", mode: "create", name: "", icon: "", floorId: "" });
    } else if (this._view === "labels") {
      this._openDialog({ type: "label", mode: "create", name: "", icon: "", color: "" });
    } else {
      // Person wird in HA angelegt (wie unter Einstellungen → Personen)
      this._openDialog({ type: "person", mode: "create", name: "", color: "", icon: "" });
    }
  }

  /** Anzahl Geräte in einer Kategorie samt allen Unterkategorien. */
  _subtreeCount(catId) {
    if (!this._data) return 0;
    return this._data.devices.filter(
      (dev) => dev.category_id && (dev.category_id === catId || this._isDescendant(dev.category_id, catId))
    ).length;
  }

  /** Liegt Kategorie `id` unterhalb von `ancestorId` (Kind, Enkel, …)? */
  _isDescendant(id, ancestorId) {
    let cat = this._cat(id);
    const seen = new Set();
    while (cat && cat.parent_id && !seen.has(cat.id)) {
      if (cat.parent_id === ancestorId) return true;
      seen.add(cat.id);
      cat = this._cat(cat.parent_id);
    }
    return false;
  }

  /**
   * Alle Kategorien in Baum-Reihenfolge mit Tiefe: [{ cat, depth }, …].
   * skipId: diese Kategorie samt Unterbaum weglassen (für die Eltern-Auswahl).
   */
  _flatTree(skipId = null) {
    const out = [];
    const walk = (parentId, depth) => {
      for (const c of this._children(parentId)) {
        if (c.id === skipId) continue;
        out.push({ cat: c, depth });
        walk(c.id, depth + 1);
      }
    };
    walk(null, 0);
    return out;
  }

  // ------------------------------------------------------------ Aktionen

  _toggle(id) {
    if (this._view !== "categories") {
      // Bereiche/Labels: Zustand nur im Browser merken
      const set = this._localCollapsed[this._view];
      if (set.has(id)) set.delete(id);
      else set.add(id);
      this._saveLocalCollapsed();
      this._renderTree();
      return;
    }
    let collapsed;
    if (id === UNASSIGNED) {
      collapsed = this._data.unassigned_collapsed = !this._data.unassigned_collapsed;
    } else {
      const cat = this._cat(id);
      if (!cat) return;
      collapsed = cat.collapsed = !cat.collapsed;
    }
    this._renderTree();
    this._call({ type: "device_manager/category/collapse", category_id: id, collapsed });
  }

  /** Ist in der aktuellen Ansicht irgendein Abschnitt aufgeklappt? */
  _anyExpanded() {
    if (!this._data) return false;
    if (this._view === "categories") {
      return !this._data.unassigned_collapsed || this._data.categories.some((c) => !c.collapsed);
    }
    const set = this._localCollapsed[this._view];
    return !set.has(UNASSIGNED) || this._nodes().some((n) => !set.has(n.id));
  }

  /**
   * Knopf „Alle auf-/zuklappen“ an den Zustand anpassen: Pfeil wie links an
   * den Abschnitten – nach unten = etwas ist offen (Klick klappt alles zu),
   * nach rechts = alles zu (Klick klappt alles auf).
   */
  _renderToggleAll() {
    const btn = this.shadowRoot && this.shadowRoot.getElementById("toggle-all-btn");
    if (!btn) return;
    const open = this._anyExpanded();
    const label = open ? "Alle zuklappen" : "Alle aufklappen";
    btn.title = label;
    btn.setAttribute("aria-label", label);
    btn.querySelector("ha-icon").setAttribute("icon", open ? "mdi:chevron-down" : "mdi:chevron-right");
  }

  /** Alle Ebenen der aktuellen Ansicht auf- (false) oder zuklappen (true). */
  _setAllCollapsed(collapsed) {
    // Zuklappen erfasst alles, Aufklappen lässt den Abschnitt ohne Zuordnung
    // („Nicht zugeordnet“, „Ohne …“) in Ruhe
    if (!this._data) return;
    if (collapsed) {
      // Auch die Unterebenen der Geräte zuklappen (in allen Ansichten):
      // danach ist nirgends mehr etwas teilweise aufgeklappt
      this._open.clear();
      this._inactiveOpen.clear();
      this._lsSet(LS_TREE_OPEN, []);
    }
    if (this._view === "categories") {
      this._data.categories.forEach((c) => (c.collapsed = collapsed));
      if (collapsed) this._data.unassigned_collapsed = true;
      this._renderTree();
      this._call({ type: "device_manager/category/collapse_all", collapsed });
      return;
    }
    // Bereiche/Labels/Personen: nur im Browser gemerkt
    const set = this._localCollapsed[this._view];
    const noneCollapsed = set.has(UNASSIGNED);
    set.clear();
    if (collapsed) {
      this._nodes().forEach((n) => set.add(n.id));
      set.add(UNASSIGNED);
    } else if (noneCollapsed) {
      set.add(UNASSIGNED);
    }
    this._saveLocalCollapsed();
    this._renderTree();
  }

  /** Zugeklappte Gruppen der Ansichten außer Kategorien im Browser merken. */
  _saveLocalCollapsed() {
    const out = {};
    for (const [key, set] of Object.entries(this._localCollapsed)) out[key] = [...set];
    this._lsSet(LS_COLLAPSED, out);
  }

  /** Geräte einer Person zuordnen (personId null = „Ohne Person“; ein Aufruf, einmal speichern). */
  _assignPersonMany(deviceIds, personId) {
    this._reassign("person_id", deviceIds, personId);
  }

  /** Geräte einer Kategorie zuordnen (categoryId null = „Nicht zugeordnet“). */
  _assignMany(deviceIds, categoryId) {
    this._reassign("category_id", deviceIds, categoryId);
  }

  /**
   * Geräte der Gruppe einer Ansicht zuordnen: Bereich setzen, Person oder
   * Kategorie zuordnen bzw. Label hinzufügen (groupId null = „Ohne …“).
   */
  _assignToGroup(view, deviceIds, groupId) {
    if (view === "areas") this._setAreaMany(deviceIds, groupId);
    else if (view === "persons") this._assignPersonMany(deviceIds, groupId);
    else if (view === "labels") this._applyLabelsMany(deviceIds, [groupId], []);
    else this._assignMany(deviceIds, groupId);
  }

  /**
   * Gemeinsamer Weg für Zuordnungen mit genau einem Wert je Gerät:
   * field = "category_id" | "area_id" | "person_id", value null = keine.
   * Zeigt sofort an, speichert, und bietet „Rückgängig“ (stellt je Gerät
   * den vorherigen Wert wieder her).
   */
  _reassign(field, deviceIds, value, undoable = true) {
    const prev = new Map(); // Gerät → vorheriger Wert
    for (const id of deviceIds) {
      const dev = this._device(id);
      if (dev && (dev[field] ?? null) !== value) prev.set(id, dev[field] ?? null);
    }
    if (!prev.size) return;
    const ids = [...prev.keys()];
    ids.forEach((id) => (this._device(id)[field] = value));
    this._renderTree();

    if (field === "category_id") {
      this._call({ type: "device_manager/device/assign", device_ids: ids, category_id: value });
    } else if (field === "area_id") {
      this._call({ type: "device_manager/device/set_area", device_ids: ids, area_id: value });
    } else {
      this._call({ type: "device_manager/device/assign_person", device_ids: ids, person_id: value });
    }

    if (!undoable) return;
    const who = ids.length === 1 ? `„${this._device(ids[0]).name}“` : `${ids.length} Geräte`;
    this._toast(`${who} nach „${this._targetName(field, value)}“ verschoben`, {
      label: "Rückgängig",
      run: () => {
        const byPrev = new Map();
        for (const [id, v] of prev) {
          if (!byPrev.has(v)) byPrev.set(v, []);
          byPrev.get(v).push(id);
        }
        for (const [v, group] of byPrev) this._reassign(field, group, v, false);
      },
    });
  }

  /** Anzeigename eines Zuordnungsziels für Meldungen. */
  _targetName(field, value) {
    if (field === "category_id") return value ? (this._cat(value) || {}).name || "?" : UNASSIGNED_NAME;
    if (field === "area_id") return value ? (this._area(value) || {}).name || "?" : VIEWS.areas.noneName;
    const p = value && this._person(value);
    return value ? (p ? p.name : "?") : VIEWS.persons.noneName;
  }

  /**
   * Bereich von Geräten setzen (areaId null = „Ohne Bereich“). Wird in HA
   * gespeichert. Alle Wege (Drag & Drop, „Verschieben nach …“, Plus-Fenster)
   * laufen hier zusammen.
   */
  _setAreaMany(deviceIds, areaId) {
    this._reassign("area_id", deviceIds, areaId);
  }

  /**
   * Alle Bereiche als Liste in Baum-Reihenfolge: Hauptbereich (alphabetisch),
   * direkt danach seine Unterbereiche (Kurzname, depth 1).
   */
  _areaTree() {
    const areas = this._data ? this._data.areas || [] : [];
    const floors = this._data ? this._data.floors || [] : [];
    const byName = (a, b) => COLLATOR.compare(a.short_name || a.name, b.short_name || b.name);
    const out = [];
    const addMains = (mains, depth) => {
      for (const main of mains.sort(byName)) {
        out.push({ ...main, depth });
        for (const sub of areas.filter((a) => a.parent_id === main.id).sort(byName)) {
          out.push({ ...sub, name: sub.short_name || sub.name, depth: depth + 1 });
        }
      }
    };
    const mains = areas.filter((a) => !a.parent_id);
    if (!floors.length) {
      addMains(mains, 0);
      return out;
    }
    // Wie in der Seitenleiste: Etage (nur Überschrift) → Bereich → Unterbereich
    const known = new Set(floors.map((f) => f.id));
    const groups = [
      ...floors.map((f) => ({ name: f.name, icon: f.icon || "mdi:home-floor-1", items: mains.filter((a) => a.floor_id === f.id) })),
      { name: "Ohne Etage", icon: "mdi:home-off-outline", items: mains.filter((a) => !known.has(a.floor_id)) },
    ];
    for (const g of groups) {
      if (!g.items.length) continue;
      out.push({ id: null, heading: true, name: g.name, icon: g.icon, depth: 0 });
      addMains(g.items, 1);
    }
    return out;
  }

  /** Bereich (Rohdaten vom Backend) nach ID. */
  _area(id) {
    return this._data ? (this._data.areas || []).find((a) => a.id === id) : undefined;
  }

  /** Label (Rohdaten vom Backend) nach ID; Personen-Labels sind dort nicht enthalten. */
  _label(id) {
    return this._data ? (this._data.labels || []).find((l) => l.id === id) : undefined;
  }

  /** Person (von HA, mit unserer Farbe/Icon) nach ID. */
  _person(id) {
    return this._data ? (this._data.persons || []).find((p) => p.id === id) : undefined;
  }

  /**
   * Labels von Geräten ändern: `add` hinzufügen, `remove` entfernen (Label-IDs).
   * Alle Wege (Drag & Drop, Dialog „Labels zuordnen“, Plus-Fenster) laufen hier
   * zusammen. Wird in HA gespeichert; die Meldung bietet „Rückgängig“.
   */
  _applyLabelsMany(deviceIds, add, remove, undoable = true) {
    const devices = deviceIds.map((id) => this._device(id)).filter(Boolean);
    this._changeLabels("device", devices, add, remove, undoable);
  }

  /** Labels an Entitäten hinzufügen/entfernen (Ziehen im Baum, Label-Dialog der Entität). */
  _applyEntityLabels(entityIds, add, remove, undoable = true) {
    const entities = entityIds.map((id) => this._entity(id)).filter(Boolean);
    this._changeLabels("entity", entities, add, remove, undoable);
  }

  /**
   * Gemeinsamer Weg für Labels an Geräten und Entitäten (kind "device" | "entity"):
   * je Element festhalten, was sich wirklich ändert, sofort anzeigen, in HA
   * speichern und „Rückgängig“ anbieten (macht je Element genau das Gegenteil).
   */
  _changeLabels(kind, items, add, remove, undoable) {
    const changes = [];
    for (const item of items) {
      const has = new Set(item.labels || []);
      const a = add.filter((l) => l && l !== UNASSIGNED && !has.has(l));
      const r = remove.filter((l) => l && l !== UNASSIGNED && has.has(l));
      if (a.length || r.length) changes.push({ item, add: a, remove: r });
    }
    if (!changes.length) return;

    // Sofort anzeigen, dann speichern
    for (const c of changes) {
      c.item.labels = [...new Set([...(c.item.labels || []).filter((l) => !c.remove.includes(l)), ...c.add])];
    }
    if (kind === "entity") this._entMulti.clear();
    this._renderTree();
    const ids = changes.map((c) => c.item.id);
    this._call(
      kind === "entity"
        ? { type: "device_manager/entity/set_labels", entity_ids: ids, add, remove }
        : { type: "device_manager/device/set_labels", device_ids: ids, add, remove }
    );

    if (!undoable) return;
    let who = `${changes.length} ${kind === "entity" ? "Entitäten" : "Geräte"}`;
    if (changes.length === 1) {
      const item = changes[0].item;
      const dev = kind === "entity" ? this._device(item.device_id) : item;
      who = `„${kind !== "entity" ? item.name : dev ? this._entityName(item, dev) : item.id}“`;
    }
    this._toast(this._labelChangeText(who, add, remove), {
      label: "Rückgängig",
      run: () => {
        for (const c of changes) this._changeLabels(kind, [c.item], c.remove, c.add, false);
      },
    });
  }

  /** Meldungstext zu einer Label-Änderung („Label „X“ zu „Gerät“ hinzugefügt“ …). */
  _labelChangeText(who, add, remove) {
    const names = (ids) => ids.map((id) => `„${this._labelName(id)}“`).join(", ");
    if (add.length && remove.length) {
      return add.length === 1 && remove.length === 1
        ? `${who} von Label ${names(remove)} nach ${names(add)} verschoben`
        : `Labels von ${who} geändert`;
    }
    if (add.length) return `${add.length === 1 ? "Label" : "Labels"} ${names(add)} zu ${who} hinzugefügt`;
    return `${remove.length === 1 ? "Label" : "Labels"} ${names(remove)} von ${who} entfernt`;
  }

  /**
   * Kategorie verschieben:
   *   mode "into"            → als letzte Unterkategorie von targetId
   *   mode "before"/"after"  → vor/hinter targetId auf dessen Ebene
   *   targetId UNASSIGNED    → als letzte Hauptkategorie
   * Lokal wird genau so umsortiert wie im Backend (store.async_move_category).
   */
  _moveCategory(id, targetId, mode) {
    const cats = this._data.categories;
    const moved = this._cat(id);
    if (!moved) return;
    let parentId = null;
    let index = null; // Position unter den neuen Geschwistern, null = ans Ende
    if (targetId !== UNASSIGNED) {
      const target = this._cat(targetId);
      if (!target) return;
      if (mode === "into") {
        parentId = target.id;
        target.collapsed = false;
      } else {
        parentId = target.parent_id ?? null;
        const siblings = this._children(parentId).filter((c) => c.id !== id);
        index = siblings.indexOf(target) + (mode === "after" ? 1 : 0);
      }
    }

    cats.splice(cats.indexOf(moved), 1);
    moved.parent_id = parentId;
    const siblings = this._children(parentId);
    if (index !== null && index < siblings.length) cats.splice(cats.indexOf(siblings[index]), 0, moved);
    else cats.push(moved);

    this._renderTree();
    this._call({ type: "device_manager/category/move", category_id: id, parent_id: parentId, index });
  }
};
