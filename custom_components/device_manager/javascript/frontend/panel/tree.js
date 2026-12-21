/**
 * Rendern: Grundgerüst, Seitenleiste mit Baum, Unterebenen der Geräte.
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
import { STYLES } from "./styles.js";

export const TreeMixin = (Base) => class extends Base {
  // ------------------------------------------------------------ Rendern

  _renderShell() {
    const root = this.shadowRoot;
    root.innerHTML = `
      <style>${STYLES}</style>
      <header>
        <ha-menu-button></ha-menu-button>
        <button class="brand-link" id="brand-link" title="Device Manager im Marketplace öffnen">
          <img class="logo" src="${BRAND_ICON}" alt="" />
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
    this._main.addEventListener("keydown", (ev) => this._onOwnPageKey(ev));
    // Geräteseite: Entitäten auf ihre Kategoriegruppen ziehen (oder in den Baum)
    this._main.addEventListener("dragstart", (ev) => this._onDragStart(ev));
    this._main.addEventListener("dragover", (ev) => this._onDragOver(ev));
    this._main.addEventListener("dragleave", (ev) => this._onDragLeave(ev));
    this._main.addEventListener("drop", (ev) => this._onDrop(ev));
    this._main.addEventListener("dragend", () => this._endDrag());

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
    const noneCollapsed = this._localCollapsed[this._view].has(UNASSIGNED);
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
    const l = this._label(id);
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
   * Ob und in welcher Farbe, berechnet das Backend (as_label, label_color in
   * den Daten, siehe panel_data.py). Nur bei Labels und Personen gilt die
   * übergebene Farbe – im Dialog ist sie evtl. noch nicht gespeichert.
   */
  _labelLook(kind, id, color, view = this._view) {
    if (kind === "floor") return null;
    const group = ((this._data && this._data[view]) || []).find((g) => g.id === id);
    if (!group || !group.as_label) return null;
    return (view === "labels" || view === "persons" ? color : group.label_color) || "";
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

  /**
   * Label-Ansicht: Gerät steht nur unter dem Label, weil Entitäten von ihm das
   * Label tragen (das Gerät selbst nicht) → grau, darunter nur diese Entitäten.
   */
  _isGray(d, sectionId) {
    return this._view === "labels" && sectionId !== UNASSIGNED && !(d.labels || []).includes(sectionId);
  }

  /** Gerätezeile mit Pfeil zum Aufklappen; aufgeklappt folgt der Unterbaum. */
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
  _nodeHtml({ key, lvl, icon, label, count = null, defOpen = false, bodyFn, attrs = "" }) {
    const e = (v) => this._escape(v);
    const open = this._isOpen(key, defOpen);
    return `
      <li class="node" style="--lvl:${lvl}" ${attrs}>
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
    return this._naturalGroup(ent);
  }

  /** Gruppe ohne Kategorie: entscheidet die Domäne (wie auf der Geräteseite von HA). */
  _naturalGroup(ent) {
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

  /**
   * Entitäten eines Geräts nach ENTITY_GROUPS gruppieren (leere Gruppen fallen
   * weg). Je Gruppe { kind, label, icon, list, active, inactive }; list enthält
   * { ent, name }, aktive alphabetisch oben, deaktivierte alphabetisch darunter.
   */
  _entityGroups(ents, dev) {
    const byGroup = new Map(ENTITY_GROUPS.map(([k]) => [k, []]));
    for (const ent of ents) byGroup.get(this._entityGroup(ent)).push({ ent, name: this._entityName(ent, dev) });
    return ENTITY_GROUPS.filter(([kind]) => byGroup.get(kind).length).map(([kind, label, icon]) => {
      const list = byGroup.get(kind);
      list.sort((a, b) => a.ent.disabled - b.ent.disabled || COLLATOR.compare(a.name, b.name));
      return {
        kind,
        label,
        icon,
        list,
        active: list.filter((x) => !x.ent.disabled),
        inactive: list.filter((x) => x.ent.disabled),
      };
    });
  }

  /** Linktext zum Auf-/Zuklappen der deaktivierten Entitäten (wie die Geräteseite von HA). */
  _inactiveToggleText(n, open) {
    if (open) return "Weniger anzeigen";
    return `+${n} deaktivierte ${n === 1 ? "Entität" : "Entitäten"}`;
  }

  _entityGroupsHtml(d, ents) {
    const e = (v) => this._escape(v);
    if (!ents.length) return this._leafNoteHtml(1, "Keine Entitäten");
    // Deaktivierte wie auf der Geräteseite von HA zugeklappt hinter
    // „+2 deaktivierte Entitäten“, aufgeklappt endet die Liste mit „Weniger anzeigen“
    return this._entityGroups(ents, d).map(({ kind, label, icon, list, active, inactive }) => {
      const key = `d:${d.id}:ent:${kind}`;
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
        attrs: `data-ent-group="${kind}"`, // Ablageziel für die Kategorie (interaction.js)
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
};
