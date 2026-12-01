/**
 * Device Manager Panel (Stufe 2a: Kategorien-Seitenleiste mit Unterkategorien)
 *
 * Kategorien bilden einen Baum (Feld parent_id). Unterkategorien entstehen über
 * den Ordner-Plus-Knopf einer Kategorie, über „Übergeordnete Kategorie“ im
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
 *                    Gruppiert wird nach Kategorien, Bereichen oder Labels (VIEWS).
 *   _renderMain()    rechter Bereich (vorerst Platzhalter)
 *   _renderDialog()  Dialoge (Kategorie anlegen/bearbeiten/löschen, Verschieben)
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
 * Die Seitenleiste kann Geräte auf drei Arten gruppieren (Umschalter oben links):
 *   categories  eigene Kategorien des Device Managers (Baum, voll bearbeitbar)
 *   areas       Bereiche von Home Assistant  (vorerst nur Anzeige)
 *   labels      Labels von Home Assistant    (vorerst nur Anzeige; ein Gerät kann
 *               mehrere Labels haben und erscheint dann mehrfach)
 *   persons     Personen von Home Assistant; die Zuordnung (eine Person je
 *               Gerät) speichert der Device Manager selbst
 * `editable: false` heißt: Anlegen, Bearbeiten, Löschen und Zuordnen sind als
 * Knöpfe/Gesten schon vorhanden, zeigen aber nur einen Hinweis. Später sollen
 * dort die Standard-Dialoge von HA zum Anlegen von Bereichen/Labels erscheinen.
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
    this._selected = null; // ID des markierten Geräts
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
    return (this._data[this._view] || [])
      .map((g) => ({ ...g, parent_id: null, collapsed: collapsed.has(g.id) }))
      .sort((a, b) => COLLATOR.compare(a.name, b.name));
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
    return `--pill-color: ${this._colorCss(color) || "var(--secondary-text-color)"}`;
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
   * Platzhalter für Funktionen, die in Bereichs-/Label-Ansicht noch nicht
   * umgesetzt sind. Die Aktion wird ignoriert, es erscheint nur ein Hinweis.
   */
  _notSupported(what) {
    this._toast(`Noch nicht unterstützt: ${what}`);
  }

  /** „+“-Knopf oben: neue Gruppe in der aktuellen Ansicht anlegen. */
  _createGroup() {
    if (this._view === "categories") {
      this._openDialog({ type: "category", mode: "create", name: "", icon: "", parentId: null, offer: {} });
    } else {
      // Später: Standard-Dialog von HA zum Anlegen eines Bereichs bzw. Labels
      this._notSupported(`${VIEWS[this._view].one} anlegen`);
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
    const ids = deviceIds.filter((id) => {
      const dev = this._device(id);
      return dev && (dev.person_id ?? null) !== personId;
    });
    if (!ids.length) return;
    ids.forEach((id) => (this._device(id).person_id = personId));
    this._renderTree();
    this._call({ type: "device_manager/device/assign_person", device_ids: ids, person_id: personId });
  }

  /** Gerät verschieben. categoryId = null bedeutet „Nicht zugeordnet“. */
  _assign(deviceId, categoryId) {
    const dev = this._device(deviceId);
    if (!dev || (dev.category_id ?? null) === categoryId) return;
    dev.category_id = categoryId;
    this._renderTree();
    this._call({
      type: "device_manager/device/assign",
      device_id: deviceId,
      category_id: categoryId,
    });
  }

  /**
   * Bereich eines Geräts setzen (areaId null = „Ohne Bereich“).
   * Alle Wege (Drag & Drop, „Verschieben nach …“) laufen hier zusammen.
   * Vorerst nur ein Hinweis – später: config/device_registry/update mit area_id.
   */
  _setArea(deviceId, areaId) {
    const dev = this._device(deviceId);
    if (!dev || (dev.area_id ?? null) === areaId) return;
    const target = areaId ? `Bereich „${this._areaName(areaId)}“` : "„Ohne Bereich“";
    this._notSupported(`„${dev.name}“ nach ${target} verschieben`);
  }

  /**
   * Labels eines Geräts ändern: `add` hinzufügen, `remove` entfernen (Label-IDs).
   * Alle Wege (Drag & Drop, Entfernen-Symbol, Dialog) laufen hier zusammen.
   * Vorerst nur ein Hinweis – später: config/device_registry/update mit labels,
   * danach Meldung mit „Rückgängig“.
   */
  _applyLabels(deviceId, add, remove) {
    const dev = this._device(deviceId);
    if (!dev) return;
    const has = new Set(dev.labels || []);
    add = add.filter((id) => id && id !== UNASSIGNED && !has.has(id));
    remove = remove.filter((id) => id && id !== UNASSIGNED && has.has(id));
    if (!add.length && !remove.length) return;

    const names = (ids) => ids.map((id) => `„${this._labelName(id)}“`).join(", ");
    let what;
    if (add.length && remove.length) {
      what =
        add.length === 1 && remove.length === 1
          ? `„${dev.name}“ von Label ${names(remove)} nach ${names(add)} verschieben`
          : `Labels von „${dev.name}“ ändern (hinzufügen: ${names(add)}; entfernen: ${names(remove)})`;
    } else if (add.length) {
      what = `${add.length === 1 ? "Label" : "Labels"} ${names(add)} zu „${dev.name}“ hinzufügen`;
    } else {
      what = `${remove.length === 1 ? "Label" : "Labels"} ${names(remove)} von „${dev.name}“ entfernen`;
    }
    this._notSupported(what);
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
      if (ev.key === "Escape") this._showViewMenu(false);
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
    const emptyLast = (parts) => [
      ...parts.filter((p) => p.total > 0),
      ...parts.filter((p) => p.total === 0).sort((a, b) => COLLATOR.compare(a.name, b.name)),
    ];

    const branch = (node, depth) => {
      const parts = emptyLast(this._children(node.id, nodes).map((child) => branch(child, depth + 1)));
      const devices = groups.get(node.id);
      const total = devices.length + parts.reduce((sum, p) => sum + p.total, 0);
      const html = this._sectionHtml({
        id: node.id,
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
      return { html, total, name: node.name };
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
    this._tree.innerHTML =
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

  _areaName(id) {
    const a = this._data && (this._data.areas || []).find((x) => x.id === id);
    return a ? a.name : id;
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

  /** Icon – oder, falls vorhanden, ein rundes Bild (Profilbild einer Person). */
  _iconHtml(icon, picture, cls = "") {
    const e = (v) => this._escape(v);
    return picture
      ? `<img class="avatar ${cls}" src="${e(picture)}" alt="" />`
      : `<ha-icon class="${cls}" icon="${e(icon)}"></ha-icon>`;
  }

  _sectionHtml({ id, name, icon, picture, color, collapsed, devices, depth, total, childrenHtml = "", hasChildren = false, fixed = false }) {
    const editable = VIEWS[this._view].editable;
    // Labels erscheinen wie in HA als Pille in ihrer Farbe („Ohne Label“ nicht)
    const pill = this._view === "labels" && !fixed;
    const e = (v) => this._escape(v);
    devices.sort((a, b) => COLLATOR.compare(a.name, b.name));

    const items = devices.length
      ? devices
          .map(
            (d) => `
        <li class="device${d.disabled ? " disabled" : ""}${d.id === this._selected ? " selected" : ""}"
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
              : this._addDevicesBtnHtml(id)
          }
          <button class="icon-btn" data-action="cat-edit" data-id="${e(id)}" title="Bearbeiten" aria-label="Bearbeiten">
            <ha-icon icon="mdi:pencil"></ha-icon>
          </button>
          <button class="icon-btn" data-action="cat-delete" data-id="${e(id)}" title="Löschen" aria-label="Löschen">
            <ha-icon icon="mdi:delete"></ha-icon>
          </button>
        </span>`;

    // Zahl im Kopf: Geräte im ganzen Zweig. Weicht sie von den direkt
    // zugeordneten ab, steht die Aufteilung im Tooltip.
    const countTitle =
      total !== devices.length ? ` title="${devices.length} direkt, ${total} mit Unterkategorien"` : "";

    // Unterkategorien stehen über den Geräten (wie Ordner vor Dateien).
    // Die Geräteliste entfällt, wenn sie leer ist und es Unterkategorien gibt.
    const body = collapsed
      ? ""
      : `${hasChildren ? `<div class="children">${childrenHtml}</div>` : ""}
         ${devices.length || !hasChildren ? `<ul class="devices">${items}</ul>` : ""}`;

    return `
      <section class="cat${fixed ? " fixed" : ""}" data-cat="${e(id)}" style="--depth:${depth}">
        <div class="cat-head" data-action="cat-toggle" data-id="${e(id)}" ${fixed || !editable ? "" : 'draggable="true"'}>
          <ha-icon class="chev" icon="mdi:chevron-${collapsed ? "right" : "down"}"></ha-icon>
          <span class="cat-main">
            <span class="${pill ? "pill" : "plain"}"${pill ? ` style="${e(this._pillStyle(color))}"` : ""}>
              ${this._iconHtml(icon || DEFAULT_ICON, picture, "cat-icon")}
              <span class="cat-label">
                <span class="cat-name">${e(name)}</span>
                <span class="count"${countTitle}>·&nbsp;${total}</span>
              </span>
            </span>
          </span>
          ${tools}
        </div>
        ${body}
      </section>`;
  }

  _renderMain() {
    if (!this._main) return;
    const dev = this._selected ? this._device(this._selected) : null;
    this._main.innerHTML = dev
      ? `<div class="card">
           <h2>${this._escape(dev.name)}</h2>
           <p class="hint">Die Detailansicht für Geräte folgt in einem späteren Schritt.</p>
         </div>`
      : `<div class="placeholder">
           <ha-icon icon="mdi:gesture-tap"></ha-icon>
           <p>Wähle links ein Gerät aus.</p>
         </div>`;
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
      }
      // Bereiche/Labels: Bearbeiten, Löschen und Zuordnen sind vorbereitet,
      // aber noch nicht umgesetzt (später: Standard-Dialoge von HA)
      if (!VIEWS[this._view].editable) {
        switch (action) {
          case "cat-edit":
            this._notSupported(`${one} bearbeiten`);
            return;
          case "cat-delete":
            this._notSupported(`${one} löschen`);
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
          this._openDialog({ type: "category", mode: "create", name: "", icon: "", parentId: id, offer: {} });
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
    if (devEl) {
      this._selected = devEl.dataset.device;
      this._renderTree();
      this._renderMain();
    }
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
    // weil dasselbe Gerät unter mehreren Labels steht)
    this._drag = dev
      ? { kind: "device", id: dev.dataset.device, from: dev.closest("section.cat").dataset.cat }
      : { kind: "category", id: head.dataset.id };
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

    if (this._drag.kind === "device") {
      const dev = this._device(this._drag.id);
      if (!dev) return null;
      const nodeIds = new Set(this._nodes().map((n) => n.id));
      const current = this._groupIds(dev, nodeIds);
      const from = this._drag.from;

      if (this._view === "labels") {
        // Auf „Ohne Label“: das Label entfernen, aus dem gezogen wurde
        if (targetId === UNASSIGNED) {
          return from === UNASSIGNED ? null : { section, targetId, mode: "into", op: "unlabel" };
        }
        if (current.includes(targetId)) return null; // hat das Label schon
        // Shift: verschieben (Quell-Label entfernen), sonst nur hinzufügen
        const op = ev.shiftKey && from !== UNASSIGNED ? "move" : "add";
        return { section, targetId, mode: "into", op };
      }

      if (current.includes(targetId) || (!current.length && targetId === UNASSIGNED)) return null;
      return { section, targetId, mode: "into", op: "move" };
    }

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
    if (drag.kind === "device" && this._view === "areas") {
      this._setArea(drag.id, info.targetId === UNASSIGNED ? null : info.targetId);
    } else if (drag.kind === "device" && this._view === "persons") {
      this._assignPerson(drag.id, info.targetId === UNASSIGNED ? null : info.targetId);
    } else if (drag.kind === "device" && this._view === "labels") {
      if (info.op === "add") this._applyLabels(drag.id, [info.targetId], []);
      else if (info.op === "move") this._applyLabels(drag.id, [info.targetId], [drag.from]);
      else this._applyLabels(drag.id, [], [drag.from]); // auf „Ohne Label“
    } else if (drag.kind === "device") {
      this._assign(drag.id, info.targetId === UNASSIGNED ? null : info.targetId);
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
        <div class="field" id="dlg-offer">${this._offerFieldsHtml(d)}</div>`;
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
      if (d.view === "areas" || d.view === "persons") {
        // Flache Liste: Bereiche bzw. Personen
        const field = d.view === "areas" ? "area_id" : "person_id";
        const groups = (this._data ? this._data[d.view] || [] : []).slice();
        groups.sort((a, b) => COLLATOR.compare(a.name, b.name));
        const value = dev ? dev[field] : null;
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
            .map(
              (t) => `
            <button class="target${t.id === current ? " current" : ""}" data-action="dlg-move"
                    data-id="${e(t.id)}" ${t.id === current ? "disabled" : ""} style="--depth:${t.depth}">
              ${this._iconHtml(t.icon || DEFAULT_ICON, t.picture)}<span>${e(t.name)}</span>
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
                    <span class="pill" style="${e(this._pillStyle(l.color))}">
                      <ha-icon icon="${e(l.icon || VIEWS.labels.defaultIcon)}"></ha-icon>
                      <span>${e(l.name)}</span>
                    </span>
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
    } else if (d.type === "add-devices") {
      const v = VIEWS[d.view];
      const group = (this._data ? this._data[d.view] || [] : []).find((g) => g.id === d.groupId);
      title = "Geräte hinzufügen";
      body = `
        <p class="hint">zu ${d.view === "persons" ? "" : `${v.one} `}„${e(group ? group.name : "")}“</p>
        <input id="dlg-search" class="search" type="search" placeholder="Geräte suchen …"
               autocomplete="off" value="${e(d.query)}" />
        <div class="add-list" id="add-list">${this._addListHtml(d)}</div>`;
      actions += `<button id="dlg-add-btn" data-action="dlg-add-devices" ${d.selected.size ? "" : "disabled"}>${this._addBtnText(d)}</button>`;
    }

    this._dialogHost.innerHTML = `
      <div class="overlay" data-action="dlg-backdrop">
        <div class="dialog${d.type === "category" ? " has-picker" : ""}${d.type === "add-devices" ? " wide" : ""}" role="dialog" aria-modal="true">
          <h2>${title}</h2>
          ${body}
          <p class="error" id="dlg-error"></p>
          <div class="actions">${actions}</div>
        </div>
      </div>`;

    if (d.type === "category") this._renderIconField();
    if (d.type === "add-devices") this._updateAddDialog();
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

  /** „Hinzufügen“ im Fenster: Personen werden gespeichert, Bereiche/Labels noch nicht. */
  _addSelectedDevices() {
    const d = this._dialog;
    const ids = [...d.selected];
    const group = (this._data[d.view] || []).find((g) => g.id === d.groupId);
    const name = group ? group.name : "";
    const count = ids.length === 1 ? `„${(this._device(ids[0]) || {}).name}“` : `${ids.length} Geräte`;
    this._closeDialog();
    if (!ids.length) return;
    if (d.view === "persons") {
      this._assignPersonMany(ids, d.groupId);
    } else if (d.view === "areas") {
      // Später: Bereich der Geräte setzen
      this._notSupported(`${count} zu Bereich „${name}“ hinzufügen`);
    } else {
      // Später: Label zu den Geräten hinzufügen
      this._notSupported(`Label „${name}“ zu ${count} hinzufügen`);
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
      picker.placeholder = DEFAULT_ICON;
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
      if (!ok || !this._dialog || this._dialog.type !== "category") return;
      const f = this._dialogHost.querySelector("#dlg-icon-field");
      if (!f) return;
      f.innerHTML = "";
      this._renderIconField();
    });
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
          await withTimeout(customElements.whenDefined("partial-panel-resolver"), 5000);
          const ppr = document.createElement("partial-panel-resolver");
          ppr.hass = { panels: [{ url_path: "tmp", component_name: "config" }] };
          ppr._updateRoutes();
          await ppr.routerOptions.routes.tmp.load();
          await withTimeout(customElements.whenDefined("ha-panel-config"), 5000);
          const cpr = document.createElement("ha-panel-config");
          await cpr.routerOptions.routes.automation.load();
          await withTimeout(customElements.whenDefined("ha-selector"), 5000);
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
        if (ev.target === a) this._closeDialog(); // nur Klick neben den Dialog
        return;
      case "dlg-cancel":
        this._closeDialog();
        return;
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
      case "dlg-label-new":
        // Später: Standard-Dialog von HA zum Anlegen eines Labels
        this._notSupported("Label anlegen");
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
      case "dlg-name":
        d.name = ev.target.value;
        break;
      case "dlg-parent": {
        d.parentId = ev.target.value || null;
        // „Wie übergeordnet (ja/nein)“ hängt vom Elternteil ab → neu zeichnen
        const offer = this._dialogHost.querySelector("#dlg-offer");
        if (offer) offer.innerHTML = this._offerFieldsHtml(d);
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
    if (ev.key === "Escape") this._closeDialog();
    else if (ev.key === "Enter" && ev.target.localName !== "select" && this._dialog && this._dialog.type === "category") {
      this._saveCategory();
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

  _toast(text) {
    const t = this.shadowRoot.getElementById("toast");
    if (!t) return;
    t.textContent = text;
    t.classList.add("show");
    clearTimeout(this._toastTimer);
    this._toastTimer = setTimeout(() => t.classList.remove("show"), 4000);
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
  .pill {
    display: inline-flex; align-items: center; gap: 6px;
    min-width: 0; max-width: 100%; box-sizing: border-box;
    padding: 2px 12px 2px 8px; border-radius: 16px;
    background: color-mix(in srgb, var(--pill-color) 30%, transparent);
    color: var(--primary-text-color);
    --mdc-icon-size: 18px;
  }
  .pill .cat-label { flex: 0 1 auto; }
  .avatar { width: 20px; height: 20px; flex: none; border-radius: 50%; object-fit: cover; }
  .target .avatar { width: 20px; height: 20px; }
  .cat-head .pill .cat-icon { --mdc-icon-size: 18px; color: inherit; }
  .pill .count { color: inherit; opacity: 0.7; }
  .cat-name { min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .count { flex: none; font-weight: 400; color: var(--secondary-text-color); }
  /* Symbole zum Bearbeiten eng beieinander; das rechte bleibt am rechten Rand */
  .tools { display: flex; flex: none; }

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
  .field input, .field select {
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
  .field-title-row { display: flex; align-items: center; justify-content: space-between; margin-bottom: 4px; }
  .field-title-row .field-title { margin-bottom: 0; }
  .field-title-row .info { --mdc-icon-size: 18px; color: var(--secondary-text-color); cursor: help; }
  .offer-row { display: flex; align-items: center; gap: 10px; padding: 4px 0; cursor: pointer; }
  .field .offer-row input { width: 18px; height: 18px; margin: 0; padding: 0; flex: none; accent-color: var(--primary-color); }
  .offer-row .note { font-size: 12px; color: var(--secondary-text-color); }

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
`;

customElements.define("device-manager-panel", DeviceManagerPanel);
