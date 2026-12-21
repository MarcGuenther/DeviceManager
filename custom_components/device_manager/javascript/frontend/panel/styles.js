/** Styles des Panels (im Shadow-DOM, siehe _renderShell). */

export const STYLES = `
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
  .dp-head .dp-delete { flex: none; }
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
  /* Entitätszeilen sind ziehbar (div statt button, sonst zieht Firefox nicht) */
  .dp-row[draggable] { user-select: none; }
  .dp-row:focus-visible { outline: 2px solid var(--primary-color); outline-offset: -2px; }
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
  /* „Original → gesetzt“ in der Übersicht: Pfeil deutlich abgesetzt (sonst ein Leerzeichen je Seite) */
  .dt-arrow { margin: 0 0.6em; color: var(--secondary-text-color); }
  /* ⇄ hinter dem Gerät einer Entität: durch Zusammenfassen dort */
  .dt-flag { --mdc-icon-size: 14px; color: var(--secondary-text-color); vertical-align: middle; }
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
  .device.dragging, .cat-head.dragging, .ent.dragging, .dp-row.dragging { opacity: 0.4; }
  /* Entität auf eine Kategoriegruppe ihres Geräts ziehen (Baum und Geräteseite):
     gesperrte Gruppen grau, fehlende erlaubte als schemenhafte Gruppe, Ziel hervorgehoben */
  li.node.cat-blocked { opacity: 0.35; }
  li.node.cat-blocked > .node-head { background: var(--secondary-background-color); }
  .dp-card.cat-blocked { opacity: 0.45; background: var(--secondary-background-color); }
  li.node.ghost-group > .node-head {
    opacity: 0.7; font-style: italic;
    outline: 1px dashed var(--divider-color); outline-offset: -2px; border-radius: 4px;
  }
  .dp-card.ghost-group {
    opacity: 0.7; border-style: dashed; background: transparent; box-shadow: none;
  }
  li.node.drop-into > .node-head,
  .dp-card.drop-into {
    background: rgba(var(--rgb-primary-color, 3, 169, 244), 0.18);
    box-shadow: inset 0 0 0 1px var(--primary-color);
    opacity: 1;
  }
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
