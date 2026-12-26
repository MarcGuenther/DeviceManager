/**
 * Konstanten und kleine Hilfen, die alle Teile des Panels brauchen.
 */

export const UNASSIGNED = "unassigned"; // muss zu UNASSIGNED_ID in const.py passen
export const UNASSIGNED_NAME = "Nicht zugeordnet";
export const UNASSIGNED_ICON = "mdi:inbox";
export const DEFAULT_ICON = "mdi:devices"; // Kategorie ohne eigenes Icon – wie DEFAULT_ICON in const.py
export const EVENT_UPDATED = "device_manager_updated";
export const ICON_FORMAT = /^[a-z0-9_-]+:[a-z0-9_-]+$/i; // Icon-Eingabe wie „mdi:lightbulb“
export const NAME_MAX = 50; // wie NAME_MAX_LENGTH in checked_name.py
export const BRAND_ICON = "/device_manager_brand/icon.png"; // Logo (BRAND_URL in const.py)
// Dialoge mit Icon-Feld (Picker von HA, sobald nachgeladen)
export const ICON_DIALOGS = ["category", "subarea", "area", "label", "person"];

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
 * `kind`: Art einer Gruppe dieser Ansicht im Baum (data-kind; dazu kommt „floor“).
 */
export const VIEWS = {
  categories: {
    title: "Kategorien",
    kind: "category",
    one: "Kategorie",
    noneName: UNASSIGNED_NAME,
    noneIcon: UNASSIGNED_ICON,
    defaultIcon: DEFAULT_ICON,
    editable: true,
  },
  areas: {
    title: "Bereiche",
    kind: "area",
    one: "Bereich",
    noneName: "Ohne Bereich",
    noneIcon: "mdi:map-marker-off-outline",
    defaultIcon: "mdi:texture-box",
    editable: false,
  },
  labels: {
    title: "Labels",
    kind: "label",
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
    kind: "person",
    one: "Person",
    noneName: "Ohne Person",
    noneIcon: "mdi:account-off-outline",
    defaultIcon: "mdi:account",
    editable: false,
  },
};
// Farbpalette für Labels – dieselben Farbnamen wie in HA (CSS-Variable --<name>-color)
export const LABEL_COLORS = [
  "red", "pink", "purple", "deep-purple", "indigo", "blue", "light-blue", "cyan",
  "teal", "green", "light-green", "lime", "yellow", "amber", "orange", "deep-orange",
  "brown", "light-grey", "grey", "dark-grey", "blue-grey", "black", "white",
];

// Verwaltungsseiten von HA je Ansicht (Knopf in der Leisten-Kopfzeile)
export const HA_PAGES = {
  areas: "/config/areas/dashboard",
  labels: "/config/labels",
  persons: "/config/person",
};

// Etagen in der Bereichs-Ansicht: eigene Knoten-IDs, damit sie nicht mit
// Bereichs-IDs kollidieren. FLOOR_NONE = „Ohne Etage“.
export const FLOOR_NONE = "floor:none";
export const floorNodeId = (floorId) => (floorId ? `floor:${floorId}` : FLOOR_NONE);

// Ansichten, für die eine Kategorie Geräte anbieten kann (wie OFFER_VIEWS in const.py)
export const OFFER_VIEWS = ["areas", "labels", "persons"];

// Gewählte Ansicht und auf-/zugeklappte Bereiche/Labels merkt sich der Browser
// (Kategorien speichern ihren Zustand dagegen im Backend).
export const LS_VIEW = "device_manager.view";
export const LS_COLLAPSED = "device_manager.collapsed";
// Seitenleiste: Breite (per Griff am rechten Rand ziehbar). Hochkant/Handy
// klappt der Baum nach oben weg (siehe _setAsideCollapsed) – nicht gemerkt.
export const LS_ASIDE_WIDTH = "device_manager.aside_width";
export const LS_SELECTED = "device_manager.selected"; // zuletzt angezeigtes Gerät
export const LS_TABS = "device_manager.tabs"; // geöffnete Geräte (Tabs)
export const LS_ACTIVE_TAB = "device_manager.active_tab"; // zuletzt aktiver Tab (auch Übersicht/Einstellungen)
export const ASIDE_DEFAULT = 320;
export const ASIDE_MIN = 220;
export const ASIDE_MAX = 800;

// Anzeigenamen der Eigenschaften, die Device Tools ändern kann
export const DT_ATTR_LABELS = {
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
export const LS_TREE_OPEN = "device_manager.device_tree"; // alle Knoten starten zugeklappt
export const LS_OV_COLLAPSED = "device_manager.overview_collapsed"; // zugeklappte Gruppen der ⇄-Übersicht
// Umstieg von Device Tools vorerst nicht angeboten (E23): Import-Assistent
// und Schalter „Überschreiben ein/aus“ sind ausgeblendet, das Backend hat keine Befehle dafür.
export const DT_MIGRATION_OFFERED = false;
// Geräteinformation (eigene Geräteseite: Karte und Dialog „bearbeiten“)
export const INFO_FIELDS = [
  ["name", "Name"],
  ["manufacturer", "Hersteller"],
  ["model", "Modell"],
  ["model_id", "Modell-ID"],
  ["sw_version", "Firmware"],
  ["hw_version", "Hardware-Version"],
  ["serial_number", "Seriennummer"],
  ["configuration_url", "Konfigurations-URL"],
];
// Nur bei eigenen Geräten änderbar (E40); keine Infos, deshalb ohne ↺
export const OWN_FIELDS = ["via_device_id", "entry_type"];
export const ENTRY_TYPES = [
  ["", "Gerät"],
  ["service", "Dienst"],
];
// Gruppen wie auf der Geräteseite von HA: Kategorie Konfiguration/Diagnose,
// sonst nach Domain (event → Ereignisse, sensor/binary_sensor → Sensoren)
export const ENTITY_GROUPS = [
  ["control", "Steuerelemente", "mdi:tune-variant"],
  ["sensor", "Sensoren", "mdi:eye-outline"],
  ["event", "Ereignisse", "mdi:bell-outline"],
  ["config", "Konfiguration", "mdi:cog-outline"],
  ["diagnostic", "Diagnose", "mdi:stethoscope"],
];
export const SENSOR_DOMAINS = ["sensor", "binary_sensor"];
export const RELATED_GROUPS = [
  ["automation", "Automationen", "mdi:robot", "Automation"],
  ["script", "Skripte", "mdi:script-text-outline", "Skript"],
  ["scene", "Szenen", "mdi:palette", "Szene"],
];
// Hover-Texte der Links zu Seiten von HA – alle im Stil „<Ziel> in Home Assistant öffnen“
export const haLinkTitle = (what) => `${what} in Home Assistant öffnen`;
// Ersatz-Icons je Domain, wenn die Entität selbst keins hat
export const DOMAIN_ICONS = {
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

// Auf ein Promise warten, aber höchstens ms Millisekunden (danach geht es einfach weiter)
export const withTimeout = (promise, ms) =>
  Promise.race([promise, new Promise((resolve) => setTimeout(resolve, ms))]);

// Sortiert wie ein Mensch: ä bei a, "Lampe 2" vor "Lampe 10"
export const COLLATOR = new Intl.Collator("de", { sensitivity: "base", numeric: true });
