# Class Scheme – Device Manager

Konzept für die objektorientierte Überarbeitung des Device Managers. Die
Klassen werden hier Stück für Stück erarbeitet: je Klasse Ziel, Eigenschaften,
Methoden und Festlegungen. Erst wenn das Konzept steht, wird Code geändert.

**Status der Einträge:**
- **Festgelegt** – gemeinsam beschlossen
- **Entwurf** – vorgeschlagen, noch nicht besprochen
- **Offen** – Frage, die noch geklärt werden muss

---

<br>

## 1. Grundsätze

<br>

### 1.1 Schreibweise (Festgelegt)

Wir halten uns an [PEP 8](https://peps.python.org/pep-0008/), den üblichen
Stil in Python und in Home Assistant.

| Was | Schreibweise | Beispiel | C#-Entsprechung |
|---|---|---|---|
| Klassen | PascalCase | `ItemDevice`, `SaveLoadAdapterDevice` | gleich |
| Eigenschaften, Methoden, Variablen | snake_case | `name_by_user`, `assign_category()` | `NameByUser`, `AssignCategory()` |
| Konstanten | GROSS_MIT_UNTERSTRICH | `MAX_NAME_LENGTH` | `MaxNameLength` |
| Intern (nicht für außen) | führender Unterstrich | `_store`, `_reconcile()` | `private` |

Gründe: Home Assistant nutzt durchgehend snake_case, Prüfwerkzeuge (Ruff,
Pylint) erwarten es, und die JSON-Schlüssel der Speicherdatei lassen sich eins
zu eins abbilden.

Klassennamen sind englisch (wie in Home Assistant und Python),
Kommentare und Docstrings dürfen deutsch sein.

**Parameter umbrechen** (bei Definitionen und Aufrufen):

- Der erste Parameter steht direkt hinter `(`; bei Methoden ist das `self`,
  mit `*` dahinter, wenn nur Schlüsselwort-Parameter folgen.
- Jeder weitere Parameter steht in einer eigenen Zeile, exakt in der Spalte
  des ersten (PEP 8: „aligned with opening delimiter“).
- Die schließende Klammer steht hinter dem letzten Parameter, ohne Komma
  davor.
- Mit nur einem Parameter bleibt alles in einer Zeile
  (`def start(self) -> None:`).

```python
class ServiceDevice(Service):
    def __init__(self, *,
                 lock: asyncio.Lock,
                 syncs: tuple[Sync, ...],
                 source_file: SourceFile,
                 save_load_adapter_device: SaveLoadAdapterDevice,
                 save_load_adapter_category: SaveLoadAdapterCategory,
                 save_load_adapter_person: SaveLoadAdapterPerson) -> None:
        super().__init__(lock=lock,
                         syncs=syncs,
                         source_file=source_file)
        self._save_load_adapter_device: Final[SaveLoadAdapterDevice] = save_load_adapter_device
        self._save_load_adapter_category: Final[SaveLoadAdapterCategory] = save_load_adapter_category
        self._save_load_adapter_person: Final[SaveLoadAdapterPerson] = save_load_adapter_person
```

Kein automatischer Formatierer: `ruff format` und `black` können diese Form
nicht und würden sie umbauen. Der Stil wird beim Schreiben eingehalten,
`ruff check` prüft die Ausrichtung.

<br>

### 1.2 Verweise auf andere Items (Festgelegt)

Eigenschaften, die auf ein anderes Item verweisen, enden auf `_id`, davor
steht das Item: `category_id`, `person_id`, `sub_area_id`. Die eigene ID
eines Items heißt nur `id`.

Das ist dieselbe Schreibweise wie in Home Assistant (`area_id`,
`via_device_id`, `device_id`), so passen unsere Namen und die von HA
zusammen.

Listen oder Mengen von Verweisen enden auf `_ids`, das Item davor steht in
der Einzahl: `label_ids`, `merged_source_ids`.

<br>

### 1.3 Aufbau einer Klassenbeschreibung (Festgelegt)

Alle Daten eines Items sind **Member**. Ein Item ist **eine Klasse in einer
Datei** (siehe 1.8). Seine Beschreibung ist nach den **Quellen** der Member
gegliedert (siehe `EnumMemberSource`, 3.4); jede Quelle bildet eine
Überschrift:

1. Allgemein – mit der **Identität** `id` und allem, was mehrere Quellen
   betrifft
2. Home Assistant (`HA`)
3. Device Manager (`DM`)
4. Info (`INFO`), sofern das Item Infos hat

In derselben Reihenfolge stehen die Member auch in der Datei. Unter jeder
Quelle stehen immer dieselben drei Gruppen:

- **Member** – gespeicherte Daten; erst die Verweise (`…_id`,
  alphabetisch), dann die übrigen Werte
- **Getter** – aus den Membern berechnet, nirgends gespeichert
- **Methoden** – ändern Member

Danach folgen die Aufgaben im zugehörigen Service.

**Getter fragen, Methoden ändern** (C#/allgemein: Command-Query Separation)

- **Getter** liefern eine Information und ändern nichts – auch Prüfungen
  wie `can_delete` oder `is_expired(now)`.
- **Methoden** ändern Member und liefern keine Information.
- Getter **ohne** Parameter werden im Code als `@property` geschrieben
  (`device.can_delete`). Getter **mit** Parameter werden im Code als Methode
  geschrieben (`device.is_expired(now)`), weil `@property` (wie die
  C#-Property) keine Parameter kennt. Im Konzept sind beide Getter.

<br>

### 1.4 IDs in Home Assistant (Festgelegt)

- **Geräte-ID:** von HA vergebene zufällige UUID, 32 Hex-Zeichen ohne
  Bindestriche, z. B. `a3f1c9e27b5d4e0f8c6a1b2d3e4f5a6b`. Ohne Bedeutung,
  stabil über Neustarts und Updates.
- HA erkennt ein Gerät über die Kennungen der Integration wieder
  (`identifiers`, z. B. `("hue", "…")`, und `connections`, z. B. `("mac", "…")`)
  und behält dann die ID.
- **Eigene Geräte** des Device Managers tragen die Kennung
  `("device_manager", <zufällige Hex-ID>)`.
- **Bereichs-IDs** werden aus dem Namen gebildet, z. B. `wohnzimmer`.
- **Entitäten** haben eine interne Registry-ID (UUID, stabil) und die
  sichtbare `entity_id` wie `sensor.wohnzimmer_temperatur` (ändert sich beim
  Umbenennen).
- Gespeichert werden die Geräte in `config/.storage/core.device_registry`
  (nur lesen, nie von Hand ändern).
- **Geräte-ID und Kennungen:** Die Geräte-ID ist ein künstlicher Schlüssel
  (C#/Datenbank: Surrogate Key), die Kennungen (`identifiers`,
  `connections`) sind fachliche Schlüssel der Integration (Natural Key).
  HA nutzt die Kennungen nur, um ein Gerät wiederzuerkennen und so die
  Geräte-ID stabil zu halten. **Wir arbeiten nur mit der Geräte-ID**; die
  Kennungen bildet das `ItemDevice` nicht ab.
- Ein HA-Eintrag (`DeviceEntry`) ist **unveränderlich**: Ändert HA ein Gerät,
  wird der Eintrag nicht angepasst, sondern durch einen neuen ersetzt.

<br>

### 1.5 Item, Service und SaveLoadAdapter (Festgelegt)

Sechs Rollen, jede in eigenen Klassen. Im Konzept und im Gespräch werden nur
diese Begriffe verwendet:

| Rolle | Aufgabe |
|---|---|
| **Item** (`ItemDevice`, `ItemCategory` …) | Enthält alle Member, kennt seine Regeln, ändert seine Member über seine Methoden und merkt sich, was sich geändert hat |
| **SaveLoadAdapter** (`SaveLoadAdapterDevice` …) | Einziger Zugang zu den Quellen: baut beim Laden das Item aus HA-Registry und unserer Datei, schreibt beim Speichern die geänderten Member zurück in ihre Quelle. Entscheidet nichts. |
| **Service** (`ServiceDevice` …) | Führt Befehle und HA-Events aus: lässt Items laden, ruft ihre Methoden auf, lässt speichern; jede ändernde Methode läuft im Rahmen (siehe 1.11) |
| **Sync** (`SyncLabel` …) | Gleicht HA an unsere Daten an (Soll gegen Ist); läuft im Rahmen nach jeder Work, nie als Eingang (siehe 1.11) |
| **Api** (`ApiDevice` …) | Eingang für Panel-Befehle: übersetzt einen WebSocket-Befehl in einen Service-Aufruf und schickt Ergebnis oder Fehler zurück (siehe 1.12) |
| **Listener** (`ListenerDevice` …) | Eingang für HA-Events: übersetzt ein Event in einen Service-Aufruf (siehe 1.12) |

**Alles geht über das Item.** Der Service spricht mit dem
SaveLoadAdapter nur über Items: `load()` liefert eines, `save(obj)`
schreibt es zurück. In C# entspricht das Entity Framework: Entity ändern, dann
`SaveChanges()`.

**Weg einer Änderung** (Beispiel: Gerät in Bereich „Küche“ und Kategorie
„Lampen“):

```
Panel ─► ApiDevice ──► ServiceDevice
                          │ 1. SaveLoadAdapterDevice.load(id)    ─► ItemDevice
                          │ 2. device.set_area("kueche")
                          │    device.assign_category("lampen")
                          │ 3. SaveLoadAdapterDevice.save(device)
                          │       Member (Device Manager)  ─► unsere Datei
                          │       Member (Home Assistant)  ─► HA-Registry
                          └ 4. Syncs (z. B. SyncLabel gleicht die Labels in HA an)
                                    ▼
                    Event „device_manager_updated“ ─► Panels laden neu
```

**Änderungsverfolgung** (C#: Change Tracking): Jeder Member eines Items ist
ein `Member`-Objekt mit Startwert und aktuellem Wert (siehe 3.6). Beim Speichern schreibt der SaveLoadAdapter **nur die
geänderten** Member, und zwar jeweils in ihre Quelle. So wird nie ein Wert
überschrieben, den jemand anderes (z. B. du in HA) zwischenzeitlich geändert
hat und der in diesem Durchlauf gar nicht angefasst wurde.

**Regeln**

- Die Aufforderung geht nie zuerst an das Item, sondern an den
  Service. Das Item stößt keinen Service an.
- **Nur SaveLoadAdapter greifen auf Quellen zu** (HA-Registries,
  `SourceFile`).
  Services und Items nie direkt.
- **Member werden nur über Methoden des Items geändert**, nicht durch
  direktes Zuweisen – so gelten seine Regeln immer, auch wenn ein anderer
  Service das Item bearbeitet (z. B. `ServicePerson` ruft
  `device.clear_person()` auf).
- **Services rufen sich nicht gegenseitig auf.** Braucht ein Service fremde
  Items, holt er sie über deren SaveLoadAdapter (z. B. `ServicePerson`
  nutzt `SaveLoadAdapterPerson` und `SaveLoadAdapterDevice`). So entstehen
  keine Ketten, bei denen unklar ist, wer was auslöst und wie oft gespeichert
  wird.
- Der SaveLoadAdapter **entscheidet nichts**, er überträgt nur.
- **Anlegen und Löschen** sind keine Änderung eines Members. Dafür hat der
  SaveLoadAdapter eigene Befehle (z. B. `create_own()`, `remove(obj)`) –
  auch sie arbeiten mit Items.

**Aufgaben im Ablauf**

| Wer | Aufgabe |
|---|---|
| Panel | Nimmt die Aktion entgegen, schickt den Befehl |
| Api | Eingang ins Backend: prüft die Parameter, ruft den Service auf |
| Service | Lässt Items laden, prüft Zusammenhänge, ruft ihre Methoden auf, lässt speichern (Work) |
| Sync | Gleicht danach HA an unsere Daten an |
| Item | Ändert seine Member, prüft dabei seine Regeln, merkt sich die Änderungen |
| SaveLoadAdapter | Baut Items aus den Quellen; schreibt geänderte Member in ihre Quelle zurück |

**Validierung auf drei Ebenen**

| Ebene | Prüft | Beispiel |
|---|---|---|
| Api | Form der Eingabe | Name 1–50 Zeichen, Farbformat |
| Service | Zusammenhänge zwischen Items | Gibt es die Kategorie? Gibt es die Person in HA? |
| Item | Eigene Regeln | Nur eigene Geräte löschen; Kategorie nicht in eigene Unterkategorie verschieben |

**Welche Klassen einen Service bekommen**

- Die **Items**, die man im Panel direkt bearbeitet: `ServiceDevice`,
  `ServiceCategory`, `ServiceArea`, `ServiceLabel`, `ServicePerson`,
  `ServiceSettings`.
- **Kleine Bausteine**, die Teil eines Items sind (z. B.
  `OfferSettings` in der Kategorie), bekommen keinen eigenen Service; sie
  werden über den Service ihres Items geändert.
- **Abläufe über mehrere Items** (z. B. Abgleich der gepflegten Labels)
  sind Syncs; sie laufen im Rahmen jedes Durchlaufs (siehe 1.11).
- **Aufgaben, die zu keinem einzelnen Item gehören**, sind eigene Services:
  `ServicePanel` (Daten fürs Panel, nur lesend).

<br>

### 1.6 Namensschema bei Vererbung (Festgelegt)

Eine abgeleitete Klasse übernimmt den Namen ihrer Basisklasse und ergänzt ihn
um ein weiteres Wort am Ende. Die Vererbungsgeschichte steht so im Namen.

| Basisklasse | Abgeleitete Klassen |
|---|---|
| `Item` | `ItemDevice`, `ItemPerson`, `ItemCategory`, `ItemSettings` |
| `SaveLoadAdapter` | `SaveLoadAdapterDevice`, `SaveLoadAdapterPerson`, `SaveLoadAdapterCategory` |
| `Service` | `ServiceDevice`, `ServicePerson`, `ServiceCategory`, `ServicePanel` |
| `Api` | `ApiDevice`, `ApiCategory`, `ApiPanel` |
| `Listener` | `ListenerDevice`, `ListenerEntity`, `ListenerPerson`, `ListenerArea`, `ListenerLabel`, `ListenerSystem` |
| `Sync` | `SyncEntity`, `SyncPerson`, `SyncArea`, `SyncLabel` |
| `Error` | `ErrorNotFound`, `ErrorRule`, `ErrorRelation`, `ErrorSource` |
| `ConverterJson` | `ConverterJsonStr`, `ConverterJsonDatetime`, `ConverterJsonFrozenset`, `ConverterJsonInfo` |
| Enum (`StrEnum`) | `EnumMemberSource`, `EnumMemberDeviceHa`, `EnumMemberDeviceDm`, `EnumMemberDeviceInfo`, `EnumSourceFileSection` |

**Enums** beginnen mit `Enum`, gefolgt vom Zweck. Der Name des Enums steht
in PascalCase (in Python ist ein Enum eine Klasse), die Werte in
GROSS_MIT_UNTERSTRICH (Konstanten, wie in C#).

Bei den Fehlerklassen ist das eine **bewusste Abweichung von PEP 8**, das
Exception-Namen mit `Error` am **Ende** empfiehlt (`NotFoundError`). Unser
Schema hält alle Fehlerklassen beieinander.

Gilt, wo es sich sinnvoll umsetzen lässt – auch für die Items selbst
(`ItemDevice`, nicht `Device`). Vorteile: Alle Klassen einer Familie
stehen in Dateilisten und in der Autovervollständigung beieinander, und die
drei Klassen eines Items enden gleich (`ItemDevice`,
`ServiceDevice`, `SaveLoadAdapterDevice`). Variablen bleiben kurz:
`device = save_load_adapter.load(id)`. (In
Python ist sonst die umgekehrte Reihenfolge üblich, z. B.
`DeviceSaveLoadAdapter`; PEP 8 erlaubt beides.)

Kürzel für die Quellen (in den Enum-Namen): `Ha` = Home Assistant,
`Dm` = Device Manager.

Vermieden werden Namensendungen, die anderswo schon belegt sind:
`…Manager` (Integration und Hauptklasse `DeviceManager`), `…Registry`
(Klassen von HA), `…Store` (unsere Speicherdatei, Klasse `Store` von HA).

<br>

### 1.7 Lebensdauer (Festgelegt)

| Art | Beispiele | Lebensdauer | C#-Entsprechung |
|---|---|---|---|
| Service | `ServiceDevice` | dauerhaft: einmal beim Start der Integration angelegt, bis sie entladen wird | Singleton |
| SaveLoadAdapter | `SaveLoadAdapterDevice` | dauerhaft | Singleton |
| Sync | `SyncLabel` | dauerhaft | Singleton |
| Api, Listener | `ApiDevice`, `ListenerDevice` | dauerhaft | Singleton |
| Quelle | `SourceFile`, HA-Registries | dauerhaft | Singleton |
| Item | `ItemDevice` | **ein Durchlauf** | Transient |

- **Ein Durchlauf** ist die Bearbeitung eines Befehls aus dem Panel oder eines
  Events aus HA (z. B. „Gerät wurde gelöscht“).
- **Items** werden zu Beginn eines Durchlaufs vom SaveLoadAdapter frisch
  gebaut (mit dem aktuellen Stand aus HA und aus unserer Datei), benutzt,
  gespeichert und danach verworfen. Sie werden nie aufbewahrt.
- **Services und SaveLoadAdapter** bewahren **keine Daten von Items** zwischen
  zwei Durchläufen auf – sie wären sonst veraltet. Sie halten nur Verweise auf
  ihre Helfer. Erlaubt ist Zustand, der den **Ablauf** betrifft (z. B. ein
  Lock, damit nie zwei Änderungen gleichzeitig laufen).
- Die dauerhaften Klassen legt beim Start die Hauptklasse `DeviceManager` an
  (C#: Composition Root) und übergibt ihnen ihre Helfer und Quellen
  (Injection).
- Die Quellen halten ihre Daten selbst im Arbeitsspeicher: `SourceFile` lädt
  unsere Datei einmal beim Start und schreibt sie am Ende eines Durchlaufs
  zurück (siehe 3.9); die HA-Registry macht es mit `core.device_registry`
  genauso. Unsere Datei ändert niemand außer uns, deshalb veraltet das
  Dateiobjekt nie.

<br>

### 1.8 Ordner- und Dateistruktur (Festgelegt)

```
custom_components/device_manager/
│
├── __init__.py, manifest.json, config_flow.py, const.py, …   (von HA vorgegeben)
├── device_manager.py                     class DeviceManager   (Composition Root)
│
├── framework/                            Basisklassen und ihre Helfer
│   ├── __init__.py
│   ├── item/
│   │   ├── __init__.py
│   │   ├── item.py                       class Item
│   │   ├── member.py                     class Member
│   │   └── enum_member_source.py         class EnumMemberSource
│   ├── converter/
│   │   ├── __init__.py
│   │   ├── converter_json.py             class ConverterJson     (abstrakt)
│   │   ├── converter_json_str.py         class ConverterJsonStr
│   │   ├── converter_json_datetime.py    class ConverterJsonDatetime
│   │   └── converter_json_frozenset.py   class ConverterJsonFrozenset
│   ├── save_load_adapter/
│   │   ├── __init__.py
│   │   └── save_load_adapter.py          class SaveLoadAdapter
│   ├── service/
│   │   ├── __init__.py
│   │   └── service.py                    class Service
│   ├── api/
│   │   ├── __init__.py
│   │   ├── api.py                        class Api
│   │   └── api_command.py                Decorator command()
│   ├── listener/
│   │   ├── __init__.py
│   │   ├── listener.py                   class Listener
│   │   └── listener_system.py            class ListenerSystem
│   ├── sync/
│   │   ├── __init__.py
│   │   └── sync.py                       class Sync
│   ├── source/
│   │   ├── __init__.py
│   │   ├── source_file.py                class SourceFile
│   │   └── enum_source_file_section.py   class EnumSourceFileSection
│   └── error/
│       ├── __init__.py
│       ├── error.py                      class Error
│       ├── error_not_found.py            class ErrorNotFound
│       ├── error_rule.py                 class ErrorRule
│       ├── error_relation.py             class ErrorRelation
│       └── error_source.py               class ErrorSource
│
├── items/                                ein Ordner je Item
│   ├── __init__.py
│   ├── device/
│   │   ├── __init__.py
│   │   ├── enum/
│   │   │   ├── __init__.py
│   │   │   ├── enum_member_device_ha.py      class EnumMemberDeviceHa
│   │   │   ├── enum_member_device_dm.py      class EnumMemberDeviceDm
│   │   │   └── enum_member_device_info.py    class EnumMemberDeviceInfo
│   │   ├── item_device.py                class ItemDevice
│   │   ├── service_device.py             class ServiceDevice
│   │   ├── save_load_adapter_device.py   class SaveLoadAdapterDevice
│   │   ├── api_device.py                 class ApiDevice
│   │   └── listener_device.py            class ListenerDevice
│   ├── info/                             Baustein, von mehreren Items genutzt
│   │   ├── __init__.py
│   │   ├── info.py                       class Info              (abstrakt)
│   │   ├── info_own.py                   class InfoOwn
│   │   ├── info_integration.py           class InfoIntegration
│   │   ├── info_overridden.py            class InfoOverridden
│   │   └── converter_json_info.py        class ConverterJsonInfo
│   ├── entity/       (gleicher Aufbau wie device/; dazu sync_entity.py  class SyncEntity)
│   ├── category/     (gleicher Aufbau wie device/, ohne Listener)
│   ├── area/         (gleicher Aufbau, folgt; dazu sync_area.py    class SyncArea)
│   ├── label/        (gleicher Aufbau, folgt; dazu sync_label.py   class SyncLabel)
│   └── person/       (gleicher Aufbau, folgt; dazu sync_person.py  class SyncPerson)
│
├── panel/                                Daten fürs Panel (kein Item)
│   ├── __init__.py
│   ├── service_panel.py                  class ServicePanel
│   └── api_panel.py                      class ApiPanel
```

Die Settings sind ein Item (siehe 2.2) und liegen in `items/settings/`:

```
items/settings/
├── __init__.py
├── enum/
│   ├── __init__.py
│   ├── enum_member_settings_dm.py        class EnumMemberSettingsDm
│   └── enum_subarea_mode.py              class EnumSubareaMode
├── item_settings.py                      class ItemSettings
├── service_settings.py                   class ServiceSettings
├── save_load_adapter_settings.py         class SaveLoadAdapterSettings
└── api_settings.py                       class ApiSettings
```

- **Ordner und Dateien in snake_case** (in Python sind sie Module, PEP 8).
  Der Klassenname bleibt PascalCase: `ItemDevice` steht in `item_device.py`.
- **Eine Klasse pro Datei**, der Dateiname entspricht dem Klassennamen.
- **Ein Item ist eine Datei** `item_<name>.py`. Die Quelle eines Members
  legt die Anmeldung mit `_add_member()` fest (siehe 3.4), nicht die Datei;
  eine Aufteilung nach Quellen ist deshalb nicht nötig. In der Datei stehen
  die Member nach Quellen geordnet (siehe 1.3). Wird eine Item-Klasse später
  zu groß, kann sie immer noch aufgeteilt werden.
- **`framework/`** enthält je Basisklasse einen Ordner. Weitere Klassen, die
  zu einer Basisklasse gehören, kommen mit in deren Ordner.
- **`items/`** enthält je Item einen Ordner. Darin liegen Item, Service,
  SaveLoadAdapter, Api und Listener des Items direkt, die Enums der Member im
  Unterordner `enum/`. Das `__init__.py` des Item-Ordners bündelt die
  Klassen:
  `from .items.device import ItemDevice, ServiceDevice, SaveLoadAdapterDevice`
- **Ein Sync liegt beim Item, dessen Daten er in HA angleicht** (z. B.
  `SyncLabel` in `items/label/`), auch wenn er weitere Items liest.
- **Bausteine, die zu keinem Item gehören**, bekommen einen eigenen Ordner
  neben `items/`, benannt nach der Sache, die sie bedienen, nicht nach ihrer
  Rolle (wie die Item-Ordner). `ServicePanel` und `ApiPanel` liefern dem
  Panel alle Daten in einem Aufruf und liegen deshalb in `panel/`. Kein
  Konflikt mit `frontend/panel/` (JavaScript, kein Python-Modul).
- **`ListenerSystem`** (Start von HA,
  täglicher Zeitgeber) gehört zu keinem Item und liegt in
  `framework/listener/`.
- **Bausteine, die mehrere Items nutzen** (z. B. `info/`), liegen ebenfalls
  in `items/`, parallel zu den Item-Ordnern. Sie sind selbst keine Items
  (kein Service, kein SaveLoadAdapter).
- **Settings sind ein Item** mit fester ID `"main"` (siehe 2.2) und liegen
  wie alle Items in `items/`. Ein Item braucht keinen Listener, wenn kein
  HA-Event es betrifft.
- **`device_manager.py`** liegt direkt neben `__init__.py`: `DeviceManager`
  kennt alle konkreten Klassen und gehört deshalb nicht ins Framework.
- **Offen:** Ordner für die Überschreib-Mechanik und den Umstieg von Device
  Tools folgen bei Device, Entity und dem Migrationsweg.

<br>

### 1.9 Speichern und Lock (Festgelegt)

**Wie die Quellen schreiben:** HA-Registry und `SourceFile` ändern ihre
Daten im Arbeitsspeicher **sofort**. Auf die Platte schreibt HA seine
Registries selbst; unsere Datei schreibt der Rahmen einmal am Ende des
Durchlaufs (`source_file.flush()`, siehe 1.11, 3.9). Ablehnen kann praktisch
nur HA (z. B. Bereich gibt es nicht).

**1. Feste Reihenfolge**

```
1. HA-Registry          kann ablehnen  → Fehler: bei uns wurde noch nichts geändert   (in save())
2. SourceFile           kann nicht ablehnen                                            (in save())
3. Datei schreiben      scheitert höchstens bei Plattenfehlern → ErrorSource            (im Rahmen)
```

Alle HA-Änderungen eines Items gehen in **einem** Aufruf an HA – ganz oder
gar nicht. So laufen die beiden Quellen bei einem Item nicht auseinander.

**2. Erst prüfen, dann schreiben:** Ein Service lädt zuerst alle
betroffenen Items und macht alle Prüfungen (Getter wie `can_enable`), erst
danach speichert er. Bei Mehrfachauswahl scheitert so nicht Gerät 7, nachdem
1 bis 6 schon gespeichert sind. Ein Fehler beim Speichern bleibt ein seltener
Ausnahmefall und wird gemeldet (siehe 1.10).

**3. Ein Lock für alle Services:** Ein Lock sorgt dafür, dass immer nur ein Durchlauf zur selben Zeit läuft; wer ihn holen will, während ein anderer ihn hält, wartet (Python: `asyncio.Lock`, C#: `SemaphoreSlim(1, 1)` mit `WaitAsync()`/`Release()`). HA läuft in einem Thread (asyncio);
an jedem `await` kann ein anderer Durchlauf dazwischenkommen (z. B. ein
HA-Event mitten in einem Panel-Befehl). Deshalb:

- **ein** Lock für **alle** Services (nicht je Service – `ServicePerson`
  ändert auch Geräte); `DeviceManager` legt sie an und übergibt sie
  (Injection)
- jeder Durchlauf läuft komplett unter dem Lock: laden, ändern, speichern,
  Syncs (der Rahmen, siehe 1.11)
- weil Services sich nicht gegenseitig aufrufen (1.5) und Syncs keinen
  Rahmen haben, fordert nie jemand den Lock ein zweites Mal an – keine
  Verklemmung (Deadlock)

**Eigene Änderungen lösen HA-Events aus:** Was wir in die HA-Registry
schreiben, meldet HA als Event; der folgende Durchlauf wartet auf den Lock
und sieht dann unseren Stand. Die „Wache“ reagiert darauf nicht, weil
`InfoOverridden.accept_external()` nur bei einem **vom Sollwert
abweichenden** Wert etwas ändert.

<br>

### 1.10 Fehlerkonzept (Festgelegt)

**1. Fehler sind Exceptions, keine Rückgabewerte.** Eine Methode, die ihre
Aufgabe nicht erfüllen kann, wirft eine Exception (wie in C#). Fragen
beantworten die Getter (z. B. `can_enable`).

**2. Fehlerklassen** (in `framework/error/`, Namensschema nach 1.6)

| Klasse | Wann | Code (Beispiele) | Wer wirft |
|---|---|---|---|
| `Error` (Basis) | jeder fachliche Fehler | – | – |
| `ErrorNotFound` | Item gibt es nicht | `not_found` | Service, SaveLoadAdapter |
| `ErrorRule` | Regel eines Items verletzt | `not_own`, `cannot_enable`, `merged` | Item |
| `ErrorRelation` | Zusammenhang zwischen Items stimmt nicht | `invalid_parent`, `target_merged` | Service |
| `ErrorSource` | eine Quelle lehnt ab (HA sagt nein, Datei nicht schreibbar) | `ha_rejected`, `save_failed` | SaveLoadAdapter |

Jeder Fehler hat einen `code` (für das Panel auswertbar) und einen Text zur
Anzeige:

```
Error  (abstrakt)                                  framework/error/error.py
    Member:    str                                 code
               str                                 message
```

Die abgeleiteten Klassen fügen keine Member hinzu; sie unterscheiden nur die
Art des Fehlers.

**3. Jede Ebene wirft ihre Art von Fehler** (passend zu den
Validierungsebenen in 1.5)

- **Api:** falsche Eingabeform lehnt HA schon über das Schema ab,
  bevor unser Code läuft
- **Service:** `ErrorNotFound`, `ErrorRelation`
- **Item:** `ErrorRule` – das Item schützt sich selbst: Auch wenn der
  Service vorher `can_enable` fragt, wirft `enable()` selbst, wenn es nicht
  erlaubt ist (C#: `InvalidOperationException`). So kann niemand eine Regel
  umgehen.
- **SaveLoadAdapter:** übersetzt Fehler der Quellen (z. B. `ValueError` von
  HA) in `ErrorSource` und hängt den Original-Fehler fürs Log an
  (`raise … from err`). Oberhalb des SaveLoadAdapters kennt niemand HA-Fehler.

**4. Gefangen wird nur an den Eingängen**

| Eingang | fängt | Ergebnis |
|---|---|---|
| Api (`_answer()`) | `Error` | Code und Text ans Panel |
| Listener (`_call()`) | `Error` | Warnung ins Log |
| – | alles andere (Programmfehler) | wird **nicht** gefangen: HA protokolliert den Stacktrace, das Panel zeigt „unbekannter Fehler“ |

Services, Items und SaveLoadAdapter fangen **nicht**; der Fehler läuft nach
oben durch. Der Lock wird dabei automatisch freigegeben (`async with`).

**5. Mehrfachauswahl:** Scheitert trotz „erst prüfen, dann schreiben“ (1.9)
das Speichern, bricht der Durchlauf ab. Bereits Gespeichertes bleibt
gespeichert (HA kennt keine Transaktionen, also kein Zurückrollen); die
Meldung nennt das Gerät, bei dem es scheiterte.

<br>

### 1.11 Rahmen, Work und Sync (Festgelegt)

**Der Rahmen** ist eine feste Abfolge, die die Basisklasse `Service` um jede
ändernde Methode legt. Die abgeleitete Klasse liefert nur die **Work**, den
Schritt in der Mitte:

```
Lock holen
    → Work                                  (die eigentliche Arbeit des Services)
    → alle Syncs der Reihe nach
    → source_file.flush()                   (unsere Datei schreiben, nur wenn geändert)
    → Event „device_manager_updated“
Lock freigeben                              (auch bei einem Fehler, async with)
```

```python
class ServiceDevice(Service):
    async def assign_person(self, device_id, person_id):
        async def work():
            device = self._save_load_adapter_device.load(device_id)
            device.assign_person(person_id)
            self._save_load_adapter_device.save(device)
        await self._run(work)
```

Kein Service kann Lock, Syncs oder Event vergessen oder in falscher
Reihenfolge aufrufen. Programmierkonzept: Entwurfsmuster **Template Method**
(die Basisklasse legt das Gerüst fest, die abgeleitete füllt einen Schritt);
weil die Work als Funktion übergeben wird, genauer **Execute-Around**.
Verwandt: Middleware/Pipeline in ASP.NET Core, Unit of Work.

**Work und Sync**

| | Work | Sync |
|---|---|---|
| Auslöser | Befehl vom Panel oder HA-Event | der Rahmen, nach jeder Work |
| Eingabe | Parameter (`device_id`, `person_id`) | keine |
| ändert | das Soll (unsere Daten), bringt neue Information herein | das Ist (HA), passend zum Soll |
| Fehler | `ErrorRule` usw. ans Panel | nur ins Log |
| idempotent | nicht immer (`create_own()` legt jedes Mal ein Gerät an) | immer |

**Ein Sync** bringt HA in den Zustand, der zu unseren Daten passt
(**Reconciliation**, wie die Controller in Kubernetes):

1. **Soll ermitteln** – aus unseren Daten berechnen, wie HA aussehen müsste
2. **Ist lesen** – wie HA tatsächlich aussieht
3. **Unterschiede schreiben** – nur, was abweicht; passt alles, tut er nichts

Regeln für Syncs:

- Arbeitet über SaveLoadAdapter und Items, wie ein Service.
- **Kein Eingang:** Ihn startet nur der Rahmen, nie das Panel oder ein
  HA-Event direkt.
- **Kein eigener Rahmen:** kein Lock, keine Syncs, kein Event, kein Aufruf
  von Services. Ein Sync mit Rahmen würde den Lock ein zweites Mal anfordern
  und auf sich selbst warten (`asyncio.Lock` ist nicht wiedereintrittsfähig)
  – deshalb ist Sync eine eigene Rolle und kein Service.
- **Idempotent:** Ein zweiter Lauf direkt danach ändert nichts. Unsere
  eigenen Änderungen in HA lösen Events und damit einen weiteren Durchlauf
  aus; der findet nichts mehr zu tun, es entsteht keine Schleife.
- **Vergleicht immer den Gesamtzustand**, weiß nicht, was sich geändert hat.
  Deshalb muss kein Service die Folgen seiner Änderung kennen.

**Reihenfolge:** `DeviceManager` übergibt allen Services dieselbe Liste von
Syncs in fester Reihenfolge: `SyncEntity` → `SyncPerson` → `SyncArea` → `SyncLabel`.

| Sync | gleicht ab | heute in `ha_sync.py` |
|---|---|---|
| `SyncEntity` | Entitäten zusammengefasster Geräte ans Ziel hängen, sonst zurück ans Original (nicht festgehaltene) | `overrides.py`: `desired_entity`, `async_reconcile_all` |
| `SyncPerson` | Daten von Personen, die in HA gelöscht wurden, aufräumen | `_purge_removed_persons` |
| `SyncArea` | Unterbereiche als eigene HA-Bereiche: Zugehörigkeit der Geräte und Namen | `_check_members`, `_sync_area_names` |
| `SyncLabel` | gepflegte Labels für Personen, Kategorien, Unterbereiche anlegen, benennen, an Geräte hängen | `sync_managed_labels` |

**Durchläufe mit wenig oder keiner Work:** HA-Events, die vor allem einen
Abgleich verlangen (Person umbenannt, gepflegtes Label in HA gelöscht), gehen
an eine `handle_…`-Methode des Services ihres Items (z. B.
`ServicePerson.handle_changed()`); deren Work ist klein oder leer, den Rest
erledigen die Syncs. Der Abgleich beim Start läuft über
`ServiceDevice.purge_expired()` (siehe 1.12). Einen eigenen Service nur für
Abgleiche gibt es nicht. Die Verzögerung (heute 1 Sekunde, mehrere Events =
ein Abgleich) liegt im Listener.

**Getter laufen ohne Rahmen:** Wer nur liest, braucht weder Lock noch Syncs
noch Event (das Event würde das Panel zum Neuladen auffordern – eine
Schleife). Deshalb gilt „Getter fragen, Methoden ändern“ (1.3) auch für
Services: **Ändernde Methoden laufen immer über `_run()`, Getter nie.** So
liefert `ServicePanel.data` die Panel-Daten ohne Rahmen. Wer liest, schreibt
nicht: Das Aufräumen, das heute beim Aufbau der Panel-Daten passiert
(`store.async_cleanup`), übernehmen Syncs bzw. `handle_removed`.

**Kosten:** Nach jeder Work läuft der vollständige Abgleich (wie heute). Bei
den Gerätezahlen eines Haushalts unkritisch; ein Überspringen einzelner
Syncs wird erst eingebaut, wenn es nötig ist.

<br>

### 1.12 Eingänge: Api und Listener (Festgelegt)

Ein Eingang übersetzt eine Nachricht von HA in einen Service-Aufruf. Er
entscheidet nichts und ändert nichts selbst.

```
Panel ─► WebSocket ─► ApiDevice.assign_person ─► ServiceDevice.assign_person ─► Rahmen …
HA    ─► Event     ─► ListenerDevice           ─► ServiceDevice.handle_removed ─► Rahmen …
```

**Api – Panel-Befehle** (C#: ASP.NET-Controller)

- Je Item eine Klasse (`ApiDevice`, `ApiCategory` …), eine Methode je
  WebSocket-Befehl. Heute stehen rund 40 Befehle in `api.py`.
- Schema-Prüfung und Admin-Recht stehen wie heute am Befehl – die erste
  Validierungsebene (1.5).
- Die Basisklasse liefert `_answer()`, wieder ein Rahmen (Execute-Around):
  Service aufrufen → bei Erfolg `send_result`, bei `Error` `send_error` mit
  Code und Text (1.10). Programmfehler werden nicht gefangen.
- Ist die Integration noch nicht eingerichtet, antwortet der Befehl mit
  `not_ready` (wie heute).

**Listener – HA-Events** (C#: Event-Handler, z. B. in einem
`IHostedService`)

- Je Item eine Klasse, die auf dessen Events hört (`ListenerDevice` auf die
  Geräte-Registry, `ListenerPerson` auf Personen …). `ListenerSystem` für
  alles ohne Item: Start von HA, täglicher Zeitgeber.
- Die Basisklasse liefert `start()`/`stop()` (Events an- und abmelden),
  `_call()` (Service aufrufen, bei `Error` Warnung ins Log) und
  `_call_delayed(key, …)` (mehrere Aufrufe mit demselben Schlüssel innerhalb
  einer Sekunde ergeben einen).
- Verzögert wird nur, wo es vor allem um Abgleich geht. Unsere eigenen
  Änderungen in HA lösen Events aus; die Verzögerung fasst solche Folgen
  zusammen, die Idempotenz der Syncs verhindert Schleifen (1.11).

| Event | Listener | ruft auf |
|---|---|---|
| Gerät in HA gelöscht | `ListenerDevice` | `ServiceDevice.handle_removed(id)` |
| Gerät mit alter ID zurück | `ListenerDevice` | `ServiceDevice.handle_returned(id)` |
| Geräteinformation geändert | `ListenerDevice` | `ServiceDevice.handle_info_changed(…)` |
| Entität in HA gelöscht / mit alter ID zurück | `ListenerEntity` | `ServiceEntity.handle_removed(id)` / `handle_returned(id)` |
| Gerät oder Kategorie der Entität von der Integration geändert | `ListenerEntity` | `ServiceEntity.handle_info_changed(…)` |
| Person umbenannt oder gelöscht | `ListenerPerson` | `ServicePerson.handle_changed(id)` (verzögert) |
| Bereich geändert oder gelöscht | `ListenerArea` | `ServiceArea.handle_changed(id)` |
| gepflegtes Label gelöscht | `ListenerLabel` | `ServiceLabel.handle_removed(id)` (verzögert) |
| HA gestartet, täglich | `ListenerSystem` | `ServiceDevice.purge_expired()` |

**Ablage:** Api und Listener liegen im Ordner ihres Items (1.8).

<br>

### 1.13 Konstruktoren (Festgelegt)

**Ziel:** Python erzwingt weniger als C#: Es ruft den Basiskonstruktor nicht
von selbst auf, Felder können überall entstehen, und `readonly` gibt es
nicht. Diese Regeln legen fest, was der C#-Compiler sonst sicherstellt.

```python
class ServiceDevice(Service):
    def __init__(self, *,
                 lock: asyncio.Lock,
                 syncs: tuple[Sync, ...],
                 source_file: SourceFile,
                 save_load_adapter_device: SaveLoadAdapterDevice,
                 save_load_adapter_category: SaveLoadAdapterCategory,
                 save_load_adapter_person: SaveLoadAdapterPerson) -> None:
        super().__init__(lock=lock,
                         syncs=syncs,
                         source_file=source_file)
        self._save_load_adapter_device: Final[SaveLoadAdapterDevice] = save_load_adapter_device
        self._save_load_adapter_category: Final[SaveLoadAdapterCategory] = save_load_adapter_category
        self._save_load_adapter_person: Final[SaveLoadAdapterPerson] = save_load_adapter_person
```

1. **Alles über den Konstruktor:** Was eine Klasse braucht, bekommt sie im
   Konstruktor. Keine Klasse holt sich selbst etwas aus `hass.data` oder von
   anderswo (C#: Constructor Injection).
2. **Feste Erzeuger:**

   | Objekt | wird erzeugt von |
   |---|---|
   | SourceFile, SaveLoadAdapter, Sync, Service, Api, Listener | nur `DeviceManager` (3.12) |
   | Item, Info | nur der SaveLoadAdapter (Factory) |
   | Member | das Item in seinem Konstruktor, über die geerbte Methode `_add_member()` (erzeugen und eintragen) |
   | Converter | einmal als Konstante im Modul (`CONVERTER_JSON_DATETIME = ConverterJsonDatetime()`), keine Zustände (C#: `static readonly`) |
   | Error | dort, wo der Fehler auftritt (`raise`) |

3. **Basisklasse zuerst:** Die Parameter der Basisklasse stehen vorn, die
   eigenen dahinter. `super().__init__(…)` ist die erste Zeile im
   Konstruktor (C#: `: base(…)`). Python ruft den Basiskonstruktor nicht von
   selbst auf; fehlt die Zeile, fehlen die Felder der Basisklasse ohne
   Meldung.
4. **Nur Schlüsselwort-Parameter:** `*` hinter `self` erzwingt `name=wert`
   beim Aufruf; nichts lässt sich vertauschen. Gilt auch für Items.
5. **Der Konstruktor arbeitet nicht:** nur zuweisen, bei Items die Member
   anlegen (`_add_member()`). Kein Lesen oder Schreiben von Dateien, kein
   `await`, keine Anmeldung an Events, keine Prüfung von Fachregeln. Arbeit
   gehört in eigene Methoden (`await source_file.load()`,
   `listener.start()`).
6. **`Final` für alles, was nicht neu zugewiesen wird:** Jedes Feld, das
   nach dem Konstruktor im Ablauf nicht mehr neu zugewiesen wird, wird mit
   `Final` markiert (C#: `readonly`). Das gilt für Abhängigkeiten
   (SaveLoadAdapter, Lock, SourceFile …), für die `id` eines Items und für
   die `Member`-Objekte der Items selbst: Das Feld `_area_id` zeigt immer auf
   dasselbe `Member`; nur dessen Wert ändert sich, und nur über
   `Member.set()`.
   `Final` ist nur ein Typhinweis: Python ignoriert ihn zur Laufzeit, erst
   `mypy`/`pyright` melden eine neue Zuweisung als Fehler. Wie verbindlich
   diese Prüfung läuft, legt die Teststrategie fest.
7. **Felder nur im Konstruktor:** Jedes Feld eines Objekts wird zwingend im
   Konstruktor angelegt, nie in einer anderen Methode oder von außen. Kein
   `__slots__`; abgesichert durch die Prüfwerkzeuge (Pylint
   `attribute-defined-outside-init`, mypy/pyright).
8. **Jedes Feld mit ausdrücklichem Typ:** Bei der ersten Zuweisung im
   Konstruktor steht immer der Typ, `Final[Typ]` oder `: Typ`, auch wenn er
   sich aus dem Parameter ergäbe (C#: `private readonly
   SaveLoadAdapterDevice _…`). Spätere Zuweisungen stehen ohne Typ:

   ```python
   self._save_load_adapter_device: Final[SaveLoadAdapterDevice] = save_load_adapter_device
   self._last_run: datetime | None = None
   ```
9. **Austausch über die Composition Root, keine Interfaces je Klasse:**
   Konkrete Klassen nennen beim Erzeugen nur `DeviceManager` und die
   SaveLoadAdapter; alle anderen bekommen ihre Objekte hineingereicht. Eine
   Klasse austauschen heißt eine Zeile in `DeviceManager` ändern. Python
   prüft strukturell (Duck Typing): Jedes Objekt mit denselben Methoden
   passt. Ein `Protocol` (C#: Interface) entsteht erst, wenn es wirklich
   eine zweite Umsetzung gibt (z. B. ein SaveLoadAdapter ohne HA für Tests).
   Keine zentrale Factory-Klasse: Die Rolle übernehmen `DeviceManager`
   (dauerhafte Objekte) und die SaveLoadAdapter (Items, Infos).

**Folge für das Klassenschema:** Die Konstruktorparameter sind genau die
Felder der Zeile „Member“, ohne Unterstrich; bei Items die Startwerte der
Member. Das Schema braucht deshalb keine eigene Zeile für den Konstruktor.

---

<br>

## 2. Items

<br>

### 2.1 ItemDevice (Entwurf)

**Ziel:** Ein Gerät, wie der Device Manager es sieht – ein Item mit allen
Daten des Geräts aus zwei Quellen:

- **Home Assistant:** Name, Hersteller, Bereich, Labels … stehen in der
  Geräte-Registry von HA.
- **Device Manager:** Kategorie, Besitzer, Beschreibung, Unterbereich kennt
  nur der Device Manager; sie stehen in unserer Datei.

Heute gibt es diese Klasse nicht: Die Daten eines Geräts liegen verteilt in
vier Wörterbüchern im Store (`assignments`, `person_assignments`,
`device_descriptions`, `sub_area_members`) plus im HA-Eintrag.

**Entstehung:** Ein `ItemDevice` baut nur der `SaveLoadAdapterDevice` und befüllt
dabei alle Member aus beiden Quellen. Das `ItemDevice` kennt keine HA-Dienste
(`hass`, Registries) und nicht die Datei – nur seine Member. Lebensdauer: ein
Durchlauf (siehe 1.7).

Die Klasse steht in einer Datei, `items/device/item_device.py` (siehe 1.8),
und ist im Folgenden nach den Quellen ihrer Member gegliedert (siehe 1.3).

```python
class ItemDevice(Item): ...
```

Jeder Member ist ein typisiertes Attribut `Member[T]` und wird im
Konstruktor unter seiner Quelle (`EnumMemberSource`) angemeldet
(siehe 3.4, 3.6). Die Namen kommen aus diesen Enums (je eine Datei in
`items/device/enum/`, alle `StrEnum`, Wert = Name in Kleinbuchstaben):

```
EnumMemberDeviceHa
    NAME
    NAME_BY_USER
    AREA_ID
    VIA_DEVICE_ID
    CONFIGURATION_URL
    LABEL_IDS
    DISABLED_BY
    INTEGRATION_ID

EnumMemberDeviceDm
    CATEGORY_ID
    MERGED_INTO_ID
    PERSON_ID
    SUB_AREA_ID
    DELETED_AT
    DESCRIPTION

EnumMemberDeviceInfo
    MANUFACTURER
    MODEL
    MODEL_ID
    SW_VERSION
    HW_VERSION
    SERIAL_NUMBER
```

<br>

#### 2.1.1 Allgemein

Alles, was mehrere Quellen verbindet.

**Identität** (aus der Basisklasse `Item`)

| Eigenschaft | Typ | Bedeutung |
|---|---|---|
| `id` | `str` | Geräte-ID von HA (Schlüssel für unsere Daten) |

**Getter**

| Getter | Bedeutung |
|---|---|
| `effective_area` | Unterbereich (DM), falls vorhanden, sonst HA-Bereich (so zeigt es das Panel) |
| `changes(source)` | *(aus `Item`)* Welche Member einer Quelle sich seit dem Laden geändert haben (für `save()`) |

<br>

#### 2.1.2 Home Assistant

**Member** – Quelle: HA-Registry (`EnumMemberSource.HA`)

| Member | Typ | Bedeutung |
|---|---|---|
| `name` | `str` | Name, den die Integration vergeben hat |
| `name_by_user` | `str \| None` | Vom Nutzer vergebener Name |
| `area_id` | `str \| None` | Bereich in HA |
| `via_device_id` | `str \| None` | „Verbunden über“ ein anderes Gerät |
| `configuration_url` | `str \| None` | Link zur Konfiguration |
| `label_ids` | `frozenset[str]` | Labels in HA |
| `disabled_by` | `str \| None` | Wer deaktiviert hat: `user` (Nutzer), `integration`, `config_entry` (Integrationseintrag ist deaktiviert); `None` = aktiv |
| `integration_id` | `str \| None` | **Haupt-Integration** des Geräts (HA: `primary_config_entry`), z. B. `hue`; bei eigenen Geräten `device_manager`. Ein Gerät kann in HA zu mehreren Integrationen gehören. |

Fehlt das Gerät in HA (`exists` ist `False`), sind diese Member leer.

**Entitäten** (Festgelegt): Das `ItemDevice` enthält **keine** Entitäten.
Wie in HA gehört die Zuordnung der Entität: `ItemEntity.device_id` (folgt
beim Item Entity). Wer die Entitäten eines Geräts braucht, holt sie über
`SaveLoadAdapterEntity`:

| Situation | Aufruf | Gelesen werden |
|---|---|---|
| Ganzer Baum im Panel | `load_all()` **einmal** je Durchlauf, dann nach `device_id` gruppieren (C#: `GroupBy`) | alle Entitäten, je einmal |
| Ein oder wenige Geräte (Zusammenfassen, Löschen) | `load_by_device(device_id)` | nur deren Entitäten, über den Index der Entitäten-Registry |

So steht die Zuordnung nur an einer Stelle; eine Entität verschieben ändert
nur die Entität. Die Liste „Gerät mit seinen Entitäten“ für den Baum baut der
Aufbau der Panel-Daten (C#: ViewModel), nicht das Item.

**Eigene und gepflegte Labels** (Festgelegt): `label_ids` enthält alle
Labels des Geräts in HA – deine eigenen und die, die der Device Manager
pflegt (Person, Kategorie, Unterbereich). Ob ein Label gepflegt ist, ist
eine Eigenschaft des **Labels**, nicht des Geräts: Getter
`ItemLabel.is_managed` (folgt beim Item Label). Wer nur die eigenen Labels
braucht (Panel, Schutz in `ServiceDevice`), filtert selbst:

```python
managed = {label.id for label in save_load_adapter_label.load_all() if label.is_managed}
user_labels = device.label_ids - managed
```

**Getter**

| Getter | Bedeutung |
|---|---|
| `display_name` | Angezeigter Name: `name_by_user`, sonst `name` |
| `disabled` | In HA deaktiviert (`disabled_by` ist gesetzt) |
| `exists` | Gibt es das Gerät gerade in HA? |
| `is_own` | Vom Device Manager selbst angelegt: `integration_id` ist `device_manager` |
| `can_delete` | Darf gelöscht werden? Nur eigene Geräte |
| `can_enable` | Darf aktiviert werden? Nicht, wenn der Integrationseintrag deaktiviert ist (`disabled_by` = `config_entry`); dann muss erst die Integration in HA aktiviert werden |

**Methoden**

- `rename(name)` / `reset_name()` – ändert `name_by_user`; bei eigenen
  Geräten den Namen selbst
- `set_area(area_id)` – ändert `area_id`; welcher Bereich es je nach
  Unterbereichs-Modus ist, entscheidet der Service (siehe unten)
- `add_labels(label_ids)` / `remove_labels(label_ids)` – ändert `label_ids`
- `enable()` / `disable()` – ändert `disabled_by` (`None` bzw. `user`);
  `enable()` nur, wenn `can_enable`, sonst `ErrorRule` (siehe 1.10)

<br>

#### 2.1.3 Device Manager

**Member** – Quelle: unsere Datei (`EnumMemberSource.DM`)

| Member | Typ | Bedeutung |
|---|---|---|
| `category_id` | `str \| None` | Kategorie; `None` = „Nicht zugeordnet“ |
| `merged_into_id` | `str \| None` | Gerät, in das dieses zusammengefasst ist (dann im Baum ausgeblendet); `None` = nicht zusammengefasst |
| `person_id` | `str \| None` | Besitzer des Geräts (genau eine Person oder keine) |
| `sub_area_id` | `str \| None` | Unterbereich, nur wenn er in HA kein eigener Bereich ist |
| `deleted_at` | `datetime \| None` | Zeitpunkt, zu dem wir bemerkt haben, dass das Gerät in HA fehlt; `None` = vorhanden |
| `description` | `str \| None` | Freie Beschreibung |

**Getter**

| Getter | Bedeutung |
|---|---|
| `is_merged` | Ist in ein anderes Gerät zusammengefasst (`merged_into_id` ist gesetzt) |
| `is_expired(now)` | Aufbewahrungsfrist abgelaufen? 30 Tage seit `deleted_at`, Konstante `DELETED_KEEP_DAYS = 30`. `now` wird übergeben, damit sich die Frist testen lässt. |

**Methoden**

- `assign_category(category_id)` / `clear_category()`
- `assign_person(person_id)` / `clear_person()`
- `assign_sub_area(sub_area_id)` / `clear_sub_area()` – nur Mitgliedschaft bei
  uns
- `set_description(text)`
- `merge_into(target_id)` / `unmerge()` – setzt bzw. löscht `merged_into_id`;
  nicht in sich selbst (sonst `ErrorRule`)
- `mark_deleted(now)` – setzt `deleted_at` (Gerät fehlt in HA, Daten bleiben)
- `restore()` – setzt `deleted_at` zurück (Gerät ist mit derselben ID wieder da)

<br>

#### 2.1.4 Info

**Member** – Quelle: HA-Registry und unsere Datei (`EnumMemberSource.INFO`)

| Member | Typ | Bedeutung |
|---|---|---|
| Infos (Name aus `EnumMemberDeviceInfo`) | `Member[Info]` je Info, Converter `ConverterJsonInfo` | Geräteinformationen `manufacturer`, `model`, `model_id`, `sw_version`, `hw_version`, `serial_number` – je Name ein `Member`, dessen Wert ein `Info`-Objekt ist (siehe 3.5). Welche Info-Klasse, entscheidet der `SaveLoadAdapterDevice` beim Laden (Factory): `InfoOwn` bei eigenen Geräten, `InfoIntegration` bzw. `InfoOverridden` bei fremden. |

**Getter**

| Getter | Bedeutung |
|---|---|
| `info(name)` | Das `Info`-Objekt zu einem Namen aus `EnumMemberDeviceInfo` (Wert, bei `InfoOverridden` auch Original) |
| `can_set_info(name)` | Darf diese Geräteinformation gesetzt werden? Nur Namen aus `EnumMemberDeviceInfo` |

**Methoden**

- `set_info(name, value)` / `reset_info(name)` – setzen im `Member` das
  `Info`-Objekt, das `info.set_value(value)` bzw. `info.reset()` liefert
  (`member.set(member.value.set_value(value))`). Das
  Gerät braucht keine Fallunterscheidung; das Verhalten steckt in den
  Info-Klassen.
- `accept_external_info(name, value)` – die Integration hat einen
  überschriebenen Wert geändert („Wache“): ersetzt das Objekt durch
  `info.accept_external(value)`; der neue Wert wird zum Original, angezeigt
  bleibt der Sollwert.

<br>

#### 2.1.5 Aufgaben im `ServiceDevice`

Koordinieren: laden, Zusammenhänge prüfen, Methoden aufrufen, speichern
(Work); die Syncs danach erledigt der Rahmen (siehe 1.11)

- Für jeden Panel-Befehl: Item(s) laden, Methode(n) aufrufen, speichern –
  bei **Mehrfachauswahl** für alle Geräte in einer Work, die Syncs laufen
  danach einmal
- `set_area(target)` – entscheidet je nach Unterbereichs-Modus: eigener
  HA-Bereich → `device.set_area(...)`; Unterbereich nur bei uns →
  `device.set_area(hauptbereich)` plus `device.assign_sub_area(...)`
- `add_labels(...)` / `remove_labels(...)` – vom Device Manager gepflegte
  Labels sind geschützt; der Service ermittelt sie über
  `SaveLoadAdapterLabel` (Getter `ItemLabel.is_managed`) und filtert sie
  heraus, bevor er `device.add_labels()` bzw. `device.remove_labels()`
  aufruft
- `merge(target_id, source_ids)` / `unmerge(source_id)` – Zusammenfassen
  betrifft mehrere Geräte: je Quelle `source.merge_into(target_id)` bzw.
  `source.unmerge()`. Die Entitäten zieht danach `SyncEntity` im Rahmen um
  (siehe 2.3.5), auch später neu angelegte. Prüft Zusammenhänge, z. B. dass
  das Ziel nicht selbst zusammengefasst ist. Die Quellen eines Ziels
  liefert `save_load_adapter.load_by_merged_into(target_id)`.

**Zusammenfassen** (Festgelegt): Der Verweis steht bei der **Quelle**
(`merged_into_id`), nicht als Liste beim Ziel – dieselbe Regel wie bei den
Entitäten (Verweis auf der Seite der „vielen“). So kann ein Gerät gar nicht
in zwei Ziele zusammengefasst sein.
- `create_own(name, manufacturer, model)` – über `save_load_adapter.create_own()`
- `delete(id)` – nur wenn `device.can_delete`, über `save_load_adapter.remove()`
- `handle_removed(id)` – Gerät wurde in HA gelöscht: `device.mark_deleted()`,
  Daten bleiben erhalten
- `handle_returned(id)` – Gerät ist mit derselben ID zurück:
  `device.restore()`, Kategorie, Besitzer usw. gelten wieder
- `handle_info_changed(device_id, name, value)` – die Integration hat eine
  Geräteinformation in HA geändert (HA-Event): `device.accept_external_info(name, value)`
  und speichern; bei einem überschriebenen Wert bleibt der Sollwert stehen
- `purge_expired()` – Daten aller Geräte mit abgelaufener Frist endgültig
  entfernen (z. B. beim Start und einmal täglich)

<br>

#### 2.1.6 Offene Fragen

1. ~~**Wo liegen die HA-Daten?**~~ **Festgelegt:** Alle Daten sind Member
   des Items. Der `SaveLoadAdapterDevice` befüllt beim Laden auch die
   HA-Member. Da ein `ItemDevice` nur einen Durchlauf lebt, ist der Stand **pro
   Durchlauf** aktuell. Ob die Werte dabei kopiert oder aus dem HA-Eintrag
   durchgereicht werden, entscheidet die Umsetzung.
2. ~~**Schreibt das Gerät selbst?**~~ **Festgelegt:** Der Service schreibt
   über die Methoden des `ItemDevice` – auch in HA-Member. Der
   `SaveLoadAdapterDevice` schreibt beim Speichern die geänderten Member in
   ihre Quelle (unsere Datei bzw. HA-Registry). Das `ItemDevice` selbst greift
   nie auf eine Quelle zu (siehe 1.5).
3. ~~**Nur eine Person je Gerät?**~~ **Festgelegt:** Die Person ist der
   **Besitzer** des Geräts, deshalb höchstens eine Person je Gerät
   (`person_id`). Ein Gerät steht in der Personen-Ansicht genau einmal,
   Ziehen auf eine Person ersetzt den bisherigen Besitzer. Mehrfache Nutzung
   lässt sich bei Bedarf über normale Labels abbilden.
4. ~~**Wiedererkennung nach Neueinbindung?**~~ **Festgelegt:** Variante B,
   Aufbewahren für 30 Tage. HA merkt sich gelöschte Geräte selbst
   (`deleted_devices`) und vergibt beim Neueinbinden mit denselben Kennungen
   die alte ID wieder. Bisher hat der Device Manager seine Daten aber sofort
   gelöscht. Künftig bleiben sie 30 Tage erhalten (`deleted_at`); kommt die ID
   zurück, gilt alles wieder. Eigene Kennungen (`identifiers`) merken wir
   nicht (Risiko falscher Treffer).
5. ~~**Fehlt etwas?**~~ **Festgelegt:** Aktivieren/Deaktivieren kommt dazu
   (`enable()` / `disable()` und Getter `can_enable` im Gerät, Member
   `disabled_by`). Alles Weitere ist unter „Für später“ gesammelt.

<br>

### 2.2 ItemSettings (Festgelegt)

**Ziel:** Die Einstellungen des Device Managers als normales Item. Sie
enthalten nur fachliche Einstellungen, also solche, die bestimmen, wie der
Device Manager arbeitet. Zustände der Ansicht gehören nicht hierher (siehe
2.2.3).

```
EnumMemberSettingsDm
    SUBAREA_MODE
    SUBAREA_COLOR
    PERSON_LABELS
    CATEGORY_LABELS
    CATEGORY_COLOR
    SHOW_COUNTS

EnumSubareaMode
    PREFIXED
    OWN_NAME
    LABEL
    NONE
```

```
ItemSettings  : Item                               items/settings/item_settings.py
    Member:    Member[EnumSubareaMode]             _subarea_mode
               Member[str | None]                  _subarea_color
               Member[bool]                        _person_labels
               Member[bool]                        _category_labels
               Member[str | None]                  _category_color
               Member[bool]                        _show_counts
    Getter:    EnumSubareaMode                     subarea_mode
               str | None                          subarea_color
               bool                                person_labels
               bool                                category_labels
               str | None                          category_color
               bool                                show_counts
               bool                                subareas_are_areas
    Methoden:  None                                set_subarea_mode(EnumSubareaMode mode)
               None                                set_subarea_color(str | None color)
               None                                set_person_labels(bool on)
               None                                set_category_labels(bool on)
               None                                set_category_color(str | None color)
               None                                set_show_counts(bool on)

SaveLoadAdapterSettings  : SaveLoadAdapter[ItemSettings]   items/settings/save_load_adapter_settings.py
    Member:    SourceFile                          _source_file
    Methoden:  ItemSettings                        load_main()

ServiceSettings  : Service                         items/settings/service_settings.py
    Member:    SaveLoadAdapterSettings             _save_load_adapter_settings
               SaveLoadAdapterArea                 _save_load_adapter_area
               SaveLoadAdapterLabel                _save_load_adapter_label
    Getter:    list[str]                           preview(dict[str, JsonValueType] values)
    Methoden:  async ItemSettings                  update(dict[str, JsonValueType] values)

ApiSettings  : Api                                 items/settings/api_settings.py
    Member:    ServiceSettings                     _service_settings
    Methoden:  async None                          preview(Connection connection, Msg msg)
               async None                          update(Connection connection, Msg msg)
```

<br>

#### 2.2.1 Allgemein

- **Feste ID statt keiner ID:** Es gibt genau einen Eintrag mit der ID
  `"main"` (Abschnitt `settings` in 3.9). Der Vertrag `load(id)` bleibt
  gültig; `load_main()` ist eine zusätzliche Lademethode nach 3.1, damit
  niemand die ID kennen muss.
- **Als Item** bekommen die Settings alles, was das Framework kann: Member,
  Änderungsverfolgung, Converter, `save()`, Rahmen mit Syncs. Eine
  Sonderlösung entfällt.
- **Der Modus wird ein Enum:** `EnumSubareaMode` statt String mit vier
  erlaubten Werten. `subareas_are_areas` ist wahr bei `PREFIXED` und
  `OWN_NAME` (heute `_areas_mode()`).
- **Prüfen der Eingaben** (heute `clean_settings()`) übernehmen Converter
  und Setter.
- **Kein Listener:** Kein HA-Event betrifft die Settings.

<br>

#### 2.2.2 Ablauf beim Ändern

- `ServiceSettings.update(values)` setzt im Rahmen nur die Werte (Work).
- Danach gleicht `SyncArea` die Unterbereiche an den Modus an: Verlangt er
  eigene HA-Bereiche, legt er fehlende an und verschiebt die Geräte dorthin;
  verlangt er keine, löscht er sie und verschiebt die Geräte in den
  Hauptbereich. Heute erledigt das `async_apply_settings()` selbst.
- `SyncLabel` legt Personen-, Kategorie- und Unterbereichs-Labels an oder
  entfernt sie.
- `preview(values)` berechnet die Hinweistexte für den Dialog („3
  Unterbereiche werden in HA als Bereich gelöscht …“). Es ist ein Getter,
  ändert nichts und läuft ohne Rahmen.

<br>

#### 2.2.3 Zustände der Ansicht

**Regel:** Zustände der Ansicht speichert nur das Panel im Browser
(`localStorage`), nicht unsere Datei. Unsere Datei enthält nur Fachdaten.

Heute schon im Browser: gewählte Ansicht, zugeklappte Gruppen je Ansicht,
aufgeklappte Unterebenen der Geräte, geöffnete Tabs, aktiver Tab, zuletzt
angezeigtes Gerät, Breite der linken Spalte, zugeklappte Gruppen der
⇄-Übersicht.

Die bisherige Ausnahme entfällt:
- Der Klappzustand der Kategorien kommt mit in `device_manager.collapsed`,
  wie bei Bereichen, Labels und Personen; „Nicht zugeordnet“ ist dort eine
  weitere ID.
- In unserer Datei entfallen `collapsed` je Kategorie und
  `unassigned_collapsed`.
- Die Befehle `category/collapse` und `category/collapse_all` entfallen.
- Folge: Jeder Browser hat seinen eigenen Klappzustand.

<br>

### 2.3 ItemEntity (Festgelegt)

**Ziel:** Eine Entität, wie der Device Manager sie sieht – aufgebaut nach
3.4.1 wie `ItemDevice`. Heute liegen ihre Daten in `overrides.entities` und
`overrides.originals.entities`.

```
EnumMemberEntityHa
    ENTITY_ID
    NAME
    ORIGINAL_NAME
    ICON
    ORIGINAL_ICON
    LABEL_IDS
    DISABLED_BY
    HIDDEN_BY

EnumMemberEntityDm
    DEVICE_PINNED
    DELETED_AT

EnumMemberEntityInfo
    DEVICE_ID
    ENTITY_CATEGORY
```

```
ItemEntity  : Item                                 items/entity/item_entity.py
    Member:    Member[str]                         _entity_id
               Member[str | None]                  _name
               Member[str | None]                  _original_name
               Member[str | None]                  _icon
               Member[str | None]                  _original_icon
               Member[frozenset[str]]              _label_ids
               Member[str | None]                  _disabled_by
               Member[str | None]                  _hidden_by
               Member[bool]                        _device_pinned
               Member[datetime | None]             _deleted_at
               Member[Info]                        _device_id
               Member[Info]                        _entity_category
    Getter:    str                                 entity_id
               str | None                          name
               str | None                          original_name
               str | None                          icon
               str | None                          original_icon
               frozenset[str]                      label_ids
               str | None                          disabled_by
               str | None                          hidden_by
               str | None                          display_name
               str | None                          display_icon
               bool                                disabled
               bool                                hidden
               bool                                exists
               bool                                device_pinned
               datetime | None                     deleted_at
               bool                                is_expired(datetime now)
               Info                                info(EnumMemberEntityInfo name)
               bool                                can_set_info(EnumMemberEntityInfo name)
    Methoden:  None                                add_labels(frozenset[str] label_ids)
               None                                remove_labels(frozenset[str] label_ids)
               None                                pin_device()
               None                                unpin_device()
               None                                mark_deleted(datetime now)
               None                                restore()
               None                                set_info(EnumMemberEntityInfo name, str | None value)
               None                                reset_info(EnumMemberEntityInfo name)
               None                                accept_external_info(EnumMemberEntityInfo name, str | None value)

SaveLoadAdapterEntity  : SaveLoadAdapter[ItemEntity]   items/entity/save_load_adapter_entity.py
    Member:    EntityRegistry                      _entity_registry
               SourceFile                          _source_file
    Methoden:  list[ItemEntity]                    load_by_device(str device_id)
               None                                purge(ItemEntity entity)

ServiceEntity  : Service                           items/entity/service_entity.py
    Member:    SaveLoadAdapterEntity               _save_load_adapter_entity
               SaveLoadAdapterDevice               _save_load_adapter_device
               SaveLoadAdapterLabel                _save_load_adapter_label
    Methoden:  async None                          move(list[str] entity_ids, str device_id)
               async None                          add_labels(list[str] entity_ids, frozenset[str] label_ids)
               async None                          remove_labels(list[str] entity_ids, frozenset[str] label_ids)
               async None                          handle_removed(str entity_id)
               async None                          handle_returned(str entity_id)
               async None                          handle_info_changed(str entity_id, EnumMemberEntityInfo name, str | None value)
               async None                          purge_expired()

SyncEntity  : Sync                                 items/entity/sync_entity.py
    Member:    SaveLoadAdapterEntity               _save_load_adapter_entity
               SaveLoadAdapterDevice               _save_load_adapter_device

ApiEntity  : Api                                   items/entity/api_entity.py
    Member:    ServiceEntity                       _service_entity
    Methoden:  async None                          move(Connection connection, Msg msg)
               async None                          set_labels(Connection connection, Msg msg)

ListenerEntity  : Listener                         items/entity/listener_entity.py
    Member:    ServiceEntity                       _service_entity
    Methoden:  None                                _on_entity_registry_updated(Event event)
```

<br>

#### 2.3.1 Allgemein

- **`id`** ist die stabile Registry-ID (`entry.id`), nicht die sichtbare
  `entity_id` (z. B. `sensor.wohnzimmer_temp`). `entity_id` ist ein
  HA-Member und kommt bei jedem Laden frisch aus HA; das heutige Nachziehen
  beim Umbenennen entfällt.
- **Keine Entitäten im Gerät:** Die Zuordnung steht nur hier, im Info
  `device_id` (siehe 2.1.2).
- **Gelöscht in HA:** HA vergibt beim erneuten Anlegen dieselbe Registry-ID;
  deshalb gilt die Aufbewahrung wie beim Gerät (30 Tage, `deleted_at`,
  `purge_expired()`).

<br>

#### 2.3.2 Home Assistant

| Member | Typ | Bedeutung |
|---|---|---|
| `entity_id` | `str` | Sichtbare ID, z. B. `sensor.wohnzimmer_temp` |
| `name` / `original_name` | `str \| None` | Vom Nutzer vergebener Name / Name der Integration |
| `icon` / `original_icon` | `str \| None` | Vom Nutzer vergebenes Icon / Icon der Integration |
| `label_ids` | `frozenset[str]` | Labels in HA (eigene und gepflegte, wie beim Gerät) |
| `disabled_by` / `hidden_by` | `str \| None` | Wer deaktiviert bzw. ausgeblendet hat; `None` = aktiv bzw. sichtbar |

`display_name` = `name`, sonst `original_name`; `display_icon` ebenso.
Umbenennen, Aktivieren und Ausblenden kann das Panel heute nicht; die Member
dienen nur der Anzeige (siehe 9).

<br>

#### 2.3.3 Device Manager

| Member | Typ | Bedeutung |
|---|---|---|
| `device_pinned` | `bool` | Der Nutzer hat das Gerät von Hand festgelegt; `SyncEntity` lässt die Entität dann in Ruhe |
| `deleted_at` | `datetime \| None` | Wie beim Gerät |

<br>

#### 2.3.4 Info

| Member | Bedeutung |
|---|---|
| `device_id` | Gerät der Entität. Original = Gerät, das die Integration vergeben hat; Wert = Gerät, an dem sie hängen soll |
| `entity_category` | `None` / `config` / `diagnostic`. Heute nur über den Import aus Device Tools gesetzt; `can_set_info` ist deshalb falsch (hängt am Migrationsweg, siehe 9) |

Das Original im Info ersetzt die frühere Notiz „Zurück beim Auflösen“:
Wohin eine Entität zurückkehrt, steht in `info(DEVICE_ID)`.

<br>

#### 2.3.5 An welchem Gerät hängt eine Entität?

Zwei Gründe, warum sie nicht am Original hängt:

- **Von Hand verschoben:** `ServiceEntity.move()` setzt
  `set_info(DEVICE_ID, ziel)` und `pin_device()`. Landet sie dort, wo sie
  nach der Regel ohnehin wäre, löst es stattdessen (`unpin_device()`, Gerät
  setzt dann `SyncEntity`).
- **Durch Zusammenfassen:** Das Original-Gerät ist in ein anderes
  zusammengefasst (`merged_into_id`, siehe 2.1). Das gilt auch für
  Entitäten, die die Integration erst später anlegt – deshalb ein Sync, keine
  einmalige Aktion.

**`SyncEntity`** (Soll gegen Ist, im Rahmen jedes Durchlaufs): Für jede
nicht festgehaltene Entität gilt: Ist ihr Original-Gerät zusammengefasst →
`set_info(DEVICE_ID, ziel)`, sonst `reset_info(DEVICE_ID)`. Danach schreibt
der SaveLoadAdapter wie gewohnt nur Änderungen.

**Folge für `ServiceDevice.merge()`:** setzt nur `merged_into_id` an den
Quellen; die Entitäten zieht `SyncEntity` um (2.1.5).

<br>

### 2.4 ItemCategory (Festgelegt)

**Ziel:** Eine Kategorie im Baum der Kategorien – aufgebaut nach 3.4.1. Eine
Kategorie gibt es nur im Device Manager: nur DM-Member, kein HA, kein Info,
keine Aufbewahrung, kein Listener. Die Kategorie-Labels in HA pflegt
`SyncLabel`.

```
EnumMemberCategoryDm
    NAME
    ICON
    PARENT_ID
    POSITION
    COLOR
    HA_LABEL
    OFFER_AREAS
    OFFER_LABELS
    OFFER_PERSONS

EnumOfferView
    AREAS
    LABELS
    PERSONS
```

```
ItemCategory  : Item                               items/category/item_category.py
    Member:    Member[str]                         _name
               Member[str]                         _icon
               Member[str | None]                  _parent_id
               Member[int]                         _position
               Member[str | None]                  _color
               Member[bool | None]                 _ha_label
               Member[bool | None]                 _offer_areas
               Member[bool | None]                 _offer_labels
               Member[bool | None]                 _offer_persons
    Getter:    str                                 name
               str                                 icon
               str | None                          parent_id
               int                                 position
               str | None                          color
               bool | None                         ha_label
               bool | None                         offer(EnumOfferView view)
               bool                                is_top_level
               bool                                effective_ha_label(tuple[ItemCategory, ...] ancestors)
               str | None                          effective_color(tuple[ItemCategory, ...] ancestors, str | None default)
               bool                                effective_offer(EnumOfferView view, tuple[ItemCategory, ...] ancestors)
    Methoden:  None                                rename(str name)
               None                                set_icon(str | None icon)
               None                                move_to(str | None parent_id, int position)
               None                                set_position(int position)
               None                                set_color(str | None color)
               None                                set_ha_label(bool | None on)
               None                                set_offer(EnumOfferView view, bool | None on)
               Member[bool | None]                 _offer_member(EnumOfferView view)

SaveLoadAdapterCategory  : SaveLoadAdapter[ItemCategory]   items/category/save_load_adapter_category.py
    Member:    SourceFile                          _source_file
    Methoden:  list[ItemCategory]                  load_children(str | None parent_id)
               tuple[ItemCategory, ...]            load_ancestors(str category_id)
               ItemCategory                        create(str name, str | None icon, str | None parent_id, int position)
               None                                remove(ItemCategory category)

ServiceCategory  : Service                         items/category/service_category.py
    Member:    SaveLoadAdapterCategory             _save_load_adapter_category
               SaveLoadAdapterDevice               _save_load_adapter_device
    Methoden:  async ItemCategory                  create(str name, str | None icon, str | None parent_id)
               async ItemCategory                  update(str category_id, dict[str, JsonValueType] values)
               async None                          move(str category_id, str | None parent_id, int | None index)
               async None                          delete(str category_id)
               async None                          create_defaults()

ApiCategory  : Api                                 items/category/api_category.py
    Member:    ServiceCategory                     _service_category
    Methoden:  async None                          create(Connection connection, Msg msg)
               async None                          update(Connection connection, Msg msg)
               async None                          move(Connection connection, Msg msg)
               async None                          delete(Connection connection, Msg msg)
```

<br>

#### 2.4.1 Allgemein

- **`id`:** eigene ID (`uuid4().hex`); die Standardkategorien haben feste
  IDs (`devices`, `helpers`, `integrations`).
- **Standardwerte in der Datei weggelassen:** `parent_id` `None`
  (Hauptkategorie), `color`, `ha_label` und `offer_…` `None` (geerbt).
- **Standardkategorien** („Geräte“, „Hilfsgeräte“, „Integrationen“) legt
  `ServiceCategory.create_defaults()` an; `DeviceManager.start()` ruft es
  auf, wenn der Abschnitt `categories` leer ist (im Rahmen, kein Konstruktor
  arbeitet, 1.13 Regel 5).
- **Keine Reparatur beim Laden:** Das heutige `_repair_tree()` entfällt.
  Kreise verhindert `ServiceCategory` schon beim Verschieben; eine Kategorie
  mit unbekanntem Elternteil zeigt das Panel als Hauptkategorie.
- **Geräte zuordnen** bleibt bei `ServiceDevice` / `ApiDevice`
  (`assign_category`), weil es das Gerät ändert.

<br>

#### 2.4.2 Reihenfolge

Unser Dateiformat kennt nur Einträge nach ID, keine Listen. Deshalb hat jede
Kategorie einen Member `position`; Geschwister (gleiche `parent_id`) werden
danach sortiert. Beim Anlegen (ans Ende), Verschieben und Löschen nummeriert
`ServiceCategory` die betroffenen Geschwister neu (0, 1, 2 …). Heute ergibt
sich die Reihenfolge aus der Position in der Liste.

<br>

#### 2.4.3 Geerbte Werte

`ha_label`, `color` und `offer(view)` können `None` sein: „wie die
übergeordnete Kategorie“. Das Item kennt seine Eltern nicht; die Getter
bekommen sie übergeben (wie `is_expired(now)`). Die Regel bleibt im Item,
`load_ancestors()` liefert nur die Daten:

```python
ancestors = save_load_adapter_category.load_ancestors(category.id)
category.effective_ha_label(ancestors)
```

| Getter | eigener Wert, sonst erster gesetzter Elternwert, sonst |
|---|---|
| `effective_ha_label` | `True` (Hauptkategorie wird Label) |
| `effective_color` | `default` (Einstellung `category_color`) |
| `effective_offer(view)` | `False` (nicht anbieten) |

Heute steckt diese Logik teils in `store.py`, teils im Frontend
(`_offerInherited`); künftig an einer Stelle.

<br>

#### 2.4.4 Geräte anbieten für …

Im Dialog „Geräte hinzufügen“ der Ansichten Bereiche, Labels und Personen
erscheinen nur Geräte aus Kategorien, die für diese Ansicht angeboten werden
(`True` / `False` / `None` = geerbt).

Drei einfache Member `offer_areas`, `offer_labels`, `offer_persons` statt
eines Wörterbuchs (heute `"offer": {…}`) oder einer eigenen Klasse: Jeder
Wert hat eigenes `start` / `value`, die Änderungsverfolgung arbeitet je Wert,
in der Datei stehen nur Abweichungen. Ein Wörterbuch wäre veränderlich (3.6)
und nur als Ganzes verfolgbar.

Angesprochen werden die drei über `EnumOfferView` mit gemeinsamem Getter und
Setter (Gruppe nach 3.4.1):

```python
def _offer_member(self, view: EnumOfferView) -> Member[bool | None]:
    match view:
        case EnumOfferView.AREAS:   return self._offer_areas
        case EnumOfferView.LABELS:  return self._offer_labels
        case EnumOfferView.PERSONS: return self._offer_persons

def effective_offer(self, view: EnumOfferView, ancestors: tuple[ItemCategory, ...]) -> bool:
    for category in (self, *ancestors):
        own = category.offer(view)
        if own is not None:
            return own
    return False
```

Eine neue Ansicht später: ein Enum-Wert, ein Member, eine Zeile im `match`.

<br>

#### 2.4.5 Wer prüft was

| Regel | prüft |
|---|---|
| Name nicht leer, höchstens 50 Zeichen | Item (`rename`, sonst `ErrorRule`) |
| Name unter Geschwistern nur einmal; oben ist „Nicht zugeordnet“ reserviert | `ServiceCategory` |
| nicht in sich selbst oder eine eigene Unterkategorie verschieben | `ServiceCategory` (über `load_ancestors`) |
| Löschen: Unterkategorien rücken eine Ebene hoch, doppelte Namen bekommen „(2)“; Geräte fallen nach „Nicht zugeordnet“ (`SaveLoadAdapterDevice.load_by_category`) | `ServiceCategory` |

---

<br>

## 3. Basisklassen und Ableitungen

<br>

### 3.1 SaveLoadAdapter (Entwurf)

**Ziel:** Abstrakte Basisklasse aller SaveLoadAdapter. Legt den Vertrag fest,
den jeder SaveLoadAdapter erfüllt, und dass er seine Quellen von außen bekommt.

- Generisch für eine Art von Item: `SaveLoadAdapter[T: Item]`
  (C#: `SaveLoadAdapter<T> where T : Item`).
- **Injection:** Kein SaveLoadAdapter holt sich seine Quellen selbst (z. B. aus
  `hass.data`). `DeviceManager` erzeugt alle SaveLoadAdapter beim Start und übergibt
  ihnen ihre Quellen. Welche Quellen das sind, legt jede abgeleitete Klasse
  fest (Device: HA-Registry und `SourceFile`; Category: nur `SourceFile`).
  Für Tests werden Test-Quellen übergeben.
- **Ein Abschnitt je SaveLoadAdapter:** Jeder SaveLoadAdapter besitzt in `SourceFile` genau
  einen Abschnitt (`EnumSourceFileSection`) und fasst keinen anderen an
  (siehe 3.9).
- **Lebensdauer:** dauerhaft, hält keine Daten von Items (siehe 1.7).

**Vertrag (Methoden)**

| Methode | Aufgabe |
|---|---|
| `load(id) → T` | Item erzeugen und befüllen – in einem Schritt, es gibt nie ein halb gefülltes |
| `load_many(ids) → list[T]` | mehrere Items |
| `load_all() → list[T]` | alle Items dieser Art |
| `save(obj)` | geänderte Member des Items in ihre Quelle schreiben (Änderungsverfolgung, siehe 1.5) |

**Zusätzliche Lademethoden** (Festgelegt): Abgeleitete SaveLoadAdapter
dürfen über den Vertrag hinaus weitere Lademethoden anbieten. Sie heißen
`load_by_<verweis>(<verweis>_id)` und liefern eine Liste, z. B.
`SaveLoadAdapterEntity.load_by_device(device_id)` oder später
`load_by_category(category_id)`. Es sind eigene Methoden statt einer
`load()` mit verschiedenen IDs, weil alle IDs Strings sind (keine
Überladung nach Typ möglich) und das Ergebnis verschieden ist (ein Item
oder eine Liste).

<br>

### 3.2 SaveLoadAdapterDevice (Entwurf)

**Ziel:** Einziger Zugang zu den Quellen für Geräte. Wird von allen Services
genutzt, die Geräte brauchen (`ServiceDevice`, `ServiceCategory`,
`ServicePerson`, Aufbau der Panel-Daten, Label-Abgleich …).

**Quellen (per Injection):** HA-Geräte-Registry, `SourceFile` (Abschnitt
`DEVICES`).

```
SaveLoadAdapterDevice                              items/device/save_load_adapter_device.py
    Member:    DeviceRegistry                      _device_registry
               SourceFile                          _source_file
```

**Laden**

- `load(id)`, `load_many(ids)`, `load_all()` – HA-Eintrag aus der Registry
  plus unser Eintrag aus `SourceFile` → `ItemDevice` mit allen Membern. Fehlt
  der Eintrag, gelten die Standardwerte (`None`).
- `load_by_merged_into(target_id)` – alle Geräte, die in dieses Ziel
  zusammengefasst sind
- `load_by_category(category_id)` – alle Geräte einer Kategorie (z. B. beim
  Löschen der Kategorie)
- Für die Infos (Quelle `INFO`) ist der SaveLoadAdapter die **Factory** (siehe 3.5): eigenes Gerät →
  `InfoOwn`; fremdes Gerät mit gespeichertem Sollwert → `InfoOverridden`;
  sonst `InfoIntegration`
- Werte aus unserer Datei wandelt beim Laden der `ConverterJson` des Members
  zurück (`from_json`, siehe 3.7)

**Speichern**

- `save(device)` – nur die geänderten Member (`device.changes(source)` je
  Quelle), in der Reihenfolge aus 1.9 (erst HA, dann unsere Datei), danach
  `device._accept_changes()`:
  - `HA` → HA-Registry (HA ersetzt dabei den Eintrag, siehe 1.4)
  - `DM` → `source_file.set_values(DEVICES, id, {name: member.json, …})`,
    nur die geänderten Schlüssel
  - `INFO`: `value` jeder geänderten Info → HA-Registry; bei
    `InfoOverridden` zusätzlich Sollwert und Original → `SourceFile`; wurde
    aus `InfoOverridden` wieder `InfoIntegration`, wird der Eintrag dort
    entfernt
- Auf die Platte schreibt `save()` nicht; das macht der Rahmen am Ende des
  Durchlaufs (siehe 1.11).

**Anlegen und Löschen**

- `create_own(name, manufacturer, model) → ItemDevice` – eigenes Gerät in HA
  anlegen, liefert das `ItemDevice`
- `remove(device)` – eigenes Gerät in HA löschen
- `purge(device)` – unseren Eintrag endgültig entfernen
  (`source_file.remove_entry(DEVICES, id)`)

<br>

### 3.3 Service und ServiceDevice (Entwurf)

**ServiceDevice:** Nimmt alle Befehle entgegen, die ausdrücklich ein Gerät
bearbeiten (Aufgaben siehe 2.1). Nutzt `SaveLoadAdapterDevice` und bei
Bedarf weitere SaveLoadAdapter. Lebensdauer: dauerhaft.

**Basisklasse `Service`** (Festgelegt): gibt jedem Durchlauf denselben
Rahmen, die abgeleiteten Services schreiben nur die Work (siehe 1.11).

```
Service  (abstrakt)                                framework/service/service.py
    Member:    asyncio.Lock                        _lock
               tuple[Sync, ...]                    _syncs
               SourceFile                          _source_file
    Methoden:  async None                          _run(Callable[[], Awaitable[None]] work)
```

- `_lock` – einer für alle Services, per Injection (siehe 1.9)
- `_syncs` – dieselbe Liste für alle Services, in fester Reihenfolge, per
  Injection
- `_source_file` – unser Dateiobjekt, per Injection (siehe 3.9)
- `_run(work)` – der Rahmen: Lock holen → Work → alle Syncs →
  `_source_file.flush()` → Event „device_manager_updated“ → Lock freigeben. Jede ändernde Methode läuft
  darüber, kein Getter.

**HA-Events** gehen an `handle_…`-Methoden des Services ihres Items
(`ServiceDevice.handle_removed()`, `ServicePerson.handle_changed()` …),
aufgerufen von den Listenern (siehe 1.12). Einen eigenen Service nur für
Abgleiche (früher als `ServiceSync` entworfen) gibt es nicht.

**ServicePanel** (Entwurf): liefert alle Daten fürs Panel (heute
`async_build_panel_data()` in `panel_data.py`). Nur ein Getter, deshalb ohne
Rahmen; ändert nichts (C#: ViewModel-Builder).

```
ServicePanel  : Service                            panel/service_panel.py
    Member:    SaveLoadAdapterDevice               _save_load_adapter_device
               SaveLoadAdapterEntity               _save_load_adapter_entity
               SaveLoadAdapterCategory             _save_load_adapter_category
               SaveLoadAdapterArea                 _save_load_adapter_area
               SaveLoadAdapterLabel                _save_load_adapter_label
               SaveLoadAdapterPerson               _save_load_adapter_person
               SaveLoadAdapterSettings             _save_load_adapter_settings
    Getter:    dict[str, JsonValueType]            data
```

<br>

### 3.4 Item (Entwurf)

**Ziel:** Abstrakte Basisklasse aller Items. Enthält, was jedes Item
braucht, damit es nicht in jeder abgeleiteten Klasse neu geschrieben
wird.

**Enums**

```
EnumMemberSource                                   framework/item/enum_member_source.py
    HA
    DM
    INFO
```

**Klassenschema**

```
Item  (abstrakt)                                   framework/item/item.py
    Member:    str                                                    id
               dict[EnumMemberSource, dict[StrEnum, Member[object]]]  _members
    Getter:    dict[StrEnum, object]                                  changes(EnumMemberSource source)
    Methoden:  Member[T]                                              _add_member[T](EnumMemberSource source, StrEnum name, T start, ConverterJson[T] | None converter)
               None                                                   _accept_changes()
```

- **Ein Dictionary nach Quelle:** Die Quelle eines Members ergibt sich
  daraus, unter welchem `EnumMemberSource` er angemeldet ist – nicht aus
  seinem Typ. Der innere Schlüssel ist ein Wert des Enums des Items (z. B.
  `EnumMemberDeviceHa.AREA_ID`); weil es ein `StrEnum` ist, ist er zugleich
  der Name `"area_id"`.

  | Quelle | Speichern durch den SaveLoadAdapter |
  |---|---|
  | `HA` | `value` → HA-Registry (echte Typen, kein Converter) |
  | `DM` | `json` des Members → unsere Datei |
  | `INFO` | `value` ist eine `Info`; was wohin geht, bestimmt der Info-Typ (siehe 3.5) |

  Items ohne HA-Daten oder ohne Infos haben dort keine Einträge. Eine weitere
  Quelle wäre nur ein weiterer Enum-Wert.
- **Typisierte Member im Item:** Das Item hält jeden Member als eigenes,
  typisiertes Feld (z. B. `Member[str | None] _area_id`) und zusätzlich im
  Dictionary `_members` – beides ist **dasselbe Objekt**. Beides erledigt
  in einer Zeile die geerbte Methode `_add_member()`: Sie erzeugt den Member,
  trägt ihn unter Quelle und Enum ein und gibt ihn zurück:

  ```python
  self._area_id: Final[Member[str | None]] = self._add_member(source=EnumMemberSource.HA,
                                                              name=EnumMemberDeviceHa.AREA_ID,
                                                              start=area_id)
  ```

  „add“ wie in `parser.add_argument()`: anlegen und aufnehmen (C#:
  `protected Member<T> AddMember<T>(…)`, ähnlich `DataTable.Columns.Add`).
  `T` ergibt sich aus `start`, der Typ bleibt erhalten. `Member` selbst
  kennt kein Item (kein Rückverweis). Aufruf erst nach
  `super().__init__(id=id)`, weil es `_members` vorher nicht gibt (1.13,
  Regel 3).

  **Wofür was:** Das Feld nutzt das Item selbst (`self._area_id.set(…)`,
  Getter) mit vollem Typ. Das Dictionary nutzen `changes()`,
  `_accept_changes()` und der SaveLoadAdapter, die über alle Member einer
  Quelle gehen. Zugriff im Dictionary immer über den Enum, nie über einen
  String; zum String wird der Schlüssel erst beim Schreiben in die Quelle
  (`StrEnum`).

  Der Konstruktor wird vom SaveLoadAdapter aufgerufen; das Befüllen zählt
  nicht als Änderung.
- **Von außen nur lesbar:** Je Member ein Getter, z. B.
  `str | None area_id → _area_id.value` (C#: `public string? AreaId =>
  _areaId.Value;`). Geändert wird nur über Methoden des Items.
- **`Member[object]` in der Sammlung:** Eine Sammlung mit gemischten Typen
  kann für jeden Schlüssel keinen eigenen Werttyp festhalten – in C# genauso
  (`Dictionary<string, IMember>`). `Member[object]` entspricht diesem
  `IMember`. Gebraucht wird es nur von `Item` und vom SaveLoadAdapter, die den
  Typ nicht kennen müssen. `object` statt `Any`: Wer einen Wert benutzt, muss
  ihn prüfen oder umwandeln; `Any` würde die Typprüfung abschalten.
- **`changes(source)`:** die geänderten Member **einer** Quelle,
  `{EnumMemberDeviceHa.AREA_ID: "kueche", …}`. Wird ein Wert geändert und
  wieder auf den Startwert gesetzt, gilt er nicht als geändert.
- **`_accept_changes()`:** ruft `accept()` bei allen Membern auf; der
  SaveLoadAdapter nutzt es nach erfolgreichem `save()` (C#/EF:
  `AcceptChanges()`), damit ein zweites Speichern im selben Durchlauf nichts
  erneut schreibt.
- **Vergleich über `id`:** Zwei Items mit derselben `id` gelten als dasselbe
  (C#: `Equals`/`GetHashCode` überschreiben).

Abgeleitete Klassen: `ItemDevice`, `ItemSettings`, `ItemEntity`, später
`ItemCategory`, `ItemPerson` usw.

<br>

#### 3.4.1 Aufbau eines Items (Festgelegt)

Jedes Item folgt derselben Grundlogik wie `ItemDevice`. Jedes neue Item wird
an dieser Liste geprüft:

- **Enums:** je vorhandener Quelle ein Enum `EnumMember<Item>Ha`,
  `EnumMember<Item>Dm`, `EnumMember<Item>Info` (alle `StrEnum`, in
  `items/<item>/enum/`).
- **Member:** je Member ein typisiertes Feld `Final[Member[T]]`, angelegt mit
  `self._add_member(…)`; im Konstruktor und im Schema geordnet nach Quelle:
  HA, DM, Info.
- **Getter:** je HA- und DM-Member ein Getter mit dem Namen des Members.
  Info-Member nur über `info(name)` und `can_set_info(name)`, nie einzeln.
  Ebenso haben Member, die eine Gruppe bilden und über ein eigenes Enum
  angesprochen werden, einen gemeinsamen Getter und Setter mit dem Enum als
  Parameter (z. B. `offer(view)` / `set_offer(view, on)` in
  `ItemCategory`).
  Abgeleitete Getter (`display_name`, `disabled`, `exists` …) danach.
- **Methoden:** gleiche Namen für gleiche Dinge: `add_labels` /
  `remove_labels`, `set_info` / `reset_info` / `accept_external_info`,
  `mark_deleted` / `restore`, `enable` / `disable`.
- **Gelöscht in HA:** Bleibt die HA-ID beim Wiederkommen gleich, gilt die
  Aufbewahrung wie beim Gerät: `deleted_at`, `is_expired(now)`, im
  SaveLoadAdapter `purge()`, im Service `handle_removed` /
  `handle_returned` / `purge_expired()`.
- **Klassen je Item** im Ordner `items/<item>/`: Item, SaveLoadAdapter,
  Service, Api; dazu Listener, wenn HA-Events das Item betreffen, und Sync,
  wenn HA an Daten des Items angeglichen werden muss.
- **Methoden des Services** für Panel-Befehle nehmen Listen von IDs
  (Mehrfachauswahl, eine Work), `handle_…` für HA-Events.

<br>

### 3.5 Info (Entwurf)

**Ziel:** Eine Information eines Items (z. B. Hersteller eines Geräts) mit
angezeigtem Wert. Den Namen trägt sie nicht selbst – sie liegt als Wert
eines `Member[Info]`, der unter `EnumMemberSource.INFO` angemeldet ist; der
Name ist dessen Schlüssel. Je nachdem, wem der Wert gehört, verhält sie
sich anders – das bildet je eine abgeleitete Klasse ab (Polymorphie statt
Fallunterscheidung). Kleiner Baustein: kein Service, kein SaveLoadAdapter.
Liegt in `items/info/`, damit später auch andere Items (z. B. Entität,
Person) Infos bekommen können.

**Unveränderlich** (C#: `record`): Eine Änderung liefert ein **neues**
Objekt, ggf. einer anderen Klasse. Das Item tauscht das Objekt nur aus.

**`Info`** (abstrakte Basisklasse, C#: Interface)

| | Bedeutung |
|---|---|
| `value` | Angezeigter Wert (steht auch in HA) |
| `set_value(value) → Info` | Neues Objekt mit geändertem Wert |
| `reset() → Info` | Neues Objekt ohne eigene Änderung |

**Abgeleitete Klassen**

| Klasse | Wann | hält | `set_value(v)` liefert | `reset()` liefert |
|---|---|---|---|---|
| `InfoOwn` | eigenes Gerät | `value` | `InfoOwn(v)` | *(offen: Wert leeren?)* |
| `InfoIntegration` | fremdes Gerät, nicht überschrieben | `value` (von der Integration) | `InfoOverridden(v, original=value)` | sich selbst |
| `InfoOverridden` | fremdes Gerät, überschrieben | `value` (Sollwert), `original` | `InfoOverridden(v, original)` | `InfoIntegration(original)` |

Nur `InfoOverridden` hat zusätzlich `accept_external(new) → Info`: Die
Integration hat den Wert geändert; liefert `InfoOverridden(value, original=new)`.
Ist `new` gleich dem Sollwert (z. B. unsere eigene Änderung, von HA als Event
gemeldet), liefert es sich selbst – es ändert sich nichts.

**Erzeugen:** Die passende Klasse wählt beim Laden `ConverterJsonInfo`
(siehe 3.7) bzw. der SaveLoadAdapter aus (Factory-Muster, keine Injection).
**Speichern:** Der SaveLoadAdapter
schreibt je nach Klasse – `value` immer nach HA, Sollwert und Original nur
bei `InfoOverridden` zusätzlich in unsere Datei.

<br>

### 3.6 Member (Festgelegt)

**Ziel:** Hält **einen** Member eines Items mit Startwert und aktuellem
Wert – die technische Grundlage der Änderungsverfolgung (siehe 1.5).
**Generisch:** Der Member kennt seinen Typ `T` (Python 3.13: `class
Member[T]`, C#: `Member<T>`). Eine Klasse für alle Quellen; die Quelle ergibt
sich aus der Anmeldung im Item (siehe 3.4).

```
Member[T]                                          framework/item/member.py
    Member:    T                                   start
               T                                   value
               ConverterJson[T] | None             _converter
    Getter:    bool                                changed
               JsonValueType                       json
    Methoden:  None                                set(T value)
               None                                accept()
```

- `start` – Wert beim Laden bzw. nach dem letzten Speichern
- `value` – aktueller, zu speichernder Wert
- `_converter` – wandelt den Wert für unsere Datei um (siehe 3.7); nur
  Member der Quellen `DM` und `INFO` haben einen, `HA`-Member `None` (HA
  nimmt die echten Typen)
- `changed` – `value` weicht von `start` ab; nur dann wird geschrieben
- `json` – `value` als JSON-Wert über den Converter; ohne Converter ein
  Programmfehler
- `set(value)` – setzt `value`, `start` bleibt
- `accept()` – `start = value`, nach erfolgreichem Speichern

**Werte sind unveränderlich:** Der Vergleich `value != start` funktioniert
nur, wenn niemand einen Wert „von innen“ ändert. Deshalb Mengen als
`frozenset`, Listen als `tuple` (C#: `IReadOnlySet`, `ImmutableArray`),
`Info` ist ohnehin unveränderlich. `add_labels()` erzeugt eine **neue** Menge
und übergibt sie mit `set()`.

**`start` ist nicht `original`:** `start` gilt nur für den Durchlauf und wird
nie gespeichert; `original` (bei `InfoOverridden`) ist der Wert der
Integration und wird dauerhaft gespeichert.

<br>

### 3.7 ConverterJson (Festgelegt)

**Ziel:** Wandelt einen Wert vom Typ `T` in einen JSON-Wert für unsere Datei
um und beim Laden zurück – beide Richtungen an einer Stelle
(Strategy-Muster, C#: `JsonConverter<T>` bei System.Text.Json). Jeder
`Member` bekommt beim Anlegen den Converter seines Typs.

```
ConverterJson[T]  (abstrakt)                       framework/converter/converter_json.py
│   Methoden:  JsonValueType                       to_json(T value)
│              T                                   from_json(JsonValueType data)
│
├─ ConverterJsonStr                                framework/converter/converter_json_str.py
├─ ConverterJsonDatetime                           framework/converter/converter_json_datetime.py
├─ ConverterJsonFrozenset                          framework/converter/converter_json_frozenset.py
└─ ConverterJsonInfo                               items/info/converter_json_info.py
```

| Klasse | Typ | JSON |
|---|---|---|
| `ConverterJsonStr` | `str \| None` | String oder `null` |
| `ConverterJsonDatetime` | `datetime \| None` | ISO-String, z. B. `"2026-12-10T14:00:00"`, oder `null` |
| `ConverterJsonFrozenset` | `frozenset[str]` | sortierte Liste |
| `ConverterJsonInfo` | `Info` | z. B. `{"value": "Signify", "original": "Philips"}`; beim Laden wieder die passende Info-Klasse |

- **JSON braucht keine Strings:** JSON kennt `null`, Wahrheitswerte, Zahlen,
  Listen und Objekte. Nur einige Typen werden zu Strings (z. B. `datetime`).
- **`JsonValueType`** bringt HA mit (`homeassistant.util.json`); damit ist
  auch der JSON-Wert typisiert.
- **Nur für unsere Datei:** Die HA-Registry bekommt die echten Typen, dafür
  braucht es keinen Converter.
- **Name:** `ConverterJson` sagt, wohin umgewandelt wird; ein späterer
  Converter für ein anderes Format stünde als `ConverterXyz` daneben.

<br>

### 3.8 Sync (Festgelegt)

**Ziel:** Abstrakte Basisklasse aller Syncs. Ein Sync gleicht HA an unsere
Daten an (Regeln siehe 1.11). Er bekommt seine SaveLoadAdapter per
Injection; welche, legt jede abgeleitete Klasse fest.

```
Sync  (abstrakt)                                   framework/sync/sync.py
    Methoden:  async None                          run()

SyncPerson  : Sync                                 items/person/sync_person.py
    Member:    SaveLoadAdapterPerson               _save_load_adapter_person
               SaveLoadAdapterDevice               _save_load_adapter_device

SyncArea  : Sync                                   items/area/sync_area.py
    Member:    SaveLoadAdapterArea                 _save_load_adapter_area
               SaveLoadAdapterDevice               _save_load_adapter_device
               SaveLoadAdapterSettings             _save_load_adapter_settings

SyncLabel  : Sync                                  items/label/sync_label.py
    Member:    SaveLoadAdapterLabel                _save_load_adapter_label
               SaveLoadAdapterDevice               _save_load_adapter_device
               SaveLoadAdapterPerson               _save_load_adapter_person
               SaveLoadAdapterCategory             _save_load_adapter_category
               SaveLoadAdapterArea                 _save_load_adapter_area
               SaveLoadAdapterSettings             _save_load_adapter_settings
```

**Offen:** Wie `SyncLabel` intern rechnet – wer das gewünschte Label einer
Person, Kategorie oder eines Unterbereichs liefert –, klären wir beim Item
Label, zusammen mit `ItemLabel.is_managed`.

<br>

### 3.9 SourceFile (Festgelegt)

**Ziel:** Unsere Datei (`.storage/device_manager`) im Arbeitsspeicher – das
Gegenstück zu den HA-Registries für unsere eigenen Daten. Gilt nur für unsere
Datei; HA-Registries bekommen die SaveLoadAdapter direkt, HA speichert sie selbst.

**Enums**

```
EnumSourceFileSection                              framework/source/enum_source_file_section.py
    DEVICES
    ENTITIES
    CATEGORIES
    PERSONS
    SUB_AREAS
    MANAGED_LABELS
    SETTINGS
```

**Klassenschema**

```
SourceFile                                         framework/source/source_file.py
    Member:    Store[dict[str, JsonValueType]]                                    _store
               dict[EnumSourceFileSection, dict[str, dict[str, JsonValueType]]]   _data
               bool                                                               _dirty
    Getter:    dict[str, JsonValueType] | None                                    entry(EnumSourceFileSection section, str id)
               dict[str, dict[str, JsonValueType]]                                section(EnumSourceFileSection section)
    Methoden:  None                                                               set_values(EnumSourceFileSection section, str id, dict[str, JsonValueType] values)
               None                                                               remove_entry(EnumSourceFileSection section, str id)
               async None                                                         load()
               async None                                                         flush()
```

- **Warum es das Objekt gibt:** Mehrere SaveLoadAdapter teilen sich eine Datei, und
  HAs `Store` kann eine Datei nur als Ganzes lesen und schreiben. Einer muss
  die ganze Datei halten – das ist `SourceFile`. So bleibt `load()` der
  SaveLoadAdapter synchron (kein Plattenzugriff), und am Ende eines Durchlaufs wird
  einmal geschrieben.
- **Nur JSON, keine Items:** `_data` ist der Dateiinhalt – Abschnitt →
  ID → Eintrag (ein JSON-Objekt). Die Typen kennt das Item; aus JSON werden
  echte Typen im SaveLoadAdapter (`from_json`, siehe 3.7). `SourceFile` kennt keine
  Items und keine Fachlogik (C#: `Dictionary<Section, Dictionary<string,
  Dictionary<string, JsonNode?>>>`).
- **Lebensdauer:** dauerhaft. `DeviceManager` ruft beim Start einmal
  `load()` auf. Unsere Datei ändert niemand außer uns, das Objekt veraltet
  nie.
- **Ein Abschnitt je SaveLoadAdapter:** Jeder SaveLoadAdapter liest und schreibt nur seinen
  Abschnitt.
- **Teilschreiben im Arbeitsspeicher:** `set_values()` ersetzt nur die
  übergebenen Schlüssel eines Eintrags (`dict.update()`), alle anderen
  bleiben. Ein vergessener Member wird so nie still gelöscht.
- **Ganz schreiben auf der Platte:** `flush()` schreibt die ganze Datei
  (HAs `Store` schreibt sicher über eine temporäre Datei). Aufgerufen nur vom
  Rahmen, am Ende des Durchlaufs. Scheitert es, wirft `flush()`
  `ErrorSource("save_failed")`.
- **`_dirty`:** `set_values()` und `remove_entry()` setzen es ohne
  Vergleich – wer sie aufruft, hat eine echte Änderung, denn die
  Änderungsverfolgung steckt im `Member` (`changed`). `flush()` schreibt nur,
  wenn `_dirty` gesetzt ist, und setzt es danach zurück.
- **Nur Abweichungen vom Standard:** Ein Item ohne eigene Werte hat keinen
  Eintrag; fehlt er, lädt der SaveLoadAdapter Standardwerte.

**Dateiformat** (Beispiel)

```json
{
  "devices": {
    "a1b2c3": {
      "category_id": "lampen", "person_id": "marc", "sub_area_id": "bett_links",
      "description": "Flur, über der Tür", "merged_into_id": null, "deleted_at": null,
      "info": { "manufacturer": { "value": "Signify", "original": "Philips" } }
    }
  },
  "entities":       { "7f3e…": { "device_pinned": true, "info": { "device_id": { "value": "a1b2c3", "original": "d4e5f6" } } } },
  "categories":     { "lampen": { "name": "Lampen", "icon": "mdi:lightbulb", "position": 2, "offer_areas": true } },
  "persons":        { "marc": { "color": "blue", "icon": "mdi:account" } },
  "sub_areas":      { "bett_links": { "parent_id": "schlafzimmer", "name": "Bett links", … } },
  "managed_labels": { "person:marc": { "label_id": "marc", "created": true } },
  "settings":       { "main": { "subarea_mode": "prefixed", "person_labels": true, … } }
}
```

| Abschnitt | Besitzer | heute in `store.py` |
|---|---|---|
| `devices` | `SaveLoadAdapterDevice` | `assignments`, `person_assignments`, `sub_area_members`, `device_descriptions`, `overrides.devices`, `overrides.originals.devices` |
| `entities` | `SaveLoadAdapterEntity` | `overrides.entities`, `overrides.originals.entities` |
| `categories` | `SaveLoadAdapterCategory` | `categories` (Liste) |
| `persons` | `SaveLoadAdapterPerson` | `person_colors`, `person_icons` |
| `sub_areas` | `SaveLoadAdapterArea` | `sub_areas` |
| `managed_labels` | `SaveLoadAdapterLabel` | `managed_labels` |
| `settings` | `SaveLoadAdapterSettings` | `settings` |

Das alte Format wird beim Laden einmalig über die Versionierung von HAs
`Store` umgestellt (Teil des Migrationswegs). Die Fachlogik des heutigen
`DeviceManagerStore` (`category_chain`, `_check_parent` …) wandert in Items
und Services.

**Offen:**
- Daten zum Umstieg von Device Tools (`imported`, `replaced`,
  `dt_removed_at`, `active`): eigener Abschnitt oder beim Umstellen entfallen
  (Migrationsweg)?

<br>

### 3.10 Api (Festgelegt)

**Ziel:** Basisklasse der Eingänge für Panel-Befehle (Regeln siehe 1.12).
Jede abgeleitete Klasse bekommt ihren Service per Injection und hat eine
Methode je WebSocket-Befehl.

```
Api  (abstrakt)                                    framework/api/api.py
    Methoden:  async None                          _answer(Connection connection, Msg msg, Callable[[], Awaitable[JsonValueType]] call)

ApiDevice  : Api                                   items/device/api_device.py
    Member:    ServiceDevice                       _service_device
    Methoden:  async None                          assign_person(Connection connection, Msg msg)
               async None                          set_area(Connection connection, Msg msg)
               async None                          merge(Connection connection, Msg msg)

ApiPanel  : Api                                    panel/api_panel.py
    Member:    ServicePanel                        _service_panel
    Methoden:  async None                          data(Connection connection, Msg msg)
```

Die Befehle von `ApiDevice` folgen den Methoden von `ServiceDevice`; die
vollständige Liste entsteht bei der Umsetzung.

**Anmeldung der Befehle:** HA verlangt die Anmeldung einmal beim Laden
(`async_setup`), die Api-Objekte entstehen aber erst beim Einrichten
(`async_setup_entry`). Deshalb trägt jede Api-Methode den Decorator
`command(name, schema)` (`framework/api/api_command.py`, wie heute
`_command()`):

```python
class ApiDevice(Api):
    @command("device/assign_person", {vol.Required("device_ids"): [str], …})
    async def assign_person(self, connection, msg): …
```

`async_setup()` meldet alle so markierten Methoden aller Api-Klassen bei HA
an. Kommt ein Befehl an, holt er das laufende Objekt über
`manager.api(ApiDevice)` und ruft die Methode auf; gibt es noch keinen
`DeviceManager`, antwortet er mit `not_ready`. C#: Route-Attribute an
Controllern, das Objekt liefert zur Laufzeit der DI-Container.

<br>

### 3.11 Listener (Festgelegt)

**Ziel:** Basisklasse der Eingänge für HA-Events (Regeln und Zuordnung der
Events siehe 1.12).

```
Listener  (abstrakt)                               framework/listener/listener.py
    Member:    list[Callable[[], None]]            _unsubscribes
    Methoden:  None                                start()
               None                                stop()
               None                                _call(Callable[[], Awaitable[None]] call)
               None                                _call_delayed(str key, Callable[[], Awaitable[None]] call)

ListenerDevice  : Listener                         items/device/listener_device.py
    Member:    ServiceDevice                       _service_device
    Methoden:  None                                _on_device_registry_updated(Event event)

ListenerPerson  : Listener                         items/person/listener_person.py
ListenerArea    : Listener                         items/area/listener_area.py
ListenerLabel   : Listener                         items/label/listener_label.py
ListenerSystem  : Listener                         framework/listener/listener_system.py
```

- `start()` meldet die Events an (beim Einrichten), `stop()` meldet sie ab
  (beim Entladen); dafür hält `_unsubscribes` die Abmelde-Funktionen von HA.
- Member und Methoden von `ListenerPerson`, `ListenerArea`, `ListenerLabel`
  und `ListenerSystem` folgen bei den jeweiligen Items.

<br>

### 3.12 DeviceManager (Festgelegt)

**Ziel:** Composition Root – erzeugt beim Einrichten alle dauerhaften
Objekte, verbindet sie per Injection und räumt beim Entladen auf.

```
DeviceManager                                      device_manager.py
    Member:    HomeAssistant                       _hass
               SourceFile                          _source_file
               tuple[Api, ...]                     _apis
               tuple[Listener, ...]                _listeners
    Getter:    T                                   api[T: Api](type[T] kind)
    Methoden:  async None                          start()
               async None                          stop()
```

**`__init__.py` wird dünn:** Die drei Pflichtfunktionen von HA bleiben, rufen
aber nur noch `DeviceManager` auf:

```python
async def async_setup(hass, config):
    …Frontend-Dateien bereitstellen, alle @command-Methoden bei HA anmelden (3.10)…

async def async_setup_entry(hass, entry):
    manager = DeviceManager(hass)
    await manager.start()
    entry.runtime_data = manager          # statt hass.data, so empfiehlt es HA
    …Panel anmelden…

async def async_unload_entry(hass, entry):
    await entry.runtime_data.stop()
    …Panel löschen…
```

**`start()` baut in fester Reihenfolge;** jede Stufe bekommt die vorherige
per Injection:

```
1. Quellen           SourceFile (await load()), HA-Registries
2. SaveLoadAdapter   SaveLoadAdapterDevice(device_registry, source_file) …
3. Syncs             SyncEntity, SyncPerson, SyncArea, SyncLabel   (Reihenfolge zählt, 1.11)
4. Services          ServiceDevice(lock, syncs, source_file, save_load_adapter_device, …) …
5. Eingänge          ApiDevice(service_device) …, ListenerDevice(service_device) …
6. Listener starten  listener.start() für alle
7. Erster Start      service_category.create_defaults(), wenn keine Kategorien da sind (2.4.1)
```

- Lock und Liste der Syncs legt `DeviceManager` einmal an; alle Services
  bekommen dieselben (1.9, 1.11).
- Behalten werden nur die Objekte, die später noch gebraucht werden: das
  Dateiobjekt, die Apis (für die Befehle, `api()`) und die Listener (zum
  Abmelden). Alles andere hängt an ihnen.
- Dependency Injection von Hand, ohne Container (C#: Objekte in
  `Program.cs` selbst mit `new` verbinden statt `services.AddSingleton()`).
  Bei unserer Größe übersichtlicher als ein Container.

**`stop()`:** alle Listener abmelden (`stop()`, verzögerte Aufrufe
abbrechen), zur Sicherheit `source_file.flush()`.

**Offen:** Die Überschreib-Mechanik (heute `OverrideEngine`) und der Import
von Device Tools kommen im neuen Konzept noch nicht vor; sie werden bei
Device, Entity und dem Migrationsweg geklärt und dann hier eingebaut.

---

<br>

## 4. Gesamtschema (Übersicht)

Alle bisher festgelegten Klassen auf einen Blick; Erklärungen stehen in den
Abschnitten 1 bis 3.

<br>

### 4.1 Enums

```
EnumMemberSource                                   framework/item/enum_member_source.py
    HA
    DM
    INFO

EnumSourceFileSection                              framework/source/enum_source_file_section.py
    DEVICES
    ENTITIES
    CATEGORIES
    PERSONS
    SUB_AREAS
    MANAGED_LABELS
    SETTINGS

EnumMemberDeviceHa                                 items/device/enum/enum_member_device_ha.py
    NAME
    NAME_BY_USER
    AREA_ID
    VIA_DEVICE_ID
    CONFIGURATION_URL
    LABEL_IDS
    DISABLED_BY
    INTEGRATION_ID

EnumMemberDeviceDm                                 items/device/enum/enum_member_device_dm.py
    CATEGORY_ID
    MERGED_INTO_ID
    PERSON_ID
    SUB_AREA_ID
    DELETED_AT
    DESCRIPTION

EnumMemberDeviceInfo                               items/device/enum/enum_member_device_info.py
    MANUFACTURER
    MODEL
    MODEL_ID
    SW_VERSION
    HW_VERSION
    SERIAL_NUMBER

EnumMemberSettingsDm                               items/settings/enum/enum_member_settings_dm.py
    SUBAREA_MODE
    SUBAREA_COLOR
    PERSON_LABELS
    CATEGORY_LABELS
    CATEGORY_COLOR
    SHOW_COUNTS

EnumSubareaMode                                    items/settings/enum/enum_subarea_mode.py
    PREFIXED
    OWN_NAME
    LABEL
    NONE

EnumMemberEntityHa                                 items/entity/enum/enum_member_entity_ha.py
    ENTITY_ID
    NAME
    ORIGINAL_NAME
    ICON
    ORIGINAL_ICON
    LABEL_IDS
    DISABLED_BY
    HIDDEN_BY

EnumMemberEntityDm                                 items/entity/enum/enum_member_entity_dm.py
    DEVICE_PINNED
    DELETED_AT

EnumMemberEntityInfo                               items/entity/enum/enum_member_entity_info.py
    DEVICE_ID
    ENTITY_CATEGORY

EnumMemberCategoryDm                               items/category/enum/enum_member_category_dm.py
    NAME
    ICON
    PARENT_ID
    POSITION
    COLOR
    HA_LABEL
    OFFER_AREAS
    OFFER_LABELS
    OFFER_PERSONS

EnumOfferView                                      items/category/enum/enum_offer_view.py
    AREAS
    LABELS
    PERSONS
```

<br>

### 4.2 Framework

```
Item  (abstrakt)                                   framework/item/item.py
    Member:    str                                                    id
               dict[EnumMemberSource, dict[StrEnum, Member[object]]]  _members
    Getter:    dict[StrEnum, object]                                  changes(EnumMemberSource source)
    Methoden:  Member[T]                                              _add_member[T](EnumMemberSource source, StrEnum name, T start, ConverterJson[T] | None converter)
               None                                                   _accept_changes()

Member[T]                                          framework/item/member.py
    Member:    T                                   start
               T                                   value
               ConverterJson[T] | None             _converter
    Getter:    bool                                changed
               JsonValueType                       json
    Methoden:  None                                set(T value)
               None                                accept()

ConverterJson[T]  (abstrakt)                       framework/converter/converter_json.py
    Methoden:  JsonValueType                       to_json(T value)
               T                                   from_json(JsonValueType data)

ConverterJsonStr        : ConverterJson[str | None]         framework/converter/converter_json_str.py
ConverterJsonDatetime   : ConverterJson[datetime | None]    framework/converter/converter_json_datetime.py
ConverterJsonFrozenset  : ConverterJson[frozenset[str]]     framework/converter/converter_json_frozenset.py

SaveLoadAdapter[T: Item]  (abstrakt)               framework/save_load_adapter/save_load_adapter.py
    Methoden:  T                                   load(str id)
               list[T]                             load_many(list[str] ids)
               list[T]                             load_all()
               None                                save(T obj)

Service  (abstrakt)                                framework/service/service.py
    Member:    asyncio.Lock                        _lock
               tuple[Sync, ...]                    _syncs
               SourceFile                          _source_file
    Methoden:  async None                          _run(Callable[[], Awaitable[None]] work)

Sync  (abstrakt)                                   framework/sync/sync.py
    Methoden:  async None                          run()

Api  (abstrakt)                                    framework/api/api.py
    Methoden:  async None                          _answer(Connection connection, Msg msg, Callable[[], Awaitable[JsonValueType]] call)

Listener  (abstrakt)                               framework/listener/listener.py
    Member:    list[Callable[[], None]]            _unsubscribes
    Methoden:  None                                start()
               None                                stop()
               None                                _call(Callable[[], Awaitable[None]] call)
               None                                _call_delayed(str key, Callable[[], Awaitable[None]] call)

ListenerSystem  : Listener                         framework/listener/listener_system.py

SourceFile                                         framework/source/source_file.py
    Member:    Store[dict[str, JsonValueType]]                                    _store
               dict[EnumSourceFileSection, dict[str, dict[str, JsonValueType]]]   _data
               bool                                                               _dirty
    Getter:    dict[str, JsonValueType] | None                                    entry(EnumSourceFileSection section, str id)
               dict[str, dict[str, JsonValueType]]                                section(EnumSourceFileSection section)
    Methoden:  None                                                               set_values(EnumSourceFileSection section, str id, dict[str, JsonValueType] values)
               None                                                               remove_entry(EnumSourceFileSection section, str id)
               async None                                                         load()
               async None                                                         flush()

Error  (abstrakt)                                  framework/error/error.py
    Member:    str                                 code
               str                                 message

ErrorNotFound   : Error                            framework/error/error_not_found.py
ErrorRule       : Error                            framework/error/error_rule.py
ErrorRelation   : Error                            framework/error/error_relation.py
ErrorSource     : Error                            framework/error/error_source.py
```

<br>

### 4.3 Info

```
Info  (abstrakt)                                   items/info/info.py
    Member:    str | None                          value
    Methoden:  Info                                set_value(str | None value)
               Info                                reset()

InfoOwn          : Info                            items/info/info_own.py
InfoIntegration  : Info                            items/info/info_integration.py
InfoOverridden   : Info                            items/info/info_overridden.py
    Member:    str | None                          original
    Methoden:  Info                                accept_external(str | None new)

ConverterJsonInfo  : ConverterJson[Info]           items/info/converter_json_info.py
```

<br>

### 4.4 Device

```
ItemDevice  : Item                                 items/device/item_device.py
    Member:    Member[str]                         _name
               Member[str | None]                  _name_by_user
               Member[str | None]                  _area_id
               Member[str | None]                  _via_device_id
               Member[str | None]                  _configuration_url
               Member[frozenset[str]]              _label_ids
               Member[str | None]                  _disabled_by
               Member[str | None]                  _integration_id
               Member[str | None]                  _category_id
               Member[str | None]                  _merged_into_id
               Member[str | None]                  _person_id
               Member[str | None]                  _sub_area_id
               Member[datetime | None]             _deleted_at
               Member[str | None]                  _description
               Member[Info]                        _manufacturer
               Member[Info]                        _model
               Member[Info]                        _model_id
               Member[Info]                        _sw_version
               Member[Info]                        _hw_version
               Member[Info]                        _serial_number
    Getter:    str | None                          effective_area
               str                                 name
               str | None                          name_by_user
               str | None                          area_id
               str | None                          via_device_id
               str | None                          configuration_url
               frozenset[str]                      label_ids
               str | None                          disabled_by
               str | None                          integration_id
               str                                 display_name
               bool                                disabled
               bool                                exists
               bool                                is_own
               bool                                can_delete
               bool                                can_enable
               str | None                          category_id
               str | None                          merged_into_id
               str | None                          person_id
               str | None                          sub_area_id
               datetime | None                     deleted_at
               str | None                          description
               bool                                is_merged
               bool                                is_expired(datetime now)
               Info                                info(EnumMemberDeviceInfo name)
               bool                                can_set_info(EnumMemberDeviceInfo name)
    Methoden:  None                                rename(str name)
               None                                reset_name()
               None                                set_area(str | None area_id)
               None                                add_labels(frozenset[str] label_ids)
               None                                remove_labels(frozenset[str] label_ids)
               None                                enable()
               None                                disable()
               None                                assign_category(str category_id)
               None                                clear_category()
               None                                assign_person(str person_id)
               None                                clear_person()
               None                                assign_sub_area(str sub_area_id)
               None                                clear_sub_area()
               None                                set_description(str | None text)
               None                                merge_into(str target_id)
               None                                unmerge()
               None                                mark_deleted(datetime now)
               None                                restore()
               None                                set_info(EnumMemberDeviceInfo name, str | None value)
               None                                reset_info(EnumMemberDeviceInfo name)
               None                                accept_external_info(EnumMemberDeviceInfo name, str | None value)
SaveLoadAdapterDevice  : SaveLoadAdapter[ItemDevice]   items/device/save_load_adapter_device.py
    Member:    DeviceRegistry                      _device_registry
               SourceFile                          _source_file
    Methoden:  list[ItemDevice]                    load_by_merged_into(str target_id)
               list[ItemDevice]                    load_by_category(str category_id)
               ItemDevice                          create_own(str name, str | None manufacturer, str | None model)
               None                                remove(ItemDevice device)
               None                                purge(ItemDevice device)

ServiceDevice  : Service                           items/device/service_device.py
    Member:    SaveLoadAdapterDevice               _save_load_adapter_device
    Methoden:  async None                          set_area(list[str] device_ids, str target)
               async None                          add_labels(list[str] device_ids, frozenset[str] label_ids)
               async None                          remove_labels(list[str] device_ids, frozenset[str] label_ids)
               async None                          merge(str target_id, list[str] source_ids)
               async None                          unmerge(str source_id)
               async ItemDevice                    create_own(str name, str | None manufacturer, str | None model)
               async None                          delete(str device_id)
               async None                          handle_removed(str device_id)
               async None                          handle_returned(str device_id)
               async None                          handle_info_changed(str device_id, EnumMemberDeviceInfo name, str | None value)
               async None                          purge_expired()

ApiDevice  : Api                                   items/device/api_device.py
    Member:    ServiceDevice                       _service_device
    Methoden:  async None                          assign_person(Connection connection, Msg msg)
               async None                          set_area(Connection connection, Msg msg)
               async None                          merge(Connection connection, Msg msg)

ListenerDevice  : Listener                         items/device/listener_device.py
    Member:    ServiceDevice                       _service_device
    Methoden:  None                                _on_device_registry_updated(Event event)
```

<br>

### 4.5 Entity

```
ItemEntity  : Item                                 items/entity/item_entity.py
    Member:    Member[str]                         _entity_id
               Member[str | None]                  _name
               Member[str | None]                  _original_name
               Member[str | None]                  _icon
               Member[str | None]                  _original_icon
               Member[frozenset[str]]              _label_ids
               Member[str | None]                  _disabled_by
               Member[str | None]                  _hidden_by
               Member[bool]                        _device_pinned
               Member[datetime | None]             _deleted_at
               Member[Info]                        _device_id
               Member[Info]                        _entity_category
    Getter:    str                                 entity_id
               str | None                          name
               str | None                          original_name
               str | None                          icon
               str | None                          original_icon
               frozenset[str]                      label_ids
               str | None                          disabled_by
               str | None                          hidden_by
               str | None                          display_name
               str | None                          display_icon
               bool                                disabled
               bool                                hidden
               bool                                exists
               bool                                device_pinned
               datetime | None                     deleted_at
               bool                                is_expired(datetime now)
               Info                                info(EnumMemberEntityInfo name)
               bool                                can_set_info(EnumMemberEntityInfo name)
    Methoden:  None                                add_labels(frozenset[str] label_ids)
               None                                remove_labels(frozenset[str] label_ids)
               None                                pin_device()
               None                                unpin_device()
               None                                mark_deleted(datetime now)
               None                                restore()
               None                                set_info(EnumMemberEntityInfo name, str | None value)
               None                                reset_info(EnumMemberEntityInfo name)
               None                                accept_external_info(EnumMemberEntityInfo name, str | None value)

SaveLoadAdapterEntity  : SaveLoadAdapter[ItemEntity]   items/entity/save_load_adapter_entity.py
    Member:    EntityRegistry                      _entity_registry
               SourceFile                          _source_file
    Methoden:  list[ItemEntity]                    load_by_device(str device_id)
               None                                purge(ItemEntity entity)

ServiceEntity  : Service                           items/entity/service_entity.py
    Member:    SaveLoadAdapterEntity               _save_load_adapter_entity
               SaveLoadAdapterDevice               _save_load_adapter_device
               SaveLoadAdapterLabel                _save_load_adapter_label
    Methoden:  async None                          move(list[str] entity_ids, str device_id)
               async None                          add_labels(list[str] entity_ids, frozenset[str] label_ids)
               async None                          remove_labels(list[str] entity_ids, frozenset[str] label_ids)
               async None                          handle_removed(str entity_id)
               async None                          handle_returned(str entity_id)
               async None                          handle_info_changed(str entity_id, EnumMemberEntityInfo name, str | None value)
               async None                          purge_expired()

ApiEntity  : Api                                   items/entity/api_entity.py
    Member:    ServiceEntity                       _service_entity
    Methoden:  async None                          move(Connection connection, Msg msg)
               async None                          set_labels(Connection connection, Msg msg)

ListenerEntity  : Listener                         items/entity/listener_entity.py
    Member:    ServiceEntity                       _service_entity
    Methoden:  None                                _on_entity_registry_updated(Event event)
```

<br>

### 4.6 Category

```
ItemCategory  : Item                               items/category/item_category.py
    Member:    Member[str]                         _name
               Member[str]                         _icon
               Member[str | None]                  _parent_id
               Member[int]                         _position
               Member[str | None]                  _color
               Member[bool | None]                 _ha_label
               Member[bool | None]                 _offer_areas
               Member[bool | None]                 _offer_labels
               Member[bool | None]                 _offer_persons
    Getter:    str                                 name
               str                                 icon
               str | None                          parent_id
               int                                 position
               str | None                          color
               bool | None                         ha_label
               bool | None                         offer(EnumOfferView view)
               bool                                is_top_level
               bool                                effective_ha_label(tuple[ItemCategory, ...] ancestors)
               str | None                          effective_color(tuple[ItemCategory, ...] ancestors, str | None default)
               bool                                effective_offer(EnumOfferView view, tuple[ItemCategory, ...] ancestors)
    Methoden:  None                                rename(str name)
               None                                set_icon(str | None icon)
               None                                move_to(str | None parent_id, int position)
               None                                set_position(int position)
               None                                set_color(str | None color)
               None                                set_ha_label(bool | None on)
               None                                set_offer(EnumOfferView view, bool | None on)
               Member[bool | None]                 _offer_member(EnumOfferView view)

SaveLoadAdapterCategory  : SaveLoadAdapter[ItemCategory]   items/category/save_load_adapter_category.py
    Member:    SourceFile                          _source_file
    Methoden:  list[ItemCategory]                  load_children(str | None parent_id)
               tuple[ItemCategory, ...]            load_ancestors(str category_id)
               ItemCategory                        create(str name, str | None icon, str | None parent_id, int position)
               None                                remove(ItemCategory category)

ServiceCategory  : Service                         items/category/service_category.py
    Member:    SaveLoadAdapterCategory             _save_load_adapter_category
               SaveLoadAdapterDevice               _save_load_adapter_device
    Methoden:  async ItemCategory                  create(str name, str | None icon, str | None parent_id)
               async ItemCategory                  update(str category_id, dict[str, JsonValueType] values)
               async None                          move(str category_id, str | None parent_id, int | None index)
               async None                          delete(str category_id)
               async None                          create_defaults()

ApiCategory  : Api                                 items/category/api_category.py
    Member:    ServiceCategory                     _service_category
    Methoden:  async None                          create(Connection connection, Msg msg)
               async None                          update(Connection connection, Msg msg)
               async None                          move(Connection connection, Msg msg)
               async None                          delete(Connection connection, Msg msg)
```

<br>

### 4.7 Syncs und Services ohne Item

```
SyncEntity  : Sync                                 items/entity/sync_entity.py
    Member:    SaveLoadAdapterEntity               _save_load_adapter_entity
               SaveLoadAdapterDevice               _save_load_adapter_device

SyncPerson  : Sync                                 items/person/sync_person.py
    Member:    SaveLoadAdapterPerson               _save_load_adapter_person
               SaveLoadAdapterDevice               _save_load_adapter_device

SyncArea  : Sync                                   items/area/sync_area.py
    Member:    SaveLoadAdapterArea                 _save_load_adapter_area
               SaveLoadAdapterDevice               _save_load_adapter_device
               SaveLoadAdapterSettings             _save_load_adapter_settings

SyncLabel  : Sync                                  items/label/sync_label.py
    Member:    SaveLoadAdapterLabel                _save_load_adapter_label
               SaveLoadAdapterDevice               _save_load_adapter_device
               SaveLoadAdapterPerson               _save_load_adapter_person
               SaveLoadAdapterCategory             _save_load_adapter_category
               SaveLoadAdapterArea                 _save_load_adapter_area
               SaveLoadAdapterSettings             _save_load_adapter_settings

ServicePanel  : Service                            panel/service_panel.py
    Member:    SaveLoadAdapterDevice               _save_load_adapter_device
               SaveLoadAdapterEntity               _save_load_adapter_entity
               SaveLoadAdapterCategory             _save_load_adapter_category
               SaveLoadAdapterArea                 _save_load_adapter_area
               SaveLoadAdapterLabel                _save_load_adapter_label
               SaveLoadAdapterPerson               _save_load_adapter_person
               SaveLoadAdapterSettings             _save_load_adapter_settings
    Getter:    dict[str, JsonValueType]            data

ApiPanel  : Api                                    panel/api_panel.py
    Member:    ServicePanel                        _service_panel
    Methoden:  async None                          data(Connection connection, Msg msg)
```

<br>

### 4.8 Settings

```
ItemSettings  : Item                               items/settings/item_settings.py
    Member:    Member[EnumSubareaMode]             _subarea_mode
               Member[str | None]                  _subarea_color
               Member[bool]                        _person_labels
               Member[bool]                        _category_labels
               Member[str | None]                  _category_color
               Member[bool]                        _show_counts
    Getter:    EnumSubareaMode                     subarea_mode
               str | None                          subarea_color
               bool                                person_labels
               bool                                category_labels
               str | None                          category_color
               bool                                show_counts
               bool                                subareas_are_areas
    Methoden:  None                                set_subarea_mode(EnumSubareaMode mode)
               None                                set_subarea_color(str | None color)
               None                                set_person_labels(bool on)
               None                                set_category_labels(bool on)
               None                                set_category_color(str | None color)
               None                                set_show_counts(bool on)

SaveLoadAdapterSettings  : SaveLoadAdapter[ItemSettings]   items/settings/save_load_adapter_settings.py
    Member:    SourceFile                          _source_file
    Methoden:  ItemSettings                        load_main()

ServiceSettings  : Service                         items/settings/service_settings.py
    Member:    SaveLoadAdapterSettings             _save_load_adapter_settings
               SaveLoadAdapterArea                 _save_load_adapter_area
               SaveLoadAdapterLabel                _save_load_adapter_label
    Getter:    list[str]                           preview(dict[str, JsonValueType] values)
    Methoden:  async ItemSettings                  update(dict[str, JsonValueType] values)

ApiSettings  : Api                                 items/settings/api_settings.py
    Member:    ServiceSettings                     _service_settings
    Methoden:  async None                          preview(Connection connection, Msg msg)
               async None                          update(Connection connection, Msg msg)
```

<br>

### 4.9 Composition Root

```
DeviceManager                                      device_manager.py
    Member:    HomeAssistant                       _hass
               SourceFile                          _source_file
               tuple[Api, ...]                     _apis
               tuple[Listener, ...]                _listeners
    Getter:    T                                   api[T: Api](type[T] kind)
    Methoden:  async None                          start()
               async None                          stop()
```

---

<br>

## 5. Offene Punkte im Framework

Das Grundgerüst (Item, SaveLoadAdapter, Service, Sync, Api, Listener, Rahmen)
steht. Diese Punkte gehören noch zum Framework, nicht zu einzelnen Items:

1. ~~**Eingänge**~~ **Festgelegt:** Api für Panel-Befehle, Listener für
   HA-Events, je Item im Ordner des Items; `ServiceSync` entfällt (siehe
   1.12, 3.10, 3.11).
2. ~~**Composition Root `DeviceManager`**~~ **Festgelegt:** baut beim
   Einrichten alles in fester Reihenfolge, `__init__.py` wird dünn, Befehle
   per Decorator `command()` (siehe 3.10, 3.12).
3. ~~**Store als gemeinsame Quelle**~~ **Festgelegt:** `SourceFile` hält
   unsere Datei, ein Abschnitt je SaveLoadAdapter, geschrieben einmal am Ende des
   Durchlaufs im Rahmen (siehe 3.9).
4. ~~**Settings**~~ **Festgelegt:** normales Item mit fester ID `"main"`,
   Umwandeln der Unterbereiche durch `SyncArea`, Zustände der Ansicht nur im
   Browser (siehe 2.2).
5. ~~**Ordner außerhalb von `items/`**~~ **Festgelegt:** `DeviceManager`
   liegt neben `__init__.py`; Bausteine ohne Item bekommen einen Ordner
   neben `items/`, benannt nach der Sache (`panel/`, siehe 1.8).
6. ~~**Regel für Konstruktoren**~~ **Festgelegt:** neun Regeln, u. a.
   `super().__init__` zuerst, nur Schlüsselwort-Parameter, Felder nur im
   Konstruktor, jedes Feld mit Typ (siehe 1.13).
7. ~~**Migrationsweg**~~ **Zurückgestellt:** Stand siehe 9, „Migration und
   Umstieg von Device Tools“.
8. **Teststrategie:** was getestet wird (Regeln der Items, Info-Wechsel,
   Converter hin und zurück, Anmeldung der Member, Rahmen und Syncs) und
   welche Prüfwerkzeuge verpflichtend laufen (`mypy`/`pyright` für Typen und
   `Final`, Pylint für Felder außerhalb des Konstruktors, `ruff check` für
   die Ausrichtung der Parameter).

Danach folgen die Items im Detail: Entity, Category, Area mit
Unterbereichen, Label, Person.

---

<br>

## 9. Für später

Themen, die bewusst zurückgestellt sind. Sie werden erst entschieden, wenn
das Grundkonzept steht.

<br>

### Migration und Umstieg von Device Tools

**Status:** Zurückgestellt. Der Import aus Device Tools wurde aufgenommen, um
die eigenen Daten einmalig zu überführen. Ob er in der fertigen Integration
bleibt, ist offen.

**Stand heute:**
- **Import-Assistent** im Panel (Bestandsaufnahme von Device Tools, Import,
  Erkennung des Neustarts nach dem Entfernen über `BOOT_KEY`).
- **Überschreib-Mechanik** (`OverrideEngine`, Ersatz für Device Tools):
  setzt Werte von Geräten und Entitäten in HA; Originale in
  `overrides.originals`. Im neuen Konzept teils durch Info abgedeckt (2.1.4,
  3.5), der Rest noch nicht eingeordnet (3.12).
- **Daten zum Umstieg** in unserer Datei: `imported`, `replaced`,
  `dt_removed_at`, `active`. Eigener Abschnitt in `SourceFile` oder
  entfallen (3.9)?
- **Umbau vom heutigen Code:** schrittweise oder auf einmal; dazu die
  einmalige Umstellung des Speicherformats ins neue Dateiformat (3.9), u. a.
  `merge_from` → `merged_into_id`, `attrs`/`originals` → Info.

**Zu entscheiden:**
- Import aus Device Tools dauerhaft behalten, als eigenes Werkzeug
  auslagern oder nach dem eigenen Umstieg entfernen.
- Davon abhängig: Ordner für Import und Überschreib-Mechanik (1.8) und
  deren Einbau in `DeviceManager` (3.12).

<br>

### Device

- **Weitere überschreibbare Eigenschaften:** Die Überschreib-Mechanik kann
  heute auch `via_device_id`, `configuration_url` und `entry_type` steuern
  (aus dem Device-Tools-Import), im Panel aber nicht bearbeiten. Offen: auch
  über `set_info()` änderbar machen oder nur für den Import behalten?
- **Bild zuweisen:** neuer Member (z. B. `image`) mit Methoden zum Setzen und
  Entfernen (laut Anleitung geplant).
- **Inventar-Angaben:** Kaufdatum, Garantie bis, Händler, Preis, Link zur
  Anleitung/zum Datenblatt, Batterietyp und letzter Batteriewechsel. Offen:
  feste Felder (je Angabe ein Member, klar und sortierbar) oder freie
  Zusatzfelder (Name-Wert-Paare, flexibel, aber ohne feste Bedeutung)?
- **Liste „Gelöschte Geräte“** im Panel, um aufbewahrte Daten (30 Tage) von
  Hand zu verwerfen.
- **Speicherformat Zusammenfassen:** Unsere Datei speichert heute
  `merge_from` als Liste beim Ziel. Beim Umstieg auf den neuen Code einmal
  umschreiben in `merged_into_id` je Quelle (über `migration.py`).

### Entity

- ~~**Zurück beim Auflösen**~~ **Festgelegt:** steht als Original im Info
  `device_id` (siehe 2.3.4).
- ~~**`id` der Entität**~~ **Festgelegt:** stabile Registry-ID (siehe
  2.3.1).
- **Umbenennen, Aktivieren, Ausblenden** von Entitäten im Panel: Methoden
  `rename` / `reset_name`, `enable` / `disable`, `hide` / `unhide` (Namen
  nach 3.4.1). Heute nicht vorhanden.
- **`entity_category` setzen** im Panel (`can_set_info` heute falsch);
  hängt an der Entscheidung zum Import aus Device Tools.
