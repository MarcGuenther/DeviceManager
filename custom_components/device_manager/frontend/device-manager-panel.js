/**
 * Device Manager Panel
 *
 * Links eine Seitenleiste mit allen Geräten, gruppiert nach Kategorien,
 * Bereichen, Labels oder Personen; rechts die Geräteseite von Home Assistant.
 *
 * Kategorien bilden einen Baum (Feld parent_id). Unterkategorien entstehen über
 * den Plus-Knopf einer Kategorie, über „Übergeordnete Kategorie“ im
 * Bearbeiten-Dialog oder per Drag & Drop auf die Mitte eines Kategorie-Kopfes.
 *
 * Eine "Webkomponente": Home Assistant erzeugt dieses Element, sobald du in
 * der Seitenleiste auf "Device Manager" klickst, und übergibt ihm die Eigenschaften
 * `hass` (Verbindung zu Home Assistant), `narrow` (Handy-Ansicht) und `panel`.
 *
 * Kein Build-Schritt nötig: Diese Datei wird direkt im Browser ausgeführt.
 *
 * Aufbau:
 *   _renderShell()   einmalig: Styles, Kopfzeile, linke Leiste, rechter Bereich
 *   _renderTree()    linke Leiste: Gruppen mit Geräten (bei jeder Änderung neu).
 *                    Gruppiert wird nach Kategorien, Bereichen, Labels oder
 *                    Personen (VIEWS).
 *   _renderMain()    rechter Bereich: eingebettete Geräteseite von HA
 *   _renderDialog()  alle Dialoge (Kategorie, Bereich, Unterbereich, Label,
 *                    Person, Löschen, Verschieben, Geräte hinzufügen)
 *
 * Änderungen werden sofort lokal angezeigt ("optimistisch") und dann ans Backend
 * geschickt. Schlägt das fehl, wird neu geladen. Nach jeder Änderung feuert das
 * Backend das Event "device_manager_updated"; darauf laden alle offenen Panels neu.
 */

const UNASSIGNED = "unassigned"; // muss zu UNASSIGNED_ID in const.py passen
const UNASSIGNED_NAME = "Nicht zugeordnet";
const UNASSIGNED_ICON = "mdi:inbox";
const DEFAULT_ICON = "mdi:folder";
const EVENT_UPDATED = "device_manager_updated";

/**
 * Die Seitenleiste kann Geräte auf vier Arten gruppieren (Umschalter oben links):
 *   categories  eigene Kategorien des Device Managers (Baum, voll bearbeitbar)
 *   areas       Bereiche von Home Assistant. Bereiche anlegen/ändern/löschen,
 *               Unterbereiche („Schlafzimmer · Bett links“, eine Ebene) und
 *               Geräte zuordnen schreiben in HA.
 *   labels      Labels von Home Assistant. Anlegen, ändern, löschen und
 *               zuordnen schreiben in HA. Ein Gerät kann mehrere Labels haben
 *               und erscheint dann mehrfach.
 *   persons     Personen von Home Assistant; die Zuordnung (eine Person je
 *               Gerät) speichert der Device Manager selbst und spiegelt sie
 *               als Label in HA (diese Labels fehlen in der Label-Ansicht)
 *               Personen selbst anlegen/löschen geht nicht (gehören zu HA),
 *               bearbeiten lässt sich nur ihre Farbe.
 * `editable: true` gibt es nur bei Kategorien: Die Gruppenköpfe lassen sich
 * ziehen (umsortieren/umhängen) und haben den Knopf „Unterkategorie anlegen“.
 * Bei den übrigen Ansichten hat der Kopf stattdessen „Geräte hinzufügen …“.
 */
const VIEWS = {
  categories: {
    title: "Kategorien",
    one: "Kategorie",
    noneName: UNASSIGNED_NAME,
    noneIcon: UNASSIGNED_ICON,
    defaultIcon: DEFAULT_ICON,
    editable: true,
  },
  areas: {
    title: "Bereiche",
    one: "Bereich",
    noneName: "Ohne Bereich",
    noneIcon: "mdi:map-marker-off-outline",
    defaultIcon: "mdi:texture-box",
    editable: false,
  },
  labels: {
    title: "Labels",
    one: "Label",
    noneName: "Ohne Label",
    noneIcon: "mdi:label-off-outline",
    defaultIcon: "mdi:label-outline",
    editable: false,
  },
  // Die Personen selbst gehören zu HA (nur Anzeige). Die Zuordnung Gerät →
  // Person speichert dagegen der Device Manager, sie funktioniert also schon.
  persons: {
    title: "Personen",
    one: "Person",
    noneName: "Ohne Person",
    noneIcon: "mdi:account-off-outline",
    defaultIcon: "mdi:account",
    editable: false,
  },
};
// Farbpalette für Labels – dieselben Farbnamen wie in HA (CSS-Variable --<name>-color)
const LABEL_COLORS = [
  "red", "pink", "purple", "deep-purple", "indigo", "blue", "light-blue", "cyan",
  "teal", "green", "light-green", "lime", "yellow", "amber", "orange", "deep-orange",
  "brown", "light-grey", "grey", "dark-grey", "blue-grey", "black", "white",
];

// Etagen in der Bereichs-Ansicht: eigene Knoten-IDs, damit sie nicht mit
// Bereichs-IDs kollidieren. FLOOR_NONE = „Ohne Etage“.
const FLOOR_NONE = "floor:none";
const floorNodeId = (floorId) => (floorId ? `floor:${floorId}` : FLOOR_NONE);

// Ansichten, für die eine Kategorie Geräte anbieten kann (wie OFFER_VIEWS in const.py)
const OFFER_VIEWS = ["areas", "labels", "persons"];

// Gewählte Ansicht und auf-/zugeklappte Bereiche/Labels merkt sich der Browser
// (Kategorien speichern ihren Zustand dagegen im Backend).
const LS_VIEW = "device_manager.view";
const LS_COLLAPSED = "device_manager.collapsed";

// Sortiert wie ein Mensch: ä bei a, "Lampe 2" vor "Lampe 10"
const COLLATOR = new Intl.Collator("de", { sensitivity: "base", numeric: true });

class DeviceManagerPanel extends HTMLElement {
  constructor() {
    super();
    this._hass = null;
    this._narrow = false;
    this._data = null; // Antwort von device_manager/data
    this._error = null;
    this._selected = null; // ID des Geräts, dessen Seite rechts angezeigt wird
    this._multi = new Set(); // Mehrfachauswahl (Strg-/Shift-Klick)
    this._anchor = null; // Ausgangspunkt für Shift-Klick
    this._drag = null; // { kind: "device" | "category", id }
    this._dialog = null; // aktuell offener Dialog
    this._subscribed = false;
    this._unsubs = [];
    this._reloadTimer = null;
    this._reloadPending = false;
    this._marked = null;
    this._markedCls = null;
    this._view = this._lsGet(LS_VIEW, "categories");
    if (!VIEWS[this._view]) this._view = "categories";
    // { areas: [ids], labels: [ids] } → je Ansicht ein Set zugeklappter Gruppen
    const stored = this._lsGet(LS_COLLAPSED, {});
    this._localCollapsed = {};
    for (const key of Object.keys(VIEWS)) {
      if (key !== "categories") this._localCollapsed[key] = new Set(Array.isArray(stored[key]) ? stored[key] : []);
    }
    this._applyViewDefaults(); // gilt auch, wenn das Panel in dieser Ansicht startet
    this.attachShadow({ mode: "open" });
  }

  // ------------------------------------------------------------ Eigenschaften von HA

  set hass(hass) {
    const first = !this._hass;
    this._hass = hass;
    if (this._menu) this._menu.hass = hass;
    // Eingebettete Geräteseite braucht jeden neuen Zustand (live Werte)
    if (this._deviceEl && this._deviceEl.localName !== "iframe") this._deviceEl.hass = hass;
    this._refreshUpdateBadge();
    if (this._dialog && this._dialog.type === "update") this._onUpdateHass();
    if (first) {
      this._renderShell();
      this._load();
      this._subscribe();
      this._loadIconPicker(); // im Hintergrund, damit er beim ersten Dialog bereit ist
    }
  }

  set narrow(narrow) {
    this._narrow = narrow;
    if (this._menu) this._menu.narrow = narrow;
    if (this._deviceEl && this._deviceEl.localName !== "iframe") this._deviceEl.narrow = narrow;
  }

  set panel(_panel) {}

  // HA hängt das Panel beim Wechsel auf eine andere Seite aus und später wieder ein
  connectedCallback() {
    if (this._hass && !this._subscribed) {
      this._subscribe();
      this._load();
    }
  }

  disconnectedCallback() {
    this._unsubscribe();
  }

  // ------------------------------------------------------------ Daten

  async _load() {
    try {
      this._data = await this._hass.callWS({ type: "device_manager/data" });
      this._error = null;
      if (this._selected && !this._device(this._selected)) this._selected = null;
    } catch (err) {
      this._error = this._errMsg(err);
    }
    this._renderAll();
  }

  /** Auf Änderungen lauschen (eigene Daten und HA-Geräteliste). */
  async _subscribe() {
    if (this._subscribed || !this._hass) return;
    this._subscribed = true;
    const conn = this._hass.connection;
    const onChange = () => this._scheduleReload();
    try {
      const unsubs = await Promise.all([
        conn.subscribeEvents(onChange, EVENT_UPDATED),
        conn.subscribeEvents(onChange, "device_registry_updated"),
        conn.subscribeEvents(onChange, "area_registry_updated"),
        conn.subscribeEvents(onChange, "label_registry_updated"),
        conn.subscribeEvents(onChange, "floor_registry_updated"),
      ]);
      if (!this._subscribed) {
        // Panel wurde inzwischen wieder ausgehängt
        unsubs.forEach((u) => u());
        return;
      }
      this._unsubs = unsubs;
    } catch (err) {
      this._subscribed = false;
      console.warn("Device Manager: Events konnten nicht abonniert werden", err);
    }
  }

  _unsubscribe() {
    this._subscribed = false;
    this._unsubs.forEach((u) => {
      try {
        u();
      } catch (_e) {
        /* egal */
      }
    });
    this._unsubs = [];
  }

  /** Mehrere Events kurz hintereinander = nur einmal neu laden. */
  _scheduleReload() {
    clearTimeout(this._reloadTimer);
    this._reloadTimer = setTimeout(() => {
      // Während eines Drag-Vorgangs nicht neu zeichnen, sonst bricht er ab
      if (this._drag) this._reloadPending = true;
      else this._load();
    }, 300);
  }

  /** WebSocket-Aufruf für Änderungen. Bei Fehler: Meldung zeigen und neu laden. */
  async _call(msg) {
    try {
      return await this._hass.callWS(msg);
    } catch (err) {
      this._toast(this._errMsg(err));
      this._load();
      return undefined;
    }
  }

  _cat(id) {
    return this._data ? this._data.categories.find((c) => c.id === id) : undefined;
  }

  _device(id) {
    return this._data ? this._data.devices.find((d) => d.id === id) : undefined;
  }

  /**
   * Direkte Kinder (parentId null = oberste Ebene), in Anzeige-Reihenfolge.
   * nodes: Gruppen der Ansicht; ohne Angabe die Kategorien.
   */
  _children(parentId, nodes = this._data ? this._data.categories : []) {
    return nodes.filter((c) => (c.parent_id ?? null) === parentId);
  }

  /**
   * Gruppen der aktuellen Ansicht, alle im selben Format wie Kategorien:
   * { id, name, icon, parent_id, collapsed, color? }. Bereiche und Labels sind
   * flach (keine Unterebenen) und alphabetisch sortiert.
   */
  _nodes() {
    if (!this._data) return [];
    if (this._view === "categories") return this._data.categories;
    const collapsed = this._localCollapsed[this._view];
    const floors = this._view === "areas" ? this._data.floors || [] : [];
    const useFloors = floors.length > 0; // ohne Etagen in HA keine Etagen-Ebene

    const nodes = (this._data[this._view] || [])
      // Unterbereiche hängen unter ihrem Hauptbereich und zeigen den Kurznamen
      // („Bett links“); in HA heißen sie „Schlafzimmer · Bett links“.
      // Hauptbereiche hängen (wenn es Etagen gibt) unter ihrer Etage.
      .map((g) => ({
        ...g,
        kind: this._view === "areas" ? "area" : this._view,
        name: g.short_name || g.name,
        parent_id: g.parent_id ?? (useFloors ? floorNodeId(g.floor_id) : null),
        collapsed: collapsed.has(g.id),
      }))
      .sort((a, b) => COLLATOR.compare(a.name, b.name));

    if (!useFloors) return nodes;
    // Etagen als oberste Ebene, in HA-Reihenfolge; „Ohne Etage“ immer zuletzt
    const floorNodes = floors.map((f, i) => ({
      id: floorNodeId(f.id),
      floor_id: f.id,
      kind: "floor",
      name: f.name,
      icon: f.icon || "mdi:home-floor-1",
      parent_id: null,
      order: i,
      collapsed: collapsed.has(floorNodeId(f.id)),
    }));
    floorNodes.push({
      id: FLOOR_NONE,
      floor_id: null,
      kind: "floor",
      name: "Ohne Etage",
      icon: "mdi:home-off-outline",
      parent_id: null,
      order: floors.length,
      last: true,
      collapsed: collapsed.has(FLOOR_NONE),
    });
    return [...floorNodes, ...nodes];
  }

  /** IDs der Gruppen, in denen ein Gerät in der aktuellen Ansicht steht ([] = keine). */
  _groupIds(dev, nodeIds) {
    let ids;
    if (this._view === "categories") ids = dev.category_id ? [dev.category_id] : [];
    else if (this._view === "areas") ids = dev.area_id ? [dev.area_id] : [];
    else if (this._view === "persons") ids = dev.person_id ? [dev.person_id] : [];
    else ids = dev.labels || [];
    // Verweise auf unbekannte Gruppen zählen als „keine“
    return nodeIds ? ids.filter((id) => nodeIds.has(id)) : ids;
  }

  /** Farbe eines Labels als CSS-Wert (HA speichert Namen wie "red" oder "#rrggbb"). */
  _colorCss(color) {
    if (!color) return "";
    if (/^(#|rgb|hsl)/i.test(color)) return color;
    return `var(--${color}-color, ${color})`;
  }

  /** Inline-Style für eine Label-Pille (ohne Farbe: neutrales Grau wie in HA). */
  _pillStyle(color) {
    // Deckend in der echten Label-Farbe (ohne Transparenz). Die Schrift wird
    // je nach Helligkeit der Farbe schwarz oder weiß, damit sie lesbar bleibt.
    if (!color) return "--pill-bg: var(--secondary-background-color); --pill-fg: var(--primary-text-color)";
    const css = this._colorCss(color);
    return `--pill-bg: ${css}; --pill-fg: ${this._textColorOn(css)}`;
  }

  /**
   * Schriftfarbe für eine Hintergrundfarbe (CSS-Wert, auch var(--red-color)).
   * Die Farbe wird über ein unsichtbares Element aufgelöst, dann zählt ihre
   * Helligkeit (relative Luminanz nach WCAG). Ergebnis je Farbe gemerkt.
   */
  _textColorOn(css) {
    this._textColorCache = this._textColorCache || new Map();
    if (this._textColorCache.has(css)) return this._textColorCache.get(css);
    let result = "#fff";
    try {
      const probe = document.createElement("span");
      probe.style.color = css;
      probe.style.display = "none";
      this.shadowRoot.appendChild(probe);
      const rgb = getComputedStyle(probe).color.match(/[\d.]+/g);
      probe.remove();
      if (rgb && rgb.length >= 3) {
        const lin = (c) => {
          const v = Number(c) / 255;
          return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4;
        };
        const lum = 0.2126 * lin(rgb[0]) + 0.7152 * lin(rgb[1]) + 0.0722 * lin(rgb[2]);
        // Schwarz oder Weiß – je nachdem, was mehr Kontrast hat (WCAG). Die
        // Grenze liegt bei Luminanz ≈ 0,18: Mittleres Grün, Blau, Rot, Orange
        // und Grau bekommen schwarze Schrift (wie in HA), nur dunkle Farben
        // wie Lila, Indigo, Braun oder Dunkelgrau weiße.
        const contrastBlack = (lum + 0.05) / 0.05;
        const contrastWhite = 1.05 / (lum + 0.05);
        if (contrastBlack >= contrastWhite) result = "rgba(0, 0, 0, 0.87)";
      }
    } catch (_e) {
      /* dann eben weiß */
    }
    this._textColorCache.set(css, result);
    return result;
  }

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

  /** Feste Vorgaben beim Betreten einer Ansicht: „Ohne Person“ ist immer zugeklappt. */
  _applyViewDefaults() {
    if (this._view === "persons") {
      this._localCollapsed.persons.add(UNASSIGNED);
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

  /** Alle Ebenen der aktuellen Ansicht auf- (false) oder zuklappen (true). */
  _setAllCollapsed(collapsed) {
    if (!this._data) return;
    if (this._view === "categories") {
      this._data.categories.forEach((c) => (c.collapsed = collapsed));
      this._data.unassigned_collapsed = collapsed;
      this._renderTree();
      this._call({ type: "device_manager/category/collapse_all", collapsed });
      return;
    }
    // Bereiche/Labels: nur im Browser gemerkt
    const set = this._localCollapsed[this._view];
    set.clear();
    if (collapsed) {
      this._nodes().forEach((n) => set.add(n.id));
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

  /** Person eines Geräts setzen (personId null = „Ohne Person“). Wird wirklich gespeichert. */
  _assignPerson(deviceId, personId) {
    this._assignPersonMany([deviceId], personId);
  }

  /** Mehrere Geräte einer Person zuordnen (ein Aufruf, einmal speichern). */
  _assignPersonMany(deviceIds, personId) {
    this._reassign("person_id", deviceIds, personId);
  }

  /** Gerät verschieben. categoryId = null bedeutet „Nicht zugeordnet“. */
  _assign(deviceId, categoryId) {
    this._reassign("category_id", [deviceId], categoryId);
  }

  _assignMany(deviceIds, categoryId) {
    this._reassign("category_id", deviceIds, categoryId);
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
    const p = value && (this._data.persons || []).find((x) => x.id === value);
    return value ? (p ? p.name : "?") : VIEWS.persons.noneName;
  }

  /**
   * Bereich eines Geräts setzen (areaId null = „Ohne Bereich“). Wird in HA
   * gespeichert. Alle Wege (Drag & Drop, „Verschieben nach …“, Plus-Fenster)
   * laufen hier zusammen.
   */
  _setArea(deviceId, areaId) {
    this._setAreaMany([deviceId], areaId);
  }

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

  /**
   * Labels eines Geräts ändern: `add` hinzufügen, `remove` entfernen (Label-IDs).
   * Alle Wege (Drag & Drop, Minus-Symbol, Dialog, Plus-Fenster) laufen hier
   * zusammen. Wird in HA gespeichert; die Meldung bietet „Rückgängig“.
   */
  _applyLabels(deviceId, add, remove) {
    this._applyLabelsMany([deviceId], add, remove);
  }

  _applyLabelsMany(deviceIds, add, remove, undoable = true) {
    // Je Gerät festhalten, was sich wirklich ändert (für Rückgängig)
    const changes = [];
    for (const id of deviceIds) {
      const dev = this._device(id);
      if (!dev) continue;
      const has = new Set(dev.labels || []);
      const a = add.filter((l) => l && l !== UNASSIGNED && !has.has(l));
      const r = remove.filter((l) => l && l !== UNASSIGNED && has.has(l));
      if (a.length || r.length) changes.push({ dev, add: a, remove: r });
    }
    if (!changes.length) return;

    // Sofort anzeigen, dann speichern
    for (const c of changes) {
      c.dev.labels = [...new Set([...(c.dev.labels || []).filter((l) => !c.remove.includes(l)), ...c.add])];
    }
    this._renderTree();
    this._call({
      type: "device_manager/device/set_labels",
      device_ids: changes.map((c) => c.dev.id),
      add,
      remove,
    });

    if (!undoable) return;
    const names = (ids) => ids.map((id) => `„${this._labelName(id)}“`).join(", ");
    const who = changes.length === 1 ? `„${changes[0].dev.name}“` : `${changes.length} Geräte`;
    let text;
    if (add.length && remove.length) {
      text =
        add.length === 1 && remove.length === 1
          ? `${who} von Label ${names(remove)} nach ${names(add)} verschoben`
          : `Labels von ${who} geändert`;
    } else if (add.length) {
      text = `${add.length === 1 ? "Label" : "Labels"} ${names(add)} zu ${who} hinzugefügt`;
    } else {
      text = `${remove.length === 1 ? "Label" : "Labels"} ${names(remove)} von ${who} entfernt`;
    }
    this._toast(text, {
      label: "Rückgängig",
      run: () => {
        // Genau das Gegenteil je Gerät (ohne neue Rückgängig-Meldung)
        for (const c of changes) this._applyLabelsMany([c.dev.id], c.remove, c.add, false);
      },
    });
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

  // ------------------------------------------------------------ Rendern

  _renderShell() {
    const root = this.shadowRoot;
    root.innerHTML = `
      <style>${STYLES}</style>
      <header>
        <ha-menu-button></ha-menu-button>
        <img class="logo" src="/device_manager_brand/icon.png" alt="" />
        <span class="brand">
          <span>Device Manager</span>
          <span class="version" id="version"></span>
        </span>
        <span class="header-spacer"></span>
        <button class="header-btn" id="update-btn" title="Nach Updates suchen" aria-label="Nach Updates suchen">
          <ha-icon icon="mdi:update"></ha-icon><span class="update-dot"></span>
        </button>
        <button class="header-btn" id="settings-btn" title="Einstellungen" aria-label="Einstellungen">
          <ha-icon icon="mdi:cog"></ha-icon>
        </button>
      </header>
      <div class="layout">
        <aside id="aside">
          <div class="aside-head">
            <div class="view-wrap">
              <button class="view-switch" id="view-switch" data-action="view-menu"
                      aria-haspopup="menu" aria-expanded="false" title="Gruppierung wechseln">
                <span id="view-title"></span><ha-icon icon="mdi:menu-down"></ha-icon>
              </button>
              <div class="view-menu" id="view-menu" role="menu" hidden>
                ${Object.entries(VIEWS)
                  .map(
                    ([key, v]) =>
                      `<button role="menuitemradio" data-action="view-set" data-view="${key}">${v.title}</button>`
                  )
                  .join("")}
              </div>
            </div>
            <span class="head-tools">
              <button class="add" id="add-btn" data-action="group-create">
                <ha-icon icon="mdi:plus"></ha-icon><span id="add-text"></span>
              </button>
              <button class="head-btn" data-action="expand-all" title="Alle aufklappen" aria-label="Alle aufklappen">
                <ha-icon icon="mdi:unfold-more-horizontal"></ha-icon>
              </button>
              <button class="head-btn" data-action="collapse-all" title="Alle zuklappen" aria-label="Alle zuklappen">
                <ha-icon icon="mdi:unfold-less-horizontal"></ha-icon>
              </button>
            </span>
          </div>
          <div id="tree"></div>
        </aside>
        <main id="main"></main>
      </div>
      <div id="dialog-host"></div>
      <div id="toast" class="toast"></div>
    `;

    this._menu = root.querySelector("ha-menu-button");
    this._menu.hass = this._hass;
    this._menu.narrow = this._narrow;
    this._aside = root.getElementById("aside");
    this._tree = root.getElementById("tree");
    this._main = root.getElementById("main");
    this._dialogHost = root.getElementById("dialog-host");

    // Event-Delegation: ein Listener für die ganze Leiste statt einer pro Element
    // (C#: wie ein Handler am Container, der per sender/OriginalSource unterscheidet)
    this._aside.addEventListener("click", (ev) => this._onAsideClick(ev));
    this._aside.addEventListener("dragstart", (ev) => this._onDragStart(ev));
    this._aside.addEventListener("dragover", (ev) => this._onDragOver(ev));
    this._aside.addEventListener("dragleave", (ev) => this._onDragLeave(ev));
    this._aside.addEventListener("drop", (ev) => this._onDrop(ev));
    this._aside.addEventListener("dragend", () => this._endDrag());

    this._dialogHost.addEventListener("click", (ev) => this._onDialogClick(ev));
    root.getElementById("settings-btn").addEventListener("click", () => this._openSettings());
    root.getElementById("update-btn").addEventListener("click", () => this._openUpdate());
    this._dialogHost.addEventListener("input", (ev) => this._onDialogInput(ev));
    this._dialogHost.addEventListener("change", (ev) => this._onDialogInput(ev)); // <select>
    this._dialogHost.addEventListener("keydown", (ev) => this._onDialogKey(ev));

    // Ansichts-Menü schließen bei Klick daneben oder Escape
    root.addEventListener("click", (ev) => {
      if (!ev.composedPath().some((n) => n.classList && n.classList.contains("view-wrap"))) {
        this._showViewMenu(false);
      }
    });
    root.addEventListener("keydown", (ev) => {
      if (ev.key === "Escape") {
        this._showViewMenu(false);
        if (!this._dialog) this._clearMulti();
      }
    });

    this._renderHead();
  }

  _renderAll() {
    const v = this.shadowRoot.getElementById("version");
    if (v) v.textContent = this._data ? `v${this._data.version}` : "";
    this._renderTree();
    this._renderMain();
    if (this._dialog) this._renderDialog();
  }

  _renderTree() {
    if (!this._tree) return;
    if (this._error) {
      this._tree.innerHTML = `
        <p class="error">Fehler beim Laden: ${this._escape(this._error)}</p>
        <button class="text-btn" data-action="reload">Neu laden</button>`;
      return;
    }
    if (!this._data) {
      this._tree.innerHTML = `<p class="hint pad">Lade …</p>`;
      return;
    }

    const view = VIEWS[this._view];
    const nodes = this._nodes();
    const nodeIds = new Set(nodes.map((n) => n.id));

    // Geräte auf die Gruppen der Ansicht verteilen (bei Labels evtl. mehrfach)
    const groups = new Map(nodes.map((n) => [n.id, []]));
    const unassigned = [];
    for (const dev of this._data.devices) {
      const ids = this._groupIds(dev, nodeIds);
      if (!ids.length) unassigned.push(dev);
      for (const id of ids) groups.get(id).push(dev);
    }

    // Rekursiv: Gruppe mit ihren Untergruppen. Liefert HTML und die
    // Anzahl Geräte im ganzen Zweig (für die Zahl im Kopf).
    // Leere Gruppen (keine Geräte im ganzen Zweig) ans Ende ihrer Ebene,
    // untereinander alphabetisch. Die übrigen behalten ihre Reihenfolge
    // (Kategorien: selbst festgelegt, sonst alphabetisch).
    // „Ohne Etage“ (last) steht immer ganz am Ende.
    const emptyLast = (parts) => [
      ...parts.filter((p) => p.total > 0 && !p.last),
      ...parts.filter((p) => p.total === 0 && !p.last).sort((a, b) => COLLATOR.compare(a.name, b.name)),
      ...parts.filter((p) => p.last),
    ];

    const branch = (node, depth) => {
      const parts = emptyLast(this._children(node.id, nodes).map((child) => branch(child, depth + 1)));
      const devices = groups.get(node.id);
      const total = devices.length + parts.reduce((sum, p) => sum + p.total, 0);
      const html = this._sectionHtml({
        id: node.id,
        kind: node.kind,
        name: node.name,
        icon: node.icon || view.defaultIcon,
        picture: node.picture,
        color: node.color,
        collapsed: node.collapsed,
        devices,
        depth,
        total,
        childrenHtml: parts.map((p) => p.html).join(""),
        hasChildren: parts.length > 0,
      });
      return { html, total, name: node.name, last: !!node.last };
    };

    const html = emptyLast(this._children(null, nodes).map((n) => branch(n, 0)))
      .map((p) => p.html)
      .join("");
    const noneCollapsed =
      this._view === "categories"
        ? this._data.unassigned_collapsed
        : this._localCollapsed[this._view].has(UNASSIGNED);
    const empty =
      nodes.length || this._view === "categories"
        ? ""
        : `<p class="hint pad">In Home Assistant sind noch keine ${view.title} angelegt.</p>`;
    // Hinweis auf die Mehrfachauswahl (unbekannte IDs vorher entfernen)
    for (const id of [...this._multi]) if (!this._device(id)) this._multi.delete(id);
    const multiBar = this._multi.size
      ? `<div class="multi-bar">
           <span>${this._multi.size === 1 ? "1 Gerät" : `${this._multi.size} Geräte`} markiert – zum Verschieben ziehen</span>
           <button class="text-btn" data-action="multi-clear">Aufheben</button>
         </div>`
      : "";
    this._tree.innerHTML =
      multiBar +
      empty +
      html +
      this._sectionHtml({
        id: UNASSIGNED,
        name: view.noneName,
        icon: view.noneIcon,
        collapsed: noneCollapsed,
        devices: unassigned,
        depth: 0,
        total: unassigned.length,
        fixed: true,
      });
  }

  /**
   * Symbole rechts an einer Gerätezeile. sectionId = Gruppe, unter der die
   * Zeile gerade steht (wichtig bei Labels, wo ein Gerät mehrfach erscheint).
   *   Kategorien/Bereiche: „Verschieben nach …“ (genau eine Zuordnung)
   *   Labels:              Plus „Labels hinzufügen …“ (Dialog), Minus „Aus
   *                        diesem Label entfernen“ (fehlt unter „Ohne Label“)
   */
  _deviceToolsHtml(dev, sectionId) {
    const e = (v) => this._escape(v);
    const btn = (action, icon, title, extra = "") => `
      <button class="icon-btn" data-action="${action}" data-id="${e(dev.id)}" ${extra}
              title="${title}" aria-label="${title}">
        <ha-icon icon="${icon}"></ha-icon>
      </button>`;

    if (this._view !== "labels") {
      return btn("dev-move", "mdi:folder-move", "Verschieben nach …");
    }
    const unlabel =
      sectionId === UNASSIGNED
        ? ""
        : btn("dev-unlabel", "mdi:minus", "Aus diesem Label entfernen", `data-from="${e(sectionId)}"`);
    return `<span class="tools">${btn("dev-labels", "mdi:plus", "Labels hinzufügen …")}${unlabel}</span>`;
  }

  _labelName(id) {
    const l = this._data && (this._data.labels || []).find((x) => x.id === id);
    return l ? l.name : id;
  }

  /**
   * Plus im Kopf eines Bereichs/Labels/einer Person: „Geräte hinzufügen …“.
   * Bietet keine Kategorie Geräte für diese Ansicht an, ist es ausgegraut und
   * der Tooltip nennt den Grund. (aria-disabled statt disabled, weil ein
   * deaktivierter Knopf in Browsern keinen Tooltip zeigt.)
   */
  _addDevicesBtnHtml(groupId) {
    const v = VIEWS[this._view];
    const ok = this._anyOffers(this._view);
    const title = ok
      ? "Geräte hinzufügen …"
      : `Keine Kategorie bietet Geräte für ${v.title} an. Das lässt sich im Dialog „Kategorie bearbeiten“ unter „Geräte anbieten für …“ einstellen.`;
    return `
      <button class="icon-btn${ok ? "" : " is-disabled"}" data-action="group-add-devices"
              data-id="${this._escape(groupId)}" title="${this._escape(title)}" aria-label="Geräte hinzufügen …"
              ${ok ? "" : 'aria-disabled="true"'}>
        <ha-icon icon="mdi:plus"></ha-icon>
      </button>`;
  }

  /**
   * Plus an einem Hauptbereich: Beim Überfahren mit der Maus (oder Klick,
   * z. B. auf dem Tablet) öffnet sich ein kleines Menü mit
   * „Geräte hinzufügen …“ und „Unterbereich anlegen …“. Reines CSS
   * (:hover / :focus-within), die Einträge sind normale data-action-Knöpfe.
   */
  _areaPlusMenuHtml(areaId) {
    const e = (v) => this._escape(v);
    const ok = this._anyOffers("areas");
    const why = `Keine Kategorie bietet Geräte für Bereiche an. Das lässt sich im Dialog „Kategorie bearbeiten“ unter „Geräte anbieten für …“ einstellen.`;
    return `
      <span class="plus-wrap">
        <button class="icon-btn" data-action="plus-menu" aria-haspopup="menu" aria-label="Hinzufügen …">
          <ha-icon icon="mdi:plus"></ha-icon>
        </button>
        <span class="plus-menu" role="menu">
          <button role="menuitem" data-action="group-add-devices" data-id="${e(areaId)}"
                  ${ok ? "" : `class="is-disabled" aria-disabled="true" title="${e(why)}"`}>
            <ha-icon icon="mdi:devices"></ha-icon><span>Geräte hinzufügen …</span>
          </button>
          <button role="menuitem" data-action="area-add-sub" data-id="${e(areaId)}">
            <ha-icon icon="mdi:subdirectory-arrow-right"></ha-icon><span>Unterbereich anlegen …</span>
          </button>
        </span>
      </span>`;
  }

  /** Icon – oder, falls vorhanden, ein rundes Bild (Profilbild einer Person). */
  _iconHtml(icon, picture, cls = "") {
    const e = (v) => this._escape(v);
    return picture
      ? `<img class="avatar ${cls}" src="${e(picture)}" alt="" />`
      : `<ha-icon class="${cls}" icon="${e(icon)}"></ha-icon>`;
  }

  /**
   * Wird diese Gruppe in HA als Label abgebildet? Dann → ihre Label-Farbe
   * ("" = keine Farbe), sonst null (normale Darstellung).
   *   Labels:      immer
   *   Personen:    wenn „Personen als Labels“ an ist
   *   Kategorien:  wenn „Kategorien als Labels“ an und die Kategorie angehakt ist
   *                (Farbe: eigene → übergeordnete → Standardfarbe)
   *   Bereiche:    Unterbereiche im Label-Modus (Farbe: eigene → Standardfarbe)
   */
  _labelLook(kind, id, color, view = this._view) {
    const s = this._settings();
    if (view === "labels") return color || "";
    if (view === "persons") return s.person_labels ? color || "" : null;
    if (view === "categories") {
      if (!s.category_labels || !this._catLabeled(id)) return null;
      return this._catColor(id) || "";
    }
    if (view === "areas" && kind !== "floor" && s.subarea_mode === "label") {
      const area = this._area(id);
      if (!area || !area.parent_id) return null;
      return area.color || s.subarea_color || "";
    }
    return null;
  }

  /**
   * Gemeinsamer Baustein für alle Label-Pillen (Seitenleiste, Dialoge):
   * Icon oder Profilbild im runden Feld, Name, optional Zusatz (z. B. Anzahl).
   * color: Label-Farbe ("" / null = neutral). So sehen Labels überall gleich aus.
   */
  _pillHtml({ icon, picture, name, color, extraHtml = "" }) {
    const e = (v) => this._escape(v);
    return `
      <span class="pill" style="${e(this._pillStyle(color))}">
        ${this._iconHtml(icon || VIEWS.labels.defaultIcon, picture, "cat-icon")}
        <span class="cat-label"><span class="cat-name">${e(name)}</span>${extraHtml}</span>
      </span>`;
  }

  /**
   * Icon + Name eines Elements: als Pille, wenn es in HA ein Label ist
   * (siehe _labelLook), sonst als normales Icon mit Text.
   */
  _groupLabelHtml(view, { kind, id, icon, picture, name, color }, defaultIcon) {
    const look = this._labelLook(kind, id, color, view);
    if (look !== null) return this._pillHtml({ icon: icon || defaultIcon, picture, name, color: look });
    return `${this._iconHtml(icon || defaultIcon, picture)}<span>${this._escape(name)}</span>`;
  }

  /** Label-Farbe einer Kategorie: eigene, sonst übergeordnete, sonst Standard. */
  _catColor(catId) {
    let cat = this._cat(catId);
    const seen = new Set();
    while (cat && !seen.has(cat.id)) {
      if (cat.color) return cat.color;
      seen.add(cat.id);
      cat = cat.parent_id ? this._cat(cat.parent_id) : null;
    }
    return this._settings().category_color || null;
  }

  _sectionHtml({ id, kind, name, icon, picture, color, collapsed, devices, depth, total, childrenHtml = "", hasChildren = false, fixed = false }) {
    const editable = VIEWS[this._view].editable;
    // Etagen (Bereichs-Ansicht) sind reine Überschriften: keine Knöpfe; ihre
    // Bereiche lassen sich aber auf sie ziehen
    if (kind === "floor") fixed = true;
    const areaEntry = kind === "area" ? this._area(id) : null;
    const isMainArea = !!areaEntry && !areaEntry.parent_id;
    const draggable = !fixed && (editable || kind === "area");
    // Als Pille (wie ein HA-Label) erscheint, was in HA als Label abgebildet
    // wird – je nach Einstellung. Alles andere bleibt eine normale Zeile.
    const pillColor = fixed ? null : this._labelLook(kind, id, color);
    const pill = pillColor !== null;
    if (pill) color = pillColor || null;
    const e = (v) => this._escape(v);
    devices.sort((a, b) => COLLATOR.compare(a.name, b.name));

    const items = devices.length
      ? devices
          .map(
            (d) => `
        <li class="device${d.disabled ? " disabled" : ""}${d.id === this._selected ? " selected" : ""}${this._multi.has(d.id) ? " multi" : ""}"
            draggable="true" data-device="${e(d.id)}" ${d.disabled ? 'title="Deaktiviert"' : ""}>
          <span class="dev-name">${e(d.name)}</span>
          ${this._deviceToolsHtml(d, id)}
        </li>`
          )
          .join("")
      : `<li class="empty">Geräte hierher ziehen</li>`;

    const tools = fixed
      ? ""
      : `
        <span class="tools">
          ${
            editable
              ? `<button class="icon-btn" data-action="cat-add-child" data-id="${e(id)}" title="Unterkategorie anlegen" aria-label="Unterkategorie anlegen">
                   <ha-icon icon="mdi:plus"></ha-icon>
                 </button>`
              : isMainArea // Hauptbereich: ein Plus mit Menü (Geräte / Unterbereich)
                ? this._areaPlusMenuHtml(id)
                : this._addDevicesBtnHtml(id)
          }
          <button class="icon-btn" data-action="cat-edit" data-id="${e(id)}" title="Bearbeiten" aria-label="Bearbeiten">
            <ha-icon icon="mdi:pencil"></ha-icon>
          </button>
          ${
            this._view === "persons" // Personen löscht man in HA (Einstellungen → Personen)
              ? ""
              : `<button class="icon-btn" data-action="cat-delete" data-id="${e(id)}" title="Löschen" aria-label="Löschen">
                   <ha-icon icon="mdi:delete"></ha-icon>
                 </button>`
          }
        </span>`;

    // Zahl im Kopf: Geräte im ganzen Zweig. Weicht sie von den direkt
    // zugeordneten ab, steht die Aufteilung im Tooltip.
    const countTitle =
      total !== devices.length ? ` title="${devices.length} direkt, ${total} mit Unterkategorien"` : "";

    // Unterkategorien stehen über den Geräten (wie Ordner vor Dateien).
    // Die Geräteliste entfällt, wenn sie leer ist und es Unterkategorien gibt.
    // Etagen enthalten nur Bereiche, nie direkt Geräte
    const deviceList =
      kind === "floor"
        ? hasChildren
          ? ""
          : `<ul class="devices"><li class="empty">Keine Bereiche – Bereiche hierher ziehen</li></ul>`
        : devices.length || !hasChildren
          ? `<ul class="devices">${items}</ul>`
          : "";
    const body = collapsed
      ? ""
      : `${hasChildren ? `<div class="children">${childrenHtml}</div>` : ""}${deviceList}`;

    return `
      <section class="cat${kind === "floor" ? " floor" : fixed ? " fixed" : ""}" data-cat="${e(id)}"
               data-kind="${e(kind || "")}" style="--depth:${depth}">
        <div class="cat-head${kind === "floor" ? " floor" : ""}" data-action="cat-toggle" data-id="${e(id)}" ${draggable ? 'draggable="true"' : ""}>
          <ha-icon class="chev" icon="mdi:chevron-${collapsed ? "right" : "down"}"></ha-icon>
          <span class="cat-main">
            ${
              pill
                ? this._pillHtml({
                    icon: icon || DEFAULT_ICON,
                    picture,
                    name,
                    color,
                    extraHtml: `<span class="count"${countTitle}>·&nbsp;${total}</span>`,
                  })
                : `<span class="plain">
                     ${this._iconHtml(icon || DEFAULT_ICON, picture, "cat-icon")}
                     <span class="cat-label">
                       <span class="cat-name">${e(name)}</span>
                       <span class="count"${countTitle}>·&nbsp;${total}</span>
                     </span>
                   </span>`
            }
          </span>
          ${tools}
        </div>
        ${body}
      </section>`;
  }

  /**
   * Rechter Bereich: die Geräteseite von Home Assistant für das markierte Gerät.
   *
   * Eingebettet wird <ha-config-devices> – derselbe Baustein, der in HA unter
   * Einstellungen → Geräte die Seiten anzeigt. Er bekommt eine „Route“, als
   * stünde /config/devices/device/<id> in der Adresszeile, und zeigt dann die
   * Geräteseite samt Entitäten, Automationen usw. Das Element bleibt erhalten,
   * beim Gerätewechsel ändert sich nur die Route (kein Flackern bei Updates).
   *
   * Klappt das Laden nicht (interne HA-Wege können sich ändern), wird die
   * Seite ersatzweise per iframe angezeigt (dann mit HA-Seitenleiste).
   */
  _renderMain() {
    if (!this._main) return;
    const dev = this._selected ? this._device(this._selected) : null;
    if (!dev) {
      this._deviceEl = null;
      this._main.classList.remove("device-mode");
      this._main.innerHTML = `
        <div class="placeholder">
          <ha-icon icon="mdi:gesture-tap"></ha-icon>
          <p>Wähle links ein Gerät aus.</p>
        </div>`;
      return;
    }
    this._main.classList.add("device-mode");
    if (this._deviceEl && this._main.contains(this._deviceEl)) {
      this._showDevice(dev.id);
      return;
    }
    if (this._deviceLoadingShown) return; // lädt schon
    this._deviceLoadingShown = true;
    this._main.innerHTML = `<p class="hint pad loading">Geräteseite wird geladen …</p>`;
    this._loadDevicePage().then((ok) => {
      this._deviceLoadingShown = false;
      const current = this._selected ? this._device(this._selected) : null;
      if (!current) return; // inzwischen abgewählt
      let el;
      if (ok) {
        el = document.createElement("ha-config-devices");
        el.hass = this._hass;
        el.narrow = this._narrow;
        el.isWide = window.matchMedia("(min-width: 1040px)").matches;
        el.showAdvanced = !!(this._hass.userData && this._hass.userData.showAdvanced);
      } else {
        el = document.createElement("iframe");
        el.className = "device-frame";
        el.title = "Geräteseite";
      }
      this._deviceEl = el;
      this._main.innerHTML = "";
      this._main.appendChild(el);
      this._showDevice(current.id);
    });
  }

  /** Eingebettete Geräteseite auf ein anderes Gerät umschalten. */
  _showDevice(deviceId) {
    const el = this._deviceEl;
    if (!el) return;
    if (el.localName === "iframe") {
      const src = `/config/devices/device/${encodeURIComponent(deviceId)}`;
      if (el.getAttribute("src") !== src) el.setAttribute("src", src);
      return;
    }
    const path = `/device/${deviceId}`;
    if (!el.route || el.route.path !== path) el.route = { prefix: "/config/devices", path };
    this._hookBackArrow();
  }

  /**
   * Zurück-Pfeil der eingebetteten Geräteseite umbiegen: Er soll die
   * Geräteseite schließen statt zur Geräteliste von HA zu springen.
   * Der Pfeil sitzt in <hass-subpage> (tief in Shadow-DOMs); dieses Element
   * ruft backCallback auf, wenn gesetzt. Die Seite baut sich nach dem Laden
   * erst auf, deshalb einige Sekunden lang wiederholt suchen.
   */
  _hookBackArrow() {
    clearInterval(this._backHookTimer);
    let tries = 0;
    this._backHookTimer = setInterval(() => {
      tries += 1;
      const el = this._deviceEl;
      if (!el || el.localName === "iframe" || tries > 40) {
        clearInterval(this._backHookTimer);
        return;
      }
      for (const sub of this._findDeep(el, "hass-subpage", 5)) {
        if (!sub._dmHooked) {
          sub.backCallback = () => this._closeDevicePage();
          sub._dmHooked = true;
        }
      }
    }, 250);
  }

  /** Elemente mit Tag `tag` unterhalb von `root` suchen, auch in Shadow-DOMs. */
  _findDeep(root, tag, depth) {
    const found = [];
    const walk = (node, d) => {
      if (!node || d < 0) return;
      const scopes = [node, node.shadowRoot].filter(Boolean);
      for (const scope of scopes) {
        for (const child of scope.children || []) {
          if (child.localName === tag) found.push(child);
          walk(child, d - 1);
        }
      }
    };
    walk(root, depth);
    return found;
  }

  /** Geräteseite schließen (Zurück-Pfeil): Auswahl aufheben. */
  _closeDevicePage() {
    this._selected = null;
    this._renderTree();
    this._renderMain();
  }

  // ------------------------------------------------------------ Klicks in der Leiste

  _onAsideClick(ev) {
    const actionEl = ev.target.closest("[data-action]");
    if (actionEl) {
      const id = actionEl.dataset.id;
      const action = actionEl.dataset.action;
      const one = VIEWS[this._view].one;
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
        case "expand-all":
          this._setAllCollapsed(false);
          return;
        case "collapse-all":
          this._setAllCollapsed(true);
          return;
        case "multi-clear":
          this._clearMulti();
          return;
        case "plus-menu":
          return; // öffnet nur das Menü (per CSS), sonst nichts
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
              const p = (this._data.persons || []).find((x) => x.id === id);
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
          case "dev-unlabel":
            this._applyLabels(id, [], [actionEl.dataset.from]);
            return;
          case "dev-labels": {
            const dev = this._device(id);
            if (dev) this._openDialog({ type: "labels", deviceId: id, selected: new Set(dev.labels || []) });
            return;
          }
        }
      }
      switch (action) {
        case "cat-add-child":
          this._openDialog({ type: "category", mode: "create", name: "", icon: "", parentId: id, offer: {}, haLabel: null, color: "" });
          return;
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
    this._renderTree();
    this._renderMain();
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
      this._drag = { kind: this._view === "areas" ? "area" : "category", id: head.dataset.id };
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
      ev.dataTransfer.dropEffect = info.op === "add" ? "copy" : "move";
    }
  }

  _onDragLeave(ev) {
    if (!ev.relatedTarget || !this._aside.contains(ev.relatedTarget)) this._markDrop(null);
  }

  _onDrop(ev) {
    const info = this._dropInfo(ev);
    const drag = this._drag;
    this._endDrag();
    if (!info || !drag) return;
    ev.preventDefault();
    const target = info.targetId === UNASSIGNED ? null : info.targetId;
    if (drag.kind === "area") {
      this._moveArea(drag.id, info);
    } else if (drag.kind === "device" && this._view === "areas") {
      this._setAreaMany(drag.ids, target);
    } else if (drag.kind === "device" && this._view === "persons") {
      this._assignPersonMany(drag.ids, target);
    } else if (drag.kind === "device" && this._view === "labels") {
      if (info.op === "add") this._applyLabelsMany(drag.ids, [info.targetId], []);
      else if (info.op === "move") this._applyLabelsMany(drag.ids, [info.targetId], [drag.from]);
      else this._applyLabelsMany(drag.ids, [], [drag.from]); // auf „Ohne Label“
    } else if (drag.kind === "device") {
      this._assignMany(drag.ids, target);
    } else {
      this._moveCategory(drag.id, info.targetId, info.mode);
    }
  }

  /** Aufräumen nach dem Ziehen (wird von drop und dragend aufgerufen). */
  _endDrag() {
    this._drag = null;
    this._markDrop(null);
    this.shadowRoot.querySelectorAll(".dragging").forEach((n) => n.classList.remove("dragging"));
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
    } else if (d.type === "labels") {
      // Alle Labels mit Häkchen; Änderungen erst beim Übernehmen
      const dev = this._device(d.deviceId);
      const labels = (this._data ? this._data.labels || [] : []).slice();
      labels.sort((a, b) => COLLATOR.compare(a.name, b.name));
      title = "Labels bearbeiten";
      body = `
        <p class="hint">${e(dev ? dev.name : "")}</p>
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
    } else if (d.type === "settings") {
      ({ title, body, actions } = this._settingsDialogParts(d, cancel));
    } else if (d.type === "update") {
      ({ title, body, actions } = this._updateDialogParts(d, cancel));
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
      const p = (this._data ? this._data.persons || [] : []).find((x) => x.id === d.id);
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

  // ------------------------------------------------------------ Update (Knopf in der Kopfzeile)
  //
  // Updates laufen über die Update-Entität, die HACS bzw. der Marketplace von
  // HA für diese Integration anlegt (update.*, Titel „Device Manager“). Wir
  // nutzen nur die offiziellen Dienste: homeassistant.update_entity (prüfen),
  // update.install (installieren), homeassistant.restart (neu starten).

  /** Update-Entität des Device Managers suchen (Ergebnis gemerkt). */
  _updateEntityId() {
    const states = this._hass ? this._hass.states : {};
    if (this._updateEid && states[this._updateEid]) return this._updateEid;
    // Nicht gefunden: höchstens einmal pro Minute erneut alle Zustände durchsuchen
    // (diese Funktion läuft bei jeder Zustandsänderung in HA)
    if (this._updateSearchedAt && Date.now() - this._updateSearchedAt < 60000) return null;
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

  /** Punkt am Update-Knopf, wenn eine neue Version bereitsteht. */
  _refreshUpdateBadge() {
    const btn = this.shadowRoot && this.shadowRoot.getElementById("update-btn");
    if (!btn) return;
    const eid = this._updateEntityId();
    const on = !!(eid && this._hass.states[eid].state === "on");
    btn.classList.toggle("has-update", on);
    btn.title = on ? "Update verfügbar" : "Nach Updates suchen";
  }

  /**
   * Update prüfen – zweigleisig, damit es ohne Neustart klappt:
   *  1. Der Device Manager fragt selbst bei GitHub nach der Version im
   *     Hauptzweig (device_manager/update/check).
   *  2. HACS/Marketplace soll ebenfalls neu nachsehen (hacs/repository/refresh).
   * Ein Update gilt als verfügbar, wenn GitHub eine höhere Version meldet oder
   * die Update-Entität von HACS eines anzeigt. Die Details stehen klein im Dialog.
   */
  async _openUpdate() {
    this._openDialog({ type: "update", step: "checking", diag: {} });
    const d = this._dialog;
    this._updateSearchedAt = 0; // beim Klick immer frisch suchen
    const eid = this._updateEntityId();

    d.detail = "Frage bei GitHub nach der neuesten Version …";
    this._renderDialog();
    try {
      const gh = await this._hass.callWS({ type: "device_manager/update/check" });
      d.github = gh.latest;
      d.installedVersion = gh.installed;
      d.diag.github = gh.error ? `Fehler: ${gh.error}` : gh.latest;
    } catch (err) {
      d.diag.github = `Fehler: ${this._errMsg(err)}`;
    }

    if (eid) {
      d.detail = "Lasse HACS die Informationen aktualisieren …";
      this._renderDialog();
      d.repoId = await this._refreshHacsRepository(eid, d.diag);
      try {
        await this._hass.callService("homeassistant", "update_entity", { entity_id: eid });
        await new Promise((resolve) => setTimeout(resolve, 1500));
      } catch (_e) {
        /* dann zählt der letzte bekannte Stand */
      }
    }
    if (this._dialog !== d) return; // inzwischen geschlossen

    const st = eid ? this._hass.states[eid] : null;
    d.diag.hacs = st ? `${st.attributes.latest_version || "?"} (${st.state === "on" ? "Update" : "kein Update"})` : "keine Update-Entität";
    const installed = d.installedVersion || (this._data && this._data.version);
    const githubNewer = !!d.github && this._versionGreater(d.github, installed);
    if (!eid) d.step = githubNewer ? "no-source" : "none";
    else d.step = githubNewer || (st && st.state === "on") ? "available" : "current";
    this._renderDialog();
  }

  /** „0.12.10“ > „0.12.9“? (Zahlenweise; Nicht-Zahlen zählen als 0) */
  _versionGreater(a, b) {
    const pa = String(a || "").split(".").map((x) => parseInt(x, 10) || 0);
    const pb = String(b || "").split(".").map((x) => parseInt(x, 10) || 0);
    for (let i = 0; i < Math.max(pa.length, pb.length); i++) {
      if ((pa[i] || 0) !== (pb[i] || 0)) return (pa[i] || 0) > (pb[i] || 0);
    }
    return false;
  }

  /**
   * Repository-Informationen in HACS (Marketplace) neu von GitHub holen –
   * derselbe Befehl wie „Informationen aktualisieren“ in HACS. Die Repository-
   * ID ist die interne Kennung (unique_id) der Update-Entität. Interner Befehl
   * von HACS: Schlägt er fehl (z. B. nach einer HACS-Änderung), bleibt es beim
   * bisher bekannten Stand.
   */
  async _refreshHacsRepository(eid, diag = {}) {
    let entry;
    try {
      entry = await this._hass.callWS({ type: "config/entity_registry/get", entity_id: eid });
    } catch (err) {
      diag.refresh = `Registry: ${this._errMsg(err)}`;
      return null;
    }
    if (!entry || !entry.unique_id) {
      diag.refresh = "keine Repository-ID";
      return null;
    }
    // Plattform ist „hacs“; falls der Marketplace einmal anders heißt, auch das versuchen
    const prefixes = [...new Set([entry.platform, "hacs"].filter(Boolean))];
    this._hacsPrefix = null;
    const errors = [];
    for (const prefix of prefixes) {
      try {
        await this._hass.callWS({ type: `${prefix}/repository/refresh`, repository: entry.unique_id });
        this._hacsPrefix = prefix;
        diag.refresh = `ok (${prefix})`;
        // HACS meldet den neuen Stand an die Update-Entität; kurz warten
        await new Promise((resolve) => setTimeout(resolve, 1000));
        return entry.unique_id;
      } catch (err) {
        errors.push(`${prefix}: ${this._errMsg(err)}`);
      }
    }
    diag.refresh = `fehlgeschlagen (${errors.join("; ")})`;
    return entry.unique_id;
  }

  /** Während Installation und Neustart darf der Dialog nicht geschlossen werden. */
  _dialogLocked() {
    const d = this._dialog;
    return !!d && d.type === "update" && (d.step === "installing" || d.step === "restarting");
  }

  async _installUpdate() {
    const d = this._dialog;
    const eid = this._updateEntityId();
    if (!eid) return;
    const st = this._hass.states[eid];
    d.step = "installing";
    d.target = d.github || (st.attributes || {}).latest_version;
    this._renderDialog();

    // HACS kennt die neue Version noch nicht (Entität ohne Update), GitHub aber
    // schon: direkt über HACS herunterladen lassen (ohne Versionsangabe =
    // aktueller Stand des Hauptzweigs), dann neu starten
    if (st.state !== "on" && d.repoId) {
      try {
        await this._hass.callWS({ type: `${this._hacsPrefix || "hacs"}/repository/download`, repository: d.repoId });
        this._restartHa();
      } catch (err) {
        d.step = "error";
        d.error = this._errMsg(err);
        this._renderDialog();
      }
      return;
    }

    try {
      await this._hass.callService("update", "install", { entity_id: eid });
      this._onUpdateHass(); // vielleicht schon fertig
      // Sicherung: Meldet die Update-Entität nach 3 Minuten immer noch keine
      // fertige Installation, nicht ewig warten
      setTimeout(() => {
        if (this._dialog && this._dialog.type === "update" && this._dialog.step === "installing") {
          this._dialog.step = "error";
          this._dialog.error =
            "Keine Rückmeldung, dass die Installation abgeschlossen ist. Bitte unter Einstellungen → Updates nachsehen.";
          this._renderDialog();
        }
      }, 180000);
    } catch (err) {
      d.step = "error";
      d.error = this._errMsg(err);
      this._renderDialog();
    }
  }

  /** Läuft bei jedem neuen Zustand von HA: Installation fertig? → neu starten. */
  _onUpdateHass() {
    const d = this._dialog;
    if (!d || d.type !== "update" || d.step !== "installing") return;
    const st = this._hass.states[this._updateEid];
    if (!st || st.attributes.in_progress || st.state === "on") return;
    this._restartHa();
  }

  async _restartHa() {
    const d = this._dialog;
    d.step = "restarting";
    this._renderDialog();
    try {
      // Nach dem Neustart verbindet sich das Frontend wieder → Seite neu laden,
      // damit die neue Version des Panels geladen wird
      this._hass.connection.addEventListener("ready", () => window.location.reload());
    } catch (_e) {
      /* dann lädt man die Seite eben selbst neu */
    }
    try {
      await this._hass.callService("homeassistant", "restart", {});
    } catch (_e) {
      /* die Verbindung bricht beim Neustart ab – das ist normal */
    }
  }

  _updateDialogParts(d, cancel) {
    const e = (v) => this._escape(v);
    const eid = this._updateEid;
    const st = eid ? this._hass.states[eid] : null;
    const a = st ? st.attributes : {};
    // Lesbare Versionen (aus manifest.json) vor den Commit-Kennungen von HACS
    const installed = d.installedVersion || (this._data && this._data.version) || a.installed_version || "?";
    const latest = d.github || a.latest_version || "?";
    const close = `<button class="secondary" data-action="dlg-cancel">Schließen</button>`;
    const notes = a.release_url
      ? `<p><a href="${e(a.release_url)}" target="_blank" rel="noopener">Was ist neu? (Versionshinweise)</a></p>`
      : "";
    // Kleine Diagnosezeile: was GitHub und HACS gemeldet haben
    const diag = d.diag && Object.keys(d.diag).length
      ? `<p class="hint small diag">GitHub: ${e(d.diag.github || "–")} · HACS kennt: ${e(d.diag.hacs || "–")}
           · HACS aktualisieren: ${e(d.diag.refresh || "–")}</p>`
      : "";
    switch (d.step) {
      case "no-source":
        return {
          title: "Update",
          body: `<p>Auf GitHub gibt es Version <b>${e(latest)}</b> (installiert: ${e(installed)}),
                   aber keine Update-Quelle in Home Assistant.</p>
                 <p class="hint small">Automatische Updates gibt es, wenn die Integration über HACS bzw.
                   den Marketplace installiert ist.</p>${diag}`,
          actions: close,
        };
      case "checking":
        return { title: "Update", body: `<p>${e(d.detail || "Suche nach einer neuen Version …")}</p>`, actions: close };
      case "none":
        return {
          title: "Update",
          body: `<p>Für den Device Manager wurde keine Update-Quelle gefunden.</p>
                 <p class="hint small">Updates über diesen Knopf gibt es, wenn die Integration über HACS
                   oder den Marketplace von Home Assistant installiert ist. Bei manueller Installation
                   bitte die Dateien von Hand ersetzen. Installierte Version: ${e(installed)}.</p>`,
          actions: close,
        };
      case "current":
        return {
          title: "Update",
          body: `<p>Der Device Manager ist aktuell (Version ${e(installed)}).</p>${diag}`,
          actions: close,
        };
      case "available":
        return {
          title: "Update verfügbar",
          body: `<p>Version <b>${e(latest)}</b> ist verfügbar (installiert: ${e(installed)}).</p>
                 ${notes}
                 <p class="hint small">Nach dem Update startet Home Assistant automatisch neu.
                   Ein Backup vorher ist empfehlenswert.</p>${diag}`,
          actions: `${cancel}<button data-action="dlg-update-install">Update installieren und neu starten</button>`,
        };
      case "installing":
        return {
          title: "Update wird installiert",
          body: `<p>Version ${e(d.target || latest)} wird installiert … Danach startet Home Assistant neu.</p>
                 <p class="hint small">Bitte das Fenster offen lassen.</p>`,
          actions: "",
        };
      case "restarting":
        return {
          title: "Neustart",
          body: `<p>Das Update ist installiert. Home Assistant startet neu …</p>
                 <p class="hint small">Die Seite lädt danach von selbst neu. Falls nicht: Strg + F5.</p>`,
          actions: "",
        };
      default:
        return {
          title: "Update fehlgeschlagen",
          body: `<p>Das Update konnte nicht installiert werden.</p><p class="error">${e(d.error || "")}</p>${diag}`,
          actions: close,
        };
    }
  }

  // ------------------------------------------------------------ Einstellungen (Zahnrad)

  _openSettings() {
    if (!this._data) return;
    this._openDialog({ type: "settings", step: "edit", s: { ...this._settings() }, changes: [] });
  }

  /**
   * Einstellungsdialog. Schritt „edit“: Optionen. Schritt „confirm“: Vorschau,
   * was sich in HA ändern würde (Unterbereiche umwandeln, Labels anlegen/
   * entfernen) – erst „Übernehmen“ ändert etwas.
   */
  _settingsDialogParts(d, cancel) {
    const e = (v) => this._escape(v);
    const s = d.s;
    if (d.step === "confirm") {
      return {
        title: "Einstellungen übernehmen?",
        body: `
          <p>Dadurch ändert sich in Home Assistant:</p>
          <ul class="changes">${d.changes.map((c) => `<li>${e(c)}</li>`).join("")}</ul>
          <p class="hint small">Vorher ein Backup von Home Assistant ist empfehlenswert.</p>`,
        actions: `<button class="secondary" data-action="dlg-settings-back">Zurück</button>
                  <button data-action="dlg-settings-apply">Übernehmen</button>`,
      };
    }
    const mode = (value, label, hint) => `
      <label class="radio-row">
        <input type="radio" name="dm-subarea-mode" value="${value}" ${s.subarea_mode === value ? "checked" : ""} />
        <span><b>${label}</b><br /><span class="hint small">${hint}</span></span>
      </label>`;
    return {
      title: "Einstellungen",
      body: `
        <div class="settings-group">
          <h3>Bereiche: Unterbereiche in Home Assistant</h3>
          ${mode("prefixed", "Eigener Bereich mit Hauptbereich im Namen", "z. B. Bereich „Schlafzimmer · Bett links“")}
          ${mode("own_name", "Eigener Bereich nur mit eigenem Namen", "z. B. Bereich „Bett links“ (gleiche Namen bekommen einen Zähler)")}
          ${mode("label", "Als Label", "Gerät steht im Bereich „Schlafzimmer“ und trägt das Label „Bett links“")}
          ${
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
        </div>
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
        </div>`,
      actions: `${cancel}<button data-action="dlg-settings-save">Speichern</button>`,
    };
  }

  /** „Speichern“: Vorschau holen; gibt es Änderungen in HA, erst bestätigen lassen. */
  async _saveSettings() {
    const d = this._dialog;
    try {
      const res = await this._hass.callWS({ type: "device_manager/settings/preview", settings: d.s });
      if (res.changes && res.changes.length) {
        d.step = "confirm";
        d.changes = res.changes;
        this._renderDialog();
        return;
      }
      await this._applySettings();
    } catch (err) {
      this._dialogError(this._errMsg(err));
    }
  }

  async _applySettings() {
    const d = this._dialog;
    try {
      await this._hass.callWS({ type: "device_manager/settings/save", settings: d.s });
      this._closeDialog();
      this._toast("Einstellungen übernommen");
      this._load();
    } catch (err) {
      this._dialogError(this._errMsg(err));
    }
  }

  /** Vorschau im Unterbereich-Dialog: So erscheint er in HA (je nach Einstellung). */
  _subAreaHaText(parentName, shortName) {
    const short = (shortName || "").trim() || "…";
    switch (this._settings().subarea_mode) {
      case "own_name":
        return `In Home Assistant: Bereich „${short}“ (bei gleichen Namen mit Zähler)`;
      case "label":
        return `In Home Assistant: Bereich „${parentName}“ mit Label „${short}“`;
      default:
        return `In Home Assistant: Bereich „${this._subAreaFullName(parentName, shortName)}“`;
    }
  }

  async _saveSubArea() {
    const d = this._dialog;
    const name = (d.name || "").trim();
    const icon = (d.icon || "").trim();
    if (!name) {
      this._dialogError("Bitte einen Namen eingeben.");
      return;
    }
    if (icon && !/^[a-z0-9_-]+:[a-z0-9_-]+$/i.test(icon)) {
      this._dialogError("Das Icon bitte im Format mdi:name angeben.");
      return;
    }
    const msg =
      d.mode === "create"
        ? { type: "device_manager/area/create_sub", parent_id: d.parentId, name, icon }
        : { type: "device_manager/area/update_sub", area_id: d.id, name, icon };
    if (this._settings().subarea_mode === "label") msg.color = d.color || "";
    try {
      await this._hass.callWS(msg);
      // Hauptbereich geändert → umhängen (null = eigenständiger Bereich)
      if (d.mode === "edit" && d.newParent !== undefined && d.newParent !== d.parentId) {
        await this._hass.callWS({ type: "device_manager/area/move", area_id: d.id, parent_id: d.newParent });
      }
      // Hauptbereich aufklappen, damit man den Unterbereich sieht
      this._localCollapsed.areas.delete(d.newParent ?? d.parentId);
      this._saveLocalCollapsed();
      this._closeDialog();
      this._load();
    } catch (err) {
      this._dialogError(this._errMsg(err));
    }
  }

  async _saveArea() {
    const d = this._dialog;
    const name = (d.name || "").trim();
    const icon = (d.icon || "").trim();
    if (!name) {
      this._dialogError("Bitte einen Namen eingeben.");
      return;
    }
    if (icon && !/^[a-z0-9_-]+:[a-z0-9_-]+$/i.test(icon)) {
      this._dialogError("Das Icon bitte im Format mdi:name angeben.");
      return;
    }
    const floor_id = d.floorId || null;
    const msg =
      d.mode === "create"
        ? { type: "device_manager/area/create", name, icon, floor_id }
        : { type: "device_manager/area/update", area_id: d.id, name, icon, floor_id };
    try {
      await this._hass.callWS(msg);
      // Hauptbereich gewählt → wird dessen Unterbereich (Name „Haupt · <Name>“)
      if (d.mode === "edit" && d.newParent) {
        await this._hass.callWS({ type: "device_manager/area/move", area_id: d.id, parent_id: d.newParent });
        this._localCollapsed.areas.delete(d.newParent);
        this._saveLocalCollapsed();
      }
      this._closeDialog();
      this._load();
    } catch (err) {
      this._dialogError(this._errMsg(err));
    }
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
    const icon = (d.icon || "").trim();
    if (icon && !/^[a-z0-9_-]+:[a-z0-9_-]+$/i.test(icon)) {
      this._dialogError("Das Icon bitte im Format mdi:name angeben.");
      return;
    }
    try {
      let personId = d.id;
      if (d.mode === "create") {
        const name = (d.name || "").trim();
        if (!name) {
          this._dialogError("Bitte einen Namen eingeben.");
          return;
        }
        // Offizieller Befehl von HA (derselbe wie unter Einstellungen → Personen)
        const person = await this._hass.callWS({ type: "person/create", name, device_trackers: [] });
        personId = person.id;
      }
      await this._hass.callWS({
        type: "device_manager/person/update",
        person_id: personId,
        color: d.color || "",
        icon,
      });
      this._closeDialog();
      this._load();
    } catch (err) {
      this._dialogError(this._errMsg(err));
    }
  }

  async _saveLabel() {
    const d = this._dialog;
    const name = (d.name || "").trim();
    const icon = (d.icon || "").trim();
    if (!name) {
      this._dialogError("Bitte einen Namen eingeben.");
      return;
    }
    if (icon && !/^[a-z0-9_-]+:[a-z0-9_-]+$/i.test(icon)) {
      this._dialogError("Das Icon bitte im Format mdi:name angeben.");
      return;
    }
    const color = d.color || "";
    const description = (d.description || "").trim();
    const msg =
      d.mode === "create"
        ? { type: "device_manager/label/create", name, icon, color, description }
        : { type: "device_manager/label/update", label_id: d.id, name, icon, color, description };
    try {
      const res = await this._hass.callWS(msg);
      const back = d.returnTo;
      this._closeDialog();
      await this._load();
      if (back && res && res.label_id) {
        // Zurück zu „Labels hinzufügen …“, das neue Label schon abgehakt
        back.selected.add(res.label_id);
        this._openDialog(back);
      }
    } catch (err) {
      this._dialogError(this._errMsg(err));
    }
  }

  async _deleteLabel() {
    try {
      await this._hass.callWS({ type: "device_manager/label/delete", label_id: this._dialog.id });
      this._closeDialog();
      this._load();
    } catch (err) {
      this._dialogError(this._errMsg(err));
    }
  }

  /** Label (Rohdaten vom Backend) nach ID; Personen-Labels sind dort nicht enthalten. */
  _label(id) {
    return this._data ? (this._data.labels || []).find((l) => l.id === id) : undefined;
  }

  async _deleteArea() {
    const d = this._dialog;
    try {
      await this._hass.callWS({ type: "device_manager/area/delete", area_id: d.id, delete_subs: !!d.deleteSubs });
      this._closeDialog();
      this._load();
    } catch (err) {
      this._dialogError(this._errMsg(err));
    }
  }

  async _deleteSubArea() {
    try {
      await this._hass.callWS({ type: "device_manager/area/delete_sub", area_id: this._dialog.id });
      this._closeDialog();
      this._load();
    } catch (err) {
      this._dialogError(this._errMsg(err));
    }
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

  /** „Hinzufügen“ im Fenster: Personen, Bereiche und Labels werden gespeichert. */
  _addSelectedDevices() {
    const d = this._dialog;
    const ids = [...d.selected];
    this._closeDialog();
    if (!ids.length) return;
    if (d.view === "persons") {
      this._assignPersonMany(ids, d.groupId);
    } else if (d.view === "areas") {
      this._setAreaMany(ids, d.groupId);
    } else {
      this._applyLabelsMany(ids, [d.groupId], []);
    }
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
      }
    );
  }

  /** Wird Kategorie `catId` als Label abgebildet? (null = wie übergeordnet, oben: ja) */
  _catLabeled(catId) {
    let cat = this._cat(catId);
    const seen = new Set();
    while (cat && !seen.has(cat.id)) {
      if (cat.ha_label === true || cat.ha_label === false) return cat.ha_label;
      seen.add(cat.id);
      cat = cat.parent_id ? this._cat(cat.parent_id) : null;
    }
    return true;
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
      if (!ok || !this._dialog || !["category", "subarea", "area", "label", "person"].includes(this._dialog.type)) return;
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
    const withTimeout = (promise, ms) =>
      Promise.race([promise, new Promise((resolve) => setTimeout(resolve, ms))]);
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

  /** Geräteseite von HA (<ha-config-devices>) laden. true = verfügbar. */
  _loadDevicePage() {
    if (customElements.get("ha-config-devices")) return Promise.resolve(true);
    if (!this._devicePageLoading) {
      this._devicePageLoading = this._loadConfigRoute("devices", "ha-config-devices")
        .catch((err) => console.warn("Device Manager: Geräteseite konnte nicht geladen werden", err))
        .then(() => {
          const ok = !!customElements.get("ha-config-devices");
          if (!ok) this._devicePageLoading = null;
          return ok;
        });
    }
    return this._devicePageLoading;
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

    const withTimeout = (promise, ms) =>
      Promise.race([promise, new Promise((resolve) => setTimeout(resolve, ms))]);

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
        // nur Klick neben den Dialog; während Update/Neustart nicht schließbar
        if (ev.target === a && !this._dialogLocked()) this._closeDialog();
        return;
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
        if (view === "areas") this._setArea(deviceId, id);
        else if (view === "persons") this._assignPerson(deviceId, id);
        else this._assign(deviceId, id);
        return;
      }
      case "dlg-labels-save": {
        const { deviceId, selected } = this._dialog;
        const dev = this._device(deviceId);
        this._closeDialog();
        if (!dev) return;
        const before = new Set(dev.labels || []);
        this._applyLabels(
          deviceId,
          [...selected].filter((id) => !before.has(id)),
          [...before].filter((id) => !selected.has(id))
        );
        return;
      }
      case "dlg-add-devices":
        this._addSelectedDevices();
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
        // Aus „Labels hinzufügen …“ heraus: danach dorthin zurück, neues Label abgehakt
        this._openDialog({ type: "label", mode: "create", name: "", icon: "", color: "", returnTo: this._dialog });
        return;
      case "dlg-color": {
        const group = a.closest(".swatches");
        const target = (group && group.dataset.target) || "color";
        if (this._dialog.type === "settings") this._dialog.s[target] = a.dataset.color || null;
        else this._dialog[target] = a.dataset.color;
        if (group) group.querySelectorAll(".swatch").forEach((s) => s.classList.toggle("selected", s === a));
        return;
      }
      case "dlg-label-save":
        this._saveLabel();
        return;
      case "dlg-settings-save":
        this._saveSettings();
        return;
      case "dlg-update-install":
        this._installUpdate();
        return;
      case "dlg-settings-apply":
        this._applySettings();
        return;
      case "dlg-settings-back":
        this._dialog.step = "edit";
        this._renderDialog();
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
    if (d.type === "settings") {
      const t = ev.target;
      const before = JSON.stringify(d.s);
      if (t.name === "dm-subarea-mode" && t.checked) d.s.subarea_mode = t.value;
      else if (t.id === "dlg-set-person") d.s.person_labels = t.checked;
      else if (t.id === "dlg-set-category") d.s.category_labels = t.checked;
      // Farbauswahl ein-/ausblenden (input + change feuern beide → nur bei Änderung)
      if (JSON.stringify(d.s) !== before) this._renderDialog();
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
    }
  }

  _dialogError(text) {
    const el = this._dialogHost.querySelector("#dlg-error");
    if (el) el.textContent = text;
  }

  async _saveCategory() {
    const d = this._dialog;
    const name = (d.name || "").trim();
    const icon = (d.icon || "").trim();
    const parent_id = d.parentId || null;
    // Hauptkategorien: „nein“ als null speichern, damit eine spätere
    // Unterordnung wieder vom neuen Elternteil erbt
    const offer = {};
    for (const view of OFFER_VIEWS) {
      const v = d.offer[view] ?? null;
      offer[view] = !parent_id && v === false ? null : v;
    }
    if (!name) {
      this._dialogError("Bitte einen Namen eingeben.");
      return;
    }
    if (icon && !/^[a-z0-9_-]+:[a-z0-9_-]+$/i.test(icon)) {
      this._dialogError("Das Icon bitte im Format mdi:name angeben.");
      return;
    }
    const msg =
      d.mode === "create"
        ? { type: "device_manager/category/create", name, icon, parent_id, offer }
        : { type: "device_manager/category/update", category_id: d.id, name, icon, parent_id, offer };
    // Label-Einstellungen nur senden, wenn sie im Dialog zu sehen waren
    if (this._settings().category_labels) {
      msg.ha_label = d.haLabel ?? null;
      msg.color = d.color || "";
    }
    try {
      await this._hass.callWS(msg);
      this._closeDialog();
      this._load();
    } catch (err) {
      this._dialogError(this._errMsg(err));
    }
  }

  async _deleteCategory() {
    try {
      await this._hass.callWS({ type: "device_manager/category/delete", category_id: this._dialog.id });
      this._closeDialog();
      this._load();
    } catch (err) {
      this._dialogError(this._errMsg(err));
    }
  }

  // ------------------------------------------------------------ Hilfen

  /** Kurze Meldung unten. action = { label, run } zeigt zusätzlich einen Knopf (z. B. Rückgängig). */
  _toast(text, action = null) {
    const t = this.shadowRoot.getElementById("toast");
    if (!t) return;
    t.textContent = text;
    if (action) {
      const btn = document.createElement("button");
      btn.className = "toast-btn";
      btn.textContent = action.label;
      btn.addEventListener("click", () => {
        t.classList.remove("show");
        clearTimeout(this._toastTimer);
        action.run();
      });
      t.appendChild(btn);
    }
    t.classList.add("show");
    clearTimeout(this._toastTimer);
    this._toastTimer = setTimeout(() => t.classList.remove("show"), action ? 7000 : 4000);
  }

  /** Wert aus dem Browser-Speicher (localStorage) lesen; bei Fehler `fallback`. */
  _lsGet(key, fallback) {
    try {
      const raw = window.localStorage.getItem(key);
      return raw === null ? fallback : JSON.parse(raw);
    } catch (_e) {
      return fallback;
    }
  }

  _lsSet(key, value) {
    try {
      window.localStorage.setItem(key, JSON.stringify(value));
    } catch (_e) {
      /* z. B. privater Modus: dann eben nicht merken */
    }
  }

  /** Element zum Event (Textknoten → Elternelement). */
  _el(ev) {
    const t = ev.target;
    return t && t.nodeType === 1 ? t : t && t.parentElement;
  }

  _errMsg(err) {
    return err && err.message ? err.message : String(err);
  }

  _escape(value) {
    return String(value ?? "").replace(
      /[&<>"']/g,
      (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c])
    );
  }
}

const STYLES = `
  :host {
    display: block;
    background: var(--primary-background-color);
    color: var(--primary-text-color);
    min-height: 100vh;
    font-family: var(--paper-font-body1_-_font-family, Roboto, sans-serif);
    --dm-aside-width: 320px;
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
  /* Zahnrad rechts in der Kopfzeile */
  .header-spacer { flex: 1; }
  .header-btn { position: relative; }
  /* Punkt am Update-Knopf, wenn eine neue Version bereitsteht */
  .update-dot {
    display: none; position: absolute; top: 8px; right: 8px;
    width: 8px; height: 8px; border-radius: 50%;
    background: var(--warning-color, #ff9800);
  }
  .header-btn.has-update .update-dot { display: block; }
  .header-btn {
    display: inline-flex; align-items: center; justify-content: center;
    width: 40px; height: 40px; border: none; border-radius: 50%; cursor: pointer;
    background: none; color: inherit; --mdc-icon-size: 24px;
  }
  .header-btn:hover { background: rgba(255, 255, 255, 0.12); }
  .brand { display: flex; align-items: baseline; gap: 8px; }
  .version { font-size: 12px; opacity: 0.75; }

  .layout { display: flex; height: calc(100vh - 56px); }
  aside {
    width: var(--dm-aside-width);
    flex: none;
    overflow-y: auto;
    background: var(--card-background-color);
    border-right: 1px solid var(--divider-color);
  }
  main { flex: 1; overflow-y: auto; padding: 16px; }
  /* Eingebettete Geräteseite: füllt den Bereich, scrollt selbst */
  main.device-mode { padding: 0; overflow: hidden; position: relative; min-width: 0; }
  main.device-mode > ha-config-devices { display: block; height: 100%; }
  main.device-mode > .device-frame { display: block; width: 100%; height: 100%; border: 0; }
  main.device-mode > .loading { padding: 16px; }
  @media (max-width: 700px) {
    /* Handy: Leiste oben, Geräteseite darunter mit fester Höhe */
    main.device-mode { height: calc(100vh - 56px); }
  }
  @media (max-width: 700px) {
    .layout { flex-direction: column; height: auto; }
    aside { width: auto; border-right: none; border-bottom: 1px solid var(--divider-color); }
  }

  .aside-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 12px 12px 8px 16px;
    font-weight: 500;
    color: var(--secondary-text-color);
    text-transform: uppercase;
    font-size: 12px;
    letter-spacing: 0.05em;
  }
  button { font: inherit; }
  .add {
    display: flex; align-items: center; gap: 4px;
    border: none; background: none; cursor: pointer;
    color: var(--primary-color);
    font-size: 13px; text-transform: none; letter-spacing: 0;
    padding: 4px 8px; border-radius: 6px;
    --mdc-icon-size: 18px;
  }
  .add:hover { background: var(--secondary-background-color); }

  /* Alle auf-/zuklappen und „+“ rechts in der Überschrift */
  .head-tools { display: flex; align-items: center; gap: 2px; }
  .head-btn {
    display: inline-flex; align-items: center; justify-content: center;
    width: 28px; height: 28px; padding: 0;
    border: none; background: none; border-radius: 50%; cursor: pointer;
    color: var(--secondary-text-color);
    --mdc-icon-size: 18px;
  }
  .head-btn:hover { background: var(--secondary-background-color); color: var(--primary-text-color); }

  /* Umschalter Kategorien / Bereiche / Labels */
  .view-wrap { position: relative; }
  .view-switch {
    display: flex; align-items: center; gap: 2px;
    border: none; background: none; cursor: pointer;
    color: inherit; font: inherit; text-transform: inherit; letter-spacing: inherit;
    padding: 4px 4px 4px 0; border-radius: 6px;
    --mdc-icon-size: 18px;
  }
  .view-switch:hover { color: var(--primary-text-color); }
  .view-menu {
    position: absolute; top: 100%; left: 0; z-index: 5;
    min-width: 160px; padding: 4px 0;
    background: var(--card-background-color);
    border-radius: 8px;
    box-shadow: 0 4px 16px rgba(0, 0, 0, 0.25);
    display: flex; flex-direction: column;
  }
  .view-menu[hidden] { display: none; }
  .view-menu button {
    border: none; background: none; cursor: pointer; text-align: left;
    padding: 8px 16px; font-size: 14px;
    color: var(--primary-text-color); text-transform: none; letter-spacing: 0;
  }
  .view-menu button:hover { background: var(--secondary-background-color); }
  .view-menu button.current { color: var(--primary-color); font-weight: 500; }

  section.cat { border-top: 2px solid transparent; border-bottom: 2px solid transparent; }
  section.cat.drop-into > .cat-head,
  section.cat.drop-into > .devices { background: rgba(var(--rgb-primary-color, 3, 169, 244), 0.12); }
  section.cat.drop-before { border-top-color: var(--primary-color); }
  section.cat.drop-after { border-bottom-color: var(--primary-color); }
  section.cat.fixed { margin-top: 8px; }
  /* Etagen-Überschrift in der Bereichs-Ansicht */
  .cat-head.floor { color: var(--secondary-text-color); text-transform: uppercase; font-size: 12px; letter-spacing: 0.04em; }
  .cat-head.floor .cat-icon { color: var(--secondary-text-color); }
  /* Markierte Geräte (Mehrfachauswahl) */
  .device { user-select: none; } /* Shift-Klick soll keinen Text markieren */
  .device.multi { background: rgba(var(--rgb-primary-color, 3, 169, 244), 0.22); }
  .multi-bar {
    display: flex; align-items: center; gap: 8px;
    margin: 0 8px 6px 8px; padding: 4px 10px; border-radius: 8px;
    background: rgba(var(--rgb-primary-color, 3, 169, 244), 0.12);
    font-size: 13px;
  }
  .multi-bar span { flex: 1; }

  /* Einrückung je Baumebene: --depth wird an jeder section gesetzt */
  section.cat { --dm-indent: calc(var(--depth, 0) * 18px); }

  .cat-head {
    display: flex; align-items: center; gap: 6px;
    padding: 6px 8px 6px calc(8px + var(--dm-indent));
    cursor: pointer; user-select: none;
    font-weight: 500;
  }
  .cat-head:hover { background: var(--secondary-background-color); }
  .cat-head .chev { --mdc-icon-size: 20px; color: var(--secondary-text-color); }
  .cat-head .cat-icon { --mdc-icon-size: 20px; color: var(--state-icon-color, var(--primary-color)); }
  /* Name und Anzahl: „Küche · 5“. Bei langen Namen wird nur der Name gekürzt,
     die Zahl bleibt sichtbar. */
  .cat-label { flex: 1; min-width: 0; display: flex; align-items: baseline; gap: 6px; }
  /* Icon + Name + Anzahl: normal (.plain) oder als Label-Pille (.pill) */
  .cat-main { flex: 1; min-width: 0; display: flex; align-items: center; }
  .plain { flex: 1; min-width: 0; display: flex; align-items: center; gap: 6px; }
  /* Label-Pille wie in HA: 28 px hoch, das Icon sitzt in einem 20-px-Kreis
     genau in der Mitte der linken Rundung ((28 − 20) / 2 = 4 px Abstand). */
  .pill {
    display: inline-flex; align-items: center; gap: 6px;
    min-width: 0; max-width: 100%; box-sizing: border-box;
    height: 28px; padding: 0 12px 0 4px; border-radius: 14px;
    background: var(--pill-bg);
    color: var(--pill-fg);
    font-size: 13px; font-weight: 500; line-height: 16px;
  }
  .pill > ha-icon, .pill > .cat-icon {
    flex: none; width: 20px; height: 20px; box-sizing: border-box;
    display: inline-flex; align-items: center; justify-content: center;
    /* ohne hinterlegte Kreisfläche; Icon 12 px (14 → 12,6 → nochmals −5 %) */
    background: none;
    color: inherit;
    --mdc-icon-size: 12px;
  }
  /* Profilbild einer Person: exakt 20 px rund, ohne Rand/Abstand, als Block –
     so sitzt es wie das Icon genau in der Mitte der linken Rundung
     (Pille 28 px hoch, links 4 px Abstand → (28 − 20) / 2 = 4 px rundum). */
  .pill > img.avatar {
    display: block; flex: none; align-self: center;
    width: 20px; height: 20px; min-width: 20px;
    margin: 0; padding: 0; border: 0; box-sizing: border-box;
    border-radius: 50%; object-fit: cover; object-position: center;
    background: none;
  }
  .pill .cat-label { flex: 0 1 auto; }
  .avatar { width: 20px; height: 20px; flex: none; border-radius: 50%; object-fit: cover; }
  .target .avatar { width: 20px; height: 20px; }
  .cat-head .pill .cat-icon { color: inherit; }
  .pill .count { color: inherit; opacity: 0.8; }
  .cat-name { min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .count { flex: none; font-weight: 400; color: var(--secondary-text-color); }
  /* Symbole zum Bearbeiten eng beieinander; das rechte bleibt am rechten Rand */
  .tools { display: flex; flex: none; }
  /* Plus mit Menü an Hauptbereichen: öffnet bei Mausberührung oder Klick */
  .plus-wrap { position: relative; display: inline-flex; }
  .plus-menu {
    display: none; position: absolute; top: 100%; right: 0; z-index: 6;
    flex-direction: column; min-width: 210px; padding: 4px 0;
    background: var(--card-background-color);
    border-radius: 8px; box-shadow: 0 4px 16px rgba(0, 0, 0, 0.25);
  }
  .plus-wrap:hover .plus-menu, .plus-wrap:focus-within .plus-menu { display: flex; }
  .plus-wrap:hover > .icon-btn, .plus-wrap:focus-within > .icon-btn { opacity: 1; background: var(--divider-color); }
  .plus-menu button {
    display: flex; align-items: center; gap: 10px;
    padding: 8px 14px; border: none; background: none; cursor: pointer; text-align: left;
    font-size: 14px; font-weight: 400; color: var(--primary-text-color);
    --mdc-icon-size: 18px; white-space: nowrap;
  }
  .plus-menu button:hover { background: var(--secondary-background-color); }
  .plus-menu button ha-icon { color: var(--secondary-text-color); }
  .plus-menu button.is-disabled { opacity: 0.45; cursor: default; }
  .plus-menu button.is-disabled:hover { background: none; }

  .icon-btn {
    display: inline-flex; align-items: center; justify-content: center;
    width: 28px; height: 28px; flex: none;
    border: none; background: none; border-radius: 50%;
    color: var(--secondary-text-color);
    cursor: pointer; opacity: 0.45;
    --mdc-icon-size: 18px;
  }
  .cat-head:hover .icon-btn, .device:hover .icon-btn, .device.selected .icon-btn { opacity: 1; }
  .icon-btn:hover { background: var(--divider-color); color: var(--primary-text-color); }
  @media (hover: none) { .icon-btn { opacity: 0.8; } }

  ul.devices { list-style: none; margin: 0; padding: 0 0 4px 0; }
  .device {
    display: flex; align-items: center; gap: 4px;
    /* rechts kein Innenabstand: zusammen mit margin-right steht das
       Verschieben-Symbol so genau unter dem Löschen-Symbol der Kategorie */
    padding: 2px 0 2px calc(44px + var(--dm-indent, 0px));
    min-height: 32px;
    cursor: grab;
    border-radius: 0 16px 16px 0;
    margin-right: 8px;
  }
  .device:hover { background: var(--secondary-background-color); }
  .device.selected {
    background: rgba(var(--rgb-primary-color, 3, 169, 244), 0.15);
    color: var(--primary-color);
  }
  .device.disabled .dev-name { opacity: 0.5; font-style: italic; }
  .device.dragging, .cat-head.dragging { opacity: 0.4; }
  .dev-name { flex: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .empty {
    padding: 6px 8px 8px calc(44px + var(--dm-indent, 0px));
    font-size: 13px; font-style: italic;
    color: var(--secondary-text-color);
  }

  .card {
    background: var(--card-background-color);
    border-radius: var(--ha-card-border-radius, 12px);
    box-shadow: var(--ha-card-box-shadow, 0 1px 3px rgba(0, 0, 0, 0.2));
    padding: 16px;
    max-width: 800px;
  }
  .card h2 { margin: 0 0 8px 0; font-weight: 400; }
  .placeholder {
    display: flex; flex-direction: column; align-items: center; justify-content: center;
    height: 100%; min-height: 200px;
    color: var(--secondary-text-color);
    --mdc-icon-size: 48px;
  }
  .hint { color: var(--secondary-text-color); }
  .pad { padding: 0 16px; }
  .error { color: var(--error-color, #db4437); padding: 0 16px; }
  .dialog .error { padding: 0; min-height: 1em; margin: 8px 0 0 0; }
  .text-btn {
    margin: 0 16px; border: none; background: none; cursor: pointer;
    color: var(--primary-color); padding: 4px 0;
  }

  .overlay {
    position: fixed; inset: 0; z-index: 10;
    background: rgba(0, 0, 0, 0.4);
    display: flex; align-items: center; justify-content: center;
    padding: 16px;
  }
  .dialog {
    background: var(--card-background-color);
    color: var(--primary-text-color);
    border-radius: var(--ha-dialog-border-radius, 16px);
    box-shadow: 0 8px 32px rgba(0, 0, 0, 0.3);
    padding: 20px 24px;
    width: 100%; max-width: 420px;
    max-height: 90vh; overflow-y: auto;
  }
  .dialog h2 { margin: 0 0 16px 0; font-size: 20px; font-weight: 400; }
  .field { display: block; margin-bottom: 12px; }
  .field > span { display: block; font-size: 12px; color: var(--secondary-text-color); margin-bottom: 4px; }
  .field textarea { resize: vertical; font: inherit; }
  .field input, .field select, .field textarea {
    width: 100%; box-sizing: border-box;
    padding: 8px 10px; font: inherit;
    color: var(--primary-text-color);
    background: var(--secondary-background-color);
    border: 1px solid var(--divider-color); border-radius: 8px;
  }
  .field input:focus, .field select:focus { outline: 2px solid var(--primary-color); outline-offset: -1px; }
  .field label > span { display: block; font-size: 12px; color: var(--secondary-text-color); margin-bottom: 4px; }
  .field ha-icon-picker { display: block; width: 100%; }
  .field .hint { margin: 4px 0 0 0; font-size: 12px; }
  /* Die Icon-Liste des Pickers darf über den Dialog hinausragen */
  .dialog.has-picker { overflow: visible; }
  .icon-row { display: flex; align-items: center; gap: 8px; }
  .icon-row ha-icon { --mdc-icon-size: 28px; color: var(--state-icon-color, var(--primary-color)); }
  .dialog .hint { font-size: 13px; }
  .dialog a { color: var(--primary-color); }
  .actions { display: flex; justify-content: flex-end; gap: 8px; margin-top: 12px; }
  .actions button {
    padding: 8px 16px; border: none; border-radius: 8px; cursor: pointer;
    background: var(--primary-color); color: var(--text-primary-color, #fff);
  }
  .actions button.secondary { background: none; color: var(--primary-color); }
  .actions button.danger { background: var(--error-color, #db4437); }
  .actions button:disabled { opacity: 0.4; cursor: default; }
  .targets { display: flex; flex-direction: column; gap: 4px; }
  .target {
    display: flex; align-items: center; gap: 10px;
    padding: 8px 10px 8px calc(10px + var(--depth, 0) * 18px); text-align: left;
    border: none; border-radius: 8px; cursor: pointer;
    background: none; color: var(--primary-text-color);
    --mdc-icon-size: 20px;
  }
  .target:hover { background: var(--secondary-background-color); }
  .target-head {
    display: flex; align-items: center; gap: 10px;
    padding: 10px 10px 4px 10px; --mdc-icon-size: 18px;
    font-size: 12px; text-transform: uppercase; letter-spacing: 0.04em;
    color: var(--secondary-text-color);
  }
  .checks { display: flex; flex-direction: column; gap: 2px; }
  .check {
    display: flex; align-items: center; gap: 10px;
    padding: 6px 10px; border-radius: 8px; cursor: pointer;
    --mdc-icon-size: 20px;
  }
  .check:hover { background: var(--secondary-background-color); }
  .check input { width: 18px; height: 18px; margin: 0; accent-color: var(--primary-color); }
  /* Plus ohne freigegebene Kategorie: ausgegraut, Tooltip nennt den Grund */
  .icon-btn.is-disabled, .cat-head:hover .icon-btn.is-disabled { opacity: 0.25; cursor: default; }
  .icon-btn.is-disabled:hover { background: none; color: var(--secondary-text-color); }

  /* Kategorie-Dialog: „Geräte anbieten für …“ */
  .field-title { display: block; font-size: 12px; color: var(--secondary-text-color); margin-bottom: 4px; }
  .dialog .hint.small { font-size: 12px; margin: -6px 0 12px 0; }
  /* Farbauswahl im Label-Dialog */
  .swatches { display: flex; flex-wrap: wrap; gap: 6px; }
  .swatch {
    width: 26px; height: 26px; padding: 0; border-radius: 50%; cursor: pointer;
    border: 1px solid var(--divider-color); background: none;
    display: inline-flex; align-items: center; justify-content: center;
    color: var(--secondary-text-color); --mdc-icon-size: 16px;
  }
  .person-head { display: flex; align-items: center; gap: 10px; margin-bottom: 8px; font-size: 16px; --mdc-icon-size: 28px; }
  .add-target { display: flex; align-items: center; gap: 8px; margin: 0 0 10px 0; min-width: 0; }
  .add-target > span:not(.pill) { flex: none; }
  .person-head .avatar { width: 32px; height: 32px; }
  .swatch.selected { outline: 2px solid var(--primary-text-color); outline-offset: 2px; }
  .field-title-row { display: flex; align-items: center; justify-content: space-between; margin-bottom: 4px; }
  .field-title-row .field-title { margin-bottom: 0; }
  .field-title-row .info { --mdc-icon-size: 18px; color: var(--secondary-text-color); cursor: help; }
  .offer-row { display: flex; align-items: center; gap: 10px; padding: 4px 0; cursor: pointer; }
  .field .offer-row input { width: 18px; height: 18px; margin: 0; padding: 0; flex: none; accent-color: var(--primary-color); }
  .offer-row .note { font-size: 12px; color: var(--secondary-text-color); }
  .offer-row input { width: 18px; height: 18px; margin: 0; flex: none; accent-color: var(--primary-color); }

  /* Einstellungsdialog */
  .settings-group + .settings-group { margin-top: 14px; padding-top: 12px; border-top: 1px solid var(--divider-color); }
  .settings-group h3 { margin: 0 0 6px 0; font-size: 15px; font-weight: 500; }
  .settings-group .swatches { margin: 4px 0 2px 0; }
  .radio-row { display: flex; align-items: flex-start; gap: 10px; padding: 5px 0; cursor: pointer; }
  .radio-row input { margin: 3px 0 0 0; accent-color: var(--primary-color); }
  .radio-row .hint.small { margin: 0; }
  ul.changes { margin: 6px 0 10px 0; padding-left: 20px; }
  ul.changes li { margin-bottom: 6px; }

  /* Fenster „Geräte hinzufügen“ */
  .dialog.wide { max-width: 520px; }
  .search {
    width: 100%; box-sizing: border-box; margin-bottom: 8px;
    padding: 8px 10px; font: inherit;
    color: var(--primary-text-color);
    background: var(--secondary-background-color);
    border: 1px solid var(--divider-color); border-radius: 8px;
  }
  .search:focus { outline: 2px solid var(--primary-color); outline-offset: -1px; }
  .add-list { max-height: 50vh; overflow-y: auto; margin: 0 -8px; padding: 0 8px; }
  .add-group + .add-group { margin-top: 8px; }
  .check.group-head { font-weight: 500; position: sticky; top: 0; background: var(--card-background-color); z-index: 1; }
  .check.dev-row { padding-left: 34px; min-width: 0; }
  .check .note { margin-left: auto; padding-left: 8px; flex: none; font-size: 12px; color: var(--secondary-text-color); }
  .check.done { opacity: 0.55; cursor: default; }

  .text-btn.inline {
    display: inline-flex; align-items: center; gap: 4px;
    margin: 8px 0 0 0; --mdc-icon-size: 18px;
  }
  .target.current { opacity: 0.5; cursor: default; }
  .target.current::after { content: "(aktuell)"; margin-left: auto; font-size: 12px; }

  .toast {
    position: fixed; left: 50%; bottom: 24px; transform: translate(-50%, 100px);
    background: var(--primary-text-color); color: var(--primary-background-color);
    padding: 10px 16px; border-radius: 8px;
    transition: transform 0.2s; z-index: 20; max-width: 90vw;
  }
  .toast.show { transform: translate(-50%, 0); }
  .toast-btn {
    margin-left: 16px; padding: 2px 6px; border: none; background: none; cursor: pointer;
    color: var(--primary-color); font-weight: 500; text-transform: uppercase; font-size: 13px;
  }
`;

customElements.define("device-manager-panel", DeviceManagerPanel);
