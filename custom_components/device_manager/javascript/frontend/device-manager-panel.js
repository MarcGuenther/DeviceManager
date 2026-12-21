/**
 * Device Manager Panel
 *
 * Links eine Seitenleiste mit allen Geräten, gruppiert nach Kategorien,
 * Bereichen, Labels oder Personen; rechts die eigene Geräteseite.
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
 *   _renderMain()    rechter Bereich: eigene Geräteseite, ⇄-Übersicht oder Einstellungen
 *   _renderDialog()  alle Dialoge (Kategorie, Bereich, Unterbereich, Label,
 *                    Person, Löschen, Verschieben, Geräte hinzufügen)
 *
 * Änderungen werden sofort lokal angezeigt ("optimistisch") und dann ans Backend
 * geschickt. Schlägt das fehl, wird neu geladen. Nach jeder Änderung feuert das
 * Backend das Event "device_manager_updated"; darauf laden alle offenen Panels neu.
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
} from "./panel/constants.js";
import { ViewActionsMixin } from "./panel/view-actions.js";
import { TreeMixin } from "./panel/tree.js";
import { DevicePageMixin } from "./panel/device-page.js";
import { MainAreaMixin } from "./panel/main-area.js";
import { InteractionMixin } from "./panel/interaction.js";
import { DialogsMixin } from "./panel/dialogs.js";
import { UpdateMixin } from "./panel/update.js";
import { DialogActionsMixin } from "./panel/dialog-actions.js";

// Die Klasse ist auf mehrere Dateien verteilt (Mixins in ./panel/). Jede
// Datei steuert Methoden bei; hier stehen Konstruktor, Eigenschaften von HA,
// Laden der Daten und allgemeine Hilfen.
const PanelBase = [
  ViewActionsMixin,
  TreeMixin,
  DevicePageMixin,
  MainAreaMixin,
  InteractionMixin,
  DialogsMixin,
  UpdateMixin,
  DialogActionsMixin,
].reduce((Base, mixin) => mixin(Base), HTMLElement);

class DeviceManagerPanel extends PanelBase {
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
    // { categories: [ids], areas: [ids], … } → je Ansicht ein Set zugeklappter Gruppen
    const stored = this._lsGet(LS_COLLAPSED, {});
    this._localCollapsed = {};
    for (const key of Object.keys(VIEWS)) {
      this._localCollapsed[key] = new Set(Array.isArray(stored[key]) ? stored[key] : []);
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
    // Rechts steht die eigene Geräteseite; die von HA öffnet der Gerätename (Link)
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

  _entity(id) {
    return this._data ? (this._data.entities || []).find((x) => x.id === id) : undefined;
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
    const collapsed = this._localCollapsed[this._view];
    if (this._view === "categories") {
      return this._data.categories.map((c) => ({ ...c, collapsed: collapsed.has(c.id) }));
    }
    const floors = this._view === "areas" ? this._data.floors || [] : [];
    const useFloors = floors.length > 0; // ohne Etagen in HA keine Etagen-Ebene

    const nodes = (this._data[this._view] || [])
      // Unterbereiche hängen unter ihrem Hauptbereich und zeigen den Kurznamen
      // („Bett links“); in HA heißen sie „Schlafzimmer · Bett links“.
      // Hauptbereiche hängen (wenn es Etagen gibt) unter ihrer Etage.
      .map((g) => ({
        ...g,
        kind: VIEWS[this._view].kind,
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

// Nach einem Update lädt eine offene HA-Seite das Panel unter dem neuen
// Versionspfad erneut, der Name ist aber schon vergeben. Dann bleibt die
// alte Fassung, bis die Seite neu geladen wird.
if (!customElements.get("device-manager-panel")) {
  customElements.define("device-manager-panel", DeviceManagerPanel);
}
