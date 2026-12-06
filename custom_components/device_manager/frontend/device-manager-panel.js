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

// Verwaltungsseiten von HA je Ansicht (Knopf in der Leisten-Kopfzeile)
const HA_PAGES = {
  areas: "/config/areas/dashboard",
  labels: "/config/labels",
  persons: "/config/person",
};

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
// Seitenleiste: Breite (per Griff am rechten Rand ziehbar). Hochkant/Handy
// klappt der Baum nach oben weg (siehe _setAsideCollapsed) – nicht gemerkt.
const LS_ASIDE_WIDTH = "device_manager.aside_width";
const LS_SELECTED = "device_manager.selected"; // zuletzt angezeigtes Gerät
const LS_TABS = "device_manager.tabs"; // geöffnete Geräte (Tabs)
const LS_ACTIVE_TAB = "device_manager.active_tab"; // zuletzt aktiver Tab (auch Übersicht/Einstellungen)
const ASIDE_DEFAULT = 320;
const ASIDE_MIN = 220;
const ASIDE_MAX = 800;

// Anzeigenamen der Eigenschaften, die Device Tools ändern kann
const DT_ATTR_LABELS = {
  manufacturer: "Hersteller",
  model: "Modell",
  model_id: "Modell-ID",
  sw_version: "Firmware",
  hw_version: "Hardware-Version",
  serial_number: "Seriennummer",
  via_device_id: "Verbunden über",
  configuration_url: "Konfigurations-URL",
  entry_type: "Gerätetyp",
  device_id: "Gerät",
  entity_category: "Entitätskategorie",
};

/**
 * Unterebenen eines Geräts im Baum (in allen Ansichten):
 *   die Entitätsgruppen wie auf der Geräteseite von HA (Steuerelemente,
 *   Sensoren, …) direkt unter dem Gerät, darin die Entitäten
 * Auf-/zugeklappt merkt sich der Browser (LS_TREE_OPEN).
 */
const LS_TREE_OPEN = "device_manager.device_tree"; // alle Knoten starten zugeklappt
const LS_OV_COLLAPSED = "device_manager.overview_collapsed"; // zugeklappte Gruppen der ⇄-Übersicht
// Geräteinformation (eigene Geräteseite: Karte und Dialog „bearbeiten“)
const INFO_FIELDS = [
  ["name", "Name"],
  ["manufacturer", "Hersteller"],
  ["model", "Modell"],
  ["model_id", "Modell-ID"],
  ["sw_version", "Firmware"],
  ["hw_version", "Hardware-Version"],
  ["serial_number", "Seriennummer"],
];
// Gruppen wie auf der Geräteseite von HA: Kategorie Konfiguration/Diagnose,
// sonst nach Domain (event → Ereignisse, sensor/binary_sensor → Sensoren)
const ENTITY_GROUPS = [
  ["control", "Steuerelemente", "mdi:tune-variant"],
  ["sensor", "Sensoren", "mdi:eye-outline"],
  ["event", "Ereignisse", "mdi:bell-outline"],
  ["config", "Konfiguration", "mdi:cog-outline"],
  ["diagnostic", "Diagnose", "mdi:stethoscope"],
];
const SENSOR_DOMAINS = ["sensor", "binary_sensor"];
const RELATED_GROUPS = [
  ["automation", "Automationen", "mdi:robot", "Automation"],
  ["script", "Skripte", "mdi:script-text-outline", "Skript"],
  ["scene", "Szenen", "mdi:palette", "Szene"],
];
// Hover-Texte der Links zu Seiten von HA – alle im Stil „<Ziel> in Home Assistant öffnen“
const haLinkTitle = (what) => `${what} in Home Assistant öffnen`;
// Ersatz-Icons je Domain, wenn die Entität selbst keins hat
const DOMAIN_ICONS = {
  automation: "mdi:robot",
  binary_sensor: "mdi:checkbox-blank-circle-outline",
  button: "mdi:gesture-tap-button",
  camera: "mdi:video",
  climate: "mdi:thermostat",
  cover: "mdi:window-shutter",
  event: "mdi:bell-ring-outline",
  fan: "mdi:fan",
  light: "mdi:lightbulb",
  lock: "mdi:lock",
  media_player: "mdi:cast",
  number: "mdi:ray-vertex",
  scene: "mdi:palette",
  script: "mdi:script-text-outline",
  select: "mdi:format-list-bulleted",
  sensor: "mdi:eye",
  switch: "mdi:toggle-switch-variant",
  text: "mdi:form-textbox",
  update: "mdi:package-up",
  vacuum: "mdi:robot-vacuum",
};

// Sortiert wie ein Mensch: ä bei a, "Lampe 2" vor "Lampe 10"
const COLLATOR = new Intl.Collator("de", { sensitivity: "base", numeric: true });

class DeviceManagerPanel extends HTMLElement {
  constructor() {
    super();
    this._hass = null;
    this._narrow = false;
    this._data = null; // Antwort von device_manager/data
    this._error = null;
    // ID des Geräts, dessen Seite rechts angezeigt wird. Gemerkt (LS_SELECTED),
    // weil HA das Panel beim Wegnavigieren verwirft und neu anlegt
    this._sel = this._lsGet(LS_SELECTED, null) || null;
    // Geöffnete Geräte als Tabs über dem Inhalt (gemerkt, Reihenfolge wie geöffnet)
    const tabs = this._lsGet(LS_TABS, []);
    this._tabs = Array.isArray(tabs) ? tabs.filter((t) => typeof t === "string") : [];
    if (this._sel && !this._tabs.includes(this._sel)) this._tabs.push(this._sel);
    // War zuletzt die Übersicht oder die Einstellungen vorn, nach dem ersten
    // Laden wieder dorthin (ein Gerät stellt schon LS_SELECTED wieder her)
    this._restoreTab = this._lsGet(LS_ACTIVE_TAB, null);
    this._scrollToSel = true; // nach dem Laden das Gerät links in Sicht bringen
    // Rechter Bereich zeigt statt einer Geräteseite die Übersicht (⇄) oder die Einstellungen
    this._mainMode = null; // null | "overview" | "settings"
    this._ovData = null; // Antwort von device_manager/overrides/overview
    this._ovError = null;
    this._set = null; // Einstellungsseite: { page, step, s, changes }
    this._wiz = null; // Stand des Import-Assistenten (device_manager/import/device_tools/status)
    this._wizError = null;
    this._wizBusy = false;
    this._wizDetails = false; // Daten von Device Tools im Assistenten aufgeklappt
    this._dt = null; // Bestandsaufnahme von Device Tools (device_manager/device_tools/inventory)
    this._dtImportResult = null;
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
    // Unterebenen der Geräte (siehe LS_TREE_OPEN): aufgeklappte Knoten
    const open = this._lsGet(LS_TREE_OPEN, []);
    // (Einträge mit "!" stammen von früher offenen Standard-Knoten → weg)
    // (… und mit ":rel"/":ent" von früheren Zwischenknoten „Zugehörig“/„Entitäten“)
    this._open = new Set(
      (Array.isArray(open) ? open : []).filter((k) => !/^!|:rel(:|$)|:ent$/.test(String(k)))
    );
    this._inactiveOpen = new Set(); // Entitätsgruppen mit aufgeklappten deaktivierten (nicht gemerkt)
    // ⇄-Übersicht: zugeklappte Gruppen ("own" | "changed" | "entities")
    const ovCollapsed = this._lsGet(LS_OV_COLLAPSED, []);
    this._ovCollapsed = new Set(Array.isArray(ovCollapsed) ? ovCollapsed : []);
    // Rechts: eigene Geräteseite ("own") oder die von HA ("ha")
    // Immer die eigene Seite; die von HA gibt es per ↗ neben dem Gerätenamen
    this._devicePage = "own";
    this._ownFor = null; // Gerät, dessen eigene Seite gerade steht
    this._activity = null; // Logbuch der eigenen Geräteseite
    this._actFor = null;
    this._actUnsub = null;
    this._related = new Map(); // Gerät → { loading } | { data } | { error }
    this._entsByDev = null; // Gerät → Entitäten (aus this._data.entities)
    this._entMulti = new Set(); // markierte Entitäten (gemeinsam ziehen)
    this._entAnchor = null; // Ausgangspunkt für Umschalt-Klick
    this.attachShadow({ mode: "open" });
  }

  get _selected() {
    return this._sel;
  }

  /** Gerät anzeigen; es bekommt dabei einen Tab (falls noch keiner offen ist). */
  set _selected(id) {
    this._sel = id || null;
    this._lsSet(LS_SELECTED, this._sel);
    if (this._sel && !this._tabs.includes(this._sel)) {
      this._tabs.push(this._sel);
      this._lsSet(LS_TABS, this._tabs);
    }
  }

  // ------------------------------------------------------------ Tabs über dem Inhalt
  // Je geöffnetem Gerät ein Tab (this._tabs, gemerkt in LS_TABS), dazu je ein
  // Tab für die ⇄-Übersicht ("@overview") und die Einstellungen ("@settings").
  // Aktiv: Übersicht/Einstellungen, wenn sie rechts stehen, sonst this._selected.

  /** Anzeige eines Tabs: { id, name, icon?, disabled? } oder null (Gerät weg). */
  _tabInfo(id) {
    if (id === "@overview") return { id, name: "Überschrieben", icon: "mdi:swap-horizontal-bold" };
    if (id === "@settings") return { id, name: "Einstellungen", icon: "mdi:cog" };
    const d = this._device(id);
    return d ? { id, name: d.name, disabled: d.disabled } : null;
  }

  _activeTab() {
    return this._mainMode ? `@${this._mainMode}` : this._selected;
  }

  /** Tab nach vorn holen (Gerät, Übersicht oder Einstellungen). */
  _activateTab(id) {
    if (id === "@overview") this._openOverview();
    else if (id === "@settings") {
      // Offene Einstellungen behalten ihren Stand (auch ungespeicherte Änderungen)
      if (this._set) this._showMain("settings");
      else this._openSettings();
    } else this._openDeviceFromMain(id);
  }

  _renderTabs() {
    const host = this._tabsEl;
    if (!host) return;
    const e = (v) => this._escape(v);
    const tabs = this._data ? this._tabs.map((id) => this._tabInfo(id)).filter(Boolean) : [];
    host.hidden = !tabs.length;
    if (!tabs.length) {
      host.innerHTML = "";
      return;
    }
    const activeId = this._activeTab();
    if (this._restoreTab === null) this._lsSet(LS_ACTIVE_TAB, activeId || null); // fürs nächste Öffnen
    host.innerHTML =
      tabs
        .map(
          (d) => `
        <div class="tab${d.id === activeId ? " active" : ""}${d.disabled ? " disabled" : ""}" role="tab"
             aria-selected="${d.id === activeId}" data-tab="${e(d.id)}" title="${e(d.name)}">
          ${d.icon ? `<ha-icon class="tab-icon" icon="${d.icon}"></ha-icon>` : ""}
          <span class="tab-name">${e(d.name)}</span>
          <button class="tab-close" data-tab-close="${e(d.id)}" title="Tab schließen" aria-label="Tab schließen">
            <ha-icon icon="mdi:close"></ha-icon>
          </button>
        </div>`
        )
        .join("") +
      `<button class="tab tab-all" data-tabs-close-all title="Alle Tabs schließen" aria-label="Alle Tabs schließen">
         <ha-icon icon="mdi:close"></ha-icon>
       </button>`;
  }

  _onTabsClick(ev) {
    const close = ev.target.closest("[data-tab-close]");
    if (close) {
      this._closeTab(close.dataset.tabClose);
      return;
    }
    if (ev.target.closest("[data-tabs-close-all]")) {
      this._closeAllTabs();
      return;
    }
    const tab = ev.target.closest("[data-tab]");
    if (tab && tab.dataset.tab !== this._activeTab()) this._activateTab(tab.dataset.tab);
  }

  /** Tab schließen; war er aktiv, kommt der rechte Nachbar dran (sonst der linke). */
  _closeTab(id) {
    const i = this._tabs.indexOf(id);
    if (i >= 0) {
      this._tabs.splice(i, 1);
      this._lsSet(LS_TABS, this._tabs);
    }
    if (this._activeTab() !== id) {
      this._renderTree();
      this._renderMain();
      return;
    }
    if (id === "@settings") this._set = null; // Einstellungen beim nächsten Mal frisch
    const at = i >= 0 ? i : this._tabs.length;
    const next = this._tabs[at] || this._tabs[at - 1] || null;
    if (next) {
      this._activateTab(next);
      return;
    }
    this._mainMode = null;
    this._selected = null;
    this._renderTree();
    this._renderMain();
  }

  _closeAllTabs() {
    this._tabs = [];
    this._lsSet(LS_TABS, this._tabs);
    this._mainMode = null;
    this._selected = null;
    this._set = null;
    this._renderTree();
    this._renderMain();
  }

  // ------------------------------------------------------------ Eigenschaften von HA

  set hass(hass) {
    const first = !this._hass;
    this._hass = hass;
    if (this._menu) this._menu.hass = hass;
    // Eingebettete Geräteseite braucht jeden neuen Zustand (live Werte)
    if (this._deviceEl && this._deviceEl.localName !== "iframe") this._deviceEl.hass = hass;
    this._refreshUpdateBadge();
    this._updateOwnStates(); // eigene Geräteseite: Zustände live
    if (!first) {
      // Entitäts-Icons live (manche hängen vom Zustand ab, z. B. Tür offen/zu)
      this._hydrateStateIcons(this._tree);
      this._hydrateStateIcons(this._main);
    }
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
    this._applyDeviceLayout(); // Geräteseite an die neue Breite anpassen
  }

  set panel(_panel) {}

  // HA hängt das Panel beim Wechsel auf eine andere Seite aus und später wieder ein
  connectedCallback() {
    this._scrollToSel = true;
    if (this._hass && !this._subscribed) {
      this._subscribe();
      this._load();
    }
  }

  disconnectedCallback() {
    this._unsubscribe();
    this._unsubActivity();
  }

  // ------------------------------------------------------------ Daten

  async _load() {
    try {
      this._data = await this._hass.callWS({ type: "device_manager/data" });
      // In ein anderes zusammengefasste Geräte sind leer → nicht anzeigen
      // (stehen in der ⇄-Übersicht unter „Leere Geräte“)
      this._data.devices = (this._data.devices || []).filter((d) => !d.merged_into);
      this._error = null;
      // Einstellung „Anzahlen anzeigen“ (CSS blendet sie über :host(.no-counts) aus)
      this.classList.toggle("no-counts", this._settings().show_counts === false);
      this._entsByDev = null;
      if (this._selected && !this._device(this._selected)) this._selected = null;
      // Tabs gelöschter Geräte schließen
      const alive = this._tabs.filter((id) => id.startsWith("@") || this._device(id));
      if (alive.length !== this._tabs.length) {
        this._tabs = alive;
        this._lsSet(LS_TABS, this._tabs);
      }
      this._pruneOpen();
      // Offene ⇄-Übersicht mit aktualisieren (z. B. nach Zusammenfassen im Baum)
      if (this._mainMode === "overview") this._loadOverview();
      const restore = this._restoreTab;
      this._restoreTab = null;
      if ((restore === "@overview" || restore === "@settings") && this._tabs.includes(restore) && !this._mainMode) {
        this._activateTab(restore);
      }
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
        conn.subscribeEvents(onChange, "entity_registry_updated"), // Entitäten im Baum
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
   * Alle Wege (Drag & Drop, Dialog „Labels zuordnen“, Plus-Fenster) laufen hier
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
   * Labels an Entitäten hinzufügen/entfernen (Ziehen im Baum, Label-Dialog
   * der Entität). Sofort anzeigen, in HA speichern, „Rückgängig“ anbieten.
   */
  _applyEntityLabels(entityIds, add, remove, undoable = true) {
    const all = (this._data && this._data.entities) || [];
    const changes = [];
    for (const id of entityIds) {
      const ent = all.find((x) => x.id === id);
      if (!ent) continue;
      const has = new Set(ent.labels || []);
      const a = add.filter((l) => l && l !== UNASSIGNED && !has.has(l));
      const r = remove.filter((l) => l && l !== UNASSIGNED && has.has(l));
      if (a.length || r.length) changes.push({ ent, add: a, remove: r });
    }
    if (!changes.length) return;
    for (const c of changes) {
      c.ent.labels = [...new Set([...(c.ent.labels || []).filter((l) => !c.remove.includes(l)), ...c.add])];
    }
    this._entMulti.clear();
    this._renderTree();
    this._call({
      type: "device_manager/entity/set_labels",
      entity_ids: changes.map((c) => c.ent.id),
      add,
      remove,
    });

    if (!undoable) return;
    const names = (ids) => ids.map((id) => `„${this._labelName(id)}“`).join(", ");
    let who = `${changes.length} Entitäten`;
    if (changes.length === 1) {
      const ent = changes[0].ent;
      const dev = this._device(ent.device_id);
      who = `„${dev ? this._entityName(ent, dev) : ent.id}“`;
    }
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
        for (const c of changes) this._applyEntityLabels([c.ent.id], c.remove, c.add, false);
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
        <button class="brand-link" id="brand-link" title="Device Manager im Marketplace öffnen">
          <img class="logo" src="/device_manager_brand/icon.png" alt="" />
          <span class="brand"><span>Device Manager</span></span>
        </button>
        <span class="header-spacer"></span>
        <button class="header-btn" id="update-btn" title="Update suchen und installieren" aria-label="Update suchen und installieren">
          <ha-icon icon="mdi:update"></ha-icon><span class="update-dot"></span>
        </button>
        <button class="header-btn" id="dt-btn" title="Überschriebene Geräte und Entitäten" aria-label="Überschriebene Geräte und Entitäten">
          <ha-icon icon="mdi:swap-horizontal-bold"></ha-icon>
        </button>
        <button class="header-btn" id="settings-btn" title="Einstellungen" aria-label="Einstellungen">
          <ha-icon icon="mdi:cog"></ha-icon>
        </button>
      </header>
      <div class="layout">
        <aside id="aside">
          <div class="aside-head">
            <div class="head-left">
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
            </div>
            <span class="head-tools">
              <button class="add" id="add-btn" data-action="group-create">
                <ha-icon icon="mdi:plus"></ha-icon><span id="add-text"></span>
              </button>
              <button class="head-btn" id="ha-page-btn" data-action="open-ha-page" hidden>
                <ha-icon icon="mdi:open-in-new"></ha-icon>
              </button>
              <button class="head-btn" id="toggle-all-btn" data-action="toggle-all" title="Alle zuklappen" aria-label="Alle zuklappen">
                <ha-icon icon="mdi:chevron-down"></ha-icon>
              </button>
            </span>
          </div>
          <div id="tree"></div>
        </aside>
        <div class="resizer" id="resizer" role="separator" aria-orientation="vertical"
             title="Breite ziehen · Doppelklick: Standardbreite"></div>
        <div class="content">
          <div class="tabs" id="tabs" role="tablist" hidden></div>
          <main id="main"></main>
        </div>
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
    this._tabsEl = root.getElementById("tabs");
    this._tabsEl.addEventListener("click", (ev) => this._onTabsClick(ev));
    // Mittlere Maustaste schließt einen Tab (wie im Browser)
    this._tabsEl.addEventListener("auxclick", (ev) => {
      const tab = ev.button === 1 && ev.target.closest("[data-tab]");
      if (tab) this._closeTab(tab.dataset.tab);
    });
    this._dialogHost = root.getElementById("dialog-host");

    // Seitenleiste: gemerkte Breite und eingeklappt/ausgeklappt
    this._setAsideWidth(Number(this._lsGet(LS_ASIDE_WIDTH, ASIDE_DEFAULT)) || ASIDE_DEFAULT);
    // Hochkant mit offenem Gerät: Baum gleich weggeklappt, Inhalt sichtbar
    this._setAsideCollapsed(this._isPortrait() && !!this._selected);
    this._initResizer();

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
    root.getElementById("dt-btn").addEventListener("click", () => this._openOverview());
    root.getElementById("update-btn").addEventListener("click", () => this._openUpdate());
    this._main.addEventListener("click", (ev) => this._onMainClick(ev));
    this._main.addEventListener("input", (ev) => this._onMainInput(ev));
    this._main.addEventListener("change", (ev) => this._onMainInput(ev));
    root.getElementById("brand-link").addEventListener("click", () => this._openMarketplacePage());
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

  // ------------------------------------------------------------ Seitenleiste: Breite, einklappen

  /** Breite setzen (begrenzt; rechts bleiben mindestens 300 px). */
  _setAsideWidth(px) {
    const max = Math.max(ASIDE_MIN, Math.min(ASIDE_MAX, window.innerWidth - 300));
    this._asideWidth = Math.round(Math.min(Math.max(px, ASIDE_MIN), max));
    // als Variable, damit die Handy-Ansicht (width: auto) weiter greift
    this._aside.style.setProperty("--dm-aside-width", `${this._asideWidth}px`);
  }

  /** Hochkant/Handy-Layout (Leiste oben, Inhalt darunter)? */
  _isPortrait() {
    return window.matchMedia("(max-width: 700px)").matches;
  }

  /**
   * Nur hochkant: Baum nach oben wegklappen – die Kopfzeile der Leiste bleibt
   * vollständig stehen. Weg klappt er beim Antippen eines Geräts; ein Tipp auf
   * die freie Fläche der Kopfzeile klappt auf bzw. wieder zu. Breit wirkt die
   * Klasse nicht (CSS nur im Hochkant-Layout).
   */
  _setAsideCollapsed(collapsed) {
    this._aside.classList.toggle("collapsed", collapsed);
    const head = this._aside.querySelector(".aside-head");
    if (head) {
      head.title = this._isPortrait() ? (collapsed ? "Antippen: Baum zeigen" : "Antippen: Baum wegklappen") : "";
    }
  }

  /**
   * Griff zwischen Leiste und rechtem Bereich: ziehen ändert die Breite,
   * Doppelklick setzt die Standardbreite. Pointer-Capture hält die Maus auch
   * über der eingebetteten Geräteseite fest.
   */
  _initResizer() {
    const handle = this.shadowRoot.getElementById("resizer");
    const layout = this.shadowRoot.querySelector(".layout");
    if (!handle) return;
    handle.addEventListener("pointerdown", (ev) => {
      if (ev.button !== 0) return;
      ev.preventDefault();
      const left = this._aside.getBoundingClientRect().left;
      handle.setPointerCapture(ev.pointerId);
      handle.classList.add("active");
      layout.classList.add("resizing");
      const move = (e) => this._setAsideWidth(e.clientX - left);
      const up = () => {
        handle.removeEventListener("pointermove", move);
        handle.removeEventListener("pointerup", up);
        handle.removeEventListener("pointercancel", up);
        handle.classList.remove("active");
        layout.classList.remove("resizing");
        this._lsSet(LS_ASIDE_WIDTH, this._asideWidth);
      };
      handle.addEventListener("pointermove", move);
      handle.addEventListener("pointerup", up);
      handle.addEventListener("pointercancel", up);
    });
    handle.addEventListener("dblclick", () => {
      this._setAsideWidth(ASIDE_DEFAULT);
      this._lsSet(LS_ASIDE_WIDTH, this._asideWidth);
    });
  }

  _renderAll() {
    this._renderTree();
    this._renderMain();
    if (this._dialog) this._renderDialog();
    // Nach dem Zurückkehren: zuletzt angesehenes Gerät links in Sicht bringen
    if (this._scrollToSel && this._data && this._tree) {
      this._scrollToSel = false;
      const li = this._tree.querySelector("li.device.selected");
      if (li) requestAnimationFrame(() => li.scrollIntoView({ block: "nearest" }));
    }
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
    // Labels: Geräte, die das Label nicht selbst tragen, aber Entitäten mit
    // dem Label haben, stehen grau mit darunter (zählen nicht mit)
    const grays = new Map(nodes.map((n) => [n.id, []]));
    // Zahl am Label: Geräte mit dem Label + Entitäten mit dem Label (ein Gerät,
    // bei dem nur Entitäten das Label tragen, zählt selbst nicht mit)
    const entCounts = new Map();
    if (this._view === "labels") {
      for (const ent of this._data.entities || []) {
        const dev = this._device(ent.device_id);
        if (!dev) continue;
        for (const l of ent.labels || []) {
          if (grays.has(l)) entCounts.set(l, (entCounts.get(l) || 0) + 1);
          if (!grays.has(l) || (dev.labels || []).includes(l) || grays.get(l).includes(dev)) continue;
          grays.get(l).push(dev);
        }
      }
    }

    // Rekursiv: Gruppe mit ihren Untergruppen. Liefert HTML und die
    // Anzahl Geräte im ganzen Zweig (für die Zahl im Kopf).
    // Leere Gruppen (keine Geräte im ganzen Zweig) ans Ende ihrer Ebene,
    // untereinander alphabetisch. Die übrigen behalten ihre Reihenfolge
    // (Kategorien: selbst festgelegt, sonst alphabetisch).
    // „Ohne Etage“ (last) steht immer ganz am Ende.
    // (Graue Geräte zählen nicht mit, machen eine Gruppe aber nicht „leer“.)
    const emptyLast = (parts) => [
      ...parts.filter((p) => p.shown > 0 && !p.last),
      ...parts.filter((p) => p.shown === 0 && !p.last).sort((a, b) => COLLATOR.compare(a.name, b.name)),
      ...parts.filter((p) => p.last),
    ];

    const branch = (node, depth) => {
      const parts = emptyLast(this._children(node.id, nodes).map((child) => branch(child, depth + 1)));
      const real = groups.get(node.id);
      const gray = grays.get(node.id) || [];
      const total = real.length + (entCounts.get(node.id) || 0) + parts.reduce((sum, p) => sum + p.total, 0);
      const shown = total + gray.length + parts.reduce((sum, p) => sum + p.shown - p.total, 0);
      const html = this._sectionHtml({
        id: node.id,
        kind: node.kind,
        name: node.name,
        icon: node.icon || view.defaultIcon,
        picture: node.picture,
        color: node.color,
        collapsed: node.collapsed,
        devices: [...real, ...gray],
        depth,
        total,
        childrenHtml: parts.map((p) => p.html).join(""),
        hasChildren: parts.length > 0,
      });
      return { html, total, shown, name: node.name, last: !!node.last };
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
    this._hydrateStateIcons(this._tree);
    this._renderToggleAll();
  }

  /**
   * Icon einer Entität – genau wie HA es zeigt. Reihenfolge in HA: eigenes
   * Icon (Registry), Icon der Entität, Icon aus der Integration (icons.json,
   * oft zustandsabhängig), Geräteklasse, Domäne. Das alles kennt nur HAs
   * eigenes <ha-state-icon>; es braucht hass und stateObj als Eigenschaften
   * (siehe _hydrateStateIcons). Ohne Zustand (z. B. deaktiviert) oder ohne
   * das Element: eigenes Icon, sonst Icon der Domäne.
   */
  _entityIconHtml(ent, cls = "") {
    const e = (v) => this._escape(v);
    const st = this._hass.states[ent.id];
    const own = ent.icon || (st && st.attributes.icon) || "";
    if (st && customElements.get("ha-state-icon")) {
      return `<ha-state-icon class="${cls}" data-state-icon="${e(ent.id)}"${own ? ` icon="${e(own)}"` : ""}></ha-state-icon>`;
    }
    const icon = own || DOMAIN_ICONS[ent.id.split(".")[0]] || "mdi:shape-outline";
    return `<ha-icon class="${cls}" icon="${e(icon)}"></ha-icon>`;
  }

  /** <ha-state-icon> nach dem Zeichnen mit hass und Zustand versorgen. */
  _hydrateStateIcons(root) {
    if (!root) return;
    for (const el of root.querySelectorAll("ha-state-icon[data-state-icon]")) {
      const st = this._hass.states[el.dataset.stateIcon];
      if (!st || (el.stateObj === st && el.hass)) continue; // unverändert
      el.hass = this._hass;
      el.stateObj = st;
      const own = el.getAttribute("icon");
      if (own) el.icon = own;
    }
  }

  /**
   * Symbole rechts an einer Gerätezeile. sectionId = Gruppe, unter der die
   * Zeile gerade steht (wichtig bei Labels, wo ein Gerät mehrfach erscheint).
   *   Kategorien/Bereiche/Personen: „Verschieben nach …“ (genau eine Zuordnung)
   *   Labels: Plus mit Menü – „Labels zuordnen …“ (Dialog mit Häkchen:
   *           hinzufügen und entfernen in einem) und, unter einem Label,
   *           „Entitäten zuordnen …“ (Entitäten des Geräts per Häkchen zu
   *           diesem Label). Unter „Ohne Label“ nur der erste Eintrag.
   */
  _deviceToolsHtml(dev, sectionId) {
    const e = (v) => this._escape(v);
    const btn = (action, icon, title) => `
      <button class="icon-btn" data-action="${action}" data-id="${e(dev.id)}"
              title="${title}" aria-label="${title}">
        <ha-icon icon="${icon}"></ha-icon>
      </button>`;
    if (this._view !== "labels") return btn("dev-move", "mdi:arrow-right-thin", "Verschieben nach …");
    // Labels: kein Verschieben, sondern Labels setzen → Plus
    if (!sectionId || sectionId === UNASSIGNED) return btn("dev-labels", "mdi:plus", "Labels zuordnen …");
    const item = (action, icon, text) => `
      <button role="menuitem" data-action="${action}" data-id="${e(dev.id)}" data-label="${e(sectionId)}">
        <ha-icon icon="${icon}"></ha-icon><span>${text}</span>
      </button>`;
    return `
      <span class="plus-wrap">
        <button class="icon-btn" data-action="plus-menu" aria-haspopup="menu" aria-label="Zuordnen …">
          <ha-icon icon="mdi:plus"></ha-icon>
        </button>
        <span class="plus-menu" role="menu">
          ${item("dev-labels", "mdi:label-multiple-outline", "Labels zuordnen …")}
          ${item("dev-ent-labels", "mdi:format-list-checks", "Entitäten zuordnen …")}
        </span>
      </span>`;
  }

  _labelName(id) {
    const l = this._data && (this._data.labels || []).find((x) => x.id === id);
    return l ? l.name : id;
  }

  /**
   * Plus im Kopf einer Kategorie/eines Bereichs/Labels/einer Person: Beim
   * Überfahren mit der Maus (oder Klick, z. B. auf dem Tablet) öffnet sich ein
   * kleines Menü. Reines CSS (:hover / :focus-within), die Einträge sind
   * normale data-action-Knöpfe.
   *   Kategorie:      Neues Gerät anlegen … · Unterkategorie anlegen …
   *   Hauptbereich:   Neues Gerät anlegen … · Geräte hinzufügen … · Unterbereich anlegen …
   *   sonst:          Neues Gerät anlegen … · Geräte hinzufügen …
   * „Geräte hinzufügen …“ ist ausgegraut, wenn keine Kategorie Geräte für die
   * Ansicht anbietet; der Tooltip nennt den Grund (aria-disabled statt
   * disabled, weil ein deaktivierter Knopf keinen Tooltip zeigt).
   */
  _plusMenuHtml(groupId, { isMainArea = false, editable = false } = {}) {
    const e = (v) => this._escape(v);
    const item = (action, icon, text, extra = "") => `
      <button role="menuitem" data-action="${action}" data-id="${e(groupId)}" ${extra}>
        <ha-icon icon="${icon}"></ha-icon><span>${text}</span>
      </button>`;
    // Reihenfolge: neues Gerät, vorhandene Geräte, dann die übrigen Befehle
    // Überall: neues eigenes Gerät anlegen, das gleich hier landet
    let items = item("group-new-device", "mdi:plus-box-outline", "Neues Gerät anlegen …");
    if (editable) {
      // Kategorien: Unterkategorie anlegen
      items += item("cat-add-child", "mdi:subdirectory-arrow-right", "Unterkategorie anlegen …");
    } else {
      // Bereiche, Labels, Personen: vorhandene Geräte zuordnen
      const v = VIEWS[this._view];
      const ok = this._anyOffers(this._view);
      const why = `Keine Kategorie bietet Geräte für ${v.title} an. Das lässt sich im Dialog „Kategorie bearbeiten“ unter „Geräte anbieten für …“ einstellen.`;
      items += item(
        "group-add-devices", "mdi:devices", "Geräte hinzufügen …",
        ok ? "" : `class="is-disabled" aria-disabled="true" title="${e(why)}"`
      );
      if (isMainArea) items += item("area-add-sub", "mdi:subdirectory-arrow-right", "Unterbereich anlegen …");
    }
    return `
      <span class="plus-wrap">
        <button class="icon-btn" data-action="plus-menu" aria-haspopup="menu" aria-label="Hinzufügen …">
          <ha-icon icon="mdi:plus"></ha-icon>
        </button>
        <span class="plus-menu" role="menu">${items}</span>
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
    // Graue Geräte (nur über Entitäten im Label) unter den übrigen
    devices.sort((a, b) => this._isGray(a, id) - this._isGray(b, id) || COLLATOR.compare(a.name, b.name));

    const items = devices.length
      ? devices.map((d) => this._deviceRowHtml(d, id)).join("")
      : `<li class="empty">Geräte hierher ziehen</li>`;

    const tools = fixed
      ? ""
      : `
        <span class="tools">
          ${this._plusMenuHtml(id, { isMainArea, editable })}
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
    // Labels: Geräte mit dem Label + Entitäten mit dem Label (graue Geräte nicht)
    let countTitle =
      total !== devices.length ? ` title="${devices.length} direkt, ${total} mit Unterkategorien"` : "";
    if (this._view === "labels" && !fixed) {
      const devCount = devices.filter((d) => !this._isGray(d, id)).length;
      const entCount = total - devCount;
      countTitle = ` title="${devCount} ${devCount === 1 ? "Gerät" : "Geräte"}, ${entCount} ${
        entCount === 1 ? "Entität" : "Entitäten"
      } mit diesem Label"`;
    }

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
    // Labels ohne Geräte und Entitäten: nichts aufzuklappen (kein Pfeil, kein
    // Inhalt). Ablegen per Ziehen geht weiter über die Kopfzeile.
    const empty = this._view === "labels" && !fixed && !devices.length && !hasChildren;
    const body =
      collapsed || empty
        ? ""
        : `${hasChildren ? `<div class="children">${childrenHtml}</div>` : ""}${deviceList}`;

    return `
      <section class="cat${kind === "floor" ? " floor" : fixed ? " fixed" : ""}" data-cat="${e(id)}"
               data-kind="${e(kind || "")}" style="--depth:${depth}">
        <div class="cat-head${kind === "floor" ? " floor" : ""}" data-action="cat-toggle" data-id="${e(id)}" ${draggable ? 'draggable="true"' : ""}>
          <ha-icon class="chev" icon="mdi:chevron-${collapsed || empty ? "right" : "down"}"${
            empty ? ' style="visibility:hidden"' : ""
          }></ha-icon>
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

  // ------------------------------------------------------------ Unterebenen der Geräte

  /** Gerätezeile mit Pfeil zum Aufklappen; aufgeklappt folgt der Unterbaum. */
  /**
   * Label-Ansicht: Gerät steht nur unter dem Label, weil Entitäten von ihm das
   * Label tragen (das Gerät selbst nicht) → grau, darunter nur diese Entitäten.
   */
  _isGray(d, sectionId) {
    return this._view === "labels" && sectionId !== UNASSIGNED && !(d.labels || []).includes(sectionId);
  }

  _deviceRowHtml(d, sectionId) {
    const e = (v) => this._escape(v);
    const gray = this._isGray(d, sectionId);
    // Graue Geräte haben je Label einen eigenen Knoten, der von selbst offen ist
    const key = gray ? `d:${d.id}:lbl:${sectionId}` : `d:${d.id}`;
    // Unter einem Label: ohne Entitäten mit dem Label gibt es nichts aufzuklappen
    const underLabel = this._view === "labels" && sectionId && sectionId !== UNASSIGNED;
    const expandable =
      !underLabel || this._entitiesOf(d.id).some((x) => (x.labels || []).includes(sectionId));
    const open = expandable && this._isOpen(key, gray);
    const title = [d.disabled ? "Deaktiviert" : "", gray ? "Das Gerät selbst hat das Label nicht – nur Entitäten davon" : ""]
      .filter(Boolean)
      .join(" · ");
    return `
      <li class="device${d.disabled ? " disabled" : ""}${gray ? " via-ent" : ""}${d.id === this._selected ? " selected" : ""}${this._multi.has(d.id) ? " multi" : ""}"
          draggable="true" data-device="${e(d.id)}" ${title ? `title="${e(title)}"` : ""}>
        ${
          expandable
            ? `<button class="chev-btn" data-action="node-toggle" data-key="${e(key)}" ${gray ? 'data-def="1"' : ""}
                       title="${open ? "Zuklappen" : "Aufklappen"}" aria-expanded="${open}">
                 <ha-icon icon="mdi:chevron-${open ? "down" : "right"}"></ha-icon>
               </button>`
            : `<span class="chev-btn chev-empty" aria-hidden="true"></span>`
        }
        <span class="dev-name">${e(d.name)}</span>
        ${this._deviceToolsHtml(d, sectionId)}
      </li>
      ${open ? this._deviceTreeHtml(d, sectionId) : ""}`;
  }

  /**
   * Knoten zugeklappt/aufgeklappt? defOpen: ohne Eingriff offen (Entitätsgruppen);
   * gemerkt wird dann das Zuklappen ("!" + key).
   */
  _isOpen(key, defOpen = false) {
    return defOpen ? !this._open.has(`!${key}`) : this._open.has(key);
  }

  _toggleNode(key, defOpen) {
    const k = defOpen ? `!${key}` : key;
    if (this._open.has(k)) this._open.delete(k);
    else this._open.add(k);
    // Zugeklappt → alle Unterebenen darunter ebenfalls zurück auf zu bzw.
    // ihren Standard; deaktivierte Entitäten beim nächsten Mal wieder zu
    if (!this._isOpen(key, defOpen)) {
      const below = (x) => x.replace(/^!/, "").startsWith(`${key}:`);
      for (const x of [...this._open]) if (below(x)) this._open.delete(x);
      for (const x of [...this._inactiveOpen]) {
        if (x === key || x.startsWith(`${key}:`)) this._inactiveOpen.delete(x);
      }
    }
    this._lsSet(LS_TREE_OPEN, [...this._open]);
    this._renderTree();
  }

  /** Gemerkte Knoten von Geräten, die es nicht mehr gibt, vergessen. */
  _pruneOpen() {
    if (!this._data) return;
    const ids = new Set(this._data.devices.map((d) => d.id));
    let changed = false;
    for (const k of [...this._open]) {
      if (!ids.has(k.replace(/^!/, "").split(":")[1])) {
        this._open.delete(k);
        changed = true;
      }
    }
    if (changed) this._lsSet(LS_TREE_OPEN, [...this._open]);
  }

  /** Knoten mit Pfeil; bodyFn liefert die Kind-Zeilen (nur wenn offen). */
  _nodeHtml({ key, lvl, icon, label, count = null, defOpen = false, bodyFn }) {
    const e = (v) => this._escape(v);
    const open = this._isOpen(key, defOpen);
    return `
      <li class="node" style="--lvl:${lvl}">
        <div class="node-row node-head" data-action="node-toggle" data-key="${e(key)}" ${defOpen ? 'data-def="1"' : ""}
             aria-expanded="${open}">
          <ha-icon class="node-chev" icon="mdi:chevron-${open ? "down" : "right"}"></ha-icon>
          <ha-icon class="node-icon" icon="${e(icon)}"></ha-icon>
          <span class="node-label">${e(label)}</span>
          ${count !== null ? `<span class="count">·&nbsp;${count}</span>` : ""}
        </div>
        ${open ? `<ul class="node-list">${bodyFn()}</ul>` : ""}
      </li>`;
  }

  _leafNoteHtml(lvl, text, cls = "") {
    return `<li class="node-row leaf node-note ${cls}" style="--lvl:${lvl}"><span class="node-spacer"></span>${this._escape(text)}</li>`;
  }

  /** Unter dem Gerät direkt die Entitätsgruppen (Steuerelemente, Sensoren, …). */
  _deviceTreeHtml(d, sectionId = null) {
    // Label-Ansicht: unter einem Label nur die Entitäten, die es selbst tragen
    // (egal, ob das Gerät das Label hat oder grau dasteht)
    const label = this._view === "labels" && sectionId && sectionId !== UNASSIGNED ? sectionId : null;
    let ents = this._entitiesOf(d.id);
    let body;
    if (label) {
      ents = ents.filter((x) => (x.labels || []).includes(label));
      body = ents.length ? this._entityGroupsHtml(d, ents) : this._leafNoteHtml(1, "Keine Entitäten mit diesem Label");
    } else {
      body = this._entityGroupsHtml(d, ents);
    }
    return `
      <li class="dev-tree">
        <ul class="node-list">${body}</ul>
      </li>`;
  }

  async _loadRelated(deviceId) {
    if (this._related.has(deviceId)) return;
    this._related.set(deviceId, { loading: true });
    let entry;
    try {
      const res = await this._hass.callWS({ type: "search/related", item_type: "device", item_id: deviceId });
      entry = { data: res || {}, names: {} };
      // Reine Namen aus der Entitäten-Registry (eigener Name, sonst Name der
      // Automation/des Skripts/der Szene) – der Anzeigename im Zustand kann
      // den Gerätenamen vorangestellt haben
      const ids = RELATED_GROUPS.flatMap(([kind]) => entry.data[kind] || []);
      if (ids.length) {
        try {
          const entries = await this._hass.callWS({ type: "config/entity_registry/get_entries", entity_ids: ids });
          for (const [id, reg] of Object.entries(entries || {})) {
            const name = reg && (reg.name || reg.original_name);
            if (name) entry.names[id] = name;
          }
        } catch (_e) {
          /* dann eben die Anzeigenamen */
        }
      }
    } catch (err) {
      entry = { error: this._errMsg(err) };
    }
    this._related.set(deviceId, entry);
    this._renderTree();
    if (this._ownFor === deviceId) this._renderMain(); // Karte „Zugehörig“ der Geräteseite
  }

  /** Automation/Szene/Skript im Editor von HA öffnen (sonst Infodialog). */
  _openRelated(entityId) {
    const st = this._hass.states[entityId];
    const [domain, objectId] = entityId.split(".");
    const id = st && st.attributes.id;
    if (domain === "automation" && id) return this._navigate(`/config/automation/edit/${encodeURIComponent(id)}`);
    if (domain === "scene" && id) return this._navigate(`/config/scene/edit/${encodeURIComponent(id)}`);
    if (domain === "script") return this._navigate(`/config/script/edit/${encodeURIComponent(objectId)}`);
    return this._moreInfo(entityId);
  }

  /** Infodialog von HA für eine Entität öffnen. */
  _moreInfo(entityId) {
    this.dispatchEvent(
      new CustomEvent("hass-more-info", { detail: { entityId }, bubbles: true, composed: true })
    );
  }

  _entitiesOf(deviceId) {
    if (!this._entsByDev) {
      this._entsByDev = new Map();
      for (const ent of (this._data && this._data.entities) || []) {
        if (!this._entsByDev.has(ent.device_id)) this._entsByDev.set(ent.device_id, []);
        this._entsByDev.get(ent.device_id).push(ent);
      }
    }
    return this._entsByDev.get(deviceId) || [];
  }

  _entityGroup(ent) {
    if (ent.category === "config" || ent.category === "diagnostic") return ent.category;
    const domain = ent.id.split(".")[0];
    if (domain === "event") return "event";
    if (SENSOR_DOMAINS.includes(domain)) return "sensor";
    return "control";
  }

  /**
   * Anzeigename wie auf der Geräteseite: eigener oder Original-Name der
   * Entität, sonst ihr Anzeigename; der Gerätename vorne fällt weg.
   */
  _entityName(ent, dev) {
    let name = ent.name;
    if (!name) {
      const st = this._hass.states[ent.id];
      name = st && st.attributes.friendly_name;
    }
    if (!name) return ent.id;
    for (const prefix of [dev.name, dev.name_original]) {
      if (prefix && name.length > prefix.length + 1 && name.startsWith(`${prefix} `)) {
        return name.slice(prefix.length + 1);
      }
    }
    return name;
  }

  /** Linktext zum Auf-/Zuklappen der deaktivierten Entitäten (wie die Geräteseite von HA). */
  _inactiveToggleText(n, open) {
    if (open) return "Weniger anzeigen";
    return `+${n} deaktivierte ${n === 1 ? "Entität" : "Entitäten"}`;
  }

  _entityGroupsHtml(d, ents) {
    const e = (v) => this._escape(v);
    if (!ents.length) return this._leafNoteHtml(1, "Keine Entitäten");
    const byGroup = new Map(ENTITY_GROUPS.map(([k]) => [k, []]));
    for (const ent of ents) byGroup.get(this._entityGroup(ent)).push({ ent, name: this._entityName(ent, d) });
    return ENTITY_GROUPS.map(([kind, label, icon]) => {
      const list = byGroup.get(kind);
      if (!list.length) return "";
      // Aktive alphabetisch oben, deaktivierte alphabetisch darunter – wie auf
      // der Geräteseite von HA zugeklappt hinter „+2 deaktivierte Entitäten“,
      // aufgeklappt endet die Liste mit „Weniger anzeigen“
      list.sort((a, b) => a.ent.disabled - b.ent.disabled || COLLATOR.compare(a.name, b.name));
      const key = `d:${d.id}:ent:${kind}`;
      const active = list.filter((x) => !x.ent.disabled);
      const inactive = list.filter((x) => x.ent.disabled);
      const inactiveOpen = this._inactiveOpen.has(key);
      const rows = (part) => this._entityRowsHtml(part);
      const toggle = inactive.length
        ? `
          <li class="node-row leaf inactive-link" style="--lvl:2" data-action="inactive-toggle" data-key="${e(key)}"
              aria-expanded="${inactiveOpen}">
            <span class="node-spacer"></span>
            <span class="more-link">${e(this._inactiveToggleText(inactive.length, inactiveOpen))}</span>
          </li>`
        : "";
      return this._nodeHtml({
        key,
        lvl: 1,
        icon,
        label,
        count: list.length,
        bodyFn: () => rows(active) + (inactiveOpen ? rows(inactive) : "") + toggle,
      });
    }).join("");
  }

  /** Zeilen der Entitäten einer Gruppe (Liste aus { ent, name }). */
  _entityRowsHtml(list) {
    const e = (v) => this._escape(v);
    return list
      .map(({ ent, name }) => {
        const notes = [ent.id, ent.disabled ? "deaktiviert" : "", ent.hidden ? "ausgeblendet" : ""].filter(Boolean);
        // „· ⇄“ hinter dem Namen: vom Device Manager an dieses Gerät verschoben
        let movedTitle = "";
        if (ent.moved) {
          const from = ent.moved_from ? this._device(ent.moved_from) : null;
          movedTitle = `Vom Device Manager hierher verschoben – ursprünglich: ${
            ent.moved_from ? (from ? from.name : "Gerät fehlt") : "ohne Gerät"
          }`;
        }
        return `
          <li class="node-row leaf link ent${ent.disabled ? " disabled" : ""}${ent.hidden ? " hidden-ent" : ""}${this._entMulti.has(ent.id) ? " multi" : ""}" style="--lvl:2"
              draggable="true" data-action="entity-open" data-entity="${e(ent.id)}" title="${e(notes.join(" · "))}">
            <span class="node-spacer"></span>
            ${this._entityIconHtml(ent, "node-icon")}
            <span class="node-label-wrap">
              <span class="node-label">${e(name)}</span>${
                ent.moved
                  ? `<span class="flag-sep">·</span><ha-icon class="node-flag" icon="mdi:swap-horizontal" title="${e(movedTitle)}"></ha-icon>`
                  : ""
              }
            </span>
            ${ent.hidden ? `<ha-icon class="node-flag muted" icon="mdi:eye-off-outline"></ha-icon>` : ""}
            ${
              // Labels der Entität setzen: nur in der Label-Ansicht
              this._view === "labels"
                ? `<button class="icon-btn ent-tool" data-action="ent-labels" data-entity="${e(ent.id)}"
                           title="Labels zuordnen …" aria-label="Labels zuordnen …">
                     <ha-icon icon="mdi:plus"></ha-icon>
                   </button>`
                : ""
            }
          </li>`;
      })
      .join("");
  }

  /**
   * Deaktivierte Entitäten einer Gruppe auf-/zuklappen. Bewusst nicht
   * gemerkt: Standard ist zu, und wird ein Knoten darüber zugeklappt,
   * sind sie beim nächsten Aufklappen wieder zu (siehe _toggleNode).
   */
  _toggleInactive(key) {
    if (this._inactiveOpen.has(key)) this._inactiveOpen.delete(key);
    else this._inactiveOpen.add(key);
    this._renderTree();
  }

  // ------------------------------------------------------------ Eigene Geräteseite
  //
  // Aufbau wie die Geräteseite von HA: oben links der Bereich (mit Etage) und
  // der Gerätename, rechts das Logo der Integration. Darunter Karten in
  // Spalten, je nach Breite des rechten Bereichs:
  //   3 Spalten: Geräteinformation + Zugehörig | Entitätsgruppen | Aktivität
  //   2 Spalten: Geräteinformation + Zugehörig + Aktivität | Entitätsgruppen
  //   1 Spalte:  Geräteinformation, Zugehörig, Entitätsgruppen, Aktivität
  // Zustände der Entitäten laufen live mit (set hass → _updateOwnStates),
  // die Aktivität kommt als Abo aus dem Logbuch (logbook/event_stream).

  /** Spaltenzahl aus der Breite des rechten Bereichs. */
  _ownCols() {
    const w = this._main ? this._main.clientWidth : 0;
    if (w >= 1180) return 3;
    if (w >= 760) return 2;
    return 1;
  }

  /** Aufräumen, wenn rechts etwas anderes als die eigene Geräteseite kommt. */
  _leaveOwnDevicePage() {
    if (!this._ownFor) return;
    this._ownFor = null;
    this._unsubActivity();
    if (this._ownSizeObserver) {
      this._ownSizeObserver.disconnect();
      this._ownSizeObserver = null;
    }
    if (this._main) {
      this._main.classList.remove("own-device");
      this._main.innerHTML = "";
    }
  }

  _renderOwnDevicePage(dev) {
    const same = this._ownFor === dev.id;
    const scroll = same ? this._main.scrollTop : 0;
    // Eingebettete HA-Seite (falls da) abbauen
    this._deviceEl = null;
    this._deviceElFor = null;
    this._stopSizeWatch();
    this._main.classList.remove("device-mode");
    this._main.classList.add("own-device");
    if (!same) {
      this._unsubActivity();
      this._related.delete(dev.id); // Zugehörig frisch laden
    }
    this._ownFor = dev.id;
    const cols = this._ownCols();
    this._ownColsNow = cols;

    const info = this._dpInfoCard(dev);
    const related = this._dpRelatedCard(dev);
    const entities = this._dpEntityCards(dev);
    const activity = `<div class="dp-card" id="dp-activity">${this._dpActivityHtml()}</div>`;
    const col = (parts) => `<div class="dp-col">${parts.join("")}</div>`;
    let columns;
    if (cols === 3) columns = [col([info, related]), col(entities), col([activity])];
    else if (cols === 2) columns = [col([info, related, activity]), col(entities)];
    else columns = [col([info, related, ...entities, activity])];

    this._main.innerHTML = `
      <div class="dp">
        ${this._dpHeadHtml(dev)}
        <div class="dp-cols cols-${cols}">${columns.join("")}</div>
      </div>`;
    const img = this._main.querySelector(".dp-brand");
    if (img) img.addEventListener("error", () => (img.style.display = "none"));
    this._hydrateStateIcons(this._main);
    this._main.scrollTop = scroll;
    this._watchOwnSize();
    this._subscribeActivity(dev.id);
  }

  /** Neu aufbauen, wenn sich durch die Breite die Spaltenzahl ändert. */
  _watchOwnSize() {
    if (this._ownSizeObserver || typeof ResizeObserver === "undefined") return;
    this._ownSizeObserver = new ResizeObserver(() => {
      if (!this._ownFor || this._ownCols() === this._ownColsNow) return;
      const dev = this._device(this._ownFor);
      if (dev) this._renderOwnDevicePage(dev);
    });
    this._ownSizeObserver.observe(this._main);
  }

  /**
   * Bereich oben auf der Geräteseite: Etage (Text), dann Teile mit Link-Ziel.
   * Unterbereiche je nach Abbildung in HA (Einstellung subarea_mode):
   *   prefixed  „Hauptbereich · Unterbereich“ als ein Link (so heißt der Bereich in HA)
   *   own_name  Hauptbereich-Link › Unterbereich-Link (eigener HA-Bereich)
   *   label     Hauptbereich-Link › Unterbereich-Link aufs Label
   *   none      Hauptbereich-Link › Unterbereich als normaler Text (gibt es in HA nicht)
   * Liefert { icon, floor, parts: [{ text, path?, title? }] } oder null.
   */
  _dpAreaPath(dev) {
    const area = dev.area_id ? this._area(dev.area_id) : null;
    if (!area) return null;
    const main = area.parent_id ? this._area(area.parent_id) : area;
    const floor = main && main.floor_id ? (this._data.floors || []).find((f) => f.id === main.floor_id) : null;
    const areaLink = (a, text) => ({
      text: text || a.name,
      path: `/config/areas/area/${encodeURIComponent(a.id)}`,
      title: haLinkTitle("Bereich"),
    });
    let parts;
    if (!area.parent_id || !main) parts = [areaLink(area)];
    else {
      const short = area.short_name || area.name;
      const mode = this._settings().subarea_mode;
      if (!area.virtual && mode === "prefixed") parts = [areaLink(area, area.name)];
      else if (!area.virtual) parts = [areaLink(main), areaLink(area, short)];
      else if (mode === "label" && area.label_id)
        // Als Label-Pille in der Labelfarbe, trotzdem klickbar
        parts = [
          areaLink(main),
          {
            text: short,
            path: "/config/labels",
            title: haLinkTitle("Label"),
            pill: area.color || this._settings().subarea_color || "",
            icon: area.icon || "mdi:texture-box", // wie am Label in HA
          },
        ];
      else parts = [areaLink(main), { text: short }];
    }
    return {
      // Vorn das Icon des Hauptbereichs (der Unterbereich zeigt seins ggf. in der Label-Pille)
      icon: (main && main.icon) || area.icon || "mdi:texture-box",
      floor: floor ? floor.name : null,
      parts,
    };
  }

  _dpBrandUrl(domain) {
    if (!domain) return null;
    if (domain === "device_manager") return "/device_manager_brand/icon.png";
    return `https://brands.home-assistant.io/_/${encodeURIComponent(domain)}/icon.png`;
  }

  _dpHeadHtml(dev) {
    const e = (v) => this._escape(v);
    const area = this._dpAreaPath(dev);
    const brand = this._dpBrandUrl(dev.integration);
    return `
      <div class="dp-head">
        <div class="dp-title">
          ${
            area
              ? `<div class="dp-area">
                   <ha-icon class="dp-area-icon" icon="${e(area.icon)}" data-dp="nav"
                            data-path="${e(area.parts[0].path || "")}" title="${e(area.parts[0].title || "")}"></ha-icon>
                   <span class="dp-area-path">${[
                     ...(area.floor ? [`<span>${e(area.floor)}</span>`] : []),
                     ...area.parts.map((p) =>
                       p.pill !== undefined
                         ? `<button class="dp-area-pill" data-dp="nav" data-path="${e(p.path)}" title="${e(p.title)}"
                                    style="${e(this._pillStyle(p.pill))}">${
                                      p.icon ? `<ha-icon icon="${e(p.icon)}"></ha-icon>` : ""
                                    }${e(p.text)}</button>`
                         : p.path
                         ? `<button class="dp-area-link" data-dp="nav" data-path="${e(p.path)}" title="${e(p.title)}">${e(p.text)}</button>`
                         : `<span class="dp-area-plain">${e(p.text)}</span>`
                     ),
                   ].join(`<span class="dp-area-sep">›</span>`)}</span>
                 </div>`
              : `<div class="dp-area"><ha-icon icon="mdi:map-marker-off-outline"></ha-icon><span>Kein Bereich</span></div>`
          }
          <div class="dp-name">
            <!-- Name als blauer Link zur Geräteseite von HA -->
            <h1 class="${dev.disabled ? "disabled" : ""}"><button class="dp-name-link" data-dp="nav"
                data-path="/config/devices/device/${e(encodeURIComponent(dev.id))}"
                title="${haLinkTitle("Gerät")}">${e(dev.name)}</button>${
                  dev.disabled ? ` <span class="dp-sub">(deaktiviert)</span>` : ""
                }</h1>
          </div>
        </div>
        ${brand ? `<img class="dp-brand" src="${e(brand)}" alt="" title="${e(dev.integration_name || dev.integration)}" referrerpolicy="no-referrer" />` : ""}
      </div>`;
  }

  _dpCard(title, body, extraHead = "") {
    return `
      <div class="dp-card">
        <div class="dp-card-head"><span>${title}</span>${extraHead}</div>
        ${body}
      </div>`;
  }

  /** Geräteinformation: nur Zeilen mit Inhalt, Titel links, Wert rechts. */
  _dpInfoCard(dev) {
    const e = (v) => this._escape(v);
    const rows = [];
    for (const [key, label] of INFO_FIELDS) {
      if (key === "name") continue; // steht als Überschrift
      const v = (dev.info || {})[key];
      if (v) rows.push([label, e(v)]);
    }
    if (dev.via_device_id) {
      const via = this._device(dev.via_device_id);
      rows.push([
        "Verbunden über",
        via ? `<button class="dp-link" data-dp="device" data-id="${e(via.id)}">${e(via.name)}</button>` : "—",
      ]);
    }
    if (dev.configuration_url) {
      const url = String(dev.configuration_url);
      rows.push([
        "Konfiguration",
        url.startsWith("homeassistant://")
          ? `<button class="dp-link" data-dp="nav" data-path="/${e(url.slice("homeassistant://".length))}"
                     title="${haLinkTitle("Konfiguration")}">Öffnen</button>`
          : `<a class="dp-link" href="${e(url)}" target="_blank" rel="noopener noreferrer"
                title="Konfiguration des Geräts in neuem Tab öffnen: ${e(url)}">Öffnen</a>`,
      ]);
    }
    // Integration als letzte Zeile, durch einen Strich von den Angaben getrennt
    if (dev.integration) {
      const link = `<button class="dp-link" data-dp="nav"
          data-path="/config/integrations/integration/${e(encodeURIComponent(dev.integration))}"
          title="${haLinkTitle("Integration")}">${e(dev.integration_name || dev.integration)}</button>`;
      rows.push(["Integration", link, rows.length > 0]);
    }
    // Eigene Beschreibung direkt unter der Überschrift, über die ganze Breite
    const desc = dev.description ? `<p class="dp-desc">${e(dev.description)}</p>` : "";
    const body = desc + (rows.length
      ? `<table class="dp-info">${rows
          .map(([k, v, sep], i) => {
            // Zeile vor dem Strich bekommt unten gleich viel Luft wie die danach oben
            const pre = rows[i + 1] && rows[i + 1][2];
            const cls = [sep ? "dp-sep" : "", pre ? "dp-pre-sep" : ""].filter(Boolean).join(" ");
            return `<tr${cls ? ` class="${cls}"` : ""}><th>${e(k)}</th><td>${v}</td></tr>`;
          })
          .join("")}</table>`
      : desc ? "" : `<p class="dp-empty">Keine Angaben</p>`);
    const edit = `
      <button class="dp-head-btn" data-dp="info-edit" data-id="${e(dev.id)}" title="Geräteinformation bearbeiten"
              aria-label="Geräteinformation bearbeiten">
        <ha-icon icon="mdi:pencil"></ha-icon>
      </button>`;
    return this._dpCard("Geräteinformation", body, edit);
  }

  _dpRelatedCard(dev) {
    const e = (v) => this._escape(v);
    const r = this._related.get(dev.id);
    if (!r) this._loadRelated(dev.id);
    let body;
    if (!r || r.loading) body = `<p class="dp-empty">Lade …</p>`;
    else if (r.error) body = `<p class="dp-empty error">Fehler: ${e(r.error)}</p>`;
    else {
      const name = (id) => (r.names && r.names[id]) || ((this._hass.states[id] || {}).attributes || {}).friendly_name || id;
      body = RELATED_GROUPS.map(([kind, label, icon, one]) => {
        const ids = (r.data[kind] || []).slice().sort((a, b) => COLLATOR.compare(name(a), name(b)));
        if (!ids.length) return "";
        return `
          <div class="dp-sub-head">${e(label)} <span class="dp-count">·&nbsp;${ids.length}</span></div>
          ${ids
            .map(
              (id) => `
            <button class="dp-row" data-dp="related" data-entity="${e(id)}" title="${e(haLinkTitle(one))}">
              <ha-icon icon="${icon}"></ha-icon><span class="dp-row-name">${e(name(id))}</span>
              <ha-icon class="dp-chev" icon="mdi:chevron-right"></ha-icon>
            </button>`
            )
            .join("")}`;
      }).join("");
      if (!body) body = `<p class="dp-empty">Keine Automationen, Skripte oder Szenen</p>`;
    }
    return this._dpCard("Zugehörig", body);
  }

  /** Zustand einer Entität als Text (wie HA ihn formatiert). */
  _dpState(ent) {
    if (ent.disabled) return "deaktiviert";
    const st = this._hass.states[ent.id];
    if (!st) return "—";
    try {
      if (this._hass.formatEntityState) return this._hass.formatEntityState(st);
    } catch (_e) {
      /* unten einfach */
    }
    const unit = st.attributes.unit_of_measurement;
    return unit ? `${st.state} ${unit}` : st.state;
  }

  /** Je Entitätsgruppe eine Karte; deaktivierte unten, zugeklappt. */
  _dpEntityCards(dev) {
    const e = (v) => this._escape(v);
    const ents = this._entitiesOf(dev.id);
    if (!ents.length) return [this._dpCard("Entitäten", `<p class="dp-empty">Keine Entitäten</p>`)];
    const byGroup = new Map(ENTITY_GROUPS.map(([k]) => [k, []]));
    for (const ent of ents) byGroup.get(this._entityGroup(ent)).push({ ent, name: this._entityName(ent, dev) });
    const row = ({ ent, name }) => {
      return `
        <button class="dp-row${ent.disabled ? " disabled" : ""}" data-dp="entity" data-entity="${e(ent.id)}" title="${e(ent.id)}">
          ${this._entityIconHtml(ent, "dp-ent-icon")}
          <span class="dp-name-wrap">
            <span class="dp-row-name">${e(name)}</span>${
              ent.moved
                ? `<span class="flag-sep">·</span><ha-icon class="dp-flag" icon="mdi:swap-horizontal" title="Vom Device Manager hierher verschoben"></ha-icon>`
                : ""
            }
          </span>
          ${ent.hidden ? `<ha-icon class="dp-flag muted" icon="mdi:eye-off-outline" title="Ausgeblendet"></ha-icon>` : ""}
          <span class="dp-state" data-state-of="${e(ent.id)}">${e(this._dpState(ent))}</span>
        </button>`;
    };
    return ENTITY_GROUPS.map(([kind, label]) => {
      const list = byGroup.get(kind);
      if (!list.length) return "";
      list.sort((a, b) => a.ent.disabled - b.ent.disabled || COLLATOR.compare(a.name, b.name));
      const active = list.filter((x) => !x.ent.disabled);
      const inactive = list.filter((x) => x.ent.disabled);
      const key = `p:${dev.id}:${kind}`;
      const open = this._inactiveOpen.has(key);
      // Wie auf der Geräteseite von HA: „+2 deaktivierte Entitäten“ bzw. „Weniger anzeigen“
      const inactiveHtml = inactive.length
        ? `${open ? inactive.map(row).join("") : ""}
           <button class="dp-inactive" data-dp="inactive" data-key="${e(key)}" aria-expanded="${open}">
             ${e(this._inactiveToggleText(inactive.length, open))}
           </button>`
        : "";
      return this._dpCard(
        `${e(label)} <span class="dp-count">·&nbsp;${list.length}</span>`,
        active.map(row).join("") + inactiveHtml
      );
    }).filter(Boolean);
  }

  /** Zustände der Entitäten live nachführen (ohne die Seite neu aufzubauen). */
  _updateOwnStates() {
    if (!this._ownFor || !this._main) return;
    const dev = this._device(this._ownFor);
    if (!dev) return;
    const byId = new Map(this._entitiesOf(dev.id).map((x) => [x.id, x]));
    for (const el of this._main.querySelectorAll("[data-state-of]")) {
      const ent = byId.get(el.dataset.stateOf);
      if (!ent) continue;
      const text = this._dpState(ent);
      if (el.textContent !== text) el.textContent = text;
    }
  }

  // ---------------------------------------------- Aktivität (Logbuch)

  async _subscribeActivity(deviceId) {
    if (this._actFor === deviceId) return;
    this._unsubActivity();
    this._actFor = deviceId;
    this._activity = { loading: true, events: [] };
    const start = new Date(Date.now() - 3 * 24 * 3600 * 1000).toISOString();
    try {
      const unsub = await this._hass.connection.subscribeMessage(
        (msg) => {
          if (this._actFor !== deviceId) return;
          const events = (msg && msg.events) || [];
          const all = [...this._activity.events, ...events].sort((a, b) => b.when - a.when).slice(0, 100);
          this._activity = { events: all };
          this._renderActivity();
        },
        { type: "logbook/event_stream", start_time: start, device_ids: [deviceId] }
      );
      if (this._actFor !== deviceId) {
        unsub();
        return;
      }
      this._actUnsub = unsub;
      if (this._activity.loading) {
        this._activity = { events: [] };
        this._renderActivity();
      }
    } catch (err) {
      if (this._actFor === deviceId) {
        this._activity = { error: this._errMsg(err), events: [] };
        this._renderActivity();
      }
    }
  }

  _unsubActivity() {
    if (this._actUnsub) {
      try {
        this._actUnsub();
      } catch (_e) {
        /* Verbindung schon weg */
      }
    }
    this._actUnsub = null;
    this._actFor = null;
  }

  _renderActivity() {
    const card = this._main && this._main.querySelector("#dp-activity");
    if (card) card.innerHTML = this._dpActivityHtml();
  }

  _dpActivityHtml() {
    const e = (v) => this._escape(v);
    const a = this._activity || { loading: true, events: [] };
    const head = `<div class="dp-card-head"><span>Aktivität</span></div>`;
    if (a.loading) return `${head}<p class="dp-empty">Lade …</p>`;
    if (a.error) return `${head}<p class="dp-empty error">Fehler: ${e(a.error)}</p>`;
    if (!a.events.length) return `${head}<p class="dp-empty">Keine Aktivität in den letzten 3 Tagen</p>`;
    const dev = this._device(this._ownFor);
    const ents = dev ? new Map(this._entitiesOf(dev.id).map((x) => [x.id, x])) : new Map();
    const today = new Date().toDateString();
    let lastDay = "";
    const rows = a.events.map((ev) => {
      const when = new Date(ev.when * 1000);
      const day = when.toDateString();
      const dayHead =
        day !== lastDay
          ? `<div class="dp-day">${e(
              day === today ? "Heute" : when.toLocaleDateString("de", { weekday: "long", day: "numeric", month: "long" })
            )}</div>`
          : "";
      lastDay = day;
      const ent = ev.entity_id ? ents.get(ev.entity_id) : null;
      const name = ent && dev ? this._entityName(ent, dev) : ev.name || ev.entity_id || "";
      let msg = ev.message || "";
      if (!msg && ev.state !== undefined && ev.entity_id) {
        let s = ev.state;
        const st = this._hass.states[ev.entity_id];
        try {
          if (st && this._hass.formatEntityState) s = this._hass.formatEntityState(st, ev.state);
        } catch (_e) {
          /* Rohwert */
        }
        msg = `→ ${s}`;
      }
      return `${dayHead}
        <div class="dp-act">
          <span class="dp-act-time">${e(when.toLocaleTimeString("de", { hour: "2-digit", minute: "2-digit" }))}</span>
          <span class="dp-act-text"><b>${e(name)}</b> ${e(msg)}</span>
        </div>`;
    });
    return head + rows.join("");
  }

  /** Klicks auf der eigenen Geräteseite. true = erledigt. */
  _onOwnPageClick(ev) {
    const el = ev.target.closest("[data-dp]");
    if (!el) return false;
    switch (el.dataset.dp) {
      case "entity":
        this._moreInfo(el.dataset.entity);
        return true;
      case "related":
        this._openRelated(el.dataset.entity);
        return true;
      case "device":
        this._openDeviceFromMain(el.dataset.id);
        return true;
      case "nav":
        this._navigate(el.dataset.path);
        return true;
      case "info-edit":
        this._openDeviceInfoDialog(el.dataset.id);
        return true;
      case "inactive": {
        const key = el.dataset.key;
        if (this._inactiveOpen.has(key)) this._inactiveOpen.delete(key);
        else this._inactiveOpen.add(key);
        const dev = this._device(this._ownFor);
        if (dev) this._renderOwnDevicePage(dev);
        return true;
      }
    }
    return false;
  }

  /**
   * Rechter Bereich: die Geräteseite von Home Assistant für das markierte Gerät.
   *
   * Eingebettet wird <ha-config-devices> – derselbe Baustein, der in HA unter
   * Einstellungen → Geräte die Seiten anzeigt. Er bekommt eine „Route“, als
   * stünde /config/devices/device/<id> in der Adresszeile, und zeigt dann die
   * Geräteseite samt Entitäten, Automationen usw.
   *
   * Damit die Seite sauber aussieht:
   *  - Je Gerät wird sie neu aufgebaut (wie in HA beim Aufruf), statt nur die
   *    Adresse zu tauschen – sonst bleiben Reste des vorigen Geräts stehen.
   *  - Ihre Spaltenaufteilung (narrow/isWide) richtet sich nach der echten
   *    Breite des rechten Bereichs, nicht nach dem Fenster (unsere Seitenleiste
   *    nimmt Platz weg), und wird bei jeder Größenänderung nachgeführt.
   * Ein Neuzeichnen der Seitenleiste (Daten-Update) lässt die Seite in Ruhe.
   *
   * Klappt das Laden nicht (interne HA-Wege können sich ändern), wird die
   * Seite ersatzweise per iframe angezeigt (dann mit HA-Seitenleiste).
   */
  _renderMain() {
    if (!this._main) return;
    this._renderTabs();
    const dev = this._selected ? this._device(this._selected) : null;
    // Eigene Geräteseite (Standard) – die HA-Seite gibt es per Knopf in der Kopfzeile
    if (!this._mainMode && dev && this._devicePage === "own") {
      this._renderOwnDevicePage(dev);
      return;
    }
    this._leaveOwnDevicePage();
    if (this._mainMode || !dev) {
      this._deviceEl = null;
      this._deviceElFor = null;
      this._stopSizeWatch();
      this._main.classList.remove("device-mode");
      if (this._mainMode === "overview") {
        this._renderOverview();
        return;
      }
      if (this._mainMode === "settings") {
        this._renderSettingsPage();
        return;
      }
      this._main.innerHTML = `
        <div class="placeholder">
          <ha-icon icon="mdi:gesture-tap"></ha-icon>
          <p>Wähle links ein Gerät aus.</p>
        </div>`;
      return;
    }
    this._main.classList.add("device-mode");
    // Dieselbe Seite für dasselbe Gerät steht schon → nichts tun
    if (this._deviceEl && this._deviceElFor === dev.id && this._main.contains(this._deviceEl)) return;
    if (customElements.get("ha-config-devices")) {
      this._mountDevicePage(dev.id, true);
      return;
    }
    if (this._deviceLoadingShown) return; // lädt schon
    this._deviceLoadingShown = true;
    this._main.innerHTML = `<p class="hint pad loading">Geräteseite wird geladen …</p>`;
    this._loadDevicePage().then((ok) => {
      this._deviceLoadingShown = false;
      const current = this._selected ? this._device(this._selected) : null;
      if (current) this._mountDevicePage(current.id, ok); // sonst inzwischen abgewählt
    });
  }

  /** Geräteseite für `deviceId` frisch anlegen und einsetzen (ok=false → iframe). */
  _mountDevicePage(deviceId, ok) {
    let el;
    if (ok) {
      el = document.createElement("ha-config-devices");
      el.hass = this._hass;
      el.showAdvanced = !!(this._hass.userData && this._hass.userData.showAdvanced);
      this._main.innerHTML = "";
      this._main.appendChild(el); // erst einsetzen, damit die Breite messbar ist
      this._deviceEl = el;
      this._applyDeviceLayout();
      el.route = { prefix: "/config/devices", path: `/device/${deviceId}` };
      this._watchSize();
      this._hookBackArrow();
    } else {
      el = document.createElement("iframe");
      el.className = "device-frame";
      el.title = "Geräteseite";
      el.setAttribute("src", `/config/devices/device/${encodeURIComponent(deviceId)}`);
      this._main.innerHTML = "";
      this._main.appendChild(el);
      this._deviceEl = el;
    }
    this._deviceElFor = deviceId;
  }

  /**
   * Spaltenaufteilung der Geräteseite aus der echten Breite des rechten
   * Bereichs ableiten. HA selbst rechnet mit der Fensterbreite und zieht
   * seine Seitenleiste (256 px) ab: „isWide“ ab 1040 px Fenster ≈ 784 px
   * Inhalt, „narrow“ unter 870 px Fenster ≈ 615 px Inhalt.
   */
  _applyDeviceLayout() {
    const el = this._deviceEl;
    if (!el || el.localName === "iframe" || !this._main) return;
    const width = this._main.clientWidth;
    if (!width) return; // noch nicht sichtbar
    const narrow = this._narrow || width < 615;
    const isWide = width >= 784;
    if (el.narrow !== narrow) el.narrow = narrow;
    if (el.isWide !== isWide) el.isWide = isWide;
  }

  /** Größe des rechten Bereichs beobachten (Fenster, Seitenleiste, Handy). */
  _watchSize() {
    if (this._sizeObserver || typeof ResizeObserver === "undefined") return;
    this._sizeObserver = new ResizeObserver(() => this._applyDeviceLayout());
    this._sizeObserver.observe(this._main);
  }

  _stopSizeWatch() {
    if (this._sizeObserver) {
      this._sizeObserver.disconnect();
      this._sizeObserver = null;
    }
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
    // desiredTitle: Spalte mit dem Zielwert (z. B. „Device Tools“ im Import); null = ohne
    const changesTable = (changes, desiredTitle = null) =>
      !changes.length
        ? ""
        : `<table class="dt-table${desiredTitle ? "" : " dt-cols3"}">
            ${desiredTitle ? "" : cols3}
            <thead><tr><th>Eigenschaft</th><th>Original</th>${desiredTitle ? `<th>${e(desiredTitle)}</th>` : ""}<th>Aktuell in HA</th><th></th></tr></thead>
            <tbody>${changes
              .map(
                (c) => `<tr>
                  <td>${e(DT_ATTR_LABELS[c.attr] || c.attr)}</td>
                  <td>${original(c.attr, c)}</td>
                  ${desiredTitle ? `<td><b>${value(c.attr, c.desired)}</b></td>` : ""}
                  <td>${value(c.attr, c.current)}</td>
                  <td>${status(c)}</td>
                </tr>`
              )
              .join("")}</tbody>
          </table>`;
    // rows: { entity_id, name?, exists?, original, original_known, current, applied, source_device_id? }
    const entLabel = (r) =>
      r.exists === false
        ? `<span class="dt-missing">${e(r.entity_id || r.registry_id)}</span> <span class="dt-sub">(fehlt)</span>`
        : `${e(r.name || r.entity_id)} <span class="dt-sub">${e(r.entity_id)}</span>`;
    const entityTable = (rows, withSource) =>
      !rows.length
        ? ""
        : `<table class="dt-table${withSource ? "" : " dt-cols3"}">
            ${withSource ? "" : cols3}
            <thead><tr><th>Entität</th>${withSource ? "<th>Quellgerät</th>" : ""}<th>Ursprüngliches Gerät</th><th>Aktuell in HA</th><th></th></tr></thead>
            <tbody>${rows
              .map(
                (r) => `<tr>
                  <td>${entLabel(r)}</td>
                  ${withSource ? `<td>${devName(r.source_device_id)}</td>` : ""}
                  <td>${original("device_id", r)}</td>
                  <td>${devName(r.current)}</td>
                  <td>${status(r)}</td>
                </tr>`
              )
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
          st.active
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
        und aktueller Stand in HA.</p>`;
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
    const empty = !st.devices && !st.entities;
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
        (d.entities.length ? `<p class="dt-line">Zugeordnete Entitäten (${d.entities.length}):</p>` : "") +
        f.entityTable(d.entities, false);
      if (d.sources.length) {
        body +=
          `<p class="dt-line">Zusammengeführt aus: ${d.sources.map((s) => f.devName(s)).join(", ")}` +
          (d.merged.length ? ` – ${d.merged.length} Entitäten` : "") +
          `</p>` +
          f.entityTable(d.merged, true);
      }
      return `
        <div class="dt-card">
          <div class="dt-card-head"><span class="dt-target">${target}</span>${badges}</div>
          ${body || `<p class="dt-line dt-sub">Keine Werte gespeichert.</p>`}
        </div>`;
    };
    const entityCard = (it) => `
      <div class="dt-card">
        <div class="dt-card-head"><span class="dt-target">${f.entLabel(it)}</span></div>
        ${f.changesTable(it.changes)}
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

    const rows = [...ov.devices.flatMap((d) => [...d.changes, ...d.entities, ...d.merged]), ...ov.entities.flatMap((x) => x.changes)];
    const notApplied = st.active ? rows.filter((r) => !r.applied).length : 0;
    // Gruppen (auf-/zuklappbar): eigene Geräte, geänderte Geräte, Entitäten
    const group = (key, icon, title, items, card) => {
      if (!items.length) return "";
      const open = !this._ovCollapsed.has(key);
      // Eigener Abschnitt je Gruppe: Die Überschrift bleibt beim Scrollen oben
      // stehen, solange man in ihrer Gruppe ist (sticky innerhalb des Abschnitts)
      return `
        <section class="dt-sec${open ? "" : " collapsed"}">
          <h3 class="dt-group dt-group-toggle" data-dt="group-toggle" data-group="${key}" aria-expanded="${open}">
            <ha-icon class="dt-chev" icon="mdi:chevron-${open ? "down" : "right"}"></ha-icon>
            <ha-icon icon="${icon}"></ha-icon>${title} <span class="dt-sub">${items.length}</span>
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
          ${group("entities", "mdi:shape-outline", "Entitäten", ov.entities, entityCard)}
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
    if (set.page === "import-dt" && this._wiz && !dtInstalled) set.page = "general";
    const node = (page, icon, label, sub) => `
      <button class="set-node${sub ? " sub" : ""}${set.page === page ? " current" : ""}" data-set="page" data-page="${page}">
        <ha-icon icon="${icon}"></ha-icon><span>${e(label)}</span>
      </button>`;
    // Einstellungen › Allgemein | Abbildung in Home Assistant; darunter ggf. Import
    const tree = `
      <nav class="set-tree">
        <div class="set-group"><ha-icon icon="mdi:cog-outline"></ha-icon><span>Einstellungen</span></div>
        ${node("general", "mdi:tune-variant", "Allgemein", true)}
        ${node("mapping", "mdi:home-export-outline", "Abbildung in Home Assistant", true)}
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
      const parts = this._settingsDialogParts(set, `<button class="secondary" data-action="dlg-cancel">Zurücksetzen</button>`);
      content = `
        <h3 class="set-title">${parts.title}</h3>
        ${parts.body}
        <p class="error" id="set-error"></p>
        <div class="actions">${parts.actions}</div>`;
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

  /** „Speichern“: Vorschau holen; gibt es Änderungen in HA, erst bestätigen lassen. */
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
    // Farbauswahl ein-/ausblenden (input + change feuern beide → nur bei Änderung)
    if (JSON.stringify(s) !== before) this._renderMain();
  }

  // ---------------------------------------------- Assistent „Import › Device Tools“

  async _loadWizard() {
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
      case "replace":
        await this._wizRun({ type: "device_manager/import/device_tools/replace_devices" }, (res) =>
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
      case "hacs": {
        // Startseite des Marketplace (HACS); dort Device Tools entfernen
        const panels = Object.values((this._hass && this._hass.panels) || {});
        const hacs = panels.find(
          (p) =>
            p.url_path === "hacs" ||
            (p.config && p.config._panel_custom && p.config._panel_custom.name === "hacs-frontend")
        );
        this._navigate(`/${hacs ? hacs.url_path : "hacs"}`);
        break;
      }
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
    const replacedDone = imported && !w.custom_pending.length;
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
        done: replacedDone,
        doneText: w.replaced.length
          ? `${w.replaced.length} eigene Geräte angelegt.`
          : "Keine von Device Tools angelegten Geräte – nichts zu tun.",
        body: `<p class="dt-line">Diese Geräte hat Device Tools selbst angelegt; sie verschwinden mit ihm. Der Device
                 Manager legt dafür eigene Geräte an (gleicher Name, Hersteller, Modell, Bereich, Labels,
                 Kategorie, Person):</p>
               <ul class="wiz-refs">${w.custom_pending.map((d) => `<li>${e(d.name)}</li>`).join("")}</ul>
               ${btn("replace", `Eigene Geräte anlegen (${w.custom_pending.length})`, "mdi:plus-box-multiple-outline", imported)}`,
        extra: refs,
      },
      {
        title: "Einträge von Device Tools löschen",
        done: removedDone,
        doneText: "Device Tools hat keine Einträge mehr.",
        body: `<p class="dt-line">Device Tools nimmt dabei seine Änderungen zurück (Entitäten wandern zu ihren
                 ursprünglichen Geräten, seine eigenen Geräte verschwinden).</p>
               ${btn("remove", `Einträge löschen (${w.entries})`, "mdi:delete-outline", replacedDone)}`,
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
          ? `<span class="dt-badge dt-badge-warn" title="Gerät gehört Device Tools und wird beim Umstieg ersetzt (neue Geräte-ID)">selbst angelegt</span>`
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
        this._set.s[target] = a.dataset.color || null;
        if (group) group.querySelectorAll(".swatch").forEach((s) => s.classList.toggle("selected", s === a));
        break;
      }
      case "dlg-settings-save":
        this._saveSettings();
        break;
      case "dlg-settings-apply":
        this._applySettings();
        break;
      case "dlg-settings-back":
        this._set.step = "edit";
        this._renderMain();
        break;
      case "dlg-cancel":
        // „Zurücksetzen“: gespeicherte Einstellungen wieder anzeigen
        this._set.step = "edit";
        this._set.s = { ...this._settings() };
        this._renderMain();
        break;
      default:
        break;
    }
  }

  /** Geräteseite schließen (Zurück-Pfeil): Auswahl aufheben. */
  _closeDevicePage() {
    this._selected = null;
    this._renderTree();
    this._renderMain();
  }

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
        case "related-open":
          this._openRelated(actionEl.dataset.entity);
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
          this._openDialog({ type: "new-device", view: this._view, groupId: id, name: "", manufacturer: "", model: "" });
          return;
        case "ent-labels": {
          // Label-Dialog einer Entität (Häkchen wie beim Gerät)
          const ent = ((this._data && this._data.entities) || []).find((x) => x.id === actionEl.dataset.entity);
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
    // Entität aus dem aufgeklappten Gerät: auf ein anderes Gerät ziehen
    const entRow = el && el.closest("li.ent[data-entity]");
    if (entRow) {
      const id = entRow.dataset.entity;
      // Teil der Mehrfachauswahl → alle markierten Entitäten ziehen
      const ids = this._entMulti.has(id) && this._entMulti.size > 1 ? [...this._entMulti] : [id];
      const all = (this._data && this._data.entities) || [];
      const from = new Map(); // Entität → bisheriges Gerät (für Rückgängig)
      for (const eid of ids) {
        const ent = all.find((x) => x.id === eid);
        if (ent) from.set(eid, ent.device_id);
      }
      if (!from.size) return;
      // Label-Ansicht: Label, unter dem gezogen wird (für „Verschieben“/„Ohne Label“)
      const sec = entRow.closest("section.cat");
      const fromLabel = this._view === "labels" && sec && sec.dataset.cat !== UNASSIGNED ? sec.dataset.cat : null;
      this._drag = { kind: "entity", id, ids: [...from.keys()], from, fromLabel };
      ev.dataTransfer.effectAllowed = "move";
      ev.dataTransfer.setData("text/plain", id);
      requestAnimationFrame(() => {
        for (const row of this._tree.querySelectorAll("li.ent[data-entity]")) {
          if (from.has(row.dataset.entity)) row.classList.add("dragging");
        }
      });
      return;
    }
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
    if (this._drag.kind === "entity") {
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
      const all = (this._data && this._data.entities) || [];
      const ents = this._drag.ids.map((id) => all.find((x) => x.id === id)).filter(Boolean);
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
    if (!ev.relatedTarget || !this._aside.contains(ev.relatedTarget)) this._markDrop(null);
  }

  _onDrop(ev) {
    const info = this._dropInfo(ev);
    const drag = this._drag;
    this._endDrag();
    if (!info || !drag) return;
    ev.preventDefault();
    const target = info.targetId === UNASSIGNED ? null : info.targetId;
    if (drag.kind === "entity" && info.op === "ent-add") {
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

  /**
   * Entitäten einem anderen Gerät zuordnen (Überschreib-Mechanik im Backend).
   * from: Map Entität → bisheriges Gerät. Sofort im Baum anzeigen;
   * „Rückgängig“ schiebt jede an ihr bisheriges Gerät zurück.
   */
  async _moveEntities(from, toId, undoable = true) {
    const all = (this._data && this._data.entities) || [];
    const ids = [...from.keys()].filter((id) => from.get(id) !== toId);
    if (!ids.length) return;
    for (const id of ids) {
      const ent = all.find((x) => x.id === id);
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
      const ent = all.find((x) => x.id === ids[0]);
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

  /**
   * Klick auf Logo/Name: Seite des Device Managers im Marketplace (HACS)
   * öffnen, also /<hacs-panel>/repository/<Repository-ID>. Die ID ist die
   * interne Kennung der Update-Entität. Ohne sie: Startseite des Marketplace.
   * Navigation innerhalb von HA wie dessen eigene navigate()-Funktion.
   */
  async _openMarketplacePage() {
    const panels = Object.values((this._hass && this._hass.panels) || {});
    const hacs = panels.find(
      (p) =>
        p.url_path === "hacs" ||
        (p.config && p.config._panel_custom && p.config._panel_custom.name === "hacs-frontend")
    );
    const base = `/${hacs ? hacs.url_path : "hacs"}`;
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

  // ------------------------------------------------------------ Einstellungen (Zahnrad)

  /**
   * Einstellungsformular (Seite „Einstellungen“ im rechten Bereich, siehe
   * _renderSettingsPage). Schritt „edit“: Optionen. Schritt „confirm“: Vorschau,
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
    const actions = `${cancel}<button data-action="dlg-settings-save">Speichern</button>`;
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
        // Zurück zu „Labels zuordnen …“, das neue Label schon abgehakt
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
  /** „Neues Gerät anlegen …“: Gerät in HA anlegen, der Gruppe zuordnen und öffnen. */
  async _createDevice() {
    const d = this._dialog;
    if (!d || d.type !== "new-device" || d.saving) return;
    const name = (d.name || "").trim();
    if (!name) {
      this._dialogError("Bitte einen Namen eingeben.");
      return;
    }
    const field = { categories: "category_id", areas: "area_id", persons: "person_id", labels: "label_id" }[d.view];
    const msg = {
      type: "device_manager/device/create",
      name,
      manufacturer: (d.manufacturer || "").trim() || null,
      model: (d.model || "").trim() || null,
    };
    if (field && d.groupId) msg[field] = d.groupId;
    d.saving = true;
    try {
      const res = await this._hass.callWS(msg);
      this._closeDialog();
      await this._load();
      if (res && res.device_id) this._openDeviceFromMain(res.device_id);
    } catch (err) {
      d.saving = false;
      this._dialogError(this._errMsg(err));
    }
  }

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
        show_counts: true,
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
        if (view === "areas") this._setArea(deviceId, id);
        else if (view === "persons") this._assignPerson(deviceId, id);
        else this._assign(deviceId, id);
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
          const ent = ((this._data && this._data.entities) || []).find((x) => x.id === entityId);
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
    // Beschreibung: eigener Befehl, nur in den Daten des Device Managers
    const desc = (d.values.description || "").trim();
    if (desc !== (d.initial.description || "").trim()) {
      jobs.push({ msg: { type: "device_manager/device/set_description", device_id: dev.id, description: desc } });
    }
    if (!jobs.length) {
      this._closeDialog();
      return;
    }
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
  /* Punkt am Update-Knopf, wenn eine neue Version bereitsteht */
  .update-dot {
    display: none; position: absolute; top: 8px; right: 8px;
    width: 8px; height: 8px; border-radius: 50%;
    background: var(--warning-color, #ff9800);
  }
  .header-btn.has-update .update-dot { display: block; }
  /* Schritte im Update-Dialog */
  .update-steps { list-style: none; margin: 8px 0; padding: 0; }
  .update-steps li { display: flex; align-items: center; gap: 8px; padding: 3px 0; color: var(--secondary-text-color); --mdc-icon-size: 18px; }
  .update-steps li.now { color: var(--primary-text-color); font-weight: 500; }
  .update-steps li.now ha-icon { color: var(--primary-color); }
  .update-steps li.done ha-icon { color: var(--success-color, #43a047); }
  .header-btn {
    position: relative;
    display: inline-flex; align-items: center; justify-content: center;
    width: 40px; height: 40px; border: none; border-radius: 50%; cursor: pointer;
    background: none; color: inherit; --mdc-icon-size: 24px;
  }
  .header-btn:hover { background: rgba(255, 255, 255, 0.12); }
  .brand { display: flex; align-items: baseline; gap: 8px; }
  /* Logo + Name als Link zur Marketplace-Seite */
  .brand-link {
    display: flex; align-items: center; gap: 8px;
    border: none; background: none; color: inherit; font: inherit;
    padding: 4px 8px 4px 0; border-radius: 8px; cursor: pointer;
  }
  .brand-link:hover { background: rgba(255, 255, 255, 0.12); }

  .layout { display: flex; height: calc(100vh - 56px); }
  /* Seitenleiste als Karte mit runden Ecken; ringsum bleibt ein Rand in der
     Hintergrundfarbe frei */
  aside {
    width: var(--dm-aside-width);
    flex: none;
    box-sizing: border-box;
    margin: 8px 0 8px 8px;
    overflow-y: auto;
    background: var(--card-background-color);
    border: 1px solid var(--divider-color);
    border-radius: var(--ha-card-border-radius, 12px);
  }
  /* Rechts: Tabs oben, darunter der Inhalt */
  .content { flex: 1; min-width: 0; min-height: 0; display: flex; flex-direction: column; }
  main { flex: 1; min-height: 0; overflow-y: auto; padding: 16px; }
  .tabs {
    /* Viele Tabs: in weitere Zeilen umbrechen statt seitlich zu scrollen */
    flex: none; display: flex; flex-wrap: wrap; align-items: center; gap: 6px;
    padding: 8px 8px 0; min-width: 0;
  }
  .tabs[hidden] { display: none; }
  /* Tabs als eigene Blöcke mit runden Ecken (wie die Karten) */
  .tab {
    flex: none; display: flex; align-items: center; gap: 2px;
    max-width: 220px; height: 34px; box-sizing: border-box;
    padding: 0 4px 0 12px; font: inherit; font-size: 13px; cursor: pointer;
    color: var(--secondary-text-color); background: var(--card-background-color);
    border: 1px solid var(--divider-color); border-radius: 8px;
    user-select: none;
  }
  .tab:hover:not(.active) { color: var(--primary-text-color); }
  /* Aktiver Tab: Farben wie eine ausgewählte Zeile im Baum */
  .tab.active {
    color: var(--primary-color);
    background:
      linear-gradient(rgba(var(--rgb-primary-color, 3, 169, 244), 0.15), rgba(var(--rgb-primary-color, 3, 169, 244), 0.15)),
      var(--card-background-color);
  }
  .tab.disabled .tab-name { font-style: italic; opacity: 0.6; }
  .tab-icon { flex: none; --mdc-icon-size: 16px; margin-right: 4px; }
  .tab-name { min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .tab-close {
    flex: none; display: inline-flex; align-items: center; justify-content: center;
    width: 24px; height: 24px; padding: 0; margin-left: 2px; border: none; border-radius: 50%;
    background: none; color: inherit; cursor: pointer; --mdc-icon-size: 16px;
  }
  .tab-close:hover { background: var(--divider-color); }
  /* Kleiner Tab am Ende: alle schließen */
  .tab.tab-all { padding: 0 8px; --mdc-icon-size: 16px; }
  /* Eingebettete Geräteseite: füllt den Bereich, scrollt selbst */
  main.device-mode { padding: 0; overflow: hidden; position: relative; min-width: 0; }
  main.device-mode > ha-config-devices { display: block; height: 100%; }
  main.device-mode > .device-frame { display: block; width: 100%; height: 100%; border: 0; }
  main.device-mode > .loading { padding: 16px; }
  @media (max-width: 700px) {
    /* Handy: Leiste oben, Geräteseite darunter mit fester Höhe */
    main.device-mode { height: calc(100vh - 56px); }
  }
  /* ---------- Eigene Geräteseite (Stil angelehnt an die Geräteseite von HA) */
  main.own-device { padding: 16px 16px 24px; overflow-y: auto; min-width: 0; }
  .dp { margin: 0 auto; } /* volle Breite, keine Höchstbreite */
  .dp-head { display: flex; align-items: flex-start; gap: 16px; margin: 0 4px 16px; }
  .dp-title { flex: 1; min-width: 0; }
  .dp-area {
    display: flex; align-items: center; gap: 6px;
    color: var(--secondary-text-color); font-size: 14px; --mdc-icon-size: 18px;
  }
  /* Etage › Bereich › Unterbereich: Teile mit HA-Seite blau als Link, sonst
     normale Schrift; Etage und Trenner grau */
  .dp-area-path { display: flex; align-items: center; gap: 6px; min-width: 0; flex-wrap: wrap; }
  .dp-area-link {
    border: none; background: none; padding: 0; cursor: pointer; font: inherit; font-size: 14px;
    color: var(--primary-color); text-align: left;
  }
  .dp-area-link:hover { text-decoration: underline; }
  .dp-area-plain { color: var(--primary-text-color); }
  /* Icon des (Haupt-)Bereichs: blau und klickbar wie der Link daneben */
  .dp-area-icon { color: var(--primary-color); cursor: pointer; flex: none; }
  /* Unterbereich als Label: Pille in der Labelfarbe, Schrift normal, klickbar */
  /* Maße wie die Label-Pillen im Baum (.pill) */
  .dp-area-pill {
    display: inline-flex; align-items: center; gap: 6px; box-sizing: border-box;
    height: 28px; padding: 0 12px 0 4px; border-radius: 14px;
    border: none; cursor: pointer; font: inherit;
    font-size: 13px; font-weight: 500; line-height: 16px;
    background: var(--pill-bg); color: var(--pill-fg);
  }
  .dp-area-pill > ha-icon {
    flex: none; width: 20px; height: 20px; box-sizing: border-box;
    display: inline-flex; align-items: center; justify-content: center;
    color: inherit; --mdc-icon-size: 12px;
  }
  .dp-area-pill:hover { filter: brightness(1.1); text-decoration: underline; }
  .dp-area-sep { color: var(--secondary-text-color); }
  .dp-head h1 {
    margin: 4px 0 0; font-size: 24px; font-weight: 400; line-height: 32px;
    overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
  }
  .dp-head h1.disabled { opacity: 0.6; }
  /* Name mit ↗ dahinter (zur Geräteseite von HA) */
  .dp-name { display: flex; align-items: center; gap: 4px; min-width: 0; margin-top: 4px; }
  .dp-name h1 { margin: 0; min-width: 0; }
  /* Gerätename als blauer Link zur Geräteseite von HA (lange Namen mit „…“) */
  .dp-name-link {
    display: inline-block; max-width: 100%; vertical-align: bottom;
    overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
    border: none; background: none; padding: 0; margin: 0; cursor: pointer;
    font: inherit; color: var(--primary-color); text-align: left;
  }
  .dp-name-link:hover { text-decoration: underline; }
  .dp-sub { font-size: 14px; color: var(--secondary-text-color); }
  .dp-brand { width: 48px; height: 48px; object-fit: contain; flex: none; }
  .dp-cols { display: grid; gap: 16px; align-items: start; }
  .dp-cols.cols-1 { grid-template-columns: minmax(0, 1fr); }
  .dp-cols.cols-2 { grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); }
  .dp-cols.cols-3 { grid-template-columns: minmax(0, 1fr) minmax(0, 1.25fr) minmax(0, 1fr); }
  .dp-col { display: flex; flex-direction: column; gap: 16px; min-width: 0; }
  .dp-card {
    background: var(--ha-card-background, var(--card-background-color));
    border-radius: var(--ha-card-border-radius, 12px);
    border: var(--ha-card-border-width, 1px) solid var(--ha-card-border-color, var(--divider-color));
    box-shadow: var(--ha-card-box-shadow, none);
    padding: 4px 0 8px; overflow: hidden;
  }
  .dp-card-head {
    display: flex; align-items: center; gap: 8px;
    padding: 12px 16px 8px; font-size: 20px; line-height: 28px; font-weight: 400;
  }
  /* Anzahl hinter Überschriften: gleiche Größe wie die Überschrift, grau,
     mit Mittelpunkt „·“ (sitzt mittig in der Zeile) als Trenner */
  .dp-count { font-size: inherit; color: var(--secondary-text-color); font-weight: 400; }
  .dp-sub-head { padding: 10px 16px 2px; font-size: 14px; font-weight: 500; color: var(--secondary-text-color); }
  .dp-empty { margin: 4px 16px 8px; color: var(--secondary-text-color); font-style: italic; }
  .dp-empty.error { color: var(--error-color, #db4437); font-style: normal; }
  /* Eigene Beschreibung: ganze Breite, Zeilenumbrüche wie eingegeben */
  .dp-desc {
    margin: 0 16px 8px; font-size: 14px; line-height: 20px;
    white-space: pre-wrap; overflow-wrap: anywhere;
  }
  table.dp-info { width: 100%; border-collapse: collapse; font-size: 14px; }
  table.dp-info th {
    text-align: left; font-weight: 400; color: var(--secondary-text-color);
    padding: 6px 8px 6px 16px; white-space: nowrap; vertical-align: top; width: 1%;
  }
  table.dp-info td { padding: 6px 16px 6px 8px; text-align: right; word-break: break-word; }
  /* Strich über der Integration (trennt sie von den Geräteangaben) */
  /* Strich genau in der Mitte: gleich viel Luft darüber und darunter */
  table.dp-info tr.dp-sep > * { border-top: 1px solid var(--divider-color); padding-top: 10px; }
  table.dp-info tr.dp-pre-sep > * { padding-bottom: 10px; }
  .dp-link {
    border: none; background: none; padding: 0; cursor: pointer; font: inherit;
    color: var(--primary-color); text-decoration: none;
  }
  .dp-link:hover { text-decoration: underline; }
  .dp-row {
    display: flex; align-items: center; gap: 12px; width: 100%;
    min-height: 40px; padding: 4px 16px; box-sizing: border-box;
    border: none; background: none; cursor: pointer; text-align: left;
    font: inherit; font-size: 14px; color: var(--primary-text-color);
    --mdc-icon-size: 22px;
  }
  .dp-row:hover { background: var(--secondary-background-color); }
  .dp-row > ha-icon, .dp-row > ha-state-icon { flex: none; color: var(--state-icon-color, var(--secondary-text-color)); }
  .dp-row-name { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .dp-state {
    flex: none; max-width: 45%; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
    color: var(--secondary-text-color);
  }
  .dp-row.disabled .dp-row-name, .dp-row.disabled .dp-state { opacity: 0.5; font-style: italic; }
  /* ⇄ direkt hinter dem Namen der Entität */
  .dp-name-wrap { flex: 1; min-width: 0; display: flex; align-items: center; gap: 4px; }
  .dp-name-wrap .dp-row-name { flex: 0 1 auto; }
  /* ⇄ grau (nicht blau – sonst sieht es wie ein Link aus), mit „·“ abgetrennt */
  .dp-name-wrap .dp-flag { flex: none; --mdc-icon-size: 14px; color: var(--secondary-text-color); }
  .flag-sep { flex: none; color: var(--secondary-text-color); }
  .dp-row > .dp-flag.muted { --mdc-icon-size: 14px; color: var(--secondary-text-color); }
  /* Stift rechts oben in einer Karte (auf Höhe der Überschrift) */
  /* Symbol bündig mit dem Text darunter (16 px Rand): 8 px Luft im 36-px-Knopf
     plus gut 2 px Leerraum in der Zeichnung des Stifts → Knopf ragt 10 px in den Rand */
  .dp-head-btn {
    margin: -4px -10px -4px auto; flex: none; display: inline-flex; align-items: center; justify-content: center;
    width: 36px; height: 36px; padding: 0; border: none; background: none; border-radius: 50%;
    cursor: pointer; color: var(--secondary-text-color); --mdc-icon-size: 20px;
  }
  .dp-head-btn:hover { background: var(--secondary-background-color); color: var(--primary-text-color); }
  .dp-card-head > span { flex: 1; min-width: 0; }
  /* Dialog „Geräteinformation bearbeiten“: Eingabe + ↺ in einer Zeile */
  .field > .info-input { margin: 0; font-size: inherit; }
  /* Titel mit „· ⇄“: alles auf einer Mittellinie */
  .field > .info-label { display: flex; align-items: center; gap: 4px; line-height: 16px; }
  .info-sep { color: var(--secondary-text-color); }
  .info-field .node-flag { --mdc-icon-size: 14px; color: var(--secondary-text-color); display: inline-flex; }
  /* ↺ sitzt im Eingabefeld am rechten Ende; der Text endet davor */
  .field > .info-input { position: relative; display: block; }
  /* Knöpfe (Automatik, ↺) im Feld rechts; das Textende setzt _syncInfoDialog davor */
  .info-btns {
    position: absolute; right: 4px; top: 50%; transform: translateY(-50%);
    display: flex; gap: 2px;
  }
  .info-btns .icon-btn { width: 28px; height: 28px; opacity: 1; }
  .info-btns .icon-btn[hidden] { display: none; }
  .info-btns .auto-btn.on { color: var(--primary-color); }
  /* Name wird automatisch gebildet: nur lesen */
  .info-input input.auto { color: var(--secondary-text-color); }
  .dp-chev { color: var(--secondary-text-color); --mdc-icon-size: 18px; }
  /* „+2 deaktivierte Entitäten“ / „Weniger anzeigen“ – blaue Linkschrift wie bei HA */
  .dp-inactive {
    display: block; width: 100%; padding: 8px 16px; box-sizing: border-box;
    border: none; background: none; cursor: pointer; text-align: left;
    font: inherit; font-size: 14px; color: var(--primary-color);
  }
  .dp-inactive:hover { text-decoration: underline; }
  .dp-day {
    padding: 10px 16px 2px; font-size: 12px; font-weight: 500; text-transform: uppercase;
    letter-spacing: 0.04em; color: var(--secondary-text-color);
  }
  .dp-act { display: flex; gap: 12px; padding: 4px 16px; font-size: 14px; }
  .dp-act-time { flex: none; width: 44px; color: var(--secondary-text-color); }
  .dp-act-text { flex: 1; min-width: 0; word-break: break-word; }
  .dp-act-text b { font-weight: 500; }

  /* Griff zum Ändern der Breite: liegt über dem rechten Rand der Leiste */
  .resizer {
    flex: none; width: 8px; margin: 0;
    position: relative; z-index: 3;
    cursor: col-resize; touch-action: none;
  }
  .resizer::after {
    content: ""; position: absolute; top: 0; bottom: 0; left: 2px; width: 3px;
    background: var(--primary-color); opacity: 0; transition: opacity 0.15s;
  }
  .resizer:hover::after, .resizer.active::after { opacity: 0.6; }
  .layout.resizing { cursor: col-resize; user-select: none; }
  .layout.resizing main { pointer-events: none; }
  /* Breit bleibt die Leiste immer offen (Breite per Ziehen). Hochkant klappt
     der Baum nach oben weg; die Kopfzeile der Leiste bleibt ganz stehen und
     klappt per Tipp auf ihre freie Fläche auf/zu. */
  @media (max-width: 700px) {
    .layout { flex-direction: column; height: auto; }
    aside { width: auto; margin: 8px 8px 0; }
    .resizer { display: none; }
    .aside-head { cursor: pointer; }
    aside.collapsed { overflow: hidden; }
    aside.collapsed #tree { display: none; }
  }

  /* Device-Tools-Übersicht im rechten Bereich */
  .dt { max-width: 1100px; }
  .dt-head { display: flex; align-items: center; gap: 8px; --mdc-icon-size: 24px; }
  .dt-head h2 { margin: 0; font-size: 20px; font-weight: 500; }
  .dt .hint { color: var(--secondary-text-color); margin: 6px 0 12px; }
  .dt-summary { display: flex; flex-wrap: wrap; gap: 8px 20px; margin: 0 0 8px; font-size: 14px; }
  .dt-group {
    display: flex; align-items: center; gap: 8px;
    margin: 20px 0 8px; font-size: 16px; font-weight: 500;
    --mdc-icon-size: 20px;
  }
  .dt-group ha-icon { color: var(--state-icon-color, var(--primary-color)); }
  /* ⇄-Übersicht: Gruppen per Klick auf die Überschrift auf-/zuklappen */
  .dt-group-toggle { cursor: pointer; user-select: none; }
  .dt-group-toggle .dt-chev { color: var(--secondary-text-color); --mdc-icon-size: 20px; }
  /* Überschrift bleibt oben stehen, solange ihre Gruppe im Blick ist */
  .dt-sec > .dt-group-toggle {
    position: sticky; top: 0; z-index: 2;
    margin: 0; padding: 12px 0 8px;
    background: var(--primary-background-color);
  }
  .dt-sec + .dt-sec { margin-top: 8px; }
  /* Zugeklappte Gruppe: nächste Überschrift dicht darunter (statt 28 px nur 8 px) */
  .dt-sec.collapsed > .dt-group-toggle { padding-bottom: 0; }
  .dt-sec.collapsed + .dt-sec { margin-top: 0; }
  .dt-sec.collapsed + .dt-sec > .dt-group-toggle { padding-top: 8px; }
  /* Kopf und Schalter bleiben stehen, nur die Liste scrollt */
  main:has(> .dt-ov) { overflow: hidden; }
  /* volle Breite (die übrigen .dt-Seiten bleiben auf 1100 px begrenzt) */
  .dt-ov { height: 100%; display: flex; flex-direction: column; min-height: 0; max-width: none; }
  .dt-fixed { flex: none; }
  .dt-scroll { flex: 1; min-height: 0; overflow-y: auto; padding-right: 4px; }
  .dt-card {
    background: var(--card-background-color);
    border-radius: var(--ha-card-border-radius, 12px);
    border: 1px solid var(--divider-color);
    padding: 10px 14px; margin-bottom: 10px;
  }
  .dt-card-head { display: flex; align-items: baseline; flex-wrap: wrap; gap: 4px 10px; margin-bottom: 6px; }
  .dt-target { font-weight: 500; font-size: 15px; }
  .dt-title { margin-left: auto; }
  .dt-sub { color: var(--secondary-text-color); font-size: 12px; }
  .dt-line { margin: 6px 0 4px; font-size: 14px; }
  .dt-badge {
    font-size: 11px; padding: 1px 8px; border-radius: 10px;
    background: var(--secondary-background-color); color: var(--secondary-text-color);
  }
  .dt-table { width: 100%; border-collapse: collapse; font-size: 13px; margin: 4px 0; }
  .dt-table th {
    text-align: left; font-weight: 500; color: var(--secondary-text-color);
    border-bottom: 1px solid var(--divider-color); padding: 4px 8px 4px 0;
  }
  .dt-table td { padding: 4px 8px 4px 0; border-bottom: 1px solid var(--divider-color); vertical-align: top; overflow-wrap: anywhere; }
  .dt-table tr:last-child td { border-bottom: none; }
  .dt-table td:last-child, .dt-table th:last-child { width: 24px; padding-right: 0; }
  /* Name | Original | Aktuell: feste Aufteilung, gleich in allen Tabellen */
  .dt-table.dt-cols3 { table-layout: fixed; }
  .dt-table.dt-cols3 col.c-name { width: 36%; }
  .dt-table.dt-cols3 col.c-val { width: auto; }
  .dt-table.dt-cols3 col.c-st { width: 24px; }
  .dt-link {
    border: none; background: none; padding: 0; cursor: pointer; text-align: left;
    color: var(--primary-color); font: inherit;
  }
  .dt-link:hover { text-decoration: underline; }
  .dt-missing { color: var(--error-color, #db4437); }
  .dt-badge-ok { background: rgba(67, 160, 71, 0.18); color: var(--success-color, #43a047); }
  .dt-badge-warn { background: rgba(255, 166, 0, 0.18); color: var(--warning-color, #ffa600); }
  .dt-import { display: flex; align-items: center; flex-wrap: wrap; gap: 8px 14px; margin: 12px 0 4px; }
  .dt-btn {
    display: inline-flex; align-items: center; gap: 6px;
    border: none; border-radius: 18px; padding: 8px 16px; cursor: pointer;
    background: var(--primary-color); color: var(--text-primary-color, #fff);
    font-size: 14px; font-weight: 500; --mdc-icon-size: 18px;
  }
  .dt-btn:hover { filter: brightness(1.1); }
  .dt-btn-plain { background: var(--secondary-background-color); color: var(--primary-text-color); }
  .dt-engine {
    display: flex; align-items: center; gap: 12px; margin: 12px 0 4px; padding: 10px 14px;
    border-radius: 12px; border: 1px solid var(--divider-color);
    --mdc-icon-size: 26px;
  }
  .dt-engine > ha-icon { color: var(--secondary-text-color); }
  .dt-engine.on { border-color: var(--success-color, #43a047); }
  .dt-engine.on > ha-icon { color: var(--success-color, #43a047); }
  .dt-engine-text { flex: 1; display: flex; flex-direction: column; gap: 2px; font-size: 14px; }

  /* Einstellungen im rechten Bereich: Baum links, Inhalt rechts */
  .set-wrap { max-width: 1200px; }
  .set-layout { display: flex; gap: 20px; align-items: flex-start; margin-top: 12px; }
  .set-tree {
    flex: none; width: 210px; display: flex; flex-direction: column; gap: 2px;
    position: sticky; top: 0;
  }
  .set-node, .set-group {
    display: flex; align-items: center; gap: 10px; padding: 8px 12px;
    border-radius: 8px; font-size: 14px; --mdc-icon-size: 20px;
  }
  .set-node {
    border: none; background: none; cursor: pointer; text-align: left;
    color: var(--primary-text-color);
  }
  .set-node:hover { background: var(--secondary-background-color); }
  .set-node.current {
    background: rgba(var(--rgb-primary-color, 3, 169, 244), 0.14);
    color: var(--primary-color); font-weight: 500;
  }
  .set-node.sub { padding-left: 30px; }
  .set-node ha-icon, .set-group ha-icon { color: var(--secondary-text-color); }
  .set-node.current ha-icon { color: var(--primary-color); }
  .set-group { color: var(--secondary-text-color); margin-top: 8px; }
  .set-group:first-child { margin-top: 0; }
  /* Einstellung „Anzahlen anzeigen“ aus: alle „· 12“ hinter Überschriften weg */
  :host(.no-counts) .count, :host(.no-counts) .dp-count { display: none; }
  .set-content {
    flex: 1; min-width: 0;
    background: var(--card-background-color);
    border: 1px solid var(--divider-color);
    border-radius: var(--ha-card-border-radius, 12px);
    padding: 16px 20px;
  }
  .set-title { margin: 0 0 12px 0; font-size: 18px; font-weight: 500; }
  .set-content .hint.small { font-size: 12px; margin: -6px 0 12px 0; }
  .set-content .radio-row .hint.small { margin: 0; }
  .set-content .error { padding: 0; min-height: 1em; margin: 8px 0 0 0; }
  /* Speichern immer unten rechts in der Karte */
  .set-content .actions { justify-content: flex-end; }
  @media (max-width: 900px) {
    .set-layout { flex-direction: column; }
    .set-tree { position: static; width: auto; flex-direction: row; flex-wrap: wrap; }
    .set-node.sub { padding-left: 12px; }
  }

  /* Import-Assistent */
  ol.wiz { list-style: none; margin: 8px 0; padding: 0; }
  .wiz-step { display: flex; gap: 12px; padding: 10px 0; border-bottom: 1px solid var(--divider-color); }
  .wiz-step:last-child { border-bottom: none; }
  .wiz-num {
    flex: none; width: 26px; height: 26px; border-radius: 50%;
    display: inline-flex; align-items: center; justify-content: center;
    font-size: 13px; font-weight: 500; --mdc-icon-size: 16px;
    background: var(--secondary-background-color); color: var(--secondary-text-color);
  }
  .wiz-step.done .wiz-num { background: var(--success-color, #43a047); color: #fff; }
  .wiz-step.current .wiz-num { background: var(--primary-color); color: var(--text-primary-color, #fff); }
  .wiz-step.todo .wiz-body > b { color: var(--secondary-text-color); font-weight: 400; }
  .wiz-body { flex: 1; min-width: 0; padding-top: 3px; }
  .wiz-body .dt-btn { margin-top: 6px; }
  ul.wiz-refs { margin: 4px 0 8px; padding-left: 18px; font-size: 13px; }
  ul.wiz-refs li { margin: 3px 0; }
  .wiz-row { display: flex; flex-wrap: wrap; gap: 8px; }
  .dt-ok-text { color: var(--success-color, #43a047); }
  .wiz-tools { display: flex; flex-wrap: wrap; gap: 8px; margin: 12px 0; }
  .wiz-finished {
    display: flex; align-items: center; gap: 10px; margin: 8px 0; padding: 10px 14px;
    border-radius: 10px; background: rgba(67, 160, 71, 0.14); --mdc-icon-size: 24px;
  }
  .wiz-finished ha-icon { color: var(--success-color, #43a047); }
  .dt-btn[disabled] { opacity: 0.5; cursor: default; }
  .dt-skipped {
    margin: 8px 0; padding: 8px 12px; border-radius: 8px; font-size: 13px;
    background: rgba(255, 166, 0, 0.12);
  }
  .dt-skipped ul { margin: 4px 0 0; padding-left: 18px; }
  .dt-ok { color: var(--success-color, #43a047); --mdc-icon-size: 18px; }
  .dt-warn { color: var(--warning-color, #ffa600); --mdc-icon-size: 18px; }
  .dt-warn-text { color: var(--warning-color, #ffa600); }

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
    /* Bleibt beim Scrollen des Baums oben stehen (über den Zeilen) */
    position: sticky; top: 0; z-index: 5;
    background: var(--card-background-color);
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
  .head-left { display: flex; align-items: center; gap: 4px; min-width: 0; }
  .head-btn {
    display: inline-flex; align-items: center; justify-content: center;
    width: 28px; height: 28px; padding: 0;
    border: none; background: none; border-radius: 50%; cursor: pointer;
    color: var(--secondary-text-color);
    --mdc-icon-size: 18px;
  }
  .head-btn:hover { background: var(--secondary-background-color); color: var(--primary-text-color); }
  .head-btn[hidden] { display: none; }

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
    border: 1px solid var(--secondary-text-color);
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

  /* Einfügelinie beim Ziehen als Schatten statt Rahmen: kostet keinen Platz,
     so stehen Gruppen so dicht wie Geräte */
  section.cat.drop-into > .cat-head,
  section.cat.drop-into > .devices { background: rgba(var(--rgb-primary-color, 3, 169, 244), 0.12); }
  section.cat.drop-before { box-shadow: inset 0 2px 0 var(--primary-color); }
  section.cat.drop-after { box-shadow: inset 0 -2px 0 var(--primary-color); }
  section.cat.fixed { margin-top: 8px; }
  /* Etagen-Überschrift in der Bereichs-Ansicht */
  .cat-head.floor { color: var(--secondary-text-color); text-transform: uppercase; font-size: 12px; letter-spacing: 0.04em; }
  .cat-head.floor .cat-icon { color: var(--secondary-text-color); }
  /* Markierte Geräte (Mehrfachauswahl) */
  .device { user-select: none; } /* Shift-Klick soll keinen Text markieren */
  .ent { user-select: none; } /* Umschalt-Klick soll keinen Text markieren */
  .device.multi, .ent.multi { background: rgba(var(--rgb-primary-color, 3, 169, 244), 0.22); }
  .multi-bar {
    display: flex; align-items: center; gap: 8px;
    margin: 0 8px 6px 8px; padding: 4px 10px; border-radius: 8px;
    background: rgba(var(--rgb-primary-color, 3, 169, 244), 0.12);
    font-size: 13px;
  }
  .multi-bar span { flex: 1; }

  /* Einrückung je Baumebene: --depth wird an jeder section gesetzt */
  /* Einheitlicher Schritt je Ebene (gemessen an der Mitte der Pfeile):
     Kategorie → Unterkategorie → Gerät → Geräteinformation → Gruppe → Eintrag.
     Pfeil-Mitte: Gruppenkopf 8 + 10 (Pfeil 20 px), Gerät 16 + 12 (Knopf 24 px),
     Unterebenen Abstand + 9 (Pfeil 18 px) – die Abstände unten sind so gewählt,
     dass jede Ebene genau --dm-step weiter rechts liegt. */
  section.cat { --dm-step: 10px; --dm-indent: calc(var(--depth, 0) * var(--dm-step)); }

  .cat-head {
    display: flex; align-items: center; gap: 6px;
    /* gleiche Zeilenhöhe wie ein Gerät (2 px + mind. 32 px + 2 px) */
    padding: 2px 8px 2px calc(8px + var(--dm-indent));
    min-height: 32px;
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
    border: 1px solid var(--secondary-text-color);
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

  ul.devices { list-style: none; margin: 0; padding: 0; }
  .device {
    display: flex; align-items: center; gap: 4px;
    /* rechts kein Innenabstand: zusammen mit margin-right steht das
       Verschieben-Symbol so genau unter dem Löschen-Symbol der Kategorie */
    /* Pfeil-Mitte = Mitte des Gruppenpfeils (18 px) + ein Schritt:
       Abstand = 18 + Schritt − 12 (halber Knopf) */
    padding: 2px 0 2px calc(6px + var(--dm-step, 10px) + var(--dm-indent, 0px));
    min-height: 32px;
    cursor: grab;
    border-radius: 0 16px 16px 0;
    margin-right: 8px;
  }
  /* Pfeil zum Aufklappen der Unterebenen eines Geräts */
  .chev-btn {
    display: inline-flex; align-items: center; justify-content: center;
    width: 24px; height: 24px; flex: none; padding: 0;
    border: none; background: none; border-radius: 50%; cursor: pointer;
    color: var(--secondary-text-color); --mdc-icon-size: 18px;
  }
  .chev-btn:hover { background: var(--divider-color); color: var(--primary-text-color); }
  /* Nichts aufzuklappen: Platz bleibt frei, damit die Namen fluchten */
  .chev-btn.chev-empty { cursor: default; background: none; }

  /* Unterebenen der Geräte: Entitätsgruppen, darin die Entitäten.
     --lvl = Ebene unter dem Gerät; Ebene 1 beginnt unter dem Gerätenamen. */
  li.dev-tree { list-style: none; }
  ul.node-list { list-style: none; margin: 0; padding: 0; }
  .node-row {
    display: flex; align-items: center; gap: 6px;
    min-height: 28px; box-sizing: border-box;
    /* Pfeil-Mitte = Gerätepfeil-Mitte (18 + Schritt) + lvl Schritte;
       Abstand = das − 9 (halber Pfeil) */
    padding: 1px 0 1px calc(9px + var(--dm-indent, 0px) + (var(--lvl, 1) + 1) * var(--dm-step, 10px));
    margin-right: 8px; border-radius: 0 14px 14px 0;
    font-size: 13px;
  }
  .node-head { cursor: pointer; user-select: none; color: var(--secondary-text-color); }
  .node-head:hover, .node-row.link:hover { background: var(--secondary-background-color); }
  .node-row.link { cursor: pointer; }
  .node-chev, .node-spacer { --mdc-icon-size: 18px; width: 18px; flex: none; color: var(--secondary-text-color); }
  /* Platzhalter statt Pfeil (Leerraum, damit Entitäten unter den Gruppennamen stehen) */
  .node-spacer { display: inline-flex; align-items: center; justify-content: center; }
  .node-icon { --mdc-icon-size: 16px; flex: none; color: var(--state-icon-color, var(--secondary-text-color)); }
  /* HAs Entitäts-Icon (ha-state-icon) wie ha-icon ausrichten */
  ha-state-icon { display: inline-flex; align-items: center; justify-content: center; }
  .node-head .node-icon { color: var(--secondary-text-color); }
  .node-label { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  /* Knotenköpfe: Anzahl direkt hinter der Überschrift (wie bei den Gruppen) */
  .node-head .node-label { flex: 0 1 auto; }
  /* Grenze zwischen aktiven und deaktivierten Entitäten (mit Pfeil) */
  /* „+2 deaktivierte Entitäten“ / „Weniger anzeigen“ im Baum (blaue Linkschrift) */
  .inactive-link { cursor: pointer; user-select: none; }
  .inactive-link .more-link { color: var(--primary-color); }
  .inactive-link:hover .more-link { text-decoration: underline; }
  .node-note { font-style: italic; color: var(--secondary-text-color); }
  .node-note.error { color: var(--error-color, #db4437); font-style: normal; }
  .node-flag { --mdc-icon-size: 14px; flex: none; color: var(--secondary-text-color); }
  /* Entität im Baum: Name, dahinter „· ⇄“ */
  .node-label-wrap { flex: 1; min-width: 0; display: flex; align-items: center; gap: 4px; }
  .node-label-wrap .node-label { flex: 0 1 auto; }
  .node-flag.muted { color: var(--secondary-text-color); }
  .node-row.ent.disabled .node-label { opacity: 0.5; font-style: italic; }
  /* Label-Knopf an der Entität: immer sichtbar (wie die Knöpfe an Geräten) */
  .ent-tool { width: 24px; height: 24px; --mdc-icon-size: 16px; }
  .node-row.ent:hover .ent-tool { opacity: 1; }
  /* Label-Ansicht: Gerät steht nur über Entitäten hier – grau hinterlegt */
  .device.via-ent:not(.selected):not(.multi):not(.drop-into) { background: var(--secondary-background-color); }
  .device.via-ent:not(.selected) .dev-name { color: var(--secondary-text-color); }
  .node-row.hidden-ent .node-label { opacity: 0.7; }
  .device:hover { background: var(--secondary-background-color); }
  .device.selected {
    background: rgba(var(--rgb-primary-color, 3, 169, 244), 0.15);
    color: var(--primary-color);
  }
  .device.disabled .dev-name { opacity: 0.5; font-style: italic; }
  .device.dragging, .cat-head.dragging, .ent.dragging { opacity: 0.4; }
  /* Entität auf ein Gerät ziehen: Zielgerät hervorheben */
  .device.drop-into {
    background: rgba(var(--rgb-primary-color, 3, 169, 244), 0.18);
    box-shadow: inset 0 0 0 1px var(--primary-color);
  }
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
  /* Dialog „Entitäten zuordnen“: Gruppen wie im Baum, Icon + Name */
  .check-group-title {
    margin: 10px 10px 2px; font-size: 12px; font-weight: 500;
    color: var(--secondary-text-color); text-transform: uppercase; letter-spacing: 0.04em;
  }
  .check-group-title:first-child { margin-top: 0; }
  .check-icon { flex: none; color: var(--state-icon-color, var(--secondary-text-color)); }
  .check-name { min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .check.ent-disabled .check-name { opacity: 0.5; font-style: italic; }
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
  /* Abstand unter der Person = Abstand der Überschrift darüber (16 px) */
  .person-head { display: flex; align-items: center; gap: 10px; margin-bottom: 16px; font-size: 16px; --mdc-icon-size: 28px; }
  .dialog .person-head + .hint.small { margin-top: 0; }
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
