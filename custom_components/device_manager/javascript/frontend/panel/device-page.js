/**
 * Eigene Geräteseite (rechter Bereich) samt Aktivität aus dem Logbuch.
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

export const DevicePageMixin = (Base) => class extends Base {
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
            pill: area.label_color || "",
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
    if (domain === "device_manager") return BRAND_ICON;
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
        ${
          // Löschen nur bei eigenen Geräten (vom Device Manager angelegt)
          dev.own
            ? `<button class="head-btn dp-delete" data-dp="delete" data-id="${e(dev.id)}"
                 title="Gerät löschen – Entitäten kehren zu ihrem ursprünglichen Gerät zurück"
                 aria-label="Gerät löschen"><ha-icon icon="mdi:delete"></ha-icon></button>`
            : ""
        }
        ${brand ? `<img class="dp-brand" src="${e(brand)}" alt="" title="${e(dev.integration_name || dev.integration)}" referrerpolicy="no-referrer" />` : ""}
      </div>`;
  }

  _dpCard(title, body, extraHead = "", attrs = "") {
    return `
      <div class="dp-card" ${attrs}>
        <div class="dp-card-head"><span>${title}</span>${extraHead}</div>
        ${body}
      </div>`;
  }

  /** Geräteinformation: nur Zeilen mit Inhalt, Titel links, Wert rechts. */
  _dpInfoCard(dev) {
    const e = (v) => this._escape(v);
    const rows = [];
    for (const [key, label] of INFO_FIELDS) {
      if (key === "name" || key === "configuration_url") continue; // Überschrift bzw. Link weiter unten
      const v = (dev.info || {})[key];
      if (v) rows.push([label, e(v)]);
    }
    if (dev.entry_type === "service") rows.push(["Gerätetyp", "Dienst"]);
    if (dev.via_device_id) {
      const via = this._device(dev.via_device_id);
      rows.push([
        "Verbunden über",
        via ? `<button class="dp-link" data-dp="device" data-id="${e(via.id)}">${e(via.name)}</button>` : "—",
      ]);
    }
    const url = (dev.info || {}).configuration_url;
    if (url) {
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
    const row = ({ ent, name }) => {
      return `
        <div class="dp-row${ent.disabled ? " disabled" : ""}" role="button" tabindex="0" draggable="true"
             data-dp="entity" data-entity="${e(ent.id)}" title="${e(ent.id)}">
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
        </div>`;
    };
    return this._entityGroups(ents, dev).map(({ kind, label, list, active, inactive }) => {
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
        active.map(row).join("") + inactiveHtml,
        "",
        `data-ent-group="${kind}"` // Ablageziel für die Kategorie (interaction.js)
      );
    });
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

  /** Entitätszeile per Tastatur öffnen (sie ist ein div, damit Firefox sie ziehen lässt). */
  _onOwnPageKey(ev) {
    if (ev.key !== "Enter" && ev.key !== " ") return;
    const row = ev.target.closest && ev.target.closest('.dp-row[data-dp="entity"]');
    if (!row) return;
    ev.preventDefault();
    this._moreInfo(row.dataset.entity);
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
      case "delete":
        this._deleteOwnDevice(el.dataset.id);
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
   * Rechter Bereich: die eigene Geräteseite des markierten Geräts – oder,
   * je nach this._mainMode, die ⇄-Übersicht bzw. die Einstellungen.
   */
  _renderMain() {
    if (!this._main) return;
    this._renderTabs();
    const dev = this._selected ? this._device(this._selected) : null;
    if (!this._mainMode && dev) {
      this._renderOwnDevicePage(dev);
      return;
    }
    this._leaveOwnDevicePage();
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
  }
};
