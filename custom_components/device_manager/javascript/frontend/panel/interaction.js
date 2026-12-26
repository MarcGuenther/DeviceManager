/**
 * Klicks in der Seitenleiste, Mehrfachauswahl, Drag & Drop.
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

export const InteractionMixin = (Base) => class extends Base {
  // ------------------------------------------------------------ Klicks in der Leiste

  _onAsideClick(ev) {
    // Hochkant: Tipp auf die freie Fläche der Kopfzeile klappt den Baum auf/zu
    if (
      this._isPortrait() &&
      ev.target.closest(".aside-head") &&
      !ev.target.closest("button, [data-action], .view-menu")
    ) {
      this._setAsideCollapsed(!this._aside.classList.contains("collapsed"));
      return;
    }
    const actionEl = ev.target.closest("[data-action]");
    if (actionEl) {
      const id = actionEl.dataset.id;
      const action = actionEl.dataset.action;
      const one = VIEWS[this._view].one;
      // Hochkant und eingeklappt: Gruppierung, Hinzufügen und Alle auf/zu
      // klappen den Baum wieder auf und führen dann ihre Funktion aus; der
      // Link zur HA-Seite lässt ihn zu.
      if (
        this._isPortrait() &&
        this._aside.classList.contains("collapsed") &&
        ["view-menu", "group-create", "toggle-all"].includes(action)
      ) {
        this._setAsideCollapsed(false);
      }
      switch (action) {
        case "view-menu": {
          const menu = this.shadowRoot.getElementById("view-menu");
          this._showViewMenu(menu.hidden);
          return;
        }
        case "view-set":
          this._setView(actionEl.dataset.view);
          return;
        case "group-create":
          this._createGroup();
          return;
        case "open-ha-page":
          if (HA_PAGES[this._view]) this._navigate(HA_PAGES[this._view]);
          return;
        case "toggle-all":
          // Ist irgendetwas offen, wird zuerst alles zugeklappt; nur wenn
          // alles zu ist, klappt der Knopf alles auf
          this._setAllCollapsed(this._anyExpanded());
          return;
        case "multi-clear":
          this._clearMulti();
          return;
        case "plus-menu":
          return; // öffnet nur das Menü (per CSS), sonst nichts
        // Unterebenen der Geräte (in allen Ansichten gleich)
        case "node-toggle":
          this._toggleNode(actionEl.dataset.key, actionEl.dataset.def === "1");
          return;
        case "inactive-toggle":
          this._toggleInactive(actionEl.dataset.key);
          return;
        case "entity-open":
          // Strg/⌘-Klick: Entität (ab)wählen; Umschalt-Klick: Bereich wählen –
          // markierte Entitäten zieht man gemeinsam auf ein anderes Gerät
          if (this._entitySelectClick(ev, actionEl.dataset.entity)) return;
          this._moreInfo(actionEl.dataset.entity);
          return;
      }
      // Eintrag im Plus-Menü gewählt → Menü schließen (Fokus weg, sonst bleibt es offen)
      if (actionEl.closest(".plus-menu") && this.shadowRoot.activeElement) {
        this.shadowRoot.activeElement.blur();
      }
      // Bereiche, Labels, Personen: eigene Dialoge je Art. Nur Personen
      // anlegen/löschen ist nicht möglich (die gehören zu HA).
      if (!VIEWS[this._view].editable) {
        const sub = this._view === "areas" ? this._area(id) : null;
        switch (action) {
          case "area-add-sub":
            this._openDialog({ type: "subarea", mode: "create", parentId: id, name: "", icon: "", color: "" });
            return;
          case "cat-edit":
            if (sub && sub.parent_id) {
              this._openDialog({
                type: "subarea",
                mode: "edit",
                id,
                parentId: sub.parent_id,
                name: sub.short_name,
                icon: sub.icon || "",
                color: sub.color || "",
              });
            } else if (sub) {
              this._openDialog({ type: "area", mode: "edit", id, name: sub.name, icon: sub.icon || "", floorId: sub.floor_id || "" });
            } else if (this._view === "labels" && this._label(id)) {
              const l = this._label(id);
              this._openDialog({
                type: "label",
                mode: "edit",
                id,
                name: l.name,
                icon: l.icon || "",
                color: l.color || "",
                description: l.description || "",
              });
            } else if (this._view === "persons") {
              const p = this._person(id);
              if (p) this._openDialog({ type: "person", id, color: p.color || "", icon: p.own_icon || "" });
            } else {
              this._notSupported(`${one} bearbeiten`);
            }
            return;
          case "cat-delete":
            if (sub && sub.parent_id) this._openDialog({ type: "subarea-delete", id });
            else if (sub) this._openDialog({ type: "area-delete", id, deleteSubs: true });
            else if (this._view === "labels" && this._label(id)) this._openDialog({ type: "label-delete", id });
            else this._notSupported(`${one} löschen`);
            return;
          case "group-add-devices":
            if (actionEl.getAttribute("aria-disabled") === "true") return; // Grund steht im Tooltip
            this._openDialog({ type: "add-devices", view: this._view, groupId: id, selected: new Set(), query: "" });
            return;
          case "dev-labels": {
            const dev = this._device(id);
            if (dev) this._openDialog({ type: "labels", deviceId: id, selected: new Set(dev.labels || []) });
            return;
          }
          case "dev-ent-labels": {
            // Entitäten des Geräts per Häkchen dem Label zuordnen, unter dem es steht
            const labelId = actionEl.dataset.label;
            const ents = this._entitiesOf(id);
            if (!this._device(id) || !labelId) return;
            this._openDialog({
              type: "ent-labels",
              deviceId: id,
              labelId,
              selected: new Set(ents.filter((x) => (x.labels || []).includes(labelId)).map((x) => x.id)),
            });
            return;
          }
        }
      }
      switch (action) {
        case "cat-add-child":
          this._openDialog({ type: "category", mode: "create", name: "", icon: "", parentId: id, offer: {}, haLabel: null, color: "" });
          return;
        case "group-new-device":
          this._openDialog({ type: "new-device", view: this._view, groupId: id, name: "", manufacturer: "", model: "", entryType: "" });
          return;
        case "ent-labels": {
          // Label-Dialog einer Entität (Häkchen wie beim Gerät)
          const ent = this._entity(actionEl.dataset.entity);
          if (ent) this._openDialog({ type: "labels", entityId: ent.id, selected: new Set(ent.labels || []) });
          return;
        }
        case "cat-edit": {
          const c = this._cat(id);
          if (c) {
            this._openDialog({
              type: "category",
              mode: "edit",
              id,
              name: c.name,
              icon: c.icon,
              parentId: c.parent_id ?? null,
              offer: { ...(c.offer || {}) },
              haLabel: c.ha_label ?? null,
              color: c.color || "",
            });
          }
          return;
        }
        case "cat-delete":
          this._openDialog({ type: "delete", id });
          return;
        case "cat-toggle":
          this._toggle(id);
          return;
        case "dev-move":
          this._openDialog({ type: "move", deviceId: id, view: this._view });
          return;
        case "reload":
          this._load();
          return;
      }
    }
    const devEl = ev.target.closest("[data-device]");
    if (devEl) this._onDeviceClick(devEl.dataset.device, ev);
  }

  /**
   * Klick auf ein Gerät:
   *   normal       → nur dieses Gerät, rechts seine Seite
   *   Strg/Cmd     → zur Mehrfachauswahl hinzufügen bzw. daraus entfernen
   *   Shift        → alle Geräte zwischen dem zuletzt geklickten und diesem
   * Markierte Geräte zieht man gemeinsam (siehe _onDragStart).
   */
  _onDeviceClick(id, ev) {
    if (ev.ctrlKey || ev.metaKey) {
      if (!this._multi.size && this._selected) this._multi.add(this._selected);
      if (this._multi.has(id)) this._multi.delete(id);
      else this._multi.add(id);
      this._anchor = id;
      this._renderTree();
      return;
    }
    if (ev.shiftKey && (this._anchor || this._selected)) {
      // Reihenfolge wie angezeigt (jedes Gerät nur einmal, auch bei Labels)
      const order = [...new Set([...this._tree.querySelectorAll("[data-device]")].map((n) => n.dataset.device))];
      const a = order.indexOf(this._anchor || this._selected);
      const b = order.indexOf(id);
      if (a >= 0 && b >= 0) {
        this._multi = new Set(order.slice(Math.min(a, b), Math.max(a, b) + 1));
        this._renderTree();
        return;
      }
    }
    this._multi.clear();
    this._anchor = id;
    this._selected = id;
    this._mainMode = null; // Geräteseite statt Übersicht
    this._renderTree();
    this._renderMain();
    // Hochkant: Baum wegklappen, damit das Gerät zu sehen ist
    if (this._isPortrait()) this._setAsideCollapsed(true);
  }

  _clearMulti() {
    if (!this._multi.size) return;
    this._multi.clear();
    this._renderTree();
  }

  // ------------------------------------------------------------ Drag & Drop
  // HTML5-Drag&Drop: dragstart (Quelle) → dragover (Ziel, preventDefault = "hier
  // darf abgelegt werden") → drop (Ziel) → dragend (Quelle).

  _onDragStart(ev) {
    const el = this._el(ev);
    // Entität aus dem aufgeklappten Gerät (Baum) oder von der Geräteseite:
    // auf ein anderes Gerät oder auf eine Kategoriegruppe des eigenen Geräts ziehen
    const pageRow = el && el.closest('.dp-row[data-dp="entity"]');
    const entRow = (el && el.closest("li.ent[data-entity]")) || pageRow;
    if (entRow) {
      const id = entRow.dataset.entity;
      // Teil der Mehrfachauswahl (nur im Baum) → alle markierten Entitäten ziehen
      const ids = !pageRow && this._entMulti.has(id) && this._entMulti.size > 1 ? [...this._entMulti] : [id];
      const from = new Map(); // Entität → bisheriges Gerät (für Rückgängig)
      for (const eid of ids) {
        const ent = this._entity(eid);
        if (ent) from.set(eid, ent.device_id);
      }
      if (!from.size) return;
      // Label-Ansicht: Label, unter dem gezogen wird (für „Verschieben“/„Ohne Label“)
      const sec = entRow.closest("section.cat");
      const fromLabel = this._view === "labels" && sec && sec.dataset.cat !== UNASSIGNED ? sec.dataset.cat : null;
      this._drag = { kind: "entity", id, ids: [...from.keys()], from, fromLabel };
      // Kategorie ändern: nur innerhalb des Geräts, in dem gezogen wird – im Baum
      // genau dieser aufgeklappte Abschnitt, sonst die Geräteseite
      const devIds = new Set(from.values());
      const scope = pageRow ? this._main : entRow.closest("li.dev-tree");
      if (devIds.size === 1 && scope) {
        this._drag.targets = this._categoryTargets([...from.keys()].map((x) => this._entity(x)));
        this._drag.scope = scope;
      }
      ev.dataTransfer.effectAllowed = "move";
      ev.dataTransfer.setData("text/plain", id);
      requestAnimationFrame(() => {
        if (pageRow) pageRow.classList.add("dragging");
        for (const row of this._tree.querySelectorAll("li.ent[data-entity]")) {
          if (from.has(row.dataset.entity)) row.classList.add("dragging");
        }
        if (this._drag && this._drag.scope) this._showCategoryTargets(this._drag);
      });
      return;
    }
    if (el && this._main.contains(el)) return; // rechts zieht man nur Entitäten
    const dev = el && el.closest("[data-device]");
    const head = el && el.closest(".cat-head[draggable]");
    const source = dev || head;
    if (!source) return;
    // from: Gruppe, aus der das Gerät gezogen wird (bei Labels entscheidend,
    // weil dasselbe Gerät unter mehreren Labels steht).
    // ids: Ist das Gerät Teil der Mehrfachauswahl, werden alle markierten gezogen.
    if (dev) {
      const id = dev.dataset.device;
      const ids = this._multi.has(id) && this._multi.size > 1 ? [...this._multi] : [id];
      this._drag = { kind: "device", id, ids, from: dev.closest("section.cat").dataset.cat };
    } else {
      // In der Bereichs-Ansicht zieht man Bereiche, sonst Kategorien
      this._drag = { kind: VIEWS[this._view].kind, id: head.dataset.id };
    }
    // Labels: Ziehen fügt hinzu (Kopieren), Shift+Ziehen verschiebt
    ev.dataTransfer.effectAllowed = dev && this._view === "labels" ? "copyMove" : "move";
    ev.dataTransfer.setData("text/plain", this._drag.id);
    requestAnimationFrame(() => source.classList.add("dragging"));
  }

  /** Wohin würde das gezogene Element jetzt fallen? null = nirgendwohin. */
  _dropInfo(ev) {
    if (!this._drag) return null;
    const el = this._el(ev);
    if (this._drag.kind === "entity") {
      // Kategoriegruppe des Geräts, in dem gezogen wird (gesperrte = kein Ziel)
      const group = el && el.closest("[data-ent-group]");
      if (group && this._drag.scope && this._drag.scope.contains(group)) {
        const kind = group.dataset.entGroup;
        return this._drag.targets.has(kind) ? { section: group, targetId: kind, mode: "into", op: "ent-category" } : null;
      }
      if (this._drag.scope === this._main && this._main.contains(el)) return null; // übrige Geräteseite
      // Ziel: eine Gerätezeile – oder die aufgeklappte Entitätsliste darunter
      const tree = el && el.closest("li.dev-tree");
      const devLi = (el && el.closest("li.device")) || (tree && tree.previousElementSibling);
      if (devLi && devLi.matches("li.device[data-device]")) {
        const targetId = devLi.dataset.device;
        // Nur, wenn sich für mindestens eine Entität etwas ändert
        if (![...this._drag.from.values()].some((dev) => dev !== targetId)) return null;
        return { section: devLi, targetId, mode: "into", op: "entity" };
      }
      // Label-Ansicht: übrige Fläche einer Label-Gruppe = Label der Entitäten
      if (this._view !== "labels") return null;
      const section = el && el.closest("section.cat");
      if (!section) return null;
      const targetId = section.dataset.cat;
      const ents = this._drag.ids.map((id) => this._entity(id)).filter(Boolean);
      const has = (x, l) => (x.labels || []).includes(l);
      const fromLabel = this._drag.fromLabel;
      if (targetId === UNASSIGNED) {
        // „Ohne Label“: das Label entfernen, unter dem gezogen wurde
        return fromLabel && ents.some((x) => has(x, fromLabel))
          ? { section, targetId, mode: "into", op: "ent-unlabel" }
          : null;
      }
      if (!ents.some((x) => !has(x, targetId))) return null; // haben es alle schon
      // Umschalt: verschieben (Quell-Label weg), sonst hinzufügen
      const op = ev.shiftKey && fromLabel && fromLabel !== targetId ? "ent-move" : "ent-add";
      return { section, targetId, mode: "into", op };
    }
    if (this._drag.kind === "device") {
      // Auf ein anderes Gerät (Zeile oder seine Entitätsliste): zusammenfassen
      const tree = el && el.closest("li.dev-tree");
      const devLi = (el && el.closest("li.device")) || (tree && tree.previousElementSibling);
      if (devLi && devLi.matches("li.device[data-device]")) {
        const targetId = devLi.dataset.device;
        if (this._drag.ids.includes(targetId)) return null;
        return { section: devLi, targetId, mode: "into", op: "merge" };
      }
    }
    const section = el && el.closest("section.cat");
    if (!section) return null;
    const targetId = section.dataset.cat;

    const targetKind = section.dataset.kind;

    if (this._drag.kind === "device") {
      if (targetKind === "floor") return null; // Geräte gehören in Bereiche, nicht Etagen
      const devs = this._drag.ids.map((id) => this._device(id)).filter(Boolean);
      if (!devs.length) return null;
      const nodeIds = new Set(this._nodes().map((n) => n.id));
      const from = this._drag.from;
      // Bei Mehrfachauswahl gilt: erlaubt, wenn sich für mindestens ein Gerät etwas ändert
      const any = (fn) => devs.some((d) => fn(this._groupIds(d, nodeIds)));

      if (this._view === "labels") {
        // Auf „Ohne Label“: das Label entfernen, aus dem gezogen wurde
        if (targetId === UNASSIGNED) {
          return from === UNASSIGNED || !any((cur) => cur.includes(from))
            ? null
            : { section, targetId, mode: "into", op: "unlabel" };
        }
        if (!any((cur) => !cur.includes(targetId))) return null; // haben das Label alle schon
        // Shift: verschieben (Quell-Label entfernen), sonst nur hinzufügen
        const op = ev.shiftKey && from !== UNASSIGNED ? "move" : "add";
        return { section, targetId, mode: "into", op };
      }

      const changes = any((cur) =>
        targetId === UNASSIGNED ? cur.length > 0 : !cur.includes(targetId)
      );
      return changes ? { section, targetId, mode: "into", op: "move" } : null;
    }

    if (this._drag.kind === "area") return this._areaDropInfo(section, targetId, targetKind);

    // Kategorie verschieben. Nicht in sich selbst oder den eigenen Unterbaum.
    if (targetId === this._drag.id || this._isDescendant(targetId, this._drag.id)) return null;
    if (targetId === UNASSIGNED) return { section, targetId, mode: "before" }; // = ans Ende
    // Oberes Viertel des Kopfes: davor; unteres Viertel: dahinter;
    // Mitte des Kopfes oder Inhalt darunter: hinein (als Unterkategorie).
    // Leere Kategorien stehen immer alphabetisch am Ende; „davor/dahinter“
    // hätte dort keine sichtbare Wirkung → nur „hinein“ anbieten.
    if (this._subtreeCount(targetId) === 0) return { section, targetId, mode: "into" };
    const head = section.querySelector(".cat-head").getBoundingClientRect();
    const y = ev.clientY;
    let mode = "into";
    if (y < head.top + head.height * 0.25) mode = "before";
    else if (y >= head.top + head.height * 0.75 && y <= head.bottom) mode = "after";
    return { section, targetId, mode };
  }

  /**
   * Bereichskopf gezogen. Erlaubte Ziele:
   *   Hauptbereich      → wird dessen Unterbereich (nur ohne eigene Unterbereiche)
   *   Etage             → wird Hauptbereich auf dieser Etage
   *   „Ohne Etage“      → wird Hauptbereich ohne Etage
   *   „Ohne Bereich“    → wird Hauptbereich (nur wenn es in HA keine Etagen gibt)
   */
  _areaDropInfo(section, targetId, targetKind) {
    const area = this._area(this._drag.id);
    if (!area || targetId === area.id) return null;
    const hasSubs = (this._data.areas || []).some((a) => a.parent_id === area.id);

    if (targetKind === "floor") {
      // Hauptbereich schon auf dieser Etage → nichts zu tun
      if (!area.parent_id && floorNodeId(area.floor_id) === targetId) return null;
      return { section, targetId, mode: "into", op: "floor" };
    }
    if (targetKind === "area") {
      const target = this._area(targetId);
      if (!target || target.parent_id || hasSubs || area.parent_id === targetId) return null;
      return { section, targetId, mode: "into", op: "sub" };
    }
    if (targetId === UNASSIGNED && area.parent_id && !(this._data.floors || []).length) {
      return { section, targetId, mode: "into", op: "main" };
    }
    return null;
  }

  /** Bereich nach dem Ablegen umhängen (schreibt in HA). */
  async _moveArea(areaId, info) {
    const msg = { type: "device_manager/area/move", area_id: areaId, parent_id: null };
    if (info.op === "sub") msg.parent_id = info.targetId;
    if (info.op === "floor") msg.floor_id = info.targetId === FLOOR_NONE ? null : info.targetId.slice("floor:".length);
    if (info.op === "sub") {
      this._localCollapsed.areas.delete(info.targetId); // Ziel aufklappen
      this._saveLocalCollapsed();
    }
    await this._call(msg);
    this._load();
  }

  _onDragOver(ev) {
    const info = this._dropInfo(ev);
    this._markDrop(info);
    if (info) {
      ev.preventDefault();
      // Mauszeiger: „+“ beim Hinzufügen eines Labels, sonst Verschieben
      ev.dataTransfer.dropEffect = info.op === "add" || info.op === "ent-add" ? "copy" : "move";
    }
  }

  _onDragLeave(ev) {
    const to = ev.relatedTarget;
    if (!to || !(this._aside.contains(to) || this._main.contains(to))) this._markDrop(null);
  }

  _onDrop(ev) {
    const info = this._dropInfo(ev);
    const drag = this._drag;
    this._endDrag();
    if (!info || !drag) return;
    ev.preventDefault();
    const target = info.targetId === UNASSIGNED ? null : info.targetId;
    if (drag.kind === "entity" && info.op === "ent-category") {
      this._setEntityCategory(drag.ids, drag.targets.get(info.targetId));
    } else if (drag.kind === "entity" && info.op === "ent-add") {
      this._applyEntityLabels(drag.ids, [info.targetId], []);
    } else if (drag.kind === "entity" && info.op === "ent-move") {
      this._applyEntityLabels(drag.ids, [info.targetId], [drag.fromLabel]);
    } else if (drag.kind === "entity" && info.op === "ent-unlabel") {
      this._applyEntityLabels(drag.ids, [], [drag.fromLabel]);
    } else if (drag.kind === "entity") {
      this._moveEntities(drag.from, info.targetId);
    } else if (drag.kind === "area") {
      this._moveArea(drag.id, info);
    } else if (drag.kind === "device" && info.op === "merge") {
      this._mergeDevices(drag.ids, info.targetId);
    } else if (drag.kind === "device" && this._view === "labels") {
      if (info.op === "add") this._applyLabelsMany(drag.ids, [info.targetId], []);
      else if (info.op === "move") this._applyLabelsMany(drag.ids, [info.targetId], [drag.from]);
      else this._applyLabelsMany(drag.ids, [], [drag.from]); // auf „Ohne Label“
    } else if (drag.kind === "device") {
      this._assignToGroup(this._view, drag.ids, target);
    } else {
      this._moveCategory(drag.id, info.targetId, info.mode);
    }
  }

  /**
   * Entitäten einem anderen Gerät zuordnen (Überschreib-Mechanik im Backend).
   * from: Map Entität → bisheriges Gerät. Sofort im Baum anzeigen;
   * „Rückgängig“ schiebt jede an ihr bisheriges Gerät zurück.
   */
  async _moveEntities(from, toId, undoable = true) {
    const ids = [...from.keys()].filter((id) => from.get(id) !== toId);
    if (!ids.length) return;
    for (const id of ids) {
      const ent = this._entity(id);
      if (ent) ent.device_id = toId;
    }
    this._entsByDev = null;
    this._entMulti.clear();
    this._open.add(`d:${toId}`); // Ziel aufklappen, damit man sie sieht
    this._lsSet(LS_TREE_OPEN, [...this._open]);
    this._renderTree();
    const res = await this._call({ type: "device_manager/entity/move", entity_ids: ids, device_id: toId });
    if (res === undefined) return; // Fehler: _call zeigt die Meldung und lädt neu
    this._load();
    if (!undoable) return;
    const to = this._device(toId);
    let what = `${ids.length} Entitäten`;
    if (ids.length === 1) {
      const ent = this._entity(ids[0]);
      what = `„${ent && to ? this._entityName(ent, to) : ids[0]}“`;
    }
    this._toast(`${what} nach „${to ? to.name : "?"}“ verschoben`, {
      label: "Rückgängig",
      run: () => {
        // je bisherigem Gerät ein Aufruf (ohne neue Rückgängig-Meldung)
        const byDev = new Map();
        for (const id of ids) {
          const dev = from.get(id);
          if (!dev) continue;
          if (!byDev.has(dev)) byDev.set(dev, new Map());
          byDev.get(dev).set(id, toId);
        }
        for (const [dev, back] of byDev) this._moveEntities(back, dev, false);
      },
    });
  }

  /**
   * Geräte zusammenfassen (Gerät auf ein anderes gezogen): alle Entitäten der
   * Quellgeräte gehören künftig zum Ziel, auch später neu angelegte. Die
   * Quellgeräte bleiben leer in HA und verschwinden aus dem Baum; trennen
   * lässt sich das per „Rückgängig“ oder in der ⇄-Übersicht.
   */
  async _mergeDevices(ids, targetId) {
    const to = this._device(targetId);
    const srcs = ids.map((id) => this._device(id)).filter((d) => d && d.id !== targetId);
    if (!to || !srcs.length) return;
    const one = srcs.length === 1;
    const names = srcs.map((d) => `„${d.name}“`).join(", ");
    if (
      !confirm(
        `${names} in „${to.name}“ zusammenfassen?\n\n` +
          `Alle Entitäten wandern zu „${to.name}“ – auch solche, die die Integration später neu anlegt. ` +
          `${one ? "Das Quellgerät bleibt" : "Die Quellgeräte bleiben"} leer in Home Assistant bestehen ` +
          `und ${one ? "wird" : "werden"} im Baum nicht mehr angezeigt. Trennen lässt sich das in der ⇄-Übersicht.`
      )
    ) return;
    const res = await this._call({
      type: "device_manager/device/merge",
      source_ids: srcs.map((d) => d.id),
      target_id: targetId,
    });
    if (res === undefined) return; // Fehler: _call zeigt die Meldung
    this._multi.clear();
    this._open.add(`d:${targetId}`); // Ziel aufklappen
    this._lsSet(LS_TREE_OPEN, [...this._open]);
    await this._load();
    this._toast(`${one ? names : `${srcs.length} Geräte`} in „${to.name}“ zusammengefasst`, {
      label: "Rückgängig",
      run: async () => {
        for (const d of srcs) {
          if ((await this._call({ type: "device_manager/device/unmerge", device_id: d.id })) === undefined) return;
        }
        this._load();
      },
    });
  }

  /**
   * Eigenes Gerät löschen (Mülleimer auf der Geräteseite). Hierher verschobene
   * oder zusammengeführte Entitäten kehren zu ihrem ursprünglichen Gerät zurück.
   */
  async _deleteOwnDevice(deviceId) {
    const dev = this._device(deviceId);
    if (!dev || !dev.own) return;
    const count = this._entitiesOf(deviceId).length;
    if (
      !confirm(
        `Gerät „${dev.name}“ löschen?\n\n` +
          (count
            ? `${count === 1 ? "Die Entität kehrt" : `Die ${count} Entitäten kehren`} zu ihrem ursprünglichen Gerät zurück. `
            : "") +
          "Kategorie, Person und Beschreibung des Geräts gehen verloren. Das lässt sich nicht rückgängig machen."
      )
    ) return;
    if ((await this._call({ type: "device_manager/device/delete", device_id: deviceId })) === undefined) return;
    await this._load(); // schließt Tab und Geräteseite des gelöschten Geräts
    this._toast(`Gerät „${dev.name}“ gelöscht`);
  }

  async _unmergeDevice(deviceId) {
    if ((await this._call({ type: "device_manager/device/unmerge", device_id: deviceId })) === undefined) return;
    this._load(); // lädt die offene Übersicht mit
  }

  /**
   * Strg/⌘- bzw. Umschalt-Klick auf eine Entität: Mehrfachauswahl.
   * true = Klick verbraucht; false = normaler Klick (Auswahl wird aufgehoben).
   */
  _entitySelectClick(ev, id) {
    if (ev.ctrlKey || ev.metaKey) {
      if (this._entMulti.has(id)) this._entMulti.delete(id);
      else this._entMulti.add(id);
      this._entAnchor = id;
      this._renderTree();
      return true;
    }
    if (ev.shiftKey && this._entAnchor) {
      // Reihenfolge wie angezeigt
      const order = [...this._tree.querySelectorAll("li.ent[data-entity]")].map((n) => n.dataset.entity);
      const a = order.indexOf(this._entAnchor);
      const b = order.indexOf(id);
      if (a >= 0 && b >= 0) {
        this._entMulti = new Set(order.slice(Math.min(a, b), Math.max(a, b) + 1));
        this._renderTree();
        return true;
      }
    }
    if (this._entMulti.size) {
      this._entMulti.clear();
      this._renderTree();
    }
    this._entAnchor = id;
    return false;
  }

  // ------------------------------------------------------------ Entitätskategorie
  // Gruppen wie auf der Geräteseite von HA: Konfiguration und Diagnose sind die
  // Kategorie der Entität; ohne Kategorie entscheidet die Domäne (Steuerelemente,
  // Sensoren, Ereignisse). Eine Entität kann also nur in ihre Domänengruppe,
  // nach Konfiguration oder nach Diagnose.

  /**
   * Erlaubte Kategoriegruppen für gezogene Entitäten: Map Gruppe → Kategorie
   * (null = keine). Erlaubt ist eine Gruppe, die für alle passt und für
   * mindestens eine etwas ändert.
   */
  _categoryTargets(ents) {
    const targets = new Map();
    const list = ents.filter(Boolean);
    for (const [kind] of ENTITY_GROUPS) {
      const category = kind === "config" || kind === "diagnostic" ? kind : null;
      const fits = list.every((x) => category !== null || this._naturalGroup(x) === kind);
      const changes = list.some((x) => this._entityGroup(x) !== kind);
      if (fits && changes) targets.set(kind, category);
    }
    return targets;
  }

  /**
   * Beim Ziehen im Gerät zeigen, wohin die Entität darf: gesperrte Gruppen
   * grau, erlaubte, die es noch nicht gibt, als schemenhafte Gruppe.
   * Schemenhafte Gruppen kommen ans Ende, untereinander in der üblichen
   * Reihenfolge: So rutscht keine vorhandene Gruppe weg, während man auf sie
   * zielt. Den sortierten Platz bekommt die Gruppe erst mit Inhalt.
   */
  _showCategoryTargets({ scope, targets }) {
    const page = scope === this._main;
    const list = page ? null : scope.querySelector(":scope > ul.node-list");
    if (!page && !list) return;
    const groups = [...(page ? scope.querySelectorAll(".dp-card[data-ent-group]") : list.querySelectorAll(":scope > li[data-ent-group]"))];
    for (const group of groups) {
      if (!targets.has(group.dataset.entGroup)) group.classList.add("cat-blocked");
    }
    // Geräteseite ohne Gruppenkarte: kein Platz für eine schemenhafte Karte
    if (page && !groups.length) return;
    let last = groups[groups.length - 1] || null;
    for (const [kind, label, icon] of ENTITY_GROUPS) {
      if (!targets.has(kind) || groups.some((g) => g.dataset.entGroup === kind)) continue;
      const ghost = this._ghostGroup(kind, label, icon, page);
      if (last) last.after(ghost);
      else list.append(ghost);
      last = ghost;
    }
  }

  /** Schemenhafte Gruppe (Baum: Überschrift, Geräteseite: Karte), nur während des Ziehens. */
  _ghostGroup(kind, label, icon, page) {
    const e = (v) => this._escape(v);
    const tpl = document.createElement("template");
    tpl.innerHTML = page
      ? `<div class="dp-card ghost-group" data-ent-group="${e(kind)}">
           <div class="dp-card-head"><span>${e(label)}</span></div>
           <p class="dp-empty">Hierher ziehen</p>
         </div>`
      : `<li class="node ghost-group" style="--lvl:1" data-ent-group="${e(kind)}">
           <div class="node-row node-head">
             <ha-icon class="node-chev" icon="mdi:chevron-right"></ha-icon>
             <ha-icon class="node-icon" icon="${e(icon)}"></ha-icon>
             <span class="node-label">${e(label)}</span>
           </div>
         </li>`;
    return tpl.content.firstElementChild;
  }

  /**
   * Kategorie der Entitäten setzen (null = keine). Sofort anzeigen;
   * „Rückgängig“ setzt jede auf ihre bisherige Kategorie zurück.
   */
  async _setEntityCategory(ids, category, undoable = true) {
    const before = new Map(); // Entität → bisherige Kategorie
    for (const id of ids) {
      const ent = this._entity(id);
      if (!ent || (ent.category ?? null) === category) continue;
      before.set(id, ent.category ?? null);
      ent.category = category;
    }
    if (!before.size) return;
    const changed = [...before.keys()];
    this._renderTree();
    if (this._ownFor) this._renderMain();
    const res = await this._call({ type: "device_manager/entity/set_category", entity_ids: changed, category });
    if (res === undefined) return; // Fehler: _call zeigt die Meldung und lädt neu
    this._load();
    if (!undoable) return;
    const first = this._entity(changed[0]);
    const group = first ? ENTITY_GROUPS.find(([kind]) => kind === this._entityGroup(first)) : null;
    let what = `${changed.length} Entitäten`;
    if (changed.length === 1 && first) {
      const dev = this._device(first.device_id);
      what = `„${dev ? this._entityName(first, dev) : first.id}“`;
    }
    this._toast(`${what} nach „${group ? group[1] : "?"}“ verschoben`, {
      label: "Rückgängig",
      run: () => {
        const byCategory = new Map();
        for (const [id, old] of before) {
          if (!byCategory.has(old)) byCategory.set(old, []);
          byCategory.get(old).push(id);
        }
        for (const [old, back] of byCategory) this._setEntityCategory(back, old, false);
      },
    });
  }

  /** Aufräumen nach dem Ziehen (wird von drop und dragend aufgerufen). */
  _endDrag() {
    this._drag = null;
    this._markDrop(null);
    this.shadowRoot.querySelectorAll(".dragging").forEach((n) => n.classList.remove("dragging"));
    this.shadowRoot.querySelectorAll(".ghost-group").forEach((n) => n.remove());
    this.shadowRoot.querySelectorAll(".cat-blocked").forEach((n) => n.classList.remove("cat-blocked"));
    if (this._reloadPending) {
      this._reloadPending = false;
      this._load();
    }
  }

  /** Ablageziel hervorheben. */
  _markDrop(info) {
    const section = info ? info.section : null;
    const cls = info ? `drop-${info.mode}` : null;
    if (this._marked && (this._marked !== section || this._markedCls !== cls)) {
      this._marked.classList.remove("drop-into", "drop-before", "drop-after");
    }
    if (section) section.classList.add(cls);
    this._marked = section;
    this._markedCls = cls;
  }
};
