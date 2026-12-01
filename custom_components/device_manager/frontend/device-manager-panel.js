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
 *   _renderTree()    linke Leiste: Kategorien mit Geräten (bei jeder Änderung neu)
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

  /** Direkte Unterkategorien (parentId null = Hauptkategorien), in Anzeige-Reihenfolge. */
  _children(parentId) {
    if (!this._data) return [];
    return this._data.categories.filter((c) => (c.parent_id ?? null) === parentId);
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
            <span>Kategorien</span>
            <button class="add" data-action="cat-create" title="Neue Kategorie">
              <ha-icon icon="mdi:plus"></ha-icon><span>Kategorie</span>
            </button>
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

    // Geräte auf Kategorien verteilen
    const groups = new Map(this._data.categories.map((c) => [c.id, []]));
    const unassigned = [];
    for (const dev of this._data.devices) {
      (groups.get(dev.category_id) || unassigned).push(dev);
    }

    // Rekursiv: Kategorie mit ihren Unterkategorien. Liefert HTML und die
    // Anzahl Geräte im ganzen Zweig (für die Zahl im Kopf).
    const branch = (cat, depth) => {
      const parts = this._children(cat.id).map((child) => branch(child, depth + 1));
      const devices = groups.get(cat.id);
      const total = devices.length + parts.reduce((sum, p) => sum + p.total, 0);
      const html = this._sectionHtml({
        id: cat.id,
        name: cat.name,
        icon: cat.icon,
        collapsed: cat.collapsed,
        devices,
        depth,
        total,
        childrenHtml: parts.map((p) => p.html).join(""),
        hasChildren: parts.length > 0,
      });
      return { html, total };
    };

    const html = this._children(null)
      .map((c) => branch(c, 0).html)
      .join("");
    this._tree.innerHTML =
      html +
      this._sectionHtml({
        id: UNASSIGNED,
        name: UNASSIGNED_NAME,
        icon: UNASSIGNED_ICON,
        collapsed: this._data.unassigned_collapsed,
        devices: unassigned,
        depth: 0,
        total: unassigned.length,
        fixed: true,
      });
  }

  _sectionHtml({ id, name, icon, collapsed, devices, depth, total, childrenHtml = "", hasChildren = false, fixed = false }) {
    const e = (v) => this._escape(v);
    devices.sort((a, b) => COLLATOR.compare(a.name, b.name));

    const items = devices.length
      ? devices
          .map(
            (d) => `
        <li class="device${d.disabled ? " disabled" : ""}${d.id === this._selected ? " selected" : ""}"
            draggable="true" data-device="${e(d.id)}" ${d.disabled ? 'title="Deaktiviert"' : ""}>
          <span class="dev-name">${e(d.name)}</span>
          <button class="icon-btn" data-action="dev-move" data-id="${e(d.id)}"
                  title="Verschieben nach …" aria-label="Verschieben nach …">
            <ha-icon icon="mdi:folder-move"></ha-icon>
          </button>
        </li>`
          )
          .join("")
      : `<li class="empty">Geräte hierher ziehen</li>`;

    const tools = fixed
      ? ""
      : `
        <button class="icon-btn" data-action="cat-add-child" data-id="${e(id)}" title="Unterkategorie anlegen" aria-label="Unterkategorie anlegen">
          <ha-icon icon="mdi:folder-plus-outline"></ha-icon>
        </button>
        <button class="icon-btn" data-action="cat-edit" data-id="${e(id)}" title="Bearbeiten" aria-label="Bearbeiten">
          <ha-icon icon="mdi:pencil"></ha-icon>
        </button>
        <button class="icon-btn" data-action="cat-delete" data-id="${e(id)}" title="Löschen" aria-label="Löschen">
          <ha-icon icon="mdi:delete"></ha-icon>
        </button>`;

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
        <div class="cat-head" data-action="cat-toggle" data-id="${e(id)}" ${fixed ? "" : 'draggable="true"'}>
          <ha-icon class="chev" icon="mdi:chevron-${collapsed ? "right" : "down"}"></ha-icon>
          <ha-icon class="cat-icon" icon="${e(icon || DEFAULT_ICON)}"></ha-icon>
          <span class="cat-name">${e(name)}</span>
          <span class="count"${countTitle}>${total}</span>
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
      switch (actionEl.dataset.action) {
        case "cat-create":
          this._openDialog({ type: "category", mode: "create", name: "", icon: "", parentId: null });
          return;
        case "cat-add-child":
          this._openDialog({ type: "category", mode: "create", name: "", icon: "", parentId: id });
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
          this._openDialog({ type: "move", deviceId: id });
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
    this._drag = dev
      ? { kind: "device", id: dev.dataset.device }
      : { kind: "category", id: head.dataset.id };
    ev.dataTransfer.effectAllowed = "move";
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
      if (!dev || (dev.category_id ?? UNASSIGNED) === targetId) return null;
      return { section, targetId, mode: "into" };
    }

    // Kategorie verschieben. Nicht in sich selbst oder den eigenen Unterbaum.
    if (targetId === this._drag.id || this._isDescendant(targetId, this._drag.id)) return null;
    if (targetId === UNASSIGNED) return { section, targetId, mode: "before" }; // = ans Ende
    // Oberes Viertel des Kopfes: davor; unteres Viertel: dahinter;
    // Mitte des Kopfes oder Inhalt darunter: hinein (als Unterkategorie).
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
      ev.dataTransfer.dropEffect = "move";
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
    if (drag.kind === "device") {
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
        <div class="field" id="dlg-icon-field"></div>`;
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
      const dev = this._device(d.deviceId);
      const current = dev ? dev.category_id ?? UNASSIGNED : null;
      const targets = [
        ...this._flatTree().map(({ cat, depth }) => ({ ...cat, depth })),
        { id: UNASSIGNED, name: UNASSIGNED_NAME, icon: UNASSIGNED_ICON, depth: 0 },
      ];
      title = "Verschieben nach …";
      body = `
        <p class="hint">${e(dev ? dev.name : "")}</p>
        <div class="targets">
          ${targets
            .map(
              (t) => `
            <button class="target${t.id === current ? " current" : ""}" data-action="dlg-move"
                    data-id="${e(t.id)}" ${t.id === current ? "disabled" : ""} style="--depth:${t.depth}">
              <ha-icon icon="${e(t.icon || DEFAULT_ICON)}"></ha-icon><span>${e(t.name)}</span>
            </button>`
            )
            .join("")}
        </div>`;
    }

    this._dialogHost.innerHTML = `
      <div class="overlay" data-action="dlg-backdrop">
        <div class="dialog${d.type === "category" ? " has-picker" : ""}" role="dialog" aria-modal="true">
          <h2>${title}</h2>
          ${body}
          <p class="error" id="dlg-error"></p>
          <div class="actions">${actions}</div>
        </div>
      </div>`;

    if (d.type === "category") this._renderIconField();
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
      field.insertAdjacentHTML("beforeend", `<p class="hint">Leer lassen für das Standard-Icon.</p>`);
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
        const deviceId = this._dialog.deviceId;
        const id = a.dataset.id;
        this._closeDialog();
        this._assign(deviceId, id === UNASSIGNED ? null : id);
        return;
      }
    }
  }

  /**
   * Eingaben sofort in this._dialog mitschreiben. So gehen sie nicht verloren,
   * wenn der Dialog neu gezeichnet wird (z. B. nach einem Update-Event).
   */
  _onDialogInput(ev) {
    const d = this._dialog;
    if (!d) return;
    switch (ev.target.id) {
      case "dlg-name":
        d.name = ev.target.value;
        break;
      case "dlg-parent":
        d.parentId = ev.target.value || null;
        break;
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
        ? { type: "device_manager/category/create", name, icon, parent_id }
        : { type: "device_manager/category/update", category_id: d.id, name, icon, parent_id };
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
  .cat-name { flex: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .count {
    font-size: 12px; font-weight: 400;
    color: var(--secondary-text-color);
    background: var(--secondary-background-color);
    border-radius: 10px; padding: 0 7px; line-height: 18px;
  }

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
    padding: 2px 8px 2px calc(44px + var(--dm-indent, 0px));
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
  .targets { display: flex; flex-direction: column; gap: 4px; }
  .target {
    display: flex; align-items: center; gap: 10px;
    padding: 8px 10px 8px calc(10px + var(--depth, 0) * 18px); text-align: left;
    border: none; border-radius: 8px; cursor: pointer;
    background: none; color: var(--primary-text-color);
    --mdc-icon-size: 20px;
  }
  .target:hover { background: var(--secondary-background-color); }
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
