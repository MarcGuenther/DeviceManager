---
schema: Architektur
schema_version: 1.1
source: custom_components/device_manager
---

## framework

**Zuständigkeit:** Basisklassen und ihre Helfer, ohne Fachwissen über einzelne
Items.
**Übergaben:** gibt items und panel die Basisklassen, die Fehler, unsere Datei
und die Protocols für Home Assistant; kennt selbst weder items noch panel.
Nimmt über `framework/api` die Befehle von frontend an und reicht sie an die
Apis in items und panel weiter.
**Sprache:** Python

### framework/api

**Zuständigkeit:** Eingänge für Panel-Befehle: Basis der Apis, der Decorator
`command()` und die Anmeldung der Befehle bei Home Assistant.

- `Api` – Basis der Eingänge für Panel-Befehle
- `Optional` – Schlüssel, der in der Nachricht fehlen darf
- `Connection` – Was die Api von HAs `ActiveConnection` braucht

### framework/conflict_guard

**Zuständigkeit:** Schutz vor einem Hin und Her mit einem anderen Werkzeug.

- `ConflictGuard` – Schutz vor einem Hin und Her mit einem anderen Werkzeug

### framework/converter

**Zuständigkeit:** Umwandlung der Werte von Membern in JSON und zurück.

- `ConverterJson` – Umwandlung eines Werts in JSON und zurück
- `ConverterJsonBool` – `bool` als `true`/`false`; `null` und Zahlen sind ungültig
- `ConverterJsonBoolNullable` – `bool | None` als `true`/`false` oder `null`
- `ConverterJsonDatetimeNullable` – `datetime | None` als ISO-String oder `null`
- `ConverterJsonEnum` – Converter für ein `StrEnum`
- `ConverterJsonFrozenset` – `frozenset[str]` als sortierte Liste (gleiche Menge, gleiche Datei)
- `ConverterJsonInt` – Converter für `int`
- `ConverterJsonIntNullable` – Converter für `int | None`
- `ConverterJsonStr` – `str` als String; `null` ist ungültig
- `ConverterJsonStrNullable` – `str | None` als String oder `null`

### framework/error

**Zuständigkeit:** die fachlichen Fehler.

- `Error` – Basis aller fachlichen Fehler
- `ErrorNotFound` – Item gibt es nicht
- `ErrorRelation` – Zusammenhang zwischen Items stimmt nicht
- `ErrorRule` – Eine Regel ist verletzt
- `ErrorSource` – Eine Quelle lehnt ab

### framework/ha

**Zuständigkeit:** Protocols und Abbilder für alles, was der Code von Home
Assistant braucht, dazu die Umsetzungen darauf.

- `AreaEntry` – Was wir von HAs `AreaEntry` lesen
- `AreaRegistry` – Was wir von HAs `AreaRegistry` brauchen
- `ConfigEntries` – Was wir von HAs `ConfigEntries` brauchen
- `ConfigEntry` – Was wir von HAs `ConfigEntry` lesen
- `DeviceEntry` – Was wir von HAs `DeviceEntry` lesen
- `DeviceRegistry` – Was wir von HAs `DeviceRegistry` brauchen
- `EntityEntry` – Was wir von HAs `RegistryEntry` einer Entität lesen
- `EntityRegistry` – Was wir von HAs `EntityRegistry` brauchen
- `EntityRegistryHa` – `EntityRegistry` über HAs Entitäten-Registry
- `EnumDeviceEntryDisabler` – Wer ein Gerät in HA deaktiviert hat
- `EnumDeviceEntryType` – Art eines Geräts in HA
- `EnumRegistryEntryDisabler` – Wer eine Entität in HA deaktiviert hat
- `Event` – Was wir von HAs `Event` lesen
- `EventBus` – Was wir von HAs `EventBus` (`hass.bus`) brauchen
- `EventBusHa` – `EventBus` über `hass.bus`
- `FloorEntry` – Was wir von HAs `FloorEntry` lesen
- `FloorRegistry` – Was wir von HAs `FloorRegistry` brauchen
- `LabelEntry` – Was wir von HAs `LabelEntry` lesen
- `LabelRegistry` – Was wir von HAs `LabelRegistry` brauchen
- `State` – Was wir von HAs `State` lesen
- `StateMachine` – Was wir von HAs `StateMachine` (`hass.states`) brauchen

### framework/item

**Zuständigkeit:** Basis der Items mit Membern und deren Schlüsseln.

- `EnumMemberSource` – Quelle eines Members
- `Item` – Abstrakte Basisklasse aller Items
- `ItemDeletable` – Item aus HA, dessen Daten bei uns das Löschen in HA eine Zeit lang überleben
- `Member` – Ein Member eines Items mit Startwert und aktuellem Wert
- `MemberKey` – Typisierter Schlüssel eines Members
- `MemberKeySettable` – Schlüssel eines frei setzbaren Members

### framework/listener

**Zuständigkeit:** Eingänge für Events aus Home Assistant.

- `Listener` – Basis der Eingänge für HA-Events
- `ListenerSystem` – Eingang für alles ohne Item: Start von HA und täglicher Zeitgeber

### framework/naming

**Zuständigkeit:** Funktionen `checked_name()` (prüft Namen),
`unique_name()` (Zähler bei gleichem Namen) und `name_rank()` (Reihenfolge
gleicher Namen); keine Klassen.

### framework/notifier

**Zuständigkeit:** Nachrichten an den Nutzer.

- `Notifier` – Nachrichten an den Nutzer
- `NotifierHa` – Nachrichten als HA-Benachrichtigung

### framework/save_load_adapter

**Zuständigkeit:** Basis der Zugänge zu den Quellen.

- `SaveLoadAdapter` – Basis aller SaveLoadAdapter
- `SaveLoadAdapterDeletable` – SaveLoadAdapter für Items aus HA, deren Daten das Löschen in HA überleben

### framework/service

**Zuständigkeit:** Basis der Services mit dem Rahmen um jede ändernde Methode.

- `Service` – Basis aller Services
- `ServiceDeletable` – Service für Items aus HA, deren Daten das Löschen in HA überleben

### framework/source

**Zuständigkeit:** unsere Datei: laden, halten, speichern und das alte Format
umstellen.

- `EnumSourceFileSection` – Abschnitte unserer Datei
- `MigrationVersion2` – Umstellung unserer Datei von Version 1 auf 2
- `SourceFile` – Unsere Datei im Arbeitsspeicher
- `Store` – Was `SourceFile` von HAs `Store` braucht
- `StoreSourceFile` – HAs `Store` für unsere Datei, mit Umstellung vom alten Format

### framework/sync

**Zuständigkeit:** Basis der Syncs.

- `Sync` – Basis aller Syncs

### framework/timestamp_history

**Zuständigkeit:** Zeitstempel in einem gleitenden Zeitfenster.

- `TimestampHistory` – Zeitstempel in einem gleitenden Zeitfenster

## frontend

**Zuständigkeit:** das Panel: Anzeige und Bedienung im Browser.
**Übergaben:** bekommt alle Daten von panel in einem Aufruf und schickt
Befehle über WebSocket an die Apis in items und panel; lädt neu, wenn
framework das Event `device_manager_updated` feuert.
**Sprache:** JavaScript

- `DeviceManagerPanel` – das Element, das Home Assistant anzeigt; lädt die Daten und setzt die Teile aus `frontend/panel` zusammen

### frontend/panel

**Zuständigkeit:** die Teile des Panels als Mixins ohne eigenen Klassennamen,
je Datei einer: Baum, rechter Bereich, Geräteseite, Dialoge und ihre
Aktionen, Klicks und Ziehen, Ansichten, Update-Knopf; dazu Konstanten und
Styles.

## items

**Zuständigkeit:** die fachlichen Objekte (Items) mit ihren Regeln, je Item
ein Untermodul.
**Übergaben:** baut auf den Basisklassen aus framework auf; gibt panel Items
und SaveLoadAdapter zum Lesen; bekommt Befehle von frontend über die Apis.
**Sprache:** Python

### items/area

**Zuständigkeit:** Bereiche aus Home Assistant und unsere Unterbereiche.

- `ItemArea` – Ein Bereich aus HA
- `ApiArea` – Panel-Befehle für Bereiche und Unterbereiche
- `ListenerArea` – Hört auf Änderungen an HAs Bereichen
- `AreaMemberKey` – Schlüssel der Member eines Bereichs
- `SaveLoadAdapterArea` – Lädt und speichert Bereiche in HAs AreaRegistry
- `ServiceArea` – Ändert Bereiche und Unterbereiche, jede Änderung im Rahmen von `_run`
- `SyncArea` – Gleicht die Unterbereiche in HA an Modus und unsere Daten an
- `ItemSubArea` – Ein Unterbereich, den es nur im Device Manager gibt
- `SubAreaMemberKey` – Schlüssel der Member eines Unterbereichs
- `SaveLoadAdapterSubArea` – Lädt und speichert Unterbereiche in unserer Datei

### items/category

**Zuständigkeit:** Kategorien, die eigene Hauptsortierung der Geräte.

- `ItemCategory` – Eine Kategorie im Baum der Kategorien
- `ApiCategory` – Panel-Befehle für Kategorien
- `CategoryMemberKey` – Schlüssel der Member einer Kategorie
- `SaveLoadAdapterCategory` – Lädt und speichert Kategorien in unserer Datei
- `ServiceCategory` – Ändert Kategorien, jede Änderung im Rahmen von `_run`

### items/device

**Zuständigkeit:** Geräte aus Home Assistant mit unseren Daten.

- `ItemDevice` – Ein Gerät aus HA mit den Daten des Device Managers
- `ApiDevice` – Panel-Befehle für Geräte
- `ListenerDevice` – Hört auf Änderungen an HAs Geräten
- `DeviceMemberKey` – Schlüssel der Member eines Geräts
- `SaveLoadAdapterDevice` – Lädt und speichert Geräte aus HAs DeviceRegistry und unserer Datei
- `ServiceDevice` – Bearbeitet Geräte, jede Änderung im Rahmen von `_run`

### items/entity

**Zuständigkeit:** Entitäten aus Home Assistant mit unseren Daten.

- `ItemEntity` – Eine Entität aus HA mit den Daten des Device Managers
- `ApiEntity` – Panel-Befehle für Entitäten
- `ListenerEntity` – Hört auf Änderungen an HAs Entitäten
- `EntityMemberKey` – Schlüssel der Member einer Entität
- `SaveLoadAdapterEntity` – Lädt und speichert Entitäten aus HAs EntityRegistry und unserer Datei
- `ServiceEntity` – Bearbeitet Entitäten, jede Änderung im Rahmen von `_run`
- `SyncEntity` – Hängt Entitäten an das Gerät, an das sie nach der Regel gehören

### items/floor

**Zuständigkeit:** Etagen aus Home Assistant.

- `ItemFloor` – Eine Etage aus HA
- `ApiFloor` – Panel-Befehle für Etagen
- `ListenerFloor` – Hört auf Änderungen an HAs Etagen
- `FloorMemberKey` – Schlüssel der Member einer Etage
- `SaveLoadAdapterFloor` – Lädt und speichert Etagen in HAs FloorRegistry
- `ServiceFloor` – Ändert Etagen, jede Änderung im Rahmen von `_run`

### items/info

**Zuständigkeit:** Informationen, die sich überschreiben lassen; Baustein für
mehrere Items, selbst kein Item.

- `ConverterJsonInfo` – Converter für `Info`
- `Info` – Eine Information eines Items mit angezeigtem Wert
- `InfoIntegration` – Info eines fremden Geräts, nicht überschrieben
- `InfoOverridden` – Info eines fremden Geräts, überschrieben
- `InfoOwn` – Info eines eigenen Geräts

### items/label

**Zuständigkeit:** Labels aus Home Assistant, normale und gepflegte.

- `ItemLabel` – Ein Label aus HA, normal oder vom Device Manager gepflegt
- `ApiLabel` – Panel-Befehle für Labels
- `EnumManagedLabelKind` – Für wen der Device Manager ein Label pflegt
- `ListenerLabel` – Hört auf gelöschte Labels in HA
- `LabelMemberKey` – Schlüssel der Member eines Labels
- `SaveLoadAdapterLabel` – Lädt und speichert Labels in HAs LabelRegistry und Abschnitt `managed_labels`
- `ServiceLabel` – Ändert normale Labels und reagiert auf gelöschte
- `SyncLabel` – Gleicht die gepflegten Labels in HA an Einstellungen und Zuordnungen an
- `LabelWanted` – Soll eines gepflegten Labels

### items/person

**Zuständigkeit:** Personen aus Home Assistant mit unseren Daten.

- `ItemPerson` – Eine Person aus HA mit unseren eigenen Daten
- `ApiPerson` – Panel-Befehle für Personen
- `ListenerPerson` – Hört auf Änderungen an Personen in HA
- `PersonMemberKey` – Schlüssel der Member einer Person
- `SaveLoadAdapterPerson` – Lädt Personen aus HA und unsere Daten aus der Datei
- `ServicePerson` – Ändert unsere Daten zu Personen, jede Änderung im Rahmen von `_run`
- `SyncPerson` – Räumt auf, was in HA gelöscht wurde, während der Device Manager nicht lief

### items/settings

**Zuständigkeit:** die Einstellungen des Device Managers.

- `ItemSettings` – Die Einstellungen des Device Managers als Item
- `ApiSettings` – Panel-Befehle für die Einstellungen
- `EnumSubareaMode` – Wie Unterbereiche in HA erscheinen
- `SettingsMemberKey` – Schlüssel der Member der Einstellungen
- `SaveLoadAdapterSettings` – Lädt und speichert die Einstellungen in unserer Datei
- `ServiceSettings` – Ändert die Einstellungen und beschreibt vorab die Folgen

## panel

**Zuständigkeit:** alle Daten fürs Panel in einem Aufruf; ändert nichts.
**Übergaben:** liest über die SaveLoadAdapter aus items, nutzt Service und Api
aus framework und übergibt frontend die fertigen Daten.
**Sprache:** Python

- `ApiPanel` – Panel-Befehle für alle Daten des Panels und die Übersicht der Überschreibungen
- `ServicePanel` – baut die Daten fürs Panel unter dem Lock, ohne Rahmen
