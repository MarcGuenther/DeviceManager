# Class Scheme – Device Manager

Konzept für die objektorientierte Überarbeitung des Device Managers. Die
Klassen werden hier Stück für Stück erarbeitet: je Klasse Ziel, Eigenschaften,
Methoden und Festlegungen. Erst wenn das Konzept steht, wird Code geändert.

**Status der Einträge:**
- **Festgelegt** – gemeinsam beschlossen
- **Entwurf** – vorgeschlagen, noch nicht besprochen
- **Offen** – Frage, die noch geklärt werden muss

**Stand:** Konzept vollständig festgelegt. Umsetzung nach dem Umbau-Weg in 9
(„Migration und Umstieg von Device Tools“): neuer Code neben dem alten, am
Ende auf einmal umschalten.

**Maßgeblich ab der Umsetzung:** der Code und die Abschnitte 1 bis 3.
Abschnitt 4 (Gesamtschema) wiederholt nur die Klassenschemas aus 2 und 3 und
wird beim Umsetzen nicht nachgepflegt; er wird später durch eine Übersicht
ersetzt.

**Lesepfad je Umsetzungsschritt** (immer zuerst 1 Grundsätze; Abschnitte
gezielt über ihre Überschrift lesen, nicht die ganze Datei):

| Schritt | zusätzlich lesen |
|---|---|
| Framework | 3.1–3.14 (Basisklassen, `SourceFile`, Api, Listener, `DeviceManager`, `Notifier`, `ConflictGuard`) |
| Category (erstes Item, mit Tests nach 1.14): erst Item und `SaveLoadAdapterCategory`; `ServiceCategory` und `ApiCategory` nach Device | 3.4, 3.4.1, 2.4 |
| Settings: erst Item und `SaveLoadAdapterSettings`; Service und Api nach SubArea und Label | 2.2 |
| Person: erst Item und `SaveLoadAdapterPerson`; Service, Sync, Api, Listener nach Device | 2.7 |
| Floor | 2.6 |
| Area mit SubArea | 2.5, 3.8 |
| Device | 2.1, 3.2, 3.5, 3.14 |
| Entity | 2.3, 3.5 |
| Label | 2.8, 3.8, 3.13 |
| Syncs, `ServicePanel`, `DeviceManager` | 1.11, 1.12, 3.3, 3.8, 3.11, 3.12 |
| Umstellung der Datei, Umschalten | 3.9.1, 9 |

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
| Eigenschaften, Methoden, Variablen | snake_case | `name_by_user`, `merge_into()` | `NameByUser`, `MergeInto()` |
| Konstanten | GROSS_MIT_UNTERSTRICH | `MAX_NAME_LENGTH` | `MaxNameLength` |
| Intern (nicht für außen) | führender Unterstrich | `_store`, `_reconcile()` | `private` |

Gründe: Home Assistant nutzt durchgehend snake_case, Prüfwerkzeuge (Ruff,
Pylint) erwarten es, und die JSON-Schlüssel der Speicherdatei lassen sich eins
zu eins abbilden.

Klassennamen sind englisch (wie in Home Assistant und Python),
Kommentare und Docstrings dürfen deutsch sein.

> **Stand der Umsetzung:** Die Regeln aus dem Code-Review (2026-12-14) –
> Umbruch erst über 120 Zeichen, keine Kürzel, Regionen, Docstrings – sind
> bisher nur in `items/device/item_device.py` und in `items/category/` bei
> Item, SaveLoadAdapter und Service umgesetzt. Sie werden erst erprobt, bevor der übrige Code nachgezogen wird. Die
> Regeln zu Konstanten und Enums gelten schon überall.

**Parameter umbrechen** (bei Definitionen und Aufrufen):

- Eine Zeile bleibt einzeilig, solange sie höchstens **120 Zeichen** hat
  (Grenze von ruff und pycodestyle in `check.ps1`).
- Nur wenn sie länger wäre, wird umgebrochen, dann vollständig:
  - Der erste Parameter steht direkt hinter `(`; bei Methoden ist das
    `self`, mit `*` dahinter, wenn nur Schlüsselwort-Parameter folgen.
  - Jeder weitere Parameter steht in einer eigenen Zeile, exakt in der
    Spalte des ersten (PEP 8: „aligned with opening delimiter“).
  - Die schließende Klammer steht hinter dem letzten Parameter, ohne Komma
    davor.

```python
class ServiceDevice(Service):
    def __init__(self, *,
                 lock: asyncio.Lock,
                 syncs: tuple[Sync, ...],
                 notify_updated: Callable[[], None],
                 save_load_adapter_device: SaveLoadAdapterDevice,
                 save_load_adapter_category: SaveLoadAdapterCategory,
                 save_load_adapter_person: SaveLoadAdapterPerson) -> None:
        super().__init__(lock=lock, syncs=syncs, notify_updated=notify_updated)
        self._save_load_adapter_device: Final[SaveLoadAdapterDevice] = save_load_adapter_device
        self._save_load_adapter_category: Final[SaveLoadAdapterCategory] = save_load_adapter_category
        self._save_load_adapter_person: Final[SaveLoadAdapterPerson] = save_load_adapter_person
```

Kein automatischer Formatierer: `ruff format` und `black` können diese Form
nicht und würden sie umbauen. Der Stil wird beim Schreiben eingehalten,
`pycodestyle` prüft die Ausrichtung (Regeln E12x/E13x; `ruff` kennt
diese Regeln nicht).

**Keine Kürzel für Klassen:** Kein Alias wie `_KEY: Final = DeviceMemberKey`;
an jeder Stelle steht der echte Klassenname (`DeviceMemberKey.NAME`), damit
man dort sieht, was gemeint ist.

**Regionen** gliedern eine Klasse und lassen sich im Editor (VS Code,
PyCharm) einklappen. Über `# region` steht eine eigene Zeile mit dem Namen,
damit er beim Zuklappen sichtbar bleibt:

```python
class ItemDevice(Item):
    """Ein Gerät aus HA mit den Daten des Device Managers (Class Scheme.md, 2.1)."""

    # getter
    # region
    @property
    def display_name(self) -> str:
        """[HA] ``name_by_user``, sonst ``name``."""
        ...
    # endregion

    # new
    # region
    def __init__(self, *,
                 ...
    # endregion

    # methods
    # region
    def rename(self, name: str) -> None:
        """[HA] Neuer Name nach ``checked_name()``: ..."""
        ...
    # endregion
```

- Direkt nach `# region` und direkt vor `# endregion` keine Leerzeile;
  zwischen zwei Regionen eine Leerzeile.
- Regionen sind flach (nicht verschachtelt), ihre Namen klein.
- Reihenfolge: `member`, `getter`, `new`, `methods`; leere fallen weg.
  - `member`: eigene Felder der Klasse (bei Items stehen die Member im
    Konstruktor, dort entfällt die Region).
  - `getter`: alle `@property` – ohne Parameter und ohne Nebenwirkung.
  - `new`: der Konstruktor.
  - `methods`: alles mit Parametern oder Änderung, auch private Helfer.
- Keine Aufteilung nach Bereich (HA, Device Manager) in eigene Regionen;
  die Zugehörigkeit steht im Docstring (siehe unten).

**Docstrings:**

- Ein Docstring steht immer als erste Anweisung im Rumpf; nur dort erkennt
  Python ihn (`__doc__`, `help()`, Tooltip im Editor).
- Keine Leerzeilen innerhalb eines Docstrings.
- **Modul-Docstring** in jeder Datei, auch wenn er bei einer Klasse pro
  Datei den Klassen-Docstring wiederholt (einheitliches Schema).
- **Klassen-Docstring:** was die Klasse ist, eine Zeile mit Verweis aufs
  Konzept.
- **Docstring des Konstruktors:** was die Parameter bedeuten (z. B. „``id``
  ist die Geräte-ID von HA.“).
- **Docstring einer Methode:** was sie tut und was ihre Parameter bedeuten.
  Haben mehrere Methoden denselben Parameter, erklärt ihn jede selbst,
  statt „gilt für alle“ an einer Stelle.
- **Keine Aufrufbezüge**, auch nicht im Konstruktor: Ein Docstring nennt
  nicht, wer die Klasse baut oder die Methode aufruft und woher der Aufrufer
  die Werte holt (nicht „Baut nur `SaveLoadAdapterDevice`“, nicht
  „(`SaveLoadAdapterCategory.load_ancestors()`)“) – das zeigt die Verwendung.
  Prüft eine Methode etwas bewusst nicht, steht genau das da („ohne Prüfung
  auf Kreise“), nicht wer es stattdessen prüft.
- **Zugehörigkeit:** Getter und Methoden eines Items beginnen mit dem
  Kennzeichen der Quelle, deren Member sie betreffen – `[HA]`, `[DM]` oder
  `[INFO]` (Werte von `EnumMemberSource`, 3.4). Betrifft ein Eintrag mehrere
  Quellen (`effective_area`), steht kein Kennzeichen.

**`if` mit nur einem `return`** steht in einer Zeile, auch mit Rückgabewert,
solange sie höchstens 120 Zeichen hat und kein `elif`/`else` folgt:
`if parent_id is None: return`. Alles andere (`raise`, Zuweisungen, Aufrufe)
bleibt in einer eigenen Zeile. ruff lässt dafür `E701` aus und prüft den
Unterschied nicht.

**`match` statt langer `elif`-Ketten** (C#: `switch`): Ab drei Zweigen, die
denselben Wert vergleichen, steht `match`/`case`; bei zwei Zweigen oder
verschiedenen Bedingungen bleibt `if`. Hinter `case` steht ein fester Wert
oder ein Name mit Punkt (`case CategoryMemberKey.NAME.name:`) – ein einfacher
Name vergleicht nicht, sondern passt immer.

**Konstanten** stehen bei der Klasse, die die zugehörige Regel umsetzt
(`ItemDeletable.DELETED_KEEP_DAYS`). `const.py` enthält nur Werte der ganzen
Integration (`DOMAIN`, URLs, Speicherschlüssel, Event-Namen).

**Feste Wertemengen** sind ein `StrEnum`, keine losen Texte:

- Abbilder von HA-Typen liegen in `framework/ha/enum_<ha_name>.py` und
  heißen `Enum` + HA-Name (`EnumDeviceEntryDisabler` für HAs
  `DeviceEntryDisabler`). Als `StrEnum` nimmt HA sie wie Text an.
- Enums, die der Device Manager selbst festlegt, liegen beim Item
  (`items/settings/item_settings__enum_subarea_mode.py`).
- Werte von außen werden tolerant gelesen („Tolerant Reader“): Ein Wert,
  den das Enum nicht kennt (z. B. nach einem HA-Update), wird zu `UNKNOWN`
  mit Warnung im Log, statt das Laden scheitern zu lassen; `UNKNOWN` wird
  nie zurückgeschrieben.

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

In derselben Reihenfolge stehen die Schlüssel der Member in `<Item>MemberKey`
(siehe 3.4) und die Zeilen im Konstruktor. Unter jeder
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
                          │ 2. device.set(DeviceMemberKey.AREA_ID, "kueche")
                          │    device.set(DeviceMemberKey.CATEGORY_ID, "lampen")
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
- **Member werden nur über das Item geändert**, nicht durch direktes
  Zuweisen: Werte ohne Regeln über `set(key, value)` (nur mit
  `MemberKeySettable`, siehe 3.4), alle anderen über fachliche Methoden des
  Items. So gelten seine Regeln immer, auch wenn ein anderer Service das Item
  bearbeitet (z. B. `ServicePerson` ruft
  `device.set(DeviceMemberKey.PERSON_ID, None)` auf).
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
| `Item` | `ItemDevice`, `ItemEntity`, `ItemCategory`, `ItemSettings`, `ItemArea`, `ItemSubArea`, `ItemFloor`, `ItemPerson`, `ItemLabel` |
| `SaveLoadAdapter` | `SaveLoadAdapterDevice`, `SaveLoadAdapterCategory`, `SaveLoadAdapterArea`, `SaveLoadAdapterSubArea`, `SaveLoadAdapterFloor`, `SaveLoadAdapterPerson`, `SaveLoadAdapterLabel` |
| `Service` | `ServiceDevice`, `ServiceCategory`, `ServiceArea`, `ServiceFloor`, `ServicePerson`, `ServiceLabel`, `ServicePanel` |
| `Api` | `ApiDevice`, `ApiCategory`, `ApiArea`, `ApiFloor`, `ApiPerson`, `ApiLabel`, `ApiPanel` |
| `Listener` | `ListenerDevice`, `ListenerEntity`, `ListenerPerson`, `ListenerArea`, `ListenerFloor`, `ListenerLabel`, `ListenerSystem` |
| `Sync` | `SyncEntity`, `SyncPerson`, `SyncArea`, `SyncLabel` |
| `MemberKey` | `MemberKeySettable` |
| `Store` (HA) | `StoreSourceFile` |
| `Error` | `ErrorNotFound`, `ErrorRule`, `ErrorRelation`, `ErrorSource` |
| `ConverterJson` | `ConverterJsonStr`, `ConverterJsonStrNullable`, `ConverterJsonInt`, `ConverterJsonIntNullable`, `ConverterJsonBoolNullable`, `ConverterJsonDatetimeNullable`, `ConverterJsonFrozenset`, `ConverterJsonInfo` |
| Enum (`StrEnum`) | `EnumMemberSource`, `EnumSourceFileSection`, `EnumSubareaMode` |

**Schlüssel der Member** (keine Ableitung): Die Klasse, die nur die
`MemberKey`-Konstanten eines Items sammelt, heißt `<Item>MemberKey`
(`DeviceMemberKey`, `EntityMemberKey` …). Die umgedrehte Reihenfolge zeigt,
dass sie **nicht** von `MemberKey` erbt (siehe 3.4).

**Regel:** Beginnt ein Name mit einer vorhandenen Klasse, erbt die Klasse
davon. Eine Hilfsklasse ohne Vererbung beginnt nie mit dem Namen einer
vorhandenen Klasse. `DeviceMemberKey` und `LabelWanted` sind erlaubt,
weil `Device` und `Label` keine Klassen sind (die Items heißen
`ItemDevice` und `ItemLabel`). Allgemeine Bausteine ohne Vererbung tragen
einen Namen, der nur ihre Aufgabe beschreibt (`TimestampHistory`, nicht
`ConflictGuardHistory`).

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

Quellen der Member: `HA` = Home Assistant, `DM` = Device Manager, `INFO`
(`EnumMemberSource`).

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
├── device_manager.py                               class DeviceManager   (Composition Root)
│
├── framework/                                      Basisklassen und ihre Helfer
│   ├── __init__.py
│   ├── item/
│   │   ├── __init__.py
│   │   ├── item.py                                 class Item
│   │   ├── item_deletable.py                       class ItemDeletable
│   │   ├── member.py                               class Member
│   │   ├── member_key.py                           class MemberKey
│   │   ├── member_key_settable.py                  class MemberKeySettable
│   │   └── enum_member_source.py                   class EnumMemberSource
│   ├── converter/
│   │   ├── __init__.py
│   │   ├── converter_json.py                       class ConverterJson     (abstrakt)
│   │   ├── converter_json_str.py                   class ConverterJsonStr
│   │   ├── converter_json_str_nullable.py          class ConverterJsonStrNullable
│   │   ├── converter_json_int.py                   class ConverterJsonInt
│   │   ├── converter_json_bool.py                  class ConverterJsonBool
│   │   ├── converter_json_enum.py                  class ConverterJsonEnum
│   │   ├── converter_json_bool_nullable.py         class ConverterJsonBoolNullable
│   │   ├── converter_json_datetime_nullable.py     class ConverterJsonDatetimeNullable
│   │   └── converter_json_frozenset.py             class ConverterJsonFrozenset
│   ├── save_load_adapter/
│   │   ├── __init__.py
│   │   ├── save_load_adapter.py                    class SaveLoadAdapter
│   │   └── save_load_adapter_deletable.py          class SaveLoadAdapterDeletable
│   ├── service/
│   │   ├── __init__.py
│   │   ├── service.py                              class Service
│   │   └── service_deletable.py                    class ServiceDeletable
│   ├── api/
│   │   ├── __init__.py
│   │   ├── api.py                                  class Api
│   │   └── api_command.py                          Decorator command()
│   ├── listener/
│   │   ├── __init__.py
│   │   ├── listener.py                             class Listener
│   │   └── listener_system.py                      class ListenerSystem
│   ├── sync/
│   │   ├── __init__.py
│   │   └── sync.py                                 class Sync
│   ├── source/
│   │   ├── __init__.py
│   │   ├── source_file.py                          class SourceFile
│   │   ├── enum_source_file_section.py             class EnumSourceFileSection
│   │   ├── store_source_file.py                    class StoreSourceFile
│   │   └── migration_version_2.py                  class MigrationVersion2
│   ├── notifier/
│   │   ├── __init__.py
│   │   └── notifier.py                             class Notifier
│   ├── conflict_guard/
│   │   ├── __init__.py
│   │   └── conflict_guard.py                       class ConflictGuard
│   ├── timestamp_history/
│   │   ├── __init__.py
│   │   └── timestamp_history.py                    class TimestampHistory
│   ├── naming/
│   │   ├── __init__.py
│   │   ├── checked_name.py                         def checked_name
│   │   └── unique_name.py                          def unique_name
│   ├── error/
│   │   ├── __init__.py
│   │   ├── error.py                                class Error
│   │   ├── error_not_found.py                      class ErrorNotFound
│   │   ├── error_rule.py                           class ErrorRule
│   │   ├── error_relation.py                       class ErrorRelation
│   │   └── error_source.py                         class ErrorSource
│   └── ha/                                         Protocols für genutzte Teile von HA
│       ├── __init__.py
│       ├── area_entry.py                           class AreaEntry      (Protocol)
│       ├── area_registry.py                        class AreaRegistry   (Protocol)
│       ├── config_entries.py                       class ConfigEntries  (Protocol)
│       ├── config_entry.py                         class ConfigEntry    (Protocol)
│       ├── device_entry.py                         class DeviceEntry    (Protocol)
│       ├── device_registry.py                      class DeviceRegistry (Protocol)
│       ├── event.py                                class Event          (Protocol)
│       ├── enum_device_entry_disabler.py           class EnumDeviceEntryDisabler (StrEnum, Abbild von DeviceEntryDisabler)
│       ├── enum_registry_entry_disabler.py         class EnumRegistryEntryDisabler (StrEnum, Abbild von RegistryEntryDisabler)
│       ├── event_bus.py                            class EventBus       (Protocol)
│       ├── entity_registry_ha.py                   class EntityRegistryHa (übersetzt entity_category, nicht exportiert)
│       ├── event_bus_ha.py                         class EventBusHa     (hass.bus, nicht exportiert)
│       ├── floor_entry.py                          class FloorEntry     (Protocol)
│       ├── floor_registry.py                       class FloorRegistry  (Protocol)
│       ├── state.py                                class State          (Protocol)
│       └── state_machine.py                        class StateMachine   (Protocol)
│
├── items/                                          ein Ordner je Item
│   ├── __init__.py
│   ├── device/
│   │   ├── __init__.py
│   │   ├── item_device.py                          class ItemDevice
│   │   ├── item_device__api.py                     class ApiDevice
│   │   ├── item_device__listener.py                class ListenerDevice
│   │   ├── item_device__member_key.py              class DeviceMemberKey
│   │   ├── item_device__save_load_adapter.py       class SaveLoadAdapterDevice
│   │   └── item_device__service.py                 class ServiceDevice
│   ├── info/                                       Baustein, von mehreren Items genutzt
│   │   ├── __init__.py
│   │   ├── info.py                                 class Info              (abstrakt)
│   │   ├── info_own.py                             class InfoOwn
│   │   ├── info_integration.py                     class InfoIntegration
│   │   ├── info_overridden.py                      class InfoOverridden
│   │   └── converter_json_info.py                  class ConverterJsonInfo
│   ├── entity/       (gleicher Aufbau wie device/; dazu item_entity__sync.py  class SyncEntity)
│   ├── category/     (gleicher Aufbau wie device/, ohne Listener)
│   ├── area/         (ItemArea und ItemSubArea, siehe 2.5; dazu item_area__sync.py  class SyncArea)
│   ├── floor/        (gleicher Aufbau wie device/, siehe 2.6)
│   ├── label/        (gleicher Aufbau wie device/, siehe 2.8; dazu item_label__sync.py  class SyncLabel)
│   └── person/       (gleicher Aufbau wie device/, siehe 2.7; dazu item_person__sync.py  class SyncPerson)
│
├── panel/                                          Daten fürs Panel (kein Item)
│   ├── __init__.py
│   ├── service_panel.py                            class ServicePanel
│   └── api_panel.py                                class ApiPanel
```

Die Settings sind ein Item (siehe 2.2) und liegen in `items/settings/`:

```
items/settings/
├── __init__.py
├── item_settings.py                        class ItemSettings
├── item_settings__api.py                   class ApiSettings
├── item_settings__enum_subarea_mode.py     class EnumSubareaMode
├── item_settings__member_key.py            class SettingsMemberKey
├── item_settings__save_load_adapter.py     class SaveLoadAdapterSettings
└── item_settings__service.py               class ServiceSettings
```

- **Ordner und Dateien in snake_case** (in Python sind sie Module, PEP 8).
  Der Klassenname bleibt PascalCase: `ItemDevice` steht in `item_device.py`,
  `ServiceDevice` in `item_device__service.py`.
- **Eine Klasse pro Datei.** Unter `framework/` und in Bausteinen wie
  `info/` und `panel/` entspricht der Dateiname dem Klassennamen
  (`save_load_adapter.py`).
- **Dateien unter `items/`: erst das Item, dann die Rolle**, getrennt durch
  **zwei Unterstriche**: `item_<item>__<rolle>.py`, z. B.
  `item_sub_area__save_load_adapter.py` für `SaveLoadAdapterSubArea`. Der
  Klassenname bleibt wie in 1.6 (Rolle vorn). So stehen alle Dateien eines
  Items in der Dateiliste direkt hintereinander, und der doppelte Unterstrich
  zeigt, wo das Item aufhört (`sub_area`) und die Rolle anfängt. Das Item
  selbst steht in `item_<item>.py` ohne Rolle und deshalb vorn.
  `__` mitten im Namen hat in Python keine Sonderbedeutung (nur Namen wie
  `__init__.py`, die damit beginnen und enden).
- **Ein Item ist eine Datei** `item_<item>.py`, seine Schlüssel stehen in
  `item_<item>__member_key.py`. Die Quelle eines Members legt sein Schlüssel fest
  (siehe 3.4), nicht die Datei;
  eine Aufteilung nach Quellen ist deshalb nicht nötig. In der Datei stehen
  die Member nach Quellen geordnet (siehe 1.3). Wird eine Item-Klasse später
  zu groß, kann sie immer noch aufgeteilt werden.
- **`framework/`** enthält je Basisklasse einen Ordner. Weitere Klassen, die
  zu einer Basisklasse gehören, kommen mit in deren Ordner.
- **`items/`** enthält je Item einen Ordner. Darin liegen Item, Service,
  SaveLoadAdapter, Api, Listener, Sync, `<Item>MemberKey` und Enums für
  Werte (z. B. `item_settings__enum_subarea_mode.py`) direkt, ohne
  Unterordner. Das `__init__.py` des Item-Ordners bündelt die Klassen:
  `from .items.device import ItemDevice, ServiceDevice, SaveLoadAdapterDevice`
- **Zwei Items in einem Ordner:** Hängen zwei Items so eng zusammen, dass
  Befehle beide in einer Work ändern, liegen sie gemeinsam im Ordner des
  führenden Items und teilen sich Service, Api, Listener und Sync. Jedes
  behält seine eigenen Dateien für Item, `<Item>MemberKey` und
  SaveLoadAdapter. Beispiel: `ItemSubArea` liegt mit `ItemArea` in
  `items/area/` (`item_sub_area.py`, `item_sub_area__member_key.py`,
  `item_sub_area__save_load_adapter.py`), denn `area/move` macht aus einem
  Hauptbereich einen Unterbereich und umgekehrt.
- **Ein Sync liegt beim Item, dessen Daten er in HA angleicht** (z. B.
  `SyncLabel` in `items/label/`), auch wenn er weitere Items liest.
- **Importe zwischen Item-Ordnern gehen auf das Untermodul**, nicht auf
  das Paket: `from ..settings.item_settings__save_load_adapter import
  SaveLoadAdapterSettings` statt `from ..settings import …`. Sonst
  entstehen Importzyklen (`settings` braucht `area` und `label`, beide
  brauchen `settings`).
- **Das `__init__.py` eines Item-Ordners exportiert nur die Datenebene**
  (Item, MemberKey, Enums, Konstanten, SaveLoadAdapter). Service, Sync,
  Api und Listener importiert man über ihr Modul, z. B. `from
  .items.device.item_device__service import ServiceDevice`. Grund: Jeder
  Import eines Untermoduls führt erst das `__init__.py` des Pakets aus;
  lüde es Services, schlösse sich der Kreis über die Services wieder. Die
  Datenebene hat keine Zyklen.
- **Bausteine, die zu keinem Item gehören**, bekommen einen eigenen Ordner
  neben `items/`, benannt nach der Sache, die sie bedienen, nicht nach ihrer
  Rolle (wie die Item-Ordner). `ServicePanel` und `ApiPanel` liefern dem
  Panel alle Daten in einem Aufruf und liegen deshalb in `panel/`. Kein
  Konflikt mit `frontend/panel/` (JavaScript, kein Python-Modul).
- **`ListenerSystem`** (Start von HA,
  täglicher Zeitgeber, startet die übrigen Listener) gehört zu keinem Item und liegt in
  `framework/listener/`.
- **Bausteine, die mehrere Items nutzen** (z. B. `info/`), liegen ebenfalls
  in `items/`, parallel zu den Item-Ordnern. Sie sind selbst keine Items
  (kein Service, kein SaveLoadAdapter).
- **Settings sind ein Item** mit fester ID `"main"` (siehe 2.2) und liegen
  wie alle Items in `items/`. Ein Item braucht keinen Listener, wenn kein
  HA-Event es betrifft.
- **`device_manager.py`** liegt direkt neben `__init__.py`: `DeviceManager`
  kennt alle konkreten Klassen und gehört deshalb nicht ins Framework.
- **Überschreib-Mechanik:** kein eigener Ordner; `ConflictGuard` und
  `TimestampHistory` liegen im Framework (siehe 3.14). Der Ordner für den
  Umstieg von Device Tools folgt mit dem Migrationsweg (siehe 9).

<br>

### 1.9 Speichern und Lock (Festgelegt)

**Wie die Quellen schreiben:** HA-Registry und `SourceFile` ändern ihre
Daten im Arbeitsspeicher **sofort**; dort liegt die Wahrheit, alle lesen
von dort. Auf die Platte schreiben beide **verzögert von selbst**, nur als
Sicherung für den nächsten Start: HA seine Registries, `SourceFile` unsere
Datei (10 Sekunden nach der letzten Änderung, siehe 3.9). Ablehnen kann
praktisch nur HA (z. B. Bereich gibt es nicht).

**1. Feste Reihenfolge**

```
1. HA-Registry          kann ablehnen  → Fehler: bei uns wurde noch nichts geändert   (in save())
2. SourceFile           kann nicht ablehnen                                            (in save())
3. Datei schreiben      verzögert durch SourceFile, scheitert höchstens bei Plattenfehlern (Log)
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
| `ErrorSource` | eine Quelle lehnt ab (HA sagt nein; Datei nicht schreibbar nur bei `flush()` in `stop()`) oder liefert ungültige Daten | `ha_rejected`, `save_failed`, `data_invalid` | SaveLoadAdapter, `SourceFile.flush()` |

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
    → Event „device_manager_updated“         (über _notify_updated, siehe 3.3)
Lock freigeben                              (auch bei einem Fehler, async with)
```

```python
class ServiceDevice(Service):
    async def assign_person(self, device_id, person_id):
        async def work():
            device = self._save_load_adapter_device.load(device_id)
            device.set(DeviceMemberKey.PERSON_ID,
                       person_id)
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
| `SyncArea` | Unterbereiche: je nach Modus HA-Bereiche anlegen oder löschen, Name, Icon und Etage setzen; Geräte in den HA-Bereich, der zu `SUB_AREA_ID` passt | `_check_members`, `_sync_area_names` |
| `SyncLabel` | gepflegte Labels für Personen, Kategorien, Unterbereiche anlegen, benennen, an Geräte hängen | `sync_managed_labels` |

**Durchläufe mit wenig oder keiner Work:** HA-Events, die vor allem einen
Abgleich verlangen (Person umbenannt, gepflegtes Label in HA gelöscht), gehen
an eine `handle_…`-Methode des Services ihres Items (z. B.
`ServicePerson.handle_changed()`); deren Work ist klein oder leer, den Rest
erledigen die Syncs. Der Abgleich beim Start läuft über den Rahmen von
`discard_expired()`, aufgerufen von `ListenerSystem` (siehe 3.11). Einen eigenen Service nur für
Abgleiche gibt es nicht. Die Verzögerung (heute 1 Sekunde, mehrere Events =
ein Abgleich) liegt im Listener.

**Getter laufen ohne Rahmen:** Wer nur liest, braucht weder Lock noch Syncs
noch Event (das Event würde das Panel zum Neuladen auffordern – eine
Schleife). Deshalb gilt „Getter fragen, Methoden ändern“ (1.3) auch für
Services: **Ändernde Methoden laufen immer über `_run()`, Getter nie.** So
liefert `ServicePanel.build()` die Panel-Daten ohne Rahmen (aber unter dem
Lock, siehe 3.3). Wer liest, schreibt
nicht: Das Aufräumen, das heute beim Aufbau der Panel-Daten passiert
(`store.async_cleanup`), übernehmen Syncs bzw. `handle_removed`.

**Kosten:** Nach jeder Work läuft der vollständige Abgleich (wie heute).
Ausnahme: Ereignis-Handler laufen über `_run_if_changed` und lassen Syncs und
Event aus, wenn ihre Work nichts geändert hat (3.3). Gemessen in einer
echten Installation (0.18.7): ein Durchlauf mit allen Syncs 0,024 s.
**Entschieden:** Ein gezielter Abgleich (nur die betroffenen Syncs oder
Items) wird nicht gebaut; bei diesen Zeiten lohnt er die zusätzliche
Fehlerquelle nicht.

**Debug-Ausgaben:** Mit `logger.set_level` auf
`custom_components.device_manager: debug` schreibt der Device Manager je
Durchlauf eine Zeile `Durchlauf <Service>.<Methode>: work …s, SyncEntity
…s, … SyncLabel …s, gesamt …s` (`Service._finish`; ein Durchlauf ohne
Änderung über `_run_if_changed` schreibt keine), je gespeichertem Item
`Speichern <Item> <id>: <Änderungen>` (`SaveLoadAdapter.save`, die Liste
wird nur bei Debug zusammengesetzt, `isEnabledFor`) und beim Angleichen der
überschriebenen Infos `Soll gegen Ist Gerät|Entität <id>: <Werte aus HA>`.
Gebaut, um den blockierten Start zu finden (0.18.3).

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
| Bereich eines Geräts in HA geändert | `ListenerDevice` | `ServiceDevice.handle_area_changed(id)` |
| Entität in HA gelöscht / mit alter ID zurück | `ListenerEntity` | `ServiceEntity.handle_removed(id)` / `handle_returned(id)` |
| Gerät oder Kategorie der Entität von der Integration geändert | `ListenerEntity` | `ServiceEntity.handle_info_changed(…)` |
| Person in HA umbenannt / gelöscht | `ListenerPerson` | `ServicePerson.handle_changed(id)` / `handle_removed(id)` (verzögert) |
| Bereich in HA geändert / gelöscht | `ListenerArea` | `ServiceArea.handle_changed(id)` / `handle_removed(id)` |
| Etage in HA geändert oder gelöscht | `ListenerFloor` | `ServiceFloor.handle_changed(id)` |
| gepflegtes Label gelöscht | `ListenerLabel` | `ServiceLabel.handle_removed(id)` (verzögert) |
| HA gestartet | `ListenerSystem` | übrige Listener starten, dann `ServiceDevice.discard_expired()`, `ServiceEntity.discard_expired()` (erster voller Abgleich) |
| täglich | `ListenerSystem` | `ServiceDevice.discard_expired()`, `ServiceEntity.discard_expired()` |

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
                 notify_updated: Callable[[], None],
                 save_load_adapter_device: SaveLoadAdapterDevice,
                 save_load_adapter_category: SaveLoadAdapterCategory,
                 save_load_adapter_person: SaveLoadAdapterPerson) -> None:
        super().__init__(lock=lock,
                         syncs=syncs,
                         notify_updated=notify_updated)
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
   | Converter | einmal als Konstante im Modul (`CONVERTER_JSON_DATETIME_NULLABLE = ConverterJsonDatetimeNullable()`), keine Zustände (C#: `static readonly`) |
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
   (SaveLoadAdapter, Lock, SourceFile …), für die `id` und das Dictionary
   `_members` eines Items und für die `MemberKey`-Konstanten. Die
   `Member`-Objekte im Dictionary bleiben dieselben; nur ihr Wert ändert
   sich, und nur über `Member.set()`.
   `Final` ist nur ein Typhinweis: Python ignoriert ihn zur Laufzeit, erst
   `mypy`/`pyright` melden eine neue Zuweisung als Fehler. Wie verbindlich
   diese Prüfung läuft, legt die Teststrategie fest (siehe 1.14).
7. **Felder nur im Konstruktor:** Jedes Feld eines Objekts wird zwingend im
   Konstruktor angelegt, nie in einer anderen Methode oder von außen. Kein
   `__slots__`; abgesichert durch die Prüfwerkzeuge (Pylint
   `attribute-defined-outside-init`, mypy/pyright). Die Regel meint Felder
   des Objekts (`self.…`). **Konstanten der Klasse** (z. B. die
   `MemberKey` in `DeviceMemberKey`) stehen im Klassenrumpf, mit `Final`;
   es gibt sie einmal für alle Objekte (C#: `static readonly`).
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

<br>

### 1.14 Teststrategie (Festgelegt, wird beim ersten Item überprüft)

**Ziel:** Ein Startpunkt für Tests und Prüfwerkzeuge. Heute gibt es weder
Tests noch Einstellungen für Prüfwerkzeuge. Was sich beim ersten
umgesetzten Item als zu viel oder zu wenig zeigt, wird hier angepasst.

**Drei Testebenen**

| Ebene | was | womit | Geschwindigkeit |
|---|---|---|---|
| 1. ohne HA | Items (Regeln, `get`/`set`, `changes`/`accept_changes`), `Member`, `ConverterJson` hin und zurück, Info-Wechsel, `TimestampHistory`, `ConflictGuard`, `MigrationVersion2` mit Beispieldateien | nur `pytest` | sehr schnell |
| 2. mit Test-SaveLoadAdaptern | Services und Syncs: Rahmen (Lock → Work → Syncs → Event), Reihenfolge der Syncs, Fehler wie `ErrorRule`, `SyncLabel._wanted()` | `pytest`, SaveLoadAdapter mit Daten im Arbeitsspeicher, per Injection übergeben (3.1) | schnell |
| 3. mit echtem HA | SaveLoadAdapter gegen echte Registries, Listener auf echte Events, `DeviceManager.start()` / `stop()`, `ListenerSystem` beim Start, Umstellung einer Datei der Version 1 | `pytest-homeassistant-custom-component` (startet ein HA im Test) | langsamer |

- **Ebene 2 nutzt die Injection:** Ein Service bekommt statt des echten
  SaveLoadAdapters einen Test-SaveLoadAdapter mit festen Daten und lässt sich
  so ohne HA prüfen (C#: Fake oder Mock über das Interface).
- **Zeit als Parameter:** `TimestampHistory.register(now)` und
  `is_expired(now)` bekommen die Zeit von außen; kein Test wartet echte
  Sekunden oder Tage.
- **Nicht getestet:** das Frontend (JavaScript); das bleibt Handarbeit.

**Ordner:** `tests/` spiegelt die Ordner des Pakets, z. B.
`tests/items/device/test_item_device.py`,
`tests/framework/item/test_member.py`. Beispieldateien (z. B. alte Dateien
der Version 1) liegen in `tests/fixtures/`.

**Prüfwerkzeuge** (verpflichtend, Einstellungen in `pyproject.toml`)

| Werkzeug | prüft |
|---|---|
| `mypy --strict` | Typen, `Final`, Generics wie `MemberKey[T]` (HA nutzt selbst mypy) |
| `pylint` | Felder außerhalb des Konstruktors (`attribute-defined-outside-init`), geschützte Zugriffe von außen (`protected-access`) |
| `ruff check` | Stil |
| `pycodestyle` (nur E12x/E13x) | Ausrichtung der Parameter (1.1) |
| `pytest` | Ebenen 1 und 2 unter Windows; Ebene 3 braucht HA, das sich unter Windows nicht installieren lässt (später WSL oder GitHub) |
| `node --check` | Syntax aller Panel-Dateien (`frontend/**/*.js`) |
| `node --test` | Panel-Logik unter `tests/frontend/*.test.mjs`: die Mixins auf einer leeren Klasse statt `HTMLElement` (`tests/frontend/panel.mjs`), ohne Browser; Aussehen und Ziehen mit der Maus weiter im Browser |

Die Python-Werkzeuge liegen in `.venv`, Node.js (LTS) ist systemweit
installiert; alles läuft zusammen über `check.ps1` in der Projektwurzel,
bei Erfolg gibt es nur `OK` aus.
`tests/conftest.py` lädt das Paket ohne dessen `__init__.py`, damit
Ebenen 1 und 2 ohne HA laufen.

**Wann getestet wird**

- **Tests entstehen mit dem Code:** Jedes Item bekommt seine Tests zusammen
  mit seiner Umsetzung, beginnend beim ersten Item.
- **Pflicht je Item:** Jede Regel aus der Tabelle „Regel – prüft“ des Items
  hat mindestens einen Test. Eine feste Quote für die Abdeckung gibt es
  nicht.
- **Vor jedem Commit** laufen alle vier Werkzeuge. Eine automatische Prüfung
  auf GitHub folgt später (siehe 9).
---

<br>

## 2. Items

<br>

### 2.1 ItemDevice (Festgelegt)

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
class ItemDevice(ItemDeletable): ...
```

Jeder Member hat einen typisierten Schlüssel `MemberKey[T]` in
`DeviceMemberKey` (`items/device/item_device__member_key.py`) und wird im
Konstruktor mit `_add_member()` angelegt; gelesen wird mit
`device.get(DeviceMemberKey.…)` (siehe 3.4, 3.6):

```
DeviceMemberKey                                    items/device/item_device__member_key.py
    HA:        MemberKey[str]                      NAME
               MemberKey[str | None]               NAME_BY_USER
               MemberKeySettable[str | None]       AREA_ID
               MemberKey[str | None]               VIA_DEVICE_ID
               MemberKey[str | None]               CONFIGURATION_URL
               MemberKey[frozenset[str]]           LABEL_IDS
               MemberKey[EnumDeviceEntryDisabler | None] DISABLED_BY
               MemberKey[str | None]               INTEGRATION_ID
    DM:        MemberKeySettable[str | None]       CATEGORY_ID
               MemberKey[str | None]               MERGED_INTO_ID
               MemberKeySettable[str | None]       PERSON_ID
               MemberKeySettable[str | None]       SUB_AREA_ID
               MemberKey[datetime | None]          DELETED_AT
               MemberKeySettable[str | None]       DESCRIPTION
    Info:      MemberKey[Info]                     MANUFACTURER
               MemberKey[Info]                     MODEL
               MemberKey[Info]                     MODEL_ID
               MemberKey[Info]                     SW_VERSION
               MemberKey[Info]                     HW_VERSION
               MemberKey[Info]                     SERIAL_NUMBER
               tuple[MemberKey[Info], ...]         INFOS
```

`INFOS` fasst die sechs Info-Schlüssel zusammen (für `can_set_info()` und
das Laden/Speichern der Infos im `SaveLoadAdapterDevice`).

In den Tabellen unten steht je Member der Name in Kleinbuchstaben; das ist
der Name im Schlüssel (`key.name`) und in Datei bzw. HA-Registry.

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
| `effective_area` | Unterbereich (`SUB_AREA_ID`), falls gesetzt, sonst HA-Bereich (so zeigt es das Panel) |
| `get(key)` | *(aus `Item`)* Wert eines Members, z. B. `device.get(DeviceMemberKey.AREA_ID)` |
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
| `disabled_by` | `EnumDeviceEntryDisabler \| None` | Wer deaktiviert hat (nur der Grund, nicht welcher Nutzer); einen Wert, den das Enum nicht kennt (neue HA-Version), lädt der SaveLoadAdapter als `UNKNOWN` mit Warnung im Log (Tolerant Reader, nicht in HA vorhanden): `user` (Nutzer), `integration`, `config_entry` (Integrationseintrag ist deaktiviert); `None` = aktiv |
| `integration_id` | `str \| None` | **Haupt-Integration** des Geräts (HA: `config_entry_id`), z. B. `hue`; bei eigenen Geräten `device_manager`. Ein Gerät kann in HA zu mehreren Integrationen gehören. |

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
`ItemLabel.is_managed` (siehe 2.8). Wer nur die eigenen Labels
braucht (Panel, Schutz in `ServiceDevice`), filtert selbst:

```python
managed = {label.id for label in save_load_adapter_label.load_all() if label.is_managed}
user_labels = device.get(DeviceMemberKey.LABEL_IDS) - managed
```

**Getter**

| Getter | Bedeutung |
|---|---|
| `display_name` | Angezeigter Name: `name_by_user`, sonst `name` |
| `disabled` | In HA deaktiviert (`disabled_by` ist gesetzt) |
| `exists` | Gibt es das Gerät gerade in HA? Kein Member: der `SaveLoadAdapterDevice` übergibt es im Konstruktor, je nachdem, ob er einen HA-Eintrag findet |
| `is_own` | Vom Device Manager selbst angelegt: `integration_id` ist `device_manager` (`DOMAIN` aus `const.py`) |
| `can_delete` | Darf gelöscht werden? Nur eigene Geräte |
| `can_enable` | Darf aktiviert werden? Nicht, wenn der Integrationseintrag deaktiviert ist (`disabled_by` = `EnumDeviceEntryDisabler.CONFIG_ENTRY`); dann muss erst die Integration in HA aktiviert werden |

**Frei setzbar** mit `set(key, value)` (`MemberKeySettable`): `AREA_ID`. Steht
das Gerät in einem Unterbereich, setzt den HA-Bereich `SyncArea` (siehe
2.1.5).

**Methoden**

- `rename(name)` / `reset_name()` – ändert `name_by_user`; bei eigenen
  Geräten den Namen selbst
- `add_labels(label_ids)` / `remove_labels(label_ids)` – ändert `label_ids`
- `enable()` / `disable()` – ändert `disabled_by` (`None` bzw. `EnumDeviceEntryDisabler.USER`);
  `enable()` nur, wenn `can_enable`, sonst `ErrorRule("enable_blocked")`
  (siehe 1.10). `disable()` lässt einen vorhandenen Grund stehen (z. B.
  `config_entry`), sonst ginge verloren, dass erst die Integration
  aktiviert werden muss

<br>

#### 2.1.3 Device Manager

**Member** – Quelle: unsere Datei (`EnumMemberSource.DM`)

| Member | Typ | Bedeutung |
|---|---|---|
| `category_id` | `str \| None` | Kategorie; `None` = „Nicht zugeordnet“ |
| `merged_into_id` | `str \| None` | Gerät, in das dieses zusammengefasst ist (dann im Baum ausgeblendet); `None` = nicht zusammengefasst |
| `person_id` | `str \| None` | Besitzer des Geräts (genau eine Person oder keine) |
| `sub_area_id` | `str \| None` | Unterbereich, in **allen** Modi (Festgelegt). Den passenden HA-Bereich (HA-Bereich des Unterbereichs oder Hauptbereich) setzt `SyncArea` |
| `deleted_at` | `datetime \| None` | Zeitpunkt, zu dem wir bemerkt haben, dass das Gerät in HA fehlt; `None` = vorhanden. Geerbt von `ItemDeletable` (3.4) |
| `description` | `str \| None` | Freie Beschreibung |

**Getter**

| Getter | Bedeutung |
|---|---|
| `is_merged` | Ist in ein anderes Gerät zusammengefasst (`merged_into_id` ist gesetzt) |

`is_expired(now)` (Frist `ItemDeletable.DELETED_KEEP_DAYS = 30` Tage seit
`deleted_at`) erbt das Gerät von `ItemDeletable` (3.4).

**Frei setzbar** mit `set(key, value)` (`MemberKeySettable`, `None` =
leeren): `CATEGORY_ID`, `PERSON_ID`, `SUB_AREA_ID`, `DESCRIPTION`. Ob die verwiesene Kategorie, Person oder der
Unterbereich existiert, prüft der Service.

**Methoden**

- `merge_into(target_id)` / `unmerge()` – setzt bzw. löscht `merged_into_id`;
  nicht in sich selbst (sonst `ErrorRule`)
- `mark_deleted(now)` / `restore()` – geerbt von `ItemDeletable` (3.4):
  Gerät fehlt in HA, Daten bleiben, erster Zeitpunkt bleibt / Gerät ist mit
  derselben ID wieder da

<br>

#### 2.1.4 Info

**Member** – Quelle: HA-Registry und unsere Datei (`EnumMemberSource.INFO`)

| Member | Typ | Bedeutung |
|---|---|---|
| Infos (Schlüssel `DeviceMemberKey.MANUFACTURER` …) | `Member[Info]` je Info, Converter `ConverterJsonInfo` | Geräteinformationen `manufacturer`, `model`, `model_id`, `sw_version`, `hw_version`, `serial_number` – je Name ein `Member`, dessen Wert ein `Info`-Objekt ist (siehe 3.5). Welche Info-Klasse, entscheidet der `SaveLoadAdapterDevice` beim Laden (Factory): `InfoOwn` bei eigenen Geräten, `InfoIntegration` bzw. `InfoOverridden` bei fremden. |

**Getter**

| Getter | Bedeutung |
|---|---|
| `get(key)` | *(aus `Item`)* Das `Info`-Objekt zu einem Info-Schlüssel, z. B. `get(DeviceMemberKey.MANUFACTURER)` (Wert, bei `InfoOverridden` auch Original) |
| `can_set_info(key)` | Darf diese Geräteinformation gesetzt werden? Nur die Info-Schlüssel aus `DeviceMemberKey.INFOS`; die Info-Methoden werfen sonst `ErrorRule("key_invalid")` |

**Methoden**

- `set_info(key, value)` / `reset_info(key)` – setzen im `Member` das
  `Info`-Objekt, das `info.set_value(value)` bzw. `info.reset()` liefert
  (`member.set(member.value.set_value(value))`). Das
  Gerät braucht keine Fallunterscheidung; das Verhalten steckt in den
  Info-Klassen.
- `accept_external_info(key, value)` – die Integration hat einen
  überschriebenen Wert geändert („Wache“): ersetzt das Objekt durch
  `info.accept_external(value)`; der neue Wert wird zum Original, angezeigt
  bleibt der Sollwert. Nur bei `InfoOverridden`; bei den anderen Infos
  steht der Wert schon in HA und von uns wird nichts gespeichert, es ändert
  sich nichts.

<br>

#### 2.1.5 Aufgaben im `ServiceDevice`

Koordinieren: laden, Zusammenhänge prüfen, Methoden aufrufen, speichern
(Work); die Syncs danach erledigt der Rahmen (siehe 1.11)

- Für jeden Panel-Befehl: Item(s) laden, Methode(n) aufrufen, speichern –
  bei **Mehrfachauswahl** für alle Geräte in einer Work, die Syncs laufen
  danach einmal
- `set_area(target)` – unabhängig vom Unterbereichs-Modus: Hauptbereich →
  `AREA_ID` = Hauptbereich, `SUB_AREA_ID` = `None`; Unterbereich →
  `AREA_ID` = sein Hauptbereich, `SUB_AREA_ID` = Unterbereich. Im
  Bereichs-Modus schiebt `SyncArea` das Gerät danach in den HA-Bereich des
  Unterbereichs. Ein Wechsel des Modus ändert so keine Zugehörigkeit, nur den
  HA-Bereich.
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
- `create_own(name, manufacturer, model, …)` – über `save_load_adapter.create_own()`;
  Kategorie, Bereich, Person und Label (heutiger Befehl `device/create`)
  werden vorher geprüft und in derselben Work gesetzt
- `delete(id)` – nur wenn `device.can_delete` (sonst `not_own`), über
  `save_load_adapter.remove()` und `discard()`; vorher Entitäten zurück und
  Zusammenfassungen lösen (2.3.6)
- `set_labels(ids, add, remove)` – ein Befehl, eine Work (heute
  `device/set_labels`); ersetzt `add_labels`/`remove_labels`
- `assign_category`, `assign_person`, `update_info`, `set_description` –
  für die heutigen Befehle `device/assign`, `device/assign_person`,
  `device/update_info`, `device/set_description`. Name: bei eigenen
  Geräten der Gerätename selbst (leer = unverändert), sonst
  `name_by_user` (leer oder gleich dem Namen = zurücksetzen). Info: ein
  Wert gleich dem Original heißt „nicht überschrieben“
  (`InfoIntegration`), wie heute
- `handle_removed(id)` – Gerät wurde in HA gelöscht: `device.mark_deleted()`,
  Daten bleiben erhalten; ohne Eintrag in unserer Datei passiert nichts.
  Die Uhrzeit kommt per Injection (`now`, C#: `TimeProvider`), damit Tests
  die Frist prüfen können
- `handle_returned(id)` – Gerät ist mit derselben ID zurück:
  `device.restore()`, Kategorie, Besitzer usw. gelten wieder
- `handle_info_changed(device_id, keys)` – die Integration hat
  Geräteinformationen in HA geändert (HA-Event). Das Event nennt nur die
  alten Werte; den neuen liest der Service über
  `SaveLoadAdapterDevice.ha_info(device_id, key)`. Zeigt HA schon unseren
  Sollwert (unsere eigene Änderung als Event), passiert nichts, auch kein
  `register`. Sonst je Schlüssel `device.accept_external_info(key, value)`
  und speichern; bei einem überschriebenen Wert bleibt der Sollwert stehen.
  Vorher `ConflictGuard.register(…)`; ist das Gerät aufgegeben, bleibt der
  fremde Wert stehen (siehe 3.14.2)
- `handle_area_changed(id)` – der Bereich des Geräts wurde in HA geändert
  (HA-Event, auch nach unseren eigenen Änderungen): Passt der neue
  HA-Bereich zu `SUB_AREA_ID` (HA-Bereich des Unterbereichs oder sein
  Hauptbereich), bleibt alles. Ist er der HA-Bereich eines anderen
  Unterbereichs, wird `SUB_AREA_ID` dieser Unterbereich. Sonst wird
  `SUB_AREA_ID` = `None`. Ersetzt `_check_members`.
- `discard_expired()` – Daten aller Geräte mit abgelaufener Frist endgültig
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
EnumSubareaMode
    PREFIXED
    OWN_NAME
    LABEL
    NONE
```

```
SettingsMemberKey                                  items/settings/item_settings__member_key.py
    DM:        MemberKeySettable[EnumSubareaMode]  SUBAREA_MODE
               MemberKeySettable[str | None]       SUBAREA_COLOR
               MemberKeySettable[bool]             PERSON_LABELS
               MemberKeySettable[bool]             CATEGORY_LABELS
               MemberKeySettable[str | None]       CATEGORY_COLOR
               MemberKeySettable[bool]             SHOW_COUNTS

ItemSettings  : Item                               items/settings/item_settings.py
    Getter:    bool                                subareas_are_areas

SaveLoadAdapterSettings  : SaveLoadAdapter[ItemSettings]   items/settings/item_settings__save_load_adapter.py
    Member:    SourceFile                          _source_file
    Methoden:  ItemSettings                        load_main()

ServiceSettings  : Service                         items/settings/item_settings__service.py
    Member:    SaveLoadAdapterSettings             _save_load_adapter_settings
               SaveLoadAdapterSubArea              _save_load_adapter_sub_area
               SaveLoadAdapterLabel                _save_load_adapter_label
               SaveLoadAdapterDevice               _save_load_adapter_device
               SaveLoadAdapterArea                 _save_load_adapter_area
    Getter:    list[str]                           preview(dict[str, JsonValueType] values)
    Methoden:  async ItemSettings                  update(dict[str, JsonValueType] values)

ApiSettings  : Api                                 items/settings/item_settings__api.py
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
- **Standardwerte im SaveLoadAdapter:** Fehlt der Eintrag `main` oder ein
  Schlüssel, gilt der Standardwert (`PREFIXED`, Farben `None`,
  `person_labels` und `show_counts` `True`, `category_labels` `False`).
  `exists(id)` ist nur für `main` wahr. Der Enum steht als String-Wert in der
  Datei (`ConverterJsonEnum`, 3.7).
- **Reihenfolge (Variante B, 9):** `ServiceSettings` und `ApiSettings` erst
  nach SubArea und Label, weil der Service deren SaveLoadAdapter braucht.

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
  ändert nichts und läuft ohne Rahmen. Für die Texte wie heute braucht es
  zusätzlich `SaveLoadAdapterDevice` (Anzahl der Geräte) und
  `SaveLoadAdapterArea` (Name des Hauptbereichs im Beispiel).
- `ApiSettings` behält das heutige Format: `settings/preview` und
  `settings/save` mit den Werten unter `settings`; `save` antwortet mit
  allen Einstellungen, `preview` mit `{"changes": [...]}`. Bei Farben gilt
  `""` als keine Farbe (wie heute).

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
- **Zeitpunkt** (Festgelegt): beim Umschalten (9). Das Frontend wird an
  dieser einen Stelle angepasst – Ausnahme von „Frontend unverändert“, damit
  keine Darstellungszustände in unseren Daten bleiben.

<br>

### 2.3 ItemEntity (Festgelegt)

**Ziel:** Eine Entität, wie der Device Manager sie sieht – aufgebaut nach
3.4.1 wie `ItemDevice`. Heute liegen ihre Daten in `overrides.entities` und
`overrides.originals.entities`.

```
EntityMemberKey                                    items/entity/item_entity__member_key.py
    HA:        MemberKey[str]                      ENTITY_ID
               MemberKey[str | None]               NAME
               MemberKey[str | None]               ORIGINAL_NAME
               MemberKey[str | None]               ICON
               MemberKey[str | None]               ORIGINAL_ICON
               MemberKey[frozenset[str]]           LABEL_IDS
               MemberKey[EnumRegistryEntryDisabler | None] DISABLED_BY
               MemberKey[str | None]               HIDDEN_BY
    DM:        MemberKeySettable[bool]             DEVICE_PINNED
               MemberKey[datetime | None]          DELETED_AT
    Info:      MemberKey[Info]                     DEVICE_ID
               MemberKey[Info]                     ENTITY_CATEGORY

ItemEntity  : ItemDeletable                        items/entity/item_entity.py
    Getter:    str | None                          display_name
               str | None                          display_icon
               bool                                disabled
               bool                                hidden
               str | None                          home_device_id
               bool                                can_set_info(MemberKey[Info] key)
    Geerbt:    exists, is_expired, mark_deleted, restore (ItemDeletable, 3.4)
    Methoden:  None                                add_labels(frozenset[str] label_ids)
               None                                remove_labels(frozenset[str] label_ids)
               None                                set_info(MemberKey[Info] key, str | None value)
               None                                reset_info(MemberKey[Info] key)
               None                                accept_external_info(MemberKey[Info] key, str | None value)

SaveLoadAdapterEntity  : SaveLoadAdapterDeletable[ItemEntity, EntityEntry]   items/entity/item_entity__save_load_adapter.py
    Member:    EntityRegistry                      _entity_registry
               SourceFile                          _source_file
               ConflictGuard                       _conflict_guard
    Methoden:  list[ItemEntity]                    load_by_entity_ids(list[str] entity_ids)
               list[ItemEntity]                    load_by_device(str device_id)
               str | None                          ha_info(str id, MemberKey[Info] key)
               None                                discard(ItemEntity entity)

ServiceEntity  : ServiceDeletable[ItemEntity]      items/entity/item_entity__service.py
    Member:    SaveLoadAdapterEntity               _save_load_adapter_entity
               SaveLoadAdapterDevice               _save_load_adapter_device
               SaveLoadAdapterLabel                _save_load_adapter_label
               ConflictGuard                       _conflict_guard
               Notifier                            _notifier
    Methoden:  async None                          move(list[str] entity_ids, str device_id)
               async None                          set_labels(list[str] entity_ids, frozenset[str] add, frozenset[str] remove)
               async None                          handle_removed()
               async None                          handle_returned(str entity_id)
               async None                          handle_info_changed(str entity_id, list[MemberKey[Info]] keys)
               async None                          discard_expired()

SyncEntity  : Sync                                 items/entity/item_entity__sync.py
    Member:    SaveLoadAdapterEntity               _save_load_adapter_entity
               SaveLoadAdapterDevice               _save_load_adapter_device
               ConflictGuard                       _conflict_guard

ApiEntity  : Api                                   items/entity/item_entity__api.py
    Member:    ServiceEntity                       _service_entity
    Methoden:  async None                          move(Connection connection, Msg msg)
               async None                          set_labels(Connection connection, Msg msg)

ListenerEntity  : Listener                         items/entity/item_entity__listener.py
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
  deshalb gilt die Aufbewahrung wie beim Gerät: `ItemEntity` erbt von
  `ItemDeletable` (3.4; 30 Tage, `deleted_at`), dazu `discard_expired()`.

<br>

#### 2.3.2 Home Assistant

| Member | Typ | Bedeutung |
|---|---|---|
| `entity_id` | `str` | Sichtbare ID, z. B. `sensor.wohnzimmer_temp` |
| `name` / `original_name` | `str \| None` | Vom Nutzer vergebener Name / Name der Integration |
| `icon` / `original_icon` | `str \| None` | Vom Nutzer vergebenes Icon / Icon der Integration |
| `label_ids` | `frozenset[str]` | Labels in HA (eigene und gepflegte, wie beim Gerät) |
| `disabled_by` | `EnumRegistryEntryDisabler \| None` | Wer deaktiviert hat: `user`, `integration`, `config_entry`, `device` (Gerät deaktiviert), `hass`; unbekannter Wert → `UNKNOWN` mit Warnung (wie beim Gerät); `None` = aktiv |
| `hidden_by` | `str \| None` | Wer ausgeblendet hat; `None` = sichtbar |

`display_name` = `name`, sonst `original_name`; `display_icon` ebenso.
Umbenennen, Aktivieren und Ausblenden kann das Panel heute nicht; die Member
dienen nur der Anzeige (siehe 9).

<br>

#### 2.3.3 Device Manager

| Member | Typ | Bedeutung |
|---|---|---|
| `device_pinned` | `bool` | Der Nutzer hat das Gerät von Hand festgelegt; `SyncEntity` lässt die Entität dann in Ruhe |
| `deleted_at` | `datetime \| None` | Wie beim Gerät; geerbt von `ItemDeletable` (3.4) |

<br>

#### 2.3.4 Info

| Member | Bedeutung |
|---|---|
| `device_id` | Gerät der Entität. Original = Gerät, das die Integration vergeben hat; Wert = Gerät, an dem sie hängen soll |
| `entity_category` | `None` / `config` / `diagnostic`. Gesetzt über `ItemEntity.set_category()` (andere Werte → `ErrorRule("value_invalid")`), Befehl `entity/set_category`, im Panel per Drag & Drop auf die Entitätsgruppen der Geräteseite und des Baums. Ohne Kategorie entscheidet die Domäne über die Gruppe (Sensoren, Ereignisse, Steuerelemente) |

Das Original im Info ersetzt die frühere Notiz „Zurück beim Auflösen“:
Wohin eine Entität zurückkehrt, steht in `get(EntityMemberKey.DEVICE_ID)`.

<br>

#### 2.3.5 An welchem Gerät hängt eine Entität?

Zwei Gründe, warum sie nicht am Original hängt:

- **Von Hand verschoben:** `ServiceEntity.move()` setzt
  `set_info(EntityMemberKey.DEVICE_ID, ziel)` und
  `set(EntityMemberKey.DEVICE_PINNED, True)`. Landet sie dort, wo sie nach
  der Regel ohnehin wäre, löst es stattdessen (`DEVICE_PINNED` = `False`,
  Gerät setzt dann `SyncEntity`).
- **Durch Zusammenfassen:** Das Original-Gerät ist in ein anderes
  zusammengefasst (`merged_into_id`, siehe 2.1). Das gilt auch für
  Entitäten, die die Integration erst später anlegt – deshalb ein Sync, keine
  einmalige Aktion.

**`SyncEntity`** (Soll gegen Ist, im Rahmen jedes Durchlaufs): Für jede
nicht festgehaltene Entität gilt: Ist ihr Original-Gerät zusammengefasst →
`set_info(EntityMemberKey.DEVICE_ID, ziel)`, sonst `reset_info(EntityMemberKey.DEVICE_ID)`. Danach schreibt
der SaveLoadAdapter wie gewohnt nur Änderungen.

**Folge für `ServiceDevice.merge()`:** setzt nur `merged_into_id` an den
Quellen; die Entitäten zieht `SyncEntity` um (2.1.5).

`home_device_id` ist das Original im Info `device_id`
(`get(DEVICE_ID).reset().value`).

<br>

#### 2.3.6 Umsetzung (Festgelegt)

- **Sichtbare ID in Befehlen und Events:** Panel und HA-Events nennen die
  `entity_id`; alle Methoden von `ServiceEntity` nehmen sie, das Item hat
  die Registry-ID als `id`. Übersetzt wird mit
  `SaveLoadAdapterEntity.load_by_entity_ids()`. `conflict_key(id)` =
  `"entity:<id>"` im Modul des SaveLoadAdapters.
- **`handle_removed()` ohne Parameter:** Beim Löschen nennt HA nur die
  sichtbare ID; der Registry-Eintrag ist dann schon weg. Deshalb bekommt
  jede Entität mit Eintrag bei uns, die in HA fehlt, `deleted_at`. Ohne
  Eintrag bei uns ist die Entität für den Device Manager ohne Belang.
- **`set_labels` und `handle_info_changed(entity_id, keys)`** wie beim Gerät
  (2.1.5): ein Befehl, eine Work; den neuen Wert liest `ha_info()`.
- **`move()` auf ein zusammengefasstes Gerät** → `ErrorRelation("merged")`.
- **Eigenes Gerät löschen** (`ServiceDevice.delete`, braucht
  `SaveLoadAdapterEntity`): Entitäten am Gerät kehren zu ihrem
  Original-Gerät zurück (`reset_info`, `DEVICE_PINNED` = `False`), in das
  Gerät zusammengefasste Geräte werden gelöst, erst dann wird es in HA
  entfernt. Hat eine Entität kein anderes Original-Gerät in HA →
  `ErrorRelation("has_entities")`, nichts wird geändert.
- **`overrides/set_active`** gehört nicht zu Entity: Überschreiben ist immer
  an (3.14.3); der Schalter kommt mit dem Umstieg von Device Tools (9).

<br>

### 2.4 ItemCategory (Festgelegt)

**Ziel:** Eine Kategorie im Baum der Kategorien – aufgebaut nach 3.4.1. Eine
Kategorie gibt es nur im Device Manager: nur DM-Member, kein HA, kein Info,
keine Aufbewahrung, kein Listener. Die Kategorie-Labels in HA pflegt
`SyncLabel`.

```
CategoryMemberKey                                  items/category/item_category__member_key.py
    DM:        MemberKey[str]                      NAME
               MemberKeySettable[str]              ICON
               MemberKey[str | None]               PARENT_ID
               MemberKeySettable[int]              POSITION
               MemberKeySettable[str | None]       COLOR
               MemberKeySettable[bool | None]      HA_LABEL
               MemberKeySettable[bool | None]      OFFER_AREAS
               MemberKeySettable[bool | None]      OFFER_LABELS
               MemberKeySettable[bool | None]      OFFER_PERSONS
    Gruppen:   frozenset[MemberKeySettable[bool | None]]  OFFERS

ItemCategory  : Item                               items/category/item_category.py
    Getter:    bool                                is_top_level
               bool                                effective_ha_label(tuple[ItemCategory, ...] ancestors)
               str | None                          effective_color(tuple[ItemCategory, ...] ancestors, str | None default)
               bool                                effective_offer(MemberKeySettable[bool | None] key, tuple[ItemCategory, ...] ancestors)
    Methoden:  None                                rename(str name)
               None                                move_to(str | None parent_id, int position)

SaveLoadAdapterCategory  : SaveLoadAdapter[ItemCategory]   items/category/item_category__save_load_adapter.py
    Member:    SourceFile                          _source_file
    Methoden:  list[ItemCategory]                  load_children(str | None parent_id)
               tuple[ItemCategory, ...]            load_ancestors(str category_id)
               ItemCategory                        create(str name, str | None icon, str | None parent_id, int position)
               None                                remove(ItemCategory category)

ServiceCategory  : Service                         items/category/item_category__service.py
    Member:    SaveLoadAdapterCategory             _save_load_adapter_category
               SaveLoadAdapterDevice               _save_load_adapter_device
    Methoden:  async ItemCategory                  create(str name, str | None icon, str | None parent_id, dict[str, JsonValueType] values)
               async ItemCategory                  update(str category_id, dict[str, JsonValueType] values)
               async None                          move(str category_id, str | None parent_id, int | None index)
               async None                          delete(str category_id)
               async None                          create_defaults()

ApiCategory  : Api                                 items/category/item_category__api.py
    Member:    ServiceCategory                     _service_category
    Methoden:  async None                          create(Connection connection, Msg msg)
               async None                          update(Connection connection, Msg msg)
               async None                          move(Connection connection, Msg msg)
               async None                          delete(Connection connection, Msg msg)
```

<br>

#### 2.4.1 Allgemein

- **`id`:** eigene ID (`uuid4().hex`), auch für die Standardkategorien:
  Nach dem Anlegen sind sie ganz normale Kategorien und von selbst
  angelegten nicht zu unterscheiden (keine festen IDs).
- **Standardwerte in der Datei weggelassen:** `parent_id` `None`
  (Hauptkategorie), `color`, `ha_label` und `offer_…` `None` (geerbt).
- **Standardkategorien** („Geräte“, „Hilfsgeräte“, „Integrationen“) legt
  `ServiceCategory.create_defaults()` an; `DeviceManager.start()` ruft es
  auf, wenn der Abschnitt `categories` leer ist (im Rahmen, kein Konstruktor
  arbeitet, 1.13 Regel 5).
- **Keine Reparatur beim Laden:** Das heutige `_repair_tree()` entfällt.
  Kreise verhindert `ServiceCategory` schon beim Verschieben; eine Kategorie
  mit unbekanntem Elternteil zeigt das Panel als Hauptkategorie.
- **Laden und Anlegen:** `name`, `icon`, `position` sind Pflicht in der
  Datei (sonst `ErrorSource("data_invalid")`). `create()` prüft den Namen
  über `rename()`, setzt ohne Icon `DEFAULT_ICON` (`"mdi:devices"`, Konstante
  im SaveLoadAdapter) und schreibt nur `name`, `icon`, `position` und, falls
  gesetzt, `parent_id`. `load_ancestors()` endet bei einem unbekannten
  Elternteil; eine Sperre gegen Kreise schützt nur vor beschädigten Dateien.
- **Heutiges Format des Frontends** (Festgelegt in der Umsetzung, Variante
  A): Das Frontend schickt flache Nachrichten (`offer: {"areas": …}`,
  `parent_id` auch bei `category/update`). `ApiCategory` übersetzt sie in
  `values` (`offer_areas` …). `create()` nimmt `values` mit, `update()` auch
  `parent_id` (verschiebt ans Ende) – so bleibt jeder Befehl eine Work.
  Doppelter Name auf einer Ebene → `ErrorRule("duplicate_name")`, Kreis →
  `ErrorRule("move_into_self")`; Zähler „(2)“ nur beim Löschen.
- **Geräte zuordnen** bleibt bei `ServiceDevice` / `ApiDevice`
  (`set(DeviceMemberKey.CATEGORY_ID, …)`), weil es das Gerät ändert.

<br>

#### 2.4.2 Reihenfolge

Unser Dateiformat kennt nur Einträge nach ID, keine Listen. Deshalb hat jede
Kategorie einen Member `position`; Geschwister (gleiche `parent_id`) werden
danach sortiert. Beim Anlegen (ans Ende), Verschieben und Löschen nummeriert
`ServiceCategory` die betroffenen Geschwister neu (0, 1, 2 …). Heute ergibt
sich die Reihenfolge aus der Position in der Liste.

<br>

#### 2.4.3 Geerbte Werte

`HA_LABEL`, `COLOR` und die `OFFER_…`-Member können `None` sein: „wie die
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
| `effective_offer(key)` | `False` (nicht anbieten) |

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

Angesprochen werden die drei über ihre Schlüssel. Gesetzt werden sie mit
`set(key, on)` (alle drei sind `MemberKeySettable`). `effective_offer(key,
ancestors)` nimmt einen der drei; dass es einer davon ist, prüft das Item an
der Gruppe `CategoryMemberKey.OFFERS` (sonst `ErrorRule`). Ein eigenes Enum für die Ansicht und ein `match` entfallen:

```python
def effective_offer(self, *,
                    key: MemberKeySettable[bool | None],
                    ancestors: tuple[ItemCategory, ...]) -> bool:
    for category in (self, *ancestors):
        own = category.get(key)
        if own is not None:
            return own
    return False
```

Das Panel schickt die Ansicht als Text (`"areas"`); `ApiCategory` wählt den
Schlüssel daraus. Eine neue Ansicht später: ein Schlüssel, eine Zeile im
Konstruktor, ein Eintrag in `OFFERS`.

<br>

#### 2.4.5 Wer prüft was

| Regel | prüft |
|---|---|
| Name nicht leer, höchstens 50 Zeichen | Item (`rename`, sonst `ErrorRule`) |
| Name unter Geschwistern nur einmal; oben ist „Nicht zugeordnet“ reserviert | `ServiceCategory` |
| nicht in sich selbst oder eine eigene Unterkategorie verschieben | `ServiceCategory` (über `load_ancestors`) |
| Löschen: Unterkategorien rücken eine Ebene hoch, doppelte Namen bekommen „(2)“; Geräte fallen nach „Nicht zugeordnet“ (`SaveLoadAdapterDevice.load_by_category`) | `ServiceCategory` |

<br>

### 2.5 ItemArea und ItemSubArea (Festgelegt)

**Ziel:** Bereiche und Unterbereiche – aufgebaut nach 3.4.1.

- Ein **Bereich** ist ein HA-Bereich: `ItemArea`, nur HA-Member.
- Einen **Unterbereich** gibt es nur im Device Manager: `ItemSubArea`, nur
  DM-Member. Je nach Einstellung `subarea_mode` (2.2) hat er in HA
  zusätzlich einen eigenen Bereich.

Beide liegen in `items/area/` und teilen sich Service, Api, Listener und Sync
(1.8). Heute steckt die Logik in `ha_sync.py`, die Daten in
`store.sub_areas` und `store.sub_area_members`.

```
AreaMemberKey                                      items/area/item_area__member_key.py
    HA:        MemberKey[str]                      NAME
               MemberKeySettable[str | None]       ICON
               MemberKeySettable[str | None]       FLOOR_ID

ItemArea  : Item                                   items/area/item_area.py
    Methoden:  None                                rename(str name)

SubAreaMemberKey                                   items/area/item_sub_area__member_key.py
    DM:        MemberKeySettable[str]              PARENT_ID
               MemberKeySettable[str | None]       HA_AREA_ID
               MemberKey[str]                      NAME
               MemberKeySettable[str | None]       ICON
               MemberKeySettable[str | None]       COLOR
               MemberKeySettable[str | None]       HA_NAME

ItemSubArea  : Item                                items/area/item_sub_area.py
    Getter:    bool                                is_area
               str                                 ha_base_name(str parent_name, EnumSubareaMode mode)
               bool                                is_renamed_in_ha(str current_name)
    Methoden:  None                                rename(str name)

SaveLoadAdapterArea  : SaveLoadAdapter[ItemArea]   items/area/item_area__save_load_adapter.py
    Member:    AreaRegistry                        _area_registry
    Methoden:  ItemArea                            create(str name, str | None icon, str | None floor_id)
               None                                remove(ItemArea area)

SaveLoadAdapterSubArea  : SaveLoadAdapter[ItemSubArea]   items/area/item_sub_area__save_load_adapter.py
    Member:    SourceFile                          _source_file
    Methoden:  list[ItemSubArea]                   load_children(str parent_id)
               ItemSubArea | None                  find_by_ha_area(str ha_area_id)
               ItemSubArea                         create(str parent_id, str name, str | None icon, str | None color)
               None                                remove(ItemSubArea sub_area)

ServiceArea  : Service                             items/area/item_area__service.py
    Member:    SaveLoadAdapterArea                 _save_load_adapter_area
               SaveLoadAdapterSubArea              _save_load_adapter_sub_area
               SaveLoadAdapterFloor                _save_load_adapter_floor
               SaveLoadAdapterDevice               _save_load_adapter_device
               SaveLoadAdapterSettings             _save_load_adapter_settings
    Methoden:  async ItemArea                      create(str name, str | None icon, str | None floor_id)
               async None                          update(str area_id, dict[str, JsonValueType] values)
               async None                          delete(str area_id, bool delete_subs)
               async None                          move(str id, str | None parent_id, dict[str, JsonValueType] values)
               async ItemSubArea                   create_sub(str parent_id, str name, str | None icon, str | None color)
               async None                          update_sub(str sub_area_id, dict[str, JsonValueType] values)
               async None                          delete_sub(str sub_area_id)
               async None                          handle_changed(str ha_area_id)
               async None                          handle_removed(str ha_area_id)

SyncArea  : Sync                                   items/area/item_area__sync.py
    Member:    SaveLoadAdapterArea                 _save_load_adapter_area
               SaveLoadAdapterSubArea              _save_load_adapter_sub_area
               SaveLoadAdapterDevice               _save_load_adapter_device
               SaveLoadAdapterSettings             _save_load_adapter_settings

ApiArea  : Api                                     items/area/item_area__api.py
    Member:    ServiceArea                         _service_area
    Methoden:  async None                          create(Connection connection, Msg msg)
               async None                          update(Connection connection, Msg msg)
               async None                          delete(Connection connection, Msg msg)
               async None                          move(Connection connection, Msg msg)
               async None                          create_sub(Connection connection, Msg msg)
               async None                          update_sub(Connection connection, Msg msg)
               async None                          delete_sub(Connection connection, Msg msg)

ListenerArea  : Listener                           items/area/item_area__listener.py
    Member:    EventBus                            _bus
               ServiceArea                         _service_area
    Methoden:  None                                _on_area_registry_updated(Event event)
```

<br>

#### 2.5.1 Allgemein

- **Hauptbereich** ist jedes `ItemArea`, auf das kein Unterbereich über
  `HA_AREA_ID` zeigt. Auch der HA-Bereich eines Unterbereichs ist ein
  `ItemArea`; das Panel zeigt ihn als Unterbereich.
- **`id`:** `ItemArea` hat die ID des HA-Bereichs. `ItemSubArea` hat in
  allen Modi eine eigene ID (`uuid4().hex`), auch wenn er in HA einen Bereich
  hat. Das Panel spricht einen Unterbereich nur über diese ID an;
  `find_sub_area(any_id)` entfällt. HA-Events kommen mit der ID des
  HA-Bereichs und werden über `find_by_ha_area()` zugeordnet (höchstens ein
  Treffer). Ältere Einträge, deren ID die des HA-Bereichs ist, bleiben
  gültig.
- **Etage:** `FLOOR_ID` setzt man am Hauptbereich. Die HA-Bereiche seiner
  Unterbereiche liegen immer auf derselben Etage; das setzt `SyncArea`
  (ersetzt `_set_children_floor`).
- **Zugehörigkeit der Geräte** steht in allen Modi in
  `DeviceMemberKey.SUB_AREA_ID` (siehe 2.1.3, 2.1.5).
- **Frei setzbar:** `ICON`, `FLOOR_ID` (Bereich); `PARENT_ID`, `HA_AREA_ID`,
  `ICON`, `COLOR`, `HA_NAME` (Unterbereich). Die Folgen in HA (Geräte, Namen,
  Etage) zieht `SyncArea` nach.
- **Umsetzung:** `AreaRegistry`/`AreaEntry` sind Protocols in
  `framework/ha/` (wie bei Floor); `SaveLoadAdapterArea` übersetzt
  `ValueError` von HA in `ErrorSource("ha_rejected")`. Namen prüft
  `checked_name()` aus `framework/naming/`. `ha_base_name()` wirft im Modus
  `label` `ErrorRule("mode_without_area")`; das Trennzeichen ist
  `PREFIX_SEPARATOR` („ · “). `load_children()` sortiert nach Name.
  `create()` des SaveLoadAdapters schreibt keine `None`-Werte; in der Datei
  sind nur `parent_id` und `name` Pflicht.

<br>

#### 2.5.2 Unterbereiche in HA (`SyncArea`)

`SyncArea` vergleicht den Sollzustand aus `ItemSubArea` und den Settings mit
dem Istzustand in HA und gleicht in dieser Reihenfolge an:

0. **Aufräumen:** Fehlt der Hauptbereich oder der eigene HA-Bereich eines
   Unterbereichs (in HA gelöscht, während der Device Manager nicht lief),
   verschwindet der Unterbereich wie bei `handle_removed`; seine Geräte
   verlieren `SUB_AREA_ID`. Sonst legte Schritt 1 einen gelöschten Bereich
   wieder an.
1. **HA-Bereich da oder nicht:** Verlangt der Modus eigene HA-Bereiche
   (`prefixed`, `own_name`), legt er für jeden Unterbereich ohne
   `HA_AREA_ID` einen an (`SaveLoadAdapterArea.create`); sonst löscht er
   vorhandene (`remove`) und setzt `HA_AREA_ID` = `None`.
2. **Name, Icon, Etage** der HA-Bereiche: Name aus `ha_base_name(parent_name,
   mode)` – `prefixed` → „Schlafzimmer · Bett links“, `own_name` → „Bett
   links“ –, bei Gleichheit mit anderen Bereichen mit Zähler; Icon des
   Unterbereichs; Etage des Hauptbereichs. Den geschriebenen Namen merkt er
   sich in `HA_NAME`. Tauschen zwei Unterbereiche ihre Namen, bekommt der
   bisherige Inhaber erst einen vorläufigen Namen („~“), sonst lehnt HA den
   Namen als vergeben ab (heute `rename_two_phase`).
3. **Geräte:** Jedes Gerät mit `SUB_AREA_ID` kommt in den HA-Bereich des
   Unterbereichs, sonst (Label-Modus, ohne eigenen Bereich) in den
   Hauptbereich.

Ein Wechsel des Modus ändert nur den Sollzustand; den Rest erledigt derselbe
Ablauf. Heute steckt das in `async_apply_settings`, `_label_sub_to_area`,
`_area_sub_to_label`, `_sync_area_names` und `_check_members`.

<br>

#### 2.5.3 Umbenennen in HA erkennen

`HA_NAME` ist der Name, den `SyncArea` zuletzt in HA geschrieben hat. Heute
steht er nur im Arbeitsspeicher (`_expected_area_names`) und geht bei einem
Neustart verloren.

`ServiceArea.handle_changed(ha_area_id)` lädt den Unterbereich über
`find_by_ha_area()`. Ist `is_renamed_in_ha(name)` wahr, hat jemand den
Bereich in HA umbenannt (den Modus liest `ServiceArea` über
`SaveLoadAdapterSettings`):

- `prefixed`: Beginnt der neue Name mit „Hauptbereich · “, wird der Rest der
  neue Kurzname (`rename`). Sonst wird der Unterbereich zu einem normalen
  Bereich (Unterbereich löschen, HA-Bereich bleibt).
- `own_name`: Der neue Name wird der Kurzname.

<br>

#### 2.5.4 Aufgaben im `ServiceArea`

- `create(name, icon, floor_id)` – Hauptbereich in HA anlegen; prüft die
  Etage (`SaveLoadAdapterFloor.exists`) und vergibt bei gleichem Namen einen
  Zähler.
- `update(area_id, values)` – Name, Icon, Etage eines Hauptbereichs.
- `delete(area_id, delete_subs)` – Hauptbereich löschen; seine Unterbereiche
  werden gelöscht oder zu Hauptbereichen.
- `move(id, parent_id, values)` – vier Fälle wie heute: Hauptbereich wird
  Unterbereich, Unterbereich bekommt einen anderen Hauptbereich, Unterbereich
  wird Hauptbereich, Hauptbereich wechselt nur die Etage. `values` kennt nur
  `floor_id`; fehlt es, bleibt die Etage (ein Unterbereich, der Hauptbereich
  wird, behält die seines bisherigen Hauptbereichs), `null` = keine Etage.
  `id` ist ein Unterbereich, wenn es ihn gibt, sonst ein Hauptbereich. Wird
  ein Hauptbereich Unterbereich, bekommen seine Geräte dessen `SUB_AREA_ID`
  (sonst verlören sie im Label-Modus ihren Bereich).
- `create_sub(…)`, `update_sub(sub_area_id, values)` – Unterbereich anlegen
  bzw. ändern; den HA-Bereich dazu legt `SyncArea` an.
- `delete_sub(sub_area_id)` – Geräte mit diesem `SUB_AREA_ID` kommen in den
  Hauptbereich (`SaveLoadAdapterDevice.load_by_sub_area`), ein vorhandener
  HA-Bereich wird gelöscht, dann der Unterbereich.
- `handle_changed(ha_area_id)` – siehe 2.5.3.
- `handle_removed(ha_area_id)` – in HA gelöscht: War es der HA-Bereich eines
  Unterbereichs, wird der Unterbereich gelöscht. War es ein Hauptbereich,
  werden seine Unterbereiche mit eigenem HA-Bereich zu normalen Bereichen,
  die übrigen werden gelöscht. Die Geräte verlieren dabei ihr
  `SUB_AREA_ID`.

<br>

#### 2.5.5 Wer prüft was

| Regel | prüft |
|---|---|
| Name nicht leer, höchstens 50 Zeichen | Item (`rename`, sonst `ErrorRule`) |
| Name unter allen HA-Bereichen nur einmal, sonst Zähler „(2)“ | `ServiceArea` (Hauptbereiche), `SyncArea` (HA-Bereiche der Unterbereiche) |
| Unterbereich nur unter einem Hauptbereich; ein Bereich mit Unterbereichen wird kein Unterbereich; nicht in sich selbst | `ServiceArea` |
| Etage existiert | `ServiceArea` (`SaveLoadAdapterFloor.exists`) |

<br>

### 2.6 ItemFloor (Festgelegt)

**Ziel:** Eine Etage aus HA – ein vollständiges Item nach 3.4.1, nur
HA-Member. Heute liest der Prototyp Etagen nur für die Auswahl beim Bereich;
künftig soll der Device Manager Etagen auch anlegen, ändern und löschen.

```
FloorMemberKey                                     items/floor/item_floor__member_key.py
    HA:        MemberKey[str]                      NAME
               MemberKeySettable[str | None]       ICON
               MemberKeySettable[int | None]       LEVEL

ItemFloor  : Item                                  items/floor/item_floor.py
    Methoden:  None                                rename(str name)

SaveLoadAdapterFloor  : SaveLoadAdapter[ItemFloor]   items/floor/item_floor__save_load_adapter.py
    Member:    FloorRegistry                       _floor_registry
    Methoden:  bool                                exists(str floor_id)
               ItemFloor                           create(str name, str | None icon, int | None level)
               None                                remove(ItemFloor floor)

ServiceFloor  : Service                            items/floor/item_floor__service.py
    Member:    SaveLoadAdapterFloor                _save_load_adapter_floor
    Methoden:  async ItemFloor                     create(str name, str | None icon, int | None level)
               async None                          update(str floor_id, dict[str, JsonValueType] values)
               async None                          delete(str floor_id)
               async None                          handle_changed(str floor_id)

ApiFloor  : Api                                    items/floor/item_floor__api.py
    Member:    ServiceFloor                        _service_floor
    Methoden:  async None                          create(Connection connection, Msg msg)
               async None                          update(Connection connection, Msg msg)
               async None                          delete(Connection connection, Msg msg)

ListenerFloor  : Listener                          items/floor/item_floor__listener.py
    Member:    EventBus                            _bus
               ServiceFloor                        _service_floor
    Methoden:  None                                _on_floor_registry_updated(Event event)
```

- **`id`:** die ID der Etage in HA.
- **Name** nicht leer, höchstens 50 Zeichen (`checked_name()` aus
  `framework/naming/`, aufgerufen von `rename` und vorher von `create()`,
  weil HA die ID erst beim Anlegen vergibt); unter allen
  Etagen nur einmal, sonst Zähler (`ServiceFloor`).
- **Löschen:** HA setzt `floor_id` seiner Bereiche selbst auf `None`; die
  HA-Bereiche der Unterbereiche folgen ihrem Hauptbereich über `SyncArea`.
- **`handle_changed(floor_id)`:** Etage in HA geändert oder gelöscht. Die
  Work ist leer; der Rahmen lässt die Syncs laufen und meldet dem Panel die
  Änderung.
- **`ListenerFloor`:** hört über `EventBus` (`hass.bus`, Protocol in
  `framework/ha/`) auf `floor_registry_updated`; Events ohne `floor_id`
  (`reorder`) bleiben unbeachtet.
- **Panel:** Die Befehle `floor/create`, `floor/update`, `floor/delete` sind
  neu; wie das Panel Etagen bearbeitet, wird bei der Umsetzung festgelegt.

<br>

### 2.7 ItemPerson (Festgelegt)

**Ziel:** Eine Person aus HA – aufgebaut nach 3.4.1. Der Device Manager
bearbeitet **nur seine eigenen Daten** zur Person: Farbe und eigenes Icon für
das Personen-Label. Anlegen, Umbenennen, Bild und Löschen bleiben HA
vorbehalten; das Panel öffnet dafür später den Personen-Dialog von HA. Heute
stehen Farbe und Icon in `store.person_colors` / `store.person_icons`.

```
PersonMemberKey                                    items/person/item_person__member_key.py
    HA:        MemberKey[str]                      NAME
               MemberKey[str | None]               PICTURE
               MemberKey[str | None]               ICON
    DM:        MemberKeySettable[str | None]       COLOR
               MemberKeySettable[str | None]       OWN_ICON

ItemPerson  : Item                                 items/person/item_person.py
    Getter:    str | None                          display_icon

SaveLoadAdapterPerson  : SaveLoadAdapter[ItemPerson]   items/person/item_person__save_load_adapter.py
    Member:    StateMachine                        _states
               Callable[[], bool]                  _is_started
               SourceFile                          _source_file
    Getter:    bool                                ready
    Methoden:  bool                                exists(str person_id)
               ItemPerson                          load_or_new(str person_id)
               list[str]                           stored_ids()
               None                                discard(str person_id)

ServicePerson  : Service                           items/person/item_person__service.py
    Member:    SaveLoadAdapterPerson               _save_load_adapter_person
               SaveLoadAdapterDevice               _save_load_adapter_device
    Methoden:  async None                          update(str person_id, dict[str, JsonValueType] values)
               async None                          handle_changed(str person_id)
               async None                          handle_removed(str person_id)

SyncPerson  : Sync                                 items/person/item_person__sync.py
    Member:    SaveLoadAdapterPerson               _save_load_adapter_person
               SaveLoadAdapterDevice               _save_load_adapter_device
               bool                                _done

ApiPerson  : Api                                   items/person/item_person__api.py
    Member:    ServicePerson                       _service_person
    Methoden:  async None                          update(Connection connection, Msg msg)

ListenerPerson  : Listener                         items/person/item_person__listener.py
    Member:    EventBus                            _bus
               ServicePerson                       _service_person
    Methoden:  None                                _on_state_changed(Event event)
```

<br>

#### 2.7.1 Allgemein

- **`id`:** die feste ID der Person in HA (Attribut `id`, bleibt beim
  Umbenennen gleich).
- **Quelle in HA:** die Entitäten `person.*` (`hass.states`), nur lesend. HA
  hat für Personen keine Registry wie für Geräte oder Bereiche; die
  Personenverwaltung von HA (`PersonStorageCollection`) ist kein offizieller
  Teil der Schnittstelle für Integrationen, deshalb schreibt der Device
  Manager dort nichts. `ready` sagt, ob HA fertig gestartet ist und die
  Personen geladen sind.
- **Kein `hass` im SaveLoadAdapter:** Er bekommt `hass.states` als Protocol
  `StateMachine` (mit `State`, beide in `framework/ha/`; HA erfüllt sie
  strukturell) und `is_started` als Funktion (`DeviceManager` übergibt
  `lambda: hass.state is CoreState.running`). So ist er ohne HA testbar;
  beim Veröffentlichen können die Protocols wie `JsonValueType` (3.7) durch
  HAs Typen ersetzt werden. Weitere HA-Teile (z. B. Registries) kommen
  ebenso als Protocol nach `framework/ha/`.
- **ID und Name wie heute:** ID ist das Attribut `id`, sonst die Entitäts-ID;
  Name ist `friendly_name`, sonst die Entitäts-ID. `icon` und
  `entity_picture` gelten nur als nicht leere Strings.
- **Reihenfolge (Variante B, 9):** `ServicePerson`, `SyncPerson`,
  `ApiPerson` und `ListenerPerson` erst nach Device.
- **HA-Member nur lesbar:** `NAME`, `PICTURE`, `ICON` – keine Methoden, keine
  `MemberKeySettable`.
- **Zwei Icons:** `ICON` kommt aus HA, `OWN_ICON` ist unser eigenes.
  `display_icon` liefert das eigene, sonst das aus HA, sonst `None` (das
  Personen-Label nimmt dann `mdi:account`).
- **Eintrag in unserer Datei** nur, wenn Farbe oder eigenes Icon gesetzt
  sind; `load(id)` liefert für jede Person aus HA ein Item, fehlende Werte
  sind `None`.
- **Anlegen, Umbenennen, Bild, Löschen** gibt es im Device Manager nicht. Das
  Panel öffnet dafür den Personen-Dialog von HA (Umsetzung später); die
  Änderungen kommen über `ListenerPerson` zurück.

<br>

#### 2.7.2 Gelöschte Personen

Ohne Aufbewahrungsfrist: Eine neu angelegte Person bekommt in HA eine neue
ID, die alte kommt nie zurück.

- `ServicePerson.handle_removed(id)` – `ListenerPerson` hat das Löschen
  bemerkt: `PERSON_ID` an allen Geräten der Person leeren
  (`SaveLoadAdapterDevice.load_by_person`), unseren Eintrag entfernen
  (`discard(person_id)` – nimmt die ID, weil sich eine gelöschte Person nicht
  mehr als Item laden lässt).
- `SyncPerson` – räumt auf, was gelöscht wurde, während der Device Manager
  nicht lief: Geräte mit unbekannter `PERSON_ID` und Einträge ohne Person
  (`stored_ids()` liefert die IDs aus unserer Datei). Nur wenn `ready` (HA
  fertig gestartet) und mindestens eine Person sichtbar ist, sonst würden
  beim Start alle Zuordnungen verschwinden (heute `_purge_removed_persons`).
  **Nur einmal je Start** (`_done`): Liefe er bei jedem `_run`, löschte er
  die Farbe einer gerade angelegten Person, die HA noch nicht zeigt (2.7.3).
  Spätere Löschungen meldet `ListenerPerson`.

<br>

#### 2.7.3 Aufgaben im `ServicePerson`

- `update(person_id, values)` – Farbe und eigenes Icon setzen. Prüft nicht,
  ob die Person schon als Entität sichtbar ist: Direkt nach dem Anlegen in HA
  fehlt sie dort eventuell noch. Deshalb `load_or_new(person_id)` statt
  `load`: zeigt HA die Person noch nicht, ein Item mit Name = ID, ohne Bild
  und HA-Icon. Sind Farbe und eigenes Icon beide leer, entfernt `save` den
  Eintrag (2.7.1).
- `ApiPerson` nimmt das heutige Format `{person_id, color?, icon?}` an
  (`icon` = `own_icon`; fehlt = unverändert, `""`/`null` = keins).
- `ListenerPerson` hört auf `state_changed`, nur `person.*`: gelöscht →
  `handle_removed`, neu oder Name/Bild/Icon geändert → `handle_changed`; ein
  reiner Ortswechsel bleibt unbeachtet.
- `handle_changed(person_id)` – Person in HA geändert (Name, Bild); die Work
  ist leer, `SyncLabel` benennt das Personen-Label danach um, der Rahmen
  meldet dem Panel die Änderung.
- `handle_removed(person_id)` – siehe 2.7.2.
- **Zuordnen** zu Geräten bleibt bei `ServiceDevice`
  (`set(DeviceMemberKey.PERSON_ID, …)`), weil es das Gerät ändert; ob es die
  Person gibt, prüft es über `SaveLoadAdapterPerson.exists`.

<br>

### 2.8 ItemLabel (Festgelegt)

**Ziel:** Ein Label aus HA – aufgebaut nach 3.4.1. Ein Item für alle Labels:
**normale** Labels legst du an, **gepflegte** Labels legt der Device Manager
selbst für Personen, Kategorien und Unterbereiche an. Ob ein Label gepflegt
ist, wissen nur wir; es steht in den DM-Membern. Heute steckt die Logik in
`managed_labels.py` und den Label-Funktionen von `ha_sync.py`, die Daten in
`store.managed_labels`.

**Enums**

```
EnumManagedLabelKind                               items/label/item_label__enum_managed_label_kind.py
    PERSON
    CATEGORY
    SUB_AREA
```

**Klassenschema**

```
LabelMemberKey                                     items/label/item_label__member_key.py
    HA:        MemberKey[str]                      NAME
               MemberKeySettable[str | None]       ICON
               MemberKeySettable[str | None]       COLOR
               MemberKeySettable[str | None]       DESCRIPTION
    DM:        MemberKey[EnumManagedLabelKind | None]  MANAGED_KIND
               MemberKey[str | None]               MANAGED_TARGET_ID
               MemberKey[bool]                     CREATED

ItemLabel  : Item                                  items/label/item_label.py
    Getter:    bool                                is_managed
               bool                                has_own_description
    Methoden:  None                                rename(str name)
               None                                manage(EnumManagedLabelKind kind, str target_id, bool created)
               None                                release()

LabelWanted  (neu)                                 items/label/item_label__wanted.py
    Member:    EnumManagedLabelKind                kind
               str                                 target_id
               str                                 base_name
               str | None                          icon
               str | None                          color
               frozenset[str]                      device_ids

SaveLoadAdapterLabel  : SaveLoadAdapter[ItemLabel]   items/label/item_label__save_load_adapter.py
    Member:    LabelRegistry                       _label_registry
               SourceFile                          _source_file
    Methoden:  list[ItemLabel]                     load_managed()
               ItemLabel                           create(str name, str | None icon, str | None color, str | None description)
               None                                remove(ItemLabel label)
               None                                discard(str label_id)
               list[str]                           stored_ids()
               tuple[EnumManagedLabelKind, str] | None  stored_target(str label_id)

ServiceLabel  : Service                            items/label/item_label__service.py
    Member:    SaveLoadAdapterLabel                _save_load_adapter_label
               SaveLoadAdapterPerson               _save_load_adapter_person
               SaveLoadAdapterCategory             _save_load_adapter_category
               SaveLoadAdapterSubArea              _save_load_adapter_sub_area
               Notifier                            _notifier
    Methoden:  async ItemLabel                     create(str name, str | None icon, str | None color, str | None description)
               async None                          update(str label_id, dict[str, JsonValueType] values)
               async None                          delete(str label_id)
               async None                          handle_removed(str label_id)

SyncLabel  : Sync                                  items/label/item_label__sync.py
    Member:    SaveLoadAdapterLabel                _save_load_adapter_label
               SaveLoadAdapterDevice               _save_load_adapter_device
               SaveLoadAdapterPerson               _save_load_adapter_person
               SaveLoadAdapterCategory             _save_load_adapter_category
               SaveLoadAdapterSubArea              _save_load_adapter_sub_area
               SaveLoadAdapterSettings             _save_load_adapter_settings
    Methoden:  list[LabelWanted]                   _wanted()

ApiLabel  : Api                                    items/label/item_label__api.py
    Member:    ServiceLabel                        _service_label
    Methoden:  async None                          create(Connection connection, Msg msg)
               async None                          update(Connection connection, Msg msg)
               async None                          delete(Connection connection, Msg msg)

ListenerLabel  : Listener                          items/label/item_label__listener.py
    Member:    ServiceLabel                        _service_label
    Methoden:  None                                _on_label_registry_updated(Event event)
```

<br>

#### 2.8.1 Allgemein

- **`id`:** die ID des Labels in HA.
- **Ein Item für normale und gepflegte Labels:** In HA ist es dasselbe
  Objekt. Gepflegt ist ein Label, wenn `MANAGED_KIND` gesetzt ist
  (`is_managed`); `MANAGED_TARGET_ID` sagt, für wen (Person, Kategorie,
  Unterbereich), `CREATED`, ob wir es angelegt haben. Fehlt unser Eintrag,
  ist es ein normales Label.
- **`manage(…)` und `release()`** statt `set`: Sie setzen die drei DM-Member
  zusammen. `release()` macht aus einem gepflegten Label wieder ein normales
  (übernommene Labels, die wir nicht angelegt haben, werden nicht gelöscht).
- **Unser Dateiabschnitt** hat die Label-ID als Schlüssel:
  `"managed_labels": { "<label_id>": { "managed_kind": "person",
  "managed_target_id": "marc", "created": true } }` (heute Schlüssel
  `"person:<id>"`, Wert die Label-ID). Der Eintrag wird immer als Ganzes
  geschrieben oder entfernt; die DM-Member brauchen deshalb keinen
  Converter. `discard(label_id)` bekommt die ID, weil das Label in HA schon
  weg sein kann; `stored_ids()` liefert alle Einträge, auch verwaiste
  (Aufräumschritt 0 in `SyncLabel`). `create` entfernt einen alten Eintrag
  mit derselben ID.
- **Beschreibung:** Gepflegte Labels tragen „Device Manager: Personenlabel“
  usw. `has_own_description` erkennt den Anfang „Device Manager:“; nur
  solche Beschreibungen überschreibt `SyncLabel`, nie deine eigenen.
- **Schutz:** `ServiceLabel.update` und `delete` lehnen gepflegte Labels ab
  (`ErrorRule`, heute `protected`). `ServiceDevice` und `ServiceEntity`
  lehnen das Hinzufügen gepflegter Labels ab und lassen sie beim Entfernen
  aus. Das Panel zeigt gepflegte Labels nicht in der Label-Ansicht
  (`is_managed`).

<br>

#### 2.8.2 Gepflegte Labels (`SyncLabel`)

`SyncLabel` berechnet selbst, welche gepflegten Labels es geben soll, und
sammelt das Ergebnis in `LabelWanted`. `LabelWanted` ist kein Item, sondern
ein unveränderliches Datenobjekt (`@dataclass(frozen=True)`, C#: `record`):
„So soll das Label aussehen, und diese Geräte sollen es tragen.“ Der Name
folgt dem Schema „Item zuerst“ wie `DeviceMemberKey`, weil die Klasse nicht
von `Item` erbt.

| Label für | gewünscht, wenn … | Name | Icon | Farbe |
|---|---|---|---|---|
| Person | `PERSON_LABELS` an und ein Gerät hat diese `PERSON_ID` | `NAME` der Person | `display_icon`, sonst `mdi:account` | `COLOR` der Person |
| Kategorie | `CATEGORY_LABELS` an, `effective_ha_label(ancestors)` wahr und ein Gerät in ihr oder einer Unterkategorie (die ganze Kette hängt am Gerät) | `NAME` der Kategorie | `ICON` der Kategorie | `effective_color(ancestors, CATEGORY_COLOR)` |
| Unterbereich | `SUBAREA_MODE` = `label` und ein Gerät hat dieses `SUB_AREA_ID` | `NAME` des Unterbereichs | `ICON`, sonst `mdi:texture-box` | `COLOR`, sonst `SUBAREA_COLOR` |

Ablauf in `run()`: `_wanted()` baut die Liste der `LabelWanted` aus Settings,
Geräten, Personen, Kategorien und Unterbereichen; die Items liefern nur ihre
Getter. Dann vergleicht `SyncLabel` mit den vorhandenen gepflegten Labels
(`load_managed()`) und gleicht an wie heute:

0. Aufräumen: Einträge in `managed_labels` ohne Label in HA (gelöscht,
   während der Device Manager nicht lief) still entfernen (`stored_ids()`,
   `discard`); das Label wird in Schritt 3 neu angelegt.
1. Nicht mehr gewünschte Labels von den Geräten nehmen; selbst angelegte
   löschen, übernommene freigeben (`release()`, eigene Beschreibung
   entfernen).
2. Namen vergeben, bei Gleichheit mit anderen Labels mit Zähler; nur selbst
   angelegte werden umbenannt, ein Namenstausch in zwei Schritten (wie
   `SyncArea`). Reihenfolge für die Zähler: Art, Name, ID.
3. Fehlende Labels anlegen (`create`, dann `manage(…, created=True)`).
4. Farbe, Icon und Beschreibung angleichen.
5. Jedes Gerät trägt genau seine gepflegten Labels; normale Labels bleiben
   unberührt.

**Geräte einmal je Lauf laden (0.18.7):** `run()` lädt die vorhandenen Geräte
einmal (`_load_devices()`) und gibt sie an `_wanted`, `_drop` und
`_place_devices` weiter, statt sie in jedem Schritt neu zu lesen.
**Ausnahme:** Löscht `_drop` ein selbst angelegtes Label, nimmt HA es sofort
von allen Geräten; die geladenen Geräte tragen dann noch die alte ID, und
Schritt 5 würde sie zurückschreiben. Deshalb meldet `_drop`, ob es gelöscht
hat, und `run()` lädt die Geräte in dem Fall neu (Test
`test_deleted_label_is_not_written_back_with_new_label`).

<br>

#### 2.8.3 Gepflegtes Label in HA gelöscht

HA kennt kein Veto: Das Label ist sofort weg, auch von allen Geräten. Der
Device Manager stellt den Sollzustand wieder her und sagt es dem Nutzer.

1. `ListenerLabel` bemerkt das Löschen und ruft verzögert
   `ServiceLabel.handle_removed(label_id)` auf.
2. War das Label gepflegt: unseren Eintrag entfernen (`discard`) und über den
   `Notifier` eine HA-Benachrichtigung zeigen, z. B.:
   > **Device Manager: Label wiederhergestellt**
   > Das Label „Marc“ wird vom Device Manager gepflegt (Personen-Label) und
   > wurde deshalb neu angelegt. Wenn du es nicht mehr möchtest, schalte es im
   > Device Manager ab: Einstellungen → Personen als Labels.

   Der Hinweis nennt je nach Art die passende Stelle (Einstellung
   `person_labels`, Häkchen „Als Label in HA“ an der Kategorie,
   Unterbereichs-Modus). Feste ID je Label (`device_manager_label_<id>`):
   eine neue Nachricht ersetzt die alte. Da das Label in HA schon weg ist,
   liest `ServiceLabel` Art und Ziel mit `stored_target(label_id)` aus
   unserem Eintrag und den Namen über `SaveLoadAdapterPerson`,
   `…Category` bzw. `…SubArea`; gibt es das Ziel nicht mehr, steht dessen
   ID in der Nachricht.
3. Im Rahmen legt `SyncLabel` das Label neu an und hängt es wieder an die
   Geräte. Es hat danach eine neue ID in HA.

Für normale Labels gibt es keine Nachricht. Wer ein gepflegtes Label
dauerhaft nicht will, schaltet es im Device Manager ab; eine Sperre aus HA
heraus gibt es nicht.

<br>

#### 2.8.4 Aufgaben im `ServiceLabel`

- `create(name, icon, color, description)` – normales Label in HA anlegen,
  bei gleichem Namen mit Zähler.
- `update(label_id, values)` – Name (`rename`, mit Zähler), Icon, Farbe,
  Beschreibung; nur normale Labels.
- `delete(label_id)` – nur normale Labels; HA entfernt es dabei von allen
  Geräten und Entitäten.
- `handle_removed(label_id)` – siehe 2.8.3.
- **An Geräte und Entitäten hängen** bleibt bei `ServiceDevice` /
  `ServiceEntity` (`add_labels`, `remove_labels`).

| Regel | prüft |
|---|---|
| Name nicht leer, höchstens 50 Zeichen | Item (`rename`, sonst `ErrorRule`) |
| Name unter allen Labels nur einmal, sonst Zähler | `ServiceLabel`, `SyncLabel` (gepflegte) |
| Gepflegte Labels nicht ändern, löschen oder von Hand anhängen | `ServiceLabel`, `ServiceDevice`, `ServiceEntity` |

---

<br>

## 3. Basisklassen und Ableitungen

<br>

### 3.1 SaveLoadAdapter (Festgelegt)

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

```
SaveLoadAdapter[T: Item]  (abstrakt)               framework/save_load_adapter/save_load_adapter.py
    Member:    type[Item]                          _item_class  (Klassenattribut, aus dem Typparameter)
    Getter:    str                                 _item_name   (= _item_class.ITEM_NAME)
    Methoden:  T                                   load(str id)
               list[T]                             load_many(list[str] ids)
               list[T]                             load_all()
               bool                                exists(str id)
               None                                save(T item)
               T                                   _read(str id)
               list[T]                             _read_all()
               None                                _write(T item)
```

**Item-Klasse aus dem Typparameter** (Festgelegt): Wie in C# gibt der
Typparameter an, welche Klasse ein SaveLoadAdapter speichert. Python löscht
`T` zur Laufzeit nicht ganz: bei `class SaveLoadAdapterDevice(SaveLoadAdapter[ItemDevice])`
steht `ItemDevice` in den Basisklassen. `SaveLoadAdapter.__init_subclass__`
liest es beim Anlegen der Unterklasse einmal aus und legt es als
Klassenattribut `_item_class` ab; abstrakte Zwischenstufen mit offenem `T`
(`SaveLoadAdapterDeletable[T, E]`) überspringt es. Damit braucht kein
Adapter eine zusätzliche Zeile; `_item_name` liefert `ITEM_NAME` des Items
(3.4) für Meldungen wie „Gerät … gibt es nicht“.

**Vertrag (Methoden)** (Festgelegt)

| Methode | Aufgabe |
|---|---|
| `load(id) → T` | Item erzeugen und befüllen – in einem Schritt, es gibt nie ein halb gefülltes. Fehlt es, `ErrorNotFound` (1.10). Nur in der Basisklasse: ruft `_read(id)` |
| `load_many(ids) → list[T]` | mehrere Items, ruft `load()` je ID |
| `load_all() → list[T]` | alle Items dieser Art. Nur in der Basisklasse: ruft `_read_all()` |
| `exists(id) → bool` | Gibt es das Item? Für Prüfungen ohne Laden, z. B. ob die Kategorie für ein Gerät existiert; wer mit einem fehlenden Item rechnet, fragt vorher |
| `save(item)` | geänderte Member des Items in ihre Quellen schreiben (Änderungsverfolgung, siehe 1.5). Nur in der Basisklasse, nie überschrieben: ruft `_write(item)`, danach `item.accept_changes()` |

**Speichern als Schablonenmethode** (Festgelegt): `save()` ist der Eingang
von außen (Services, Syncs), `_write()` die interne, abstrakte Methode, die
jeder abgeleitete SaveLoadAdapter umsetzt – er schreibt darin die geänderten
Member je nach Quelle in die HA-Registry bzw. in `SourceFile`. Wirft
`_write` einen Fehler, wird `accept_changes()` nicht erreicht und die
Änderungen bleiben offen. Kein SaveLoadAdapter kann das Bestätigen
vergessen, und `Item` braucht keinen geschützten Zugriff von außen (Pylint
`protected-access`). Gleiches Muster wie der Rahmen `_run` beim Service.
Auf die Platte schreibt `SourceFile` später von selbst (siehe 3.9).

**Laden nach demselben Muster** (Festgelegt): `load()` und `load_all()`
stehen nur in der Basisklasse und rufen die abstrakten `_read(id)` bzw.
`_read_all()`. Wirft dabei ein Converter `TypeError` (falsches JSON in der
Quelle, 3.7), übersetzt die Basisklasse das in
`ErrorSource(code="data_invalid")` mit angehängtem Original-Fehler (1.10).
Kein SaveLoadAdapter kann die Übersetzung vergessen. `load_many()` ruft
`load()` je ID. Fehler beim Schreiben (z. B. `ValueError` von HA →
`ha_rejected`) übersetzt weiter jede Ableitung in `_write()`, weil nur sie
ihre Quelle kennt. Zusätzliche Lademethoden (unten) übersetzen selbst.

**Anlegen und Löschen** (Festgelegt): nicht im Vertrag, weil die Parameter
von `create` je Item verschieden sind und nicht jedes Item alles kann (eine
Person legt nur HA an). Wo es sie gibt, heißen und verhalten sie sich gleich:

| Methode | Bedeutung | gibt es bei |
|---|---|---|
| `create(…) → T` | neues Item in seiner Quelle anlegen, mit fertiger ID | Category, Area, SubArea, Floor, Label; beim Gerät `create_own` |
| `remove(item)` | Item ganz löschen: in HA und unseren Eintrag | Device, Category, Area, SubArea, Floor, Label |
| `discard(item)` | nur **unseren** Eintrag löschen, weil das Objekt in HA schon weg ist | Device, Entity (beide aus `SaveLoadAdapterDeletable`), Person, Label |

**`SaveLoadAdapterDeletable[T: ItemDeletable, E]`** (Festgelegt): Basis der
SaveLoadAdapter für `ItemDeletable` (3.4), heute Device und Entity. `E` ist
der Typ des HA-Eintrags (`DeviceEntry`, `EntityEntry`), damit
`_from_sources` voll typisiert bleibt.

```
SaveLoadAdapterDeletable[T: ItemDeletable, E]  : SaveLoadAdapter[T]  (abstrakt)
                                                   framework/save_load_adapter/save_load_adapter_deletable.py
    Member:    SourceFile                          _source_file
               EnumSourceFileSection               _section
    New:       (SourceFile source_file, EnumSourceFileSection section)
    Methoden:  bool                                exists(str id)                 fertig: in HA oder in unserer Datei
               None                                discard(T item)                  fertig
               bool                                apply_overridden(T item)       abstrakt (für ServiceDeletable)
               T                                   _read(str id)                  fertig; fehlen beide: ErrorNotFound mit _item_name
               list[T]                             _read_all()                    fertig: alle aus HA, dazu die nur in der Datei
               E | None                            _ha_entry(str id)              abstrakt
               dict[str, E]                        _ha_entries()                  abstrakt, nach ID in der Reihenfolge von HA
               T                                   _from_sources(str id, E | None entry, dict | None data)   abstrakt
```

Die Ableitung sagt nur, wie sie einen und alle HA-Einträge holt und wie
daraus ein Item entsteht.

**Info-Behandlung bewusst doppelt** (Festgelegt): Die Info-Behandlung ist
in Gerät und Entität absichtlich doppelt (`apply_overridden`, `ha_info`,
Info-Teil von `_write`, an den Items `set_info`/`reset_info`/
`accept_external_info`, in den Services `handle_info_changed`/
`apply_all_overridden`). Eine gemeinsame Basis erst, wenn ein drittes Item
Infos bekommt (Rule of Three): Ein eigener Baustein hätte drei neue Basen
und Mehrfachvererbung gebraucht und das Ganze schwerer verständlich
gemacht als die Verdopplung, die er spart.

**Zusätzliche Lademethoden** (Festgelegt): Abgeleitete SaveLoadAdapter
dürfen weitere Lademethoden anbieten. Die Vorsilbe sagt, was passiert, wenn
es nichts gibt: `load…` wirft `ErrorNotFound` bzw. liefert eine leere Liste,
`find…` liefert `None` (C#: `Single()` gegenüber `SingleOrDefault()`).

| Muster | liefert | Beispiele |
|---|---|---|
| `load_by_<verweis>(id)` | `list[T]`, alle Items mit diesem Verweis | `load_by_device`, `load_by_category`, `load_by_person` |
| `load_children(parent_id)` / `load_ancestors(id)` | Liste bzw. Kette in einem Baum | Category, SubArea |
| `load_<filter>()` | `list[T]`, alle Items mit einer Eigenschaft | `load_managed` (Label) |
| `load_main()` | das eine Item mit fester ID | Settings |
| `find_by_<verweis>(id)` | `T \| None`, höchstens ein Treffer | `find_by_ha_area` (SubArea) |

Es sind eigene Methoden statt einer `load()` mit verschiedenen IDs, weil
alle IDs Strings sind (keine Überladung nach Typ möglich) und das Ergebnis
verschieden ist (ein Item, eine Liste oder `None`).

<br>

### 3.2 SaveLoadAdapterDevice (Festgelegt)

**Ziel:** Einziger Zugang zu den Quellen für Geräte. Wird von allen Services
genutzt, die Geräte brauchen (`ServiceDevice`, `ServiceCategory`,
`ServicePerson`, Aufbau der Panel-Daten, Label-Abgleich …).

**Quellen (per Injection):** HA-Geräte-Registry, `SourceFile` (Abschnitt
`DEVICES`).

```
SaveLoadAdapterDevice  : SaveLoadAdapterDeletable[ItemDevice, DeviceEntry]   items/device/item_device__save_load_adapter.py
    Member:    DeviceRegistry                      _device_registry
               ConfigEntries                       _config_entries
               str                                 _config_entry_id
               SourceFile                          _source_file
               ConflictGuard                       _conflict_guard
```

- **`ConfigEntries`** (Festgelegt in der Umsetzung): HA nennt am Gerät nur
  die ID des Integrationseintrags (`config_entry_id`; das frühere
  `primary_config_entry` hat HA abgekündigt). Den Namen der
  Integration (`integration_id`, z. B. `hue`) liefert erst
  `config_entries.async_get_entry(id).domain`. Protocols `ConfigEntries` /
  `ConfigEntry` in `framework/ha/`.
- **`_config_entry_id`**: ID unseres eigenen Integrationseintrags; HA legt
  ein Gerät (`create_own`) nur an einem Integrationseintrag an.
- **Gerät nur in unserer Datei** (in HA gelöscht): `exists` = `False`,
  HA-Member leer (`name` = `""`); `load_all()` liefert auch diese.
- **Schlüssel im `ConflictGuard`:** Funktion `conflict_key(device_id)` im
  selben Modul (`"device:<id>"`), auch für `ServiceDevice`.

**Laden**

- `load(id)`, `load_many(ids)`, `load_all()` – HA-Eintrag aus der Registry
  plus unser Eintrag aus `SourceFile` → `ItemDevice` mit allen Membern. Fehlt
  der Eintrag, gelten die Standardwerte (`None`).
- `load_by_merged_into(target_id)` – alle Geräte, die in dieses Ziel
  zusammengefasst sind
- `load_by_category(category_id)` – alle Geräte einer Kategorie (z. B. beim
  Löschen der Kategorie)
- `load_by_sub_area(sub_area_id)` – alle Geräte eines Unterbereichs (z. B.
  beim Löschen des Unterbereichs, in `SyncArea`)
- `load_by_person(person_id)` – alle Geräte einer Person (z. B. wenn die
  Person in HA gelöscht wurde)
- Für die Infos (Quelle `INFO`) ist der SaveLoadAdapter die **Factory** (siehe 3.5): eigenes Gerät →
  `InfoOwn`; fremdes Gerät mit gespeichertem Sollwert → `InfoOverridden`;
  sonst `InfoIntegration`
- Werte aus unserer Datei wandelt beim Laden der `ConverterJson` des Members
  zurück (`from_json`, siehe 3.7)

**Speichern**

- `_write(device)` – aufgerufen von `save(device)` der Basisklasse (3.1);
  nur die geänderten Member (`device.changes(source)` je Quelle), in der
  Reihenfolge aus 1.9 (erst HA, dann unsere Datei); das Bestätigen
  (`accept_changes()`) übernimmt danach `save()`:
  - `HA` → HA-Registry (HA ersetzt dabei den Eintrag, siehe 1.4)
  - `DM` → `source_file.set_values(DEVICES, id, device.changes_json(DM))`,
    nur die geänderten Schlüssel
  - `INFO`: `value` jeder geänderten Info → HA-Registry; bei
    `InfoOverridden` zusätzlich Sollwert und Original → `SourceFile`; wurde
    aus `InfoOverridden` wieder `InfoIntegration`, wird der Schlüssel dort
    entfernt (`source_file.remove_values(DEVICES, id, keys)`). Ist das Gerät
    im `ConflictGuard` aufgegeben, geht nichts davon nach HA.
  - Fehlt das Gerät in HA, wird nur unsere Datei geschrieben.
- Auf die Platte schreibt `save()` nicht; das macht `SourceFile` später
  von selbst (siehe 3.9).

**Anlegen und Löschen**

- `create_own(name, manufacturer, model) → ItemDevice` – eigenes Gerät in HA
  anlegen, liefert das `ItemDevice`
- `remove(device)` – eigenes Gerät in HA löschen
- `discard(device)` – unseren Eintrag endgültig entfernen
  (`source_file.remove_entry(DEVICES, id)`)

<br>

### 3.3 Service und ServiceDevice (Festgelegt)

**ServiceDevice:** Nimmt alle Befehle entgegen, die ausdrücklich ein Gerät
bearbeiten (Aufgaben siehe 2.1). Nutzt `SaveLoadAdapterDevice` und bei
Bedarf weitere SaveLoadAdapter. Lebensdauer: dauerhaft.

**Basisklasse `Service`:** gibt jedem Durchlauf denselben
Rahmen, die abgeleiteten Services schreiben nur die Work (siehe 1.11).

```
Service  (abstrakt)                                framework/service/service.py
    Member:    asyncio.Lock                        _lock
               tuple[Sync, ...]                    _syncs
               Callable[[], None]                  _notify_updated
    Methoden:  async R                             _run[R](Callable[[], Awaitable[R]] work)
```

- `_lock` – einer für alle Services, per Injection (siehe 1.9)
- `_syncs` – dieselbe Liste für alle Services, in fester Reihenfolge, per
  Injection
- `_notify_updated` – löst das Event „device_manager_updated“ aus, per
  Injection (C#: `Action`): `DeviceManager` übergibt
  `lambda: hass.bus.async_fire("device_manager_updated")`, ein Test eine
  zählende Funktion. So bleibt das Framework ohne HA testbar.
- `_run(work)` – der Rahmen: Lock holen → Work → alle Syncs → Event
  „device_manager_updated“ → Lock freigeben. Jede ändernde Methode läuft
  darüber, kein Getter. `_run` liefert das Ergebnis der Work (meist `None`,
  bei `create` das neue Item; C#: `Task<T> RunAsync<T>(Func<Task<T>> work)`).
- `_run_if_changed(work)` – derselbe Rahmen, aber Syncs und Event nur, wenn
  die Work `True` liefert (sie hat etwas geändert). **Festgelegt für
  Ereignis-Handler** (`handle_removed`, `handle_info_changed`,
  `handle_area_changed`), deren Ereignis oft nur das Echo unseres eigenen
  Schreibens ist: Sonst lief je Echo ein voller Abgleich (alle Syncs,
  0,7 s in einer echten Installation), beim Start dutzendfach hintereinander,
  und HA stand. Beim vollen Rahmen bleiben Handler, bei denen die fremde
  Änderung selbst die Syncs braucht (`handle_changed` von Etage, Person,
  Bereich; `handle_returned`, weil eine neue Entität an einem
  zusammengefassten Gerät umgehängt werden muss).
  Zähler bei gleichem Namen: `unique_name()` (`framework/naming/`).
- **Kein `SourceFile`:** Der Service kennt nur SaveLoadAdapter, Lock und
  Syncs. Mit der Datei arbeiten nur die SaveLoadAdapter; auf die Platte
  schreibt sie sich selbst (siehe 3.9).

**`ServiceDeletable[T: ItemDeletable]`** (Festgelegt): Basis der Services
für `ItemDeletable` (3.4), heute Gerät und Entität.

```
ServiceDeletable[T: ItemDeletable]  : Service  (abstrakt)
                                                   framework/service/service_deletable.py
    Member:    Callable[[], datetime]              _now
    Getter:    SaveLoadAdapterDeletable[T, Any]    _save_load_adapter_deletable   abstrakt
    New:       (lock, syncs, notify_updated, now)
    Methoden:  async None                          discard_expired()               fertig
               bool                                _mark_deleted(list[T] items)    Kern von handle_removed
               None                                _restore(T item)                Kern von handle_returned
```

- `discard_expired()` – alle laden; fehlt das Item in HA und ist die Frist
  abgelaufen, `discard`.
- `_mark_deleted(items)` – jedes in HA fehlende Item, das `mark_deleted(now)`
  mit `True` beantwortet, wird gespeichert; `True`, wenn sich etwas
  geändert hat (für `_run_if_changed`).
- `_restore(item)` – meldet `restore()` `True`, wird gespeichert; danach
  `apply_overridden` (Soll gegen Ist, 3.14.3).
- Die Ableitung lädt nur: Gerät `handle_removed(device_id)` mit einem Gerät,
  Entität `handle_removed()` mit allen (HA nennt nur die sichtbare ID);
  `handle_returned` lädt per ID bzw. `load_by_entity_ids`.
- Der SaveLoadAdapter ist ein abstrakter Getter: Die Ableitung hält ihn mit
  vollem Typ (`load_by_merged_into` …) und gibt ihn nur zurück; so gibt es
  keine zweite Referenz.

**HA-Events** gehen an `handle_…`-Methoden des Services ihres Items
(`ServiceDevice.handle_removed()`, `ServicePerson.handle_changed()` …),
aufgerufen von den Listenern (siehe 1.12). Einen eigenen Service nur für
Abgleiche (früher als `ServiceSync` entworfen) gibt es nicht.

**ServicePanel:** liefert alle Daten fürs Panel (heute
`async_build_panel_data()` in `panel_data.py`); ändert nichts (C#:
ViewModel-Builder). Bleibt ein Service, auch wenn es die Syncs nicht nutzt.
`build()` läuft ohne Rahmen, holt sich aber den Lock (`async with
self._lock`), liest alles und gibt ihn wieder frei: Ein Durchlauf wartet
zwischendurch (`await`), ohne Lock könnte das Panel einen halb fertigen
Stand sehen (Work fertig, Syncs noch nicht). Deshalb `async build()` statt
eines Getters – ein Getter kann nicht warten. Dazu gehört auch die
Übersicht der Überschreibungen (heute `overview()` der `OverrideEngine`):
alle Geräte und Entitäten mit `InfoOverridden`, `MERGED_INTO_ID` oder
`DEVICE_PINNED`, je mit Sollwert, Original und Ist-Wert, dazu
`ConflictGuard.given_up`.

```
ServicePanel  : Service                            panel/service_panel.py
    Member:    SaveLoadAdapterDevice               _save_load_adapter_device
               SaveLoadAdapterEntity               _save_load_adapter_entity
               SaveLoadAdapterCategory             _save_load_adapter_category
               SaveLoadAdapterArea                 _save_load_adapter_area
               SaveLoadAdapterSubArea              _save_load_adapter_sub_area
               SaveLoadAdapterFloor                _save_load_adapter_floor
               SaveLoadAdapterLabel                _save_load_adapter_label
               SaveLoadAdapterPerson               _save_load_adapter_person
               SaveLoadAdapterSettings             _save_load_adapter_settings
               ConflictGuard                       _conflict_guard
               str                                 _version
               Callable[[set[str]], Awaitable[dict[str, str]]]   _integration_names
    Methoden:  async dict[str, JsonValueType]      build()
```

`_version` (Versionsnummer der Integration) und `_integration_names`
(domain → Anzeigename, in HA `async_get_integrations`) kommen per Injection.
`overview()` liefert die ⇄-Übersicht (`overrides/overview`), gebildet aus
`InfoOverridden`, `MERGED_INTO_ID` und `DEVICE_PINNED`; `status.active` ist
immer `True`. `overrides/set_active` gibt es nicht mehr. Jede überschriebene
Entität steht genau einmal, als Zeile am Gerät, an dem sie jetzt hängt
(`devices[].entities`), mit `device` und `category` (je Soll, Ist, Original
oder `None`) und `merged` (Gerät durch Zusammenfassen); `entities` nur für
Entitäten ohne Gerät.
`build()` liefert die Struktur von `panel_data.py`, nur ohne Klappzustände
(`collapsed`, `unassigned_collapsed`, siehe 2.2.3). Die Label-Optik
(`as_label`, `label_color`) folgt denselben Regeln wie `SyncLabel`
(`effective_ha_label`, `effective_color`, Standardfarben aus den
Einstellungen).

<br>

### 3.4 Item (Festgelegt)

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
MemberKey[T]                                       framework/item/member_key.py
    Member:    EnumMemberSource                    source
               str                                 name

MemberKeySettable[T]  : MemberKey[T]               framework/item/member_key_settable.py

Item  (abstrakt)                                   framework/item/item.py
    Konstanten: ClassVar[str]                                 ITEM_NAME  (je Item gesetzt, z. B. "Gerät")
    Member:    str                                            id
               dict[MemberKey[object], Member[object]]        _members
    Getter:    T                                              get[T](MemberKey[T] key)
               dict[MemberKey[object], object]                changes(EnumMemberSource source)
               dict[str, JsonValueType]                       changes_json(EnumMemberSource source)
    Methoden:  None                                           set[T](MemberKeySettable[T] key, T value)
               None                                           accept_changes()
               Member[T]                                      _add_member[T](MemberKey[T] key, T start, ConverterJson[T] | None converter)
               Member[T]                                      _member[T](MemberKey[T] key)

ItemDeletable  : Item  (abstrakt)                  framework/item/item_deletable.py
    Konstanten: int                                DELETED_KEEP_DAYS = 30
               MemberKey[datetime | None]          DELETED_AT  (Quelle DM, CONVERTER_JSON_DATETIME_NULLABLE)
    Getter:    bool                                exists
    New:       (str id, bool exists, datetime | None deleted_at)
    Methoden:  bool                                is_expired(datetime now)
               bool                                mark_deleted(datetime now)
               bool                                restore()
```

**`ITEM_NAME`** ist der deutsche Name der Art von Item für Meldungen
(„Gerät“, „Entität“, „Kategorie“, „Bereich“, „Unterbereich“, „Etage“,
„Label“, „Person“, „Einstellungen“). `Item` deklariert ihn nur, jedes
konkrete Item setzt ihn; ein Test prüft, dass alle ihn haben und keiner
doppelt vorkommt. Der SaveLoadAdapter kommt über `_item_class` daran (3.1),
Service und Api über das Item.

**`ItemDeletable`** ist die Basis für Items aus HA, deren Daten bei uns das
Löschen in HA eine Zeit lang überleben (heute `ItemDevice`, `ItemEntity`;
3.4.1 „Gelöscht in HA“). Sie legt im Konstruktor den Member `deleted_at`
an und hält `exists` (kein Member, kommt vom SaveLoadAdapter).

- `DELETED_KEEP_DAYS` steht hier, weil nur diese Klasse die Frist braucht
  (1.1, Konstanten); `Final`, Gerät und Entität haben dieselbe Frist.
- `DELETED_AT` gibt es nur einmal; `DeviceMemberKey.DELETED_AT` und
  `EntityMemberKey.DELETED_AT` verweisen auf dasselbe Objekt, damit Services
  und SaveLoadAdapter weiter über den Schlüssel ihres Items lesen.
- `is_expired(now)`: Frist seit `deleted_at` abgelaufen; `now` wird
  übergeben, damit sich die Frist testen lässt.
- `mark_deleted(now)`: setzt `deleted_at`, ein schon gesetzter erster
  Zeitpunkt bleibt (die Frist verlängert sich nicht); `True`, wenn neu
  markiert.
- `restore()`: setzt `deleted_at` zurück; `True`, wenn es gesetzt war.
- Die Rückgabewerte sagen dem Service, ob gespeichert werden muss.
  Den gemeinsamen Ablauf tragen `SaveLoadAdapterDeletable` (3.1) und
  `ServiceDeletable` (3.3).

**Typisierte Schlüssel** (C#: `DependencyProperty` mit `GetValue()` in WPF)

- **`MemberKey[T]`** beschreibt einen Member: Quelle, Name und Typ. Es ist
  unveränderlich (`@dataclass(frozen=True)`, C#: `record`) und deshalb als
  Schlüssel im Dictionary geeignet. `kw_only=True` macht die Parameter des
  erzeugten Konstruktors keyword-only (1.13, Regel 4). Der Typ `T` wird nicht
  gespeichert, er existiert nur für mypy.

  ```python
  @dataclass(frozen=True, kw_only=True)
  class MemberKey[T]:
      source: EnumMemberSource
      name: str
      _hash: int = field(init=False, repr=False, compare=False)
  ```

  Den Hash berechnet `__post_init__` einmal; `__hash__` gibt ihn nur zurück.
  Schlüssel werden in jedem Durchlauf tausendfach in Dicts nachgeschlagen,
  der von `dataclass` erzeugte Hash rechnete jedes Mal neu (0.18.7:
  `SyncLabel` bei 400 Geräten von 0,035 s auf 0,017 s, zusammen mit dem
  einmaligen Laden der Geräte, 2.8.2). Gleichheit bleibt bei Quelle und
  Name; `MemberKeySettable` erbt den Hash (`eq=False`, sonst erzeugt
  `dataclass` ihn neu).

- **`MemberKeySettable[T]`** (Ableitung von `MemberKey[T]`, ohne eigene
  Felder) kennzeichnet Member **ohne Regeln**: Nur sie nimmt `set(key,
  value)` an. Ob ein Member frei gesetzt werden darf, steht damit im Typ des
  Schlüssels, und mypy meldet einen falschen Aufruf schon beim Prüfen
  (C#: Eigenschaft mit öffentlichem `set` statt `private set`).

  ```python
  @dataclass(frozen=True, kw_only=True, eq=False)
  class MemberKeySettable[T](MemberKey[T]):
      pass
  ```

- **`<Item>MemberKey`** sammelt die Schlüssel eines Items als Konstanten im
  Klassenrumpf, geordnet nach Quelle (HA, DM, Info). Sie ist **keine
  Ableitung** von `MemberKey` (Name siehe 1.6) und ersetzt die früheren
  Enums `EnumMember<Item>Ha` / `Dm` / `Info`:

  ```python
  class DeviceMemberKey:
      AREA_ID: Final = MemberKeySettable[str | None](source=EnumMemberSource.HA,
                                                     name="area_id")
      NAME: Final = MemberKey[str](source=EnumMemberSource.HA,
                                   name="name")
      MANUFACTURER: Final = MemberKey[Info](source=EnumMemberSource.INFO,
                                            name="manufacturer")
  ```

  Der Schlüssel gehört zur Klasse, nicht zu einem Gerät: Es gibt ihn einmal
  für alle Geräte, und SaveLoadAdapter und Services brauchen ihn, ohne ein
  Gerät zu haben.

**Ein Member, zwei Stellen**

- **Im Konstruktor** legt die geerbte Methode `_add_member()` den Member an
  und trägt ihn unter seinem Schlüssel ein. „add“ wie in
  `parser.add_argument()`: anlegen und aufnehmen. Aufruf erst nach
  `super().__init__(id=id)`, weil es `_members` vorher nicht gibt (1.13,
  Regel 3). Der Konstruktor wird vom SaveLoadAdapter aufgerufen; das Befüllen
  zählt nicht als Änderung.

  ```python
  class ItemDevice(Item):
      def __init__(self, *,
                   id: str,
                   area_id: str | None) -> None:
          super().__init__(id=id)
          self._add_member(DeviceMemberKey.AREA_ID,
                           area_id)
  ```

- **Im Dictionary `_members`** liegt das Member-Objekt; ein eigenes Feld je
  Member und ein eigener Getter je Member gibt es nicht.

**Lesen und Ändern**

- **Von außen nur lesbar:** ein Getter für alle Member,
  `device.get(DeviceMemberKey.AREA_ID)` → `str | None`. Er liefert nur den
  **Wert**, nie das Member-Objekt (C#: `T Get<T>(MemberKey<T> key)`).
- **Ändern ohne Regeln:** `device.set(DeviceMemberKey.AREA_ID, "kueche")`,
  nur mit `MemberKeySettable`. `None` leert den Wert; eigene Methoden wie
  `set_area` oder `clear_category` gibt es dafür nicht.
- **Ändern mit Regeln:** über fachliche Methoden des Items (`rename`,
  `enable`, `merge_into` …). Sie gelten für Member, an denen eine Regel
  hängt, die einen anderen Member ändern als ihr Name sagt oder die mehrere
  Member zugleich ändern. `set` wird in abgeleiteten Items **nicht
  überschrieben**: Es bedeutet immer „Wert setzen“, Sonderfälle stehen in
  eigenen, benannten Methoden.
- **Prüfungen später:** Braucht ein frei setzbarer Member einmal eine
  einfache Prüfung (z. B. Länge), kommt sie in den Schlüssel
  (`MemberKeySettable(…, max_length=…)`, C#/WPF: `ValidateValueCallback`),
  nicht in ein überschriebenes `set`.
- **Im Item:** `self._member(key)` liefert den Member mit vollem Typ. Im
  Dictionary liegen die Member als `Member[object]`; `cast` sagt mypy, dass
  der Member den Typ seines Schlüssels hat. Das ist garantiert, weil
  `_add_member()` ihn genau so eingetragen hat. Ein zweiter `cast` steht beim
  Eintragen in `_add_member()`: `Member[T]` ist invariant (es hat `set(T)`),
  `Member[str]` ist für mypy deshalb kein `Member[object]` (C#: `List<string>`
  ist kein `List<object>`).

  ```python
  def get[T](self, key: MemberKey[T]) -> T:
      return self._member(key).value

  def set[T](self,
             key: MemberKeySettable[T],
             value: T) -> None:
      self._member(key).set(value)

  def _member[T](self, key: MemberKey[T]) -> Member[T]:
      return cast(Member[T], self._members[key])
  ```

- **`Member[object]` in der Sammlung:** Eine Sammlung mit gemischten Typen
  kann für jeden Schlüssel keinen eigenen Werttyp festhalten – in C# genauso
  (`Dictionary<MemberKey, IMember>`). `object` statt `Any`: Wer einen Wert
  benutzt, muss ihn prüfen oder umwandeln; `Any` würde die Typprüfung
  abschalten.

**Quellen und Speichern**

- **Die Quelle steckt im Schlüssel** (`key.source`); das Dictionary ist
  deshalb flach. Items ohne HA-Daten oder ohne Infos haben dort keine
  Schlüssel. Eine weitere Quelle wäre nur ein weiterer Enum-Wert.

  | Quelle | Speichern durch den SaveLoadAdapter |
  |---|---|
  | `HA` | `value` → HA-Registry (echte Typen, kein Converter), Parametername = `key.name` |
  | `DM` | `json` des Members → unsere Datei, JSON-Schlüssel = `key.name` |
  | `INFO` | `value` ist eine `Info`; was wohin geht, bestimmt der Info-Typ (siehe 3.5) |

- **`changes(source)`:** die geänderten Member **einer** Quelle,
  `{DeviceMemberKey.AREA_ID: "kueche", …}`; gefiltert nach `key.source`.
  Wird ein Wert geändert und wieder auf den Startwert gesetzt, gilt er nicht
  als geändert.
- **`changes_json(source)`:** dieselben Member als JSON für unsere Datei,
  `{"name": "Lampen", "color": "red"}`; Schlüssel ist `key.name`, Wert
  `member.json` (Converter des Members). Der SaveLoadAdapter gibt das
  unverändert an `source_file.set_values()`; so steht der Converter nur beim
  Member, keine zweite Liste „Schlüssel → Converter“ im Adapter.
- **`accept_changes()`:** ruft `accept()` bei allen Membern auf, der
  aktuelle Wert wird zum neuen Startwert (C#/EF: `AcceptChanges()`). So
  schreibt ein zweites Speichern im selben Durchlauf nichts erneut.
  Öffentlich, weil es von außen kommt; aufgerufen wird es nur von
  `SaveLoadAdapter.save()` (siehe 3.1), nie von Services.
- **Vergleich über Klasse und `id`:** Zwei Items derselben Klasse mit
  derselben `id` gelten als dasselbe (C#: `Equals`/`GetHashCode`
  überschreiben). Die Klasse gehört dazu, damit z. B. ein Bereich und ein
  Unterbereich mit zufällig gleicher ID nicht als gleich gelten.

Abgeleitete Klassen: `ItemDevice`, `ItemSettings`, `ItemEntity`,
`ItemCategory`, `ItemArea`, `ItemSubArea`, `ItemFloor`, `ItemPerson`,
`ItemLabel`.

<br>

#### 3.4.1 Aufbau eines Items (Festgelegt)

Jedes Item folgt derselben Grundlogik wie `ItemDevice`. Jedes neue Item wird
an dieser Liste geprüft:

- **Schlüssel:** eine Klasse `<Item>MemberKey` in
  `items/<item>/item_<item>__member_key.py` mit je Member einer Konstante
  `MemberKey[T]`, geordnet nach Quelle: HA, DM, Info. Member ohne Regeln
  bekommen `MemberKeySettable[T]`.
- **Name:** Klassenattribut `ITEM_NAME` (3.4), z. B. `ITEM_NAME = "Gerät"`.
- **Member:** im Konstruktor je Schlüssel eine Zeile `self._add_member(…)`,
  in derselben Reihenfolge. Kein eigenes Feld je Member.
- **Getter:** Werte liest man über `get(key)` aus `Item`, keinen Getter je
  Member. Eigene Getter gibt es nur für abgeleitete Werte und Prüfungen
  (`display_name`, `disabled`, `exists`, `is_expired(now)`,
  `can_set_info(key)` …).
- **Methoden:** nur für Member mit Regeln (alle anderen über `set(key,
  value)`); sie ändern über `self._member(key).set(…)`; gleiche Namen für
  gleiche Dinge: `add_labels` / `remove_labels`, `set_info` / `reset_info` /
  `accept_external_info` (Parameter `MemberKey[Info]`), `mark_deleted` /
  `restore`, `enable` / `disable`.
- **Gelöscht in HA:** Bleibt die HA-ID beim Wiederkommen gleich, erbt das
  Item von `ItemDeletable` (3.4: `deleted_at`, `is_expired(now)`,
  `mark_deleted`, `restore`); im SaveLoadAdapter `discard()`, im Service
  `handle_removed` / `handle_returned` / `discard_expired()`.
- **Klassen je Item** im Ordner `items/<item>/`: `<Item>MemberKey`, Item,
  SaveLoadAdapter, Service, Api; dazu Listener, wenn HA-Events das Item
  betreffen, und Sync, wenn HA an Daten des Items angeglichen werden muss.
- **Methoden des Services** für Panel-Befehle nehmen Listen von IDs
  (Mehrfachauswahl, eine Work), `handle_…` für HA-Events.

<br>

### 3.5 Info (Festgelegt)

**Ziel:** Eine Information eines Items (z. B. Hersteller eines Geräts) mit
angezeigtem Wert. Den Namen trägt sie nicht selbst – sie liegt als Wert
eines `Member[Info]`, der unter `EnumMemberSource.INFO` angemeldet ist; der
Name ist dessen Schlüssel. Je nachdem, wem der Wert gehört, verhält sie
sich anders – das bildet je eine abgeleitete Klasse ab (Polymorphie statt
Fallunterscheidung). Kleiner Baustein: kein Service, kein SaveLoadAdapter.
Liegt in `items/info/`, weil mehrere Items Infos nutzen: das Gerät
(Hersteller, Modell …) und die Entität (`DEVICE_ID`, `ENTITY_CATEGORY`).

**Unveränderlich** (C#: `record`): Eine Änderung liefert ein **neues**
Objekt, ggf. einer anderen Klasse. Das Item tauscht das Objekt nur aus.

**`Info`** (abstrakte Basisklasse, C#: Interface)

| | Bedeutung |
|---|---|
| `value` | Angezeigter Wert (steht auch in HA) |
| `set_value(value) → Info` | Neues Objekt mit geändertem Wert |
| `can_reset` | Gibt es ein Original, zu dem man zurück kann? Das Panel zeigt „Zurücksetzen“ nur dann (C#: `CanExecute`) |
| `reset() → Info` | Neues Objekt ohne eigene Änderung |

**Abgeleitete Klassen**

| Klasse | Wann | hält | `set_value(v)` liefert | `can_reset` | `reset()` liefert |
|---|---|---|---|---|---|
| `InfoOwn` | eigenes Gerät | `value` | `InfoOwn(v)` | `False` | sich selbst |
| `InfoIntegration` | fremdes Gerät, nicht überschrieben | `value` (von der Integration) | `InfoOverridden(v, original=value)` | `False` | sich selbst |
| `InfoOverridden` | fremdes Gerät, überschrieben | `value` (Sollwert), `original` | `InfoOverridden(v, original)` | `True` | `InfoIntegration(original)` |

**Eigene Geräte haben kein Original:** Alle Werte hat der Nutzer
eingetragen, „Zurücksetzen“ hat dort keine Bedeutung. `InfoOwn.reset()`
liefert sich selbst (der Vertrag der Basisklasse bleibt, niemand prüft den
Typ), das Panel blendet den Knopf über `can_reset` aus. Einen Wert leeren
geht wie überall über `set_value(None)`.

Nur `InfoOverridden` hat zusätzlich `accept_external(new) → Info`: Die
Integration hat den Wert geändert; liefert `InfoOverridden(value, original=new)`.
Ist `new` gleich dem Sollwert (z. B. unsere eigene Änderung, von HA als Event
gemeldet), liefert es sich selbst – es ändert sich nichts.

**Erzeugen:** Die passende Klasse wählt beim Laden der SaveLoadAdapter aus
(Factory-Muster, keine Injection, siehe 3.2): Er liest erst den Eintrag in
HA (Integration und Wert), dann unsere Datei. `InfoOwn` und
`InfoIntegration` entstehen direkt aus dem Wert in HA; nur für
`InfoOverridden` gibt es einen Eintrag in unserer Datei, den
`ConverterJsonInfo` (siehe 3.7) umwandelt.
**Speichern:** Der SaveLoadAdapter
schreibt je nach Klasse – `value` immer nach HA, Sollwert und Original nur
bei `InfoOverridden` zusätzlich in unsere Datei.

<br>

### 3.6 Member (Festgelegt)

**Ziel:** Hält **einen** Member eines Items mit Startwert und aktuellem
Wert – die technische Grundlage der Änderungsverfolgung (siehe 1.5).
**Generisch:** Der Member kennt seinen Typ `T` (Python 3.13: `class
Member[T]`, C#: `Member<T>`). Eine Klasse für alle Quellen; die Quelle ergibt
sich aus seinem Schlüssel `MemberKey` (siehe 3.4).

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
├─ ConverterJsonStrNullable                        framework/converter/converter_json_str_nullable.py
├─ ConverterJsonInt                                framework/converter/converter_json_int.py
├─ ConverterJsonIntNullable                        framework/converter/converter_json_int_nullable.py
├─ ConverterJsonBool                               framework/converter/converter_json_bool.py
├─ ConverterJsonEnum[E: StrEnum]                   framework/converter/converter_json_enum.py
├─ ConverterJsonBoolNullable                       framework/converter/converter_json_bool_nullable.py
├─ ConverterJsonDatetimeNullable                   framework/converter/converter_json_datetime_nullable.py
├─ ConverterJsonFrozenset                          framework/converter/converter_json_frozenset.py
└─ ConverterJsonInfo                               items/info/converter_json_info.py
```

| Klasse | Typ | JSON |
|---|---|---|
| `ConverterJsonStr` | `str` | String |
| `ConverterJsonStrNullable` | `str \| None` | String oder `null` |
| `ConverterJsonInt` | `int` | Ganzzahl (`true`/`false` ungültig, `bool` erbt in Python von `int`) |
| `ConverterJsonIntNullable` | `int \| None` | Ganzzahl oder `null` |
| `ConverterJsonBool` | `bool` | `true`/`false` |
| `ConverterJsonEnum[E]` | ein `StrEnum` | sein String-Wert, z. B. `"prefixed"`; unbekannter Wert ungültig |
| `ConverterJsonBoolNullable` | `bool \| None` | `true`/`false` oder `null` |
| `ConverterJsonDatetimeNullable` | `datetime \| None` | ISO-String, z. B. `"2026-12-10T14:00:00"`, oder `null` |
| `ConverterJsonFrozenset` | `frozenset[str]` | sortierte Liste |
| `ConverterJsonInfo` | `Info` | nur `InfoOverridden`, z. B. `{"value": "Signify", "original": "Philips"}`; andere Info-Klassen ungültig (stehen nicht in unserer Datei, siehe 3.5) |

- **Namen:** Der Name nennt genau den Typ; `T | None` bekommt das Suffix
  `Nullable` (C#: `Nullable<T>`, `T?`). Ein Converter je Typ, weil
  `ConverterJson[T]` invariant ist: `ConverterJson[str | None]` passt nicht
  zu einem Member `str`.
- **Enums:** ein allgemeiner `ConverterJsonEnum[E]` statt einer Klasse je
  Enum. Der Enum-Typ ist feste Einstellung, kein Zustand; die Konstante
  steht im Modul des Enums (`CONVERTER_JSON_ENUM_SUBAREA_MODE =
  ConverterJsonEnum(EnumSubareaMode)`).
- **JSON braucht keine Strings:** JSON kennt `null`, Wahrheitswerte, Zahlen,
  Listen und Objekte. Nur einige Typen werden zu Strings (z. B. `datetime`).
- **`JsonValueType`** steht vorerst als eigener Typ in
  `framework/converter/json_value_type.py`, gleich aufgebaut wie der von HA
  (`homeassistant.util.json`). Grund: HA lässt sich unter Windows nicht
  installieren; so laufen Framework und Tests ohne HA und mypy prüft die
  JSON-Werte. Alle Dateien importieren den Typ nur von dort. **Beim
  Veröffentlichen** wird die Datei zu `from homeassistant.util.json import
  JsonValueType`; ab dann brauchen auch die Tests HA (WSL oder GitHub).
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

SyncPerson  : Sync                                 items/person/item_person__sync.py
    Member:    SaveLoadAdapterPerson               _save_load_adapter_person
               SaveLoadAdapterDevice               _save_load_adapter_device
               bool                                _done

SyncArea  : Sync                                   items/area/item_area__sync.py
    Member:    SaveLoadAdapterArea                 _save_load_adapter_area
               SaveLoadAdapterSubArea              _save_load_adapter_sub_area
               SaveLoadAdapterDevice               _save_load_adapter_device
               SaveLoadAdapterSettings             _save_load_adapter_settings

SyncLabel  : Sync                                  items/label/item_label__sync.py
    Member:    SaveLoadAdapterLabel                _save_load_adapter_label
               SaveLoadAdapterDevice               _save_load_adapter_device
               SaveLoadAdapterPerson               _save_load_adapter_person
               SaveLoadAdapterCategory             _save_load_adapter_category
               SaveLoadAdapterSubArea              _save_load_adapter_sub_area
               SaveLoadAdapterSettings             _save_load_adapter_settings
```

**Festgelegt:** `SyncLabel` berechnet die gewünschten gepflegten Labels
selbst und sammelt sie in `LabelWanted`; die Items liefern nur ihre Getter
(siehe 2.8.2).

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
    DEVICE_TOOLS
```

**Klassenschema**

```
Store  (Protocol)                                  framework/source/store.py
    Methoden:  async dict[str, JsonValueType] | None   async_load()
               None                                    async_delay_save(Callable[[], dict[str, JsonValueType]] data_func, float delay)
               async None                              async_save(dict[str, JsonValueType] data)

SourceFile                                         framework/source/source_file.py
    Member:    Store                                                              _store
               dict[EnumSourceFileSection, dict[str, dict[str, JsonValueType]]]   _data
    Getter:    dict[str, JsonValueType] | None                                    entry(EnumSourceFileSection section, str id)
               dict[str, dict[str, JsonValueType]]                                section(EnumSourceFileSection section)
    Methoden:  None                                                               set_values(EnumSourceFileSection section, str id, dict[str, JsonValueType] values)
               None                                                               remove_values(EnumSourceFileSection section, str id, list[str] keys)
               None                                                               remove_entry(EnumSourceFileSection section, str id)
               async None                                                         load()
               async None                                                         flush()
```

- **`Store` als Protocol** (C#: Interface): genau die drei Methoden von HAs
  `Store`, die `SourceFile` braucht. HAs `Store` und `StoreSourceFile`
  passen strukturell, ohne zu erben; Tests übergeben einen Test-Store. So
  bleibt das Framework ohne HA prüfbar (1.13 Nr. 9: zweite Umsetzung).
- **Kopien beim Lesen:** `entry()` und `section()` liefern Kopien (C#:
  `IReadOnlyDictionary`), damit niemand an `set_values()` vorbei schreibt.
  Fehlt die Datei (erster Start), sind alle Abschnitte leer.
- **Warum es das Objekt gibt:** Mehrere SaveLoadAdapter teilen sich eine Datei, und
  HAs `Store` kann eine Datei nur als Ganzes lesen und schreiben. Einer muss
  die ganze Datei halten – das ist `SourceFile`. So bleibt `load()` der
  SaveLoadAdapter synchron (kein Plattenzugriff).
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
  bleiben. Ein vergessener Member wird so nie still gelöscht. Einzelne
  Schlüssel entfernt nur ausdrücklich `remove_values()` (z. B. eine
  zurückgenommene Überschreibung einer Info).
- **Die Wahrheit liegt im Arbeitsspeicher:** Jede Änderung über
  `set_values()` / `remove_entry()` gilt sofort für alle, die lesen. Die
  Datei auf der Platte ist nur die Sicherung für den nächsten Start.
- **Verzögert schreiben wie HA:** `set_values()` und `remove_entry()` rufen
  `self._store.async_delay_save(lambda: self._data, 10)`. Jede weitere
  Änderung startet die 10 Sekunden neu; geschrieben wird dann einmal der
  aktuelle Gesamtstand (HAs `Store` schreibt sicher über eine temporäre
  Datei). Dieselben 10 Sekunden nimmt HA für seine Registries. Viele
  Änderungen, auch aus mehreren Durchläufen, ergeben so einen Schreibvorgang.
- **Herunterfahren:** Beim Beenden von HA schreibt HA alle ausstehenden
  verzögerten Speichervorgänge sofort (`homeassistant_final_write`), auch
  unsere Datei. `flush()` schreibt sofort und wird nur von
  `DeviceManager.stop()` aufgerufen (Entladen der Integration ohne Neustart).
- **Verlust** ist nur bei einem harten Absturz (z. B. Stromausfall)
  innerhalb dieser 10 Sekunden möglich, genau wie bei den Registries von HA.
  Ein Plattenfehler beim verzögerten Schreiben landet im Log von HA.
- **Kein Rahmen, keine Abhängigkeit:** Weder Service noch Rahmen kennen
  `SourceFile`; nur die SaveLoadAdapter und `DeviceManager` (Start, Stopp).
- **Nur Abweichungen vom Standard:** Ein Item ohne eigene Werte hat keinen
  Eintrag; fehlt er, lädt der SaveLoadAdapter Standardwerte.

**Dateiformat** (Beispiel)

```json
{
  "devices": {
    "a1b2c3": {
      "category_id": "lampen", "person_id": "marc", "sub_area_id": "bett_links",
      "description": "Flur, über der Tür", "merged_into_id": null, "deleted_at": null,
      "manufacturer": { "value": "Signify", "original": "Philips" }
    }
  },
  "entities":       { "7f3e…": { "device_pinned": true, "device_id": { "value": "a1b2c3", "original": "d4e5f6" } } },
  "categories":     { "lampen": { "name": "Lampen", "icon": "mdi:lightbulb", "position": 2, "offer_areas": true } },
  "persons":        { "marc": { "color": "blue", "own_icon": "mdi:account" } },
  "sub_areas":      { "bett_links": { "parent_id": "schlafzimmer", "name": "Bett links", "ha_area_id": "schlafzimmer_bett_links", "ha_name": "Schlafzimmer · Bett links", … } },
  "managed_labels": { "marc": { "managed_kind": "person", "managed_target_id": "marc", "created": true } },
  "settings":       { "main": { "subarea_mode": "prefixed", "person_labels": true, … } }
}
```

| Abschnitt | Besitzer | heute in `store.py` |
|---|---|---|
| `devices` | `SaveLoadAdapterDevice` | `assignments`, `person_assignments`, `sub_area_members`, `device_descriptions`, `overrides.devices`, `overrides.originals.devices` |
| `entities` | `SaveLoadAdapterEntity` | `overrides.entities`, `overrides.originals.entities` |
| `categories` | `SaveLoadAdapterCategory` | `categories` (Liste) |
| `persons` | `SaveLoadAdapterPerson` | `person_colors`, `person_icons` |
| `sub_areas` | `SaveLoadAdapterSubArea` | `sub_areas` |
| `managed_labels` | `SaveLoadAdapterLabel` | `managed_labels` |
| `settings` | `SaveLoadAdapterSettings` | `settings` |
| `device_tools` | keiner (nur aufbewahrt, 3.9.1) | Teile von `overrides` |

Das alte Format wird beim Laden einmalig umgestellt (siehe 3.9.1). Die
Fachlogik des heutigen `DeviceManagerStore` (`category_chain`,
`_check_parent` …) wandert in Items und Services.

<br>

#### 3.9.1 Umstellung vom heutigen Format (Festgelegt)

**Ziel:** Die heutige Datei (Version 1, `store.py`) einmalig ins neue Format
(Version 2) umwandeln, beim ersten Laden nach dem Update.

```
StoreSourceFile  : Store                           framework/source/store_source_file.py
    Member:    HomeAssistant                       _hass
               MigrationVersion2                   _migration
    Methoden:  async dict[str, JsonValueType]      _async_migrate_func(int old_major_version, int old_minor_version, dict[str, JsonValueType] old_data)

MigrationVersion2                                  framework/source/migration_version_2.py
    Member:    DeviceRegistry                      _device_registry
               AreaRegistry                        _area_registry
    Methoden:  dict[str, JsonValueType]            migrate(dict[str, JsonValueType] old_data)
```

**Ablauf**

1. **Versionsnummer:** `StoreSourceFile` arbeitet mit Version 2 (Konstante
   in seinem Modul). `const.STORAGE_VERSION` bleibt bis zum Umschalten 1,
   sonst könnte der alte Code die Datei nicht mehr laden; danach entfällt es.
   `StoreSourceFile` braucht HA und wird nicht im Paket-`__init__`
   exportiert; `MigrationVersion2` bekommt es übergeben (1.13).
2. **Eingebauter Weg von HA:** Lädt `Store` eine Datei mit kleinerer
   Version, ruft er `_async_migrate_func` auf. Dafür gibt es die Ableitung
   `StoreSourceFile` (erbt von HAs `Store`, Name nach 1.6). `SourceFile`
   nutzt sie statt des einfachen `Store`.
3. **Sicherungskopie:** Vor der Umwandlung schreibt `StoreSourceFile` die alte
   Datei einmal unverändert nach `.storage/device_manager.v1_backup`.
4. **Umwandlung:** `MigrationVersion2.migrate(old_data)` – reine Umwandlung
   „altes JSON rein, neues JSON raus“, dadurch mit Beispieldateien testbar,
   ohne HA zu starten. Die Registries braucht sie nur zum Nachschlagen; HA
   lädt sie vor allen Integrationen.
5. **Nur in eine Richtung:** Die alte Version des Device Managers kann die
   neue Datei nicht lesen. Zurück geht es nur über die Sicherungskopie.

**Abbildung alt → neu**

| heute | neu | Hinweis |
|---|---|---|
| `assignments[device]` | `devices[id].category_id` | |
| `person_assignments[device]` | `devices[id].person_id` | |
| `device_descriptions[device]` | `devices[id].description` | |
| `assignments` auf eine nicht mehr vorhandene Kategorie | entfällt | wie heute `async_cleanup` |
| `sub_area_members[device]` (Modi `label` und `none`) | `devices[id].sub_area_id` | in den Bereichs-Modi nicht gelesen (veraltete Einträge) |
| Gerät steht in HA im Bereich eines Unterbereichs (Bereichs-Modi) | `devices[id].sub_area_id` | aus der Geräte-Registry nachschlagen, sonst verschiebt `SyncArea` beim ersten Lauf alle Geräte zurück in den Hauptbereich |
| `overrides.devices[id].attrs` (die sechs Infos) + `originals.devices` | `devices[id].manufacturer` … als `{value, original}` (flach, je Info ein Schlüssel) | nur wenn `overrides.active`; fehlt das Original, gilt `original` = `value` (heute wird es nur gemerkt, wenn der Wert in HA abwich) |
| `overrides.devices[ziel].merge_from` (Liste am Ziel) | `devices[quelle].merged_into_id` | umgedreht: Verweis am Quellgerät; nur wenn `overrides.active` |
| `overrides.entities` + `originals.entities` | `entities[id].device_id` / `entity_category` als `{value, original}` | eigener Eintrag mit `device_id` → `device_pinned: true`; nur wenn `overrides.active` |
| `categories[].parent_id` unbekannt oder im Kreis | Hauptkategorie | wie heute `_repair_tree` |
| `categories` (Liste) | `categories` (nach ID) | `position` = Platz unter den Geschwistern, `offer` → `offer_areas` / `offer_labels` / `offer_persons` |
| `categories[].collapsed`, `unassigned_collapsed` | entfällt | Ansichtszustand, künftig nur im Browser (2.2) |
| `person_colors` + `person_icons` | `persons[id].color` / `own_icon` | |
| `sub_areas` | `sub_areas` | `ha_name` = aktueller Name des HA-Bereichs aus der Registry; alte Einträge ohne `ha_area_id`: `ha_area_id` = Schlüssel |
| `managed_labels["person:marc"] = {label_id, created}` | `managed_labels[label_id] = {managed_kind, managed_target_id, created}` | `person` → `person`, `cat` → `category`, `sub` → `sub_area`; ältere Dateien: auch `person_labels` |
| `settings` | `settings.main` | |
| ganzer Block `overrides`, wenn nicht aktiv | `device_tools` | unverändert, siehe unten |
| alles Übrige aus `overrides`: `imported`, `replaced`, `dt_removed_at`, `active`, `devices[].name` / `custom` / `source`, `entities[].entity_id` / `source`, Sollwerte und Originale von `via_device_id`, `configuration_url`, `entry_type` | `device_tools` | unverändert, siehe unten; diese drei Werte bleiben in HA stehen, werden aber nicht mehr gesteuert |

**Abschnitt `device_tools`:** Der Import aus Device Tools wird den Nutzern
vorerst nicht angeboten (siehe 9). Alles, was nur dazu gehört, wandert
unverändert in den Abschnitt `DEVICE_TOOLS`, als ein Eintrag mit der ID
`overrides` (jeder Abschnitt ist ID → Objekt):

- Ist `overrides.active` = `false`, sind die Überschreibungen noch nicht in
  Kraft (Device Tools steuert diese Werte). Würde man sie umwandeln, wäre
  Überschreiben sofort an (3.14.3), und beide Werkzeuge kämpften
  gegeneinander. Deshalb wandert der ganze Block `overrides` unverändert
  hierher.
- Die Daten zum Umstieg wandern in jedem Fall hierher.
- Kein SaveLoadAdapter liest den Abschnitt. Er bewahrt die Daten, bis über
  einen Import entschieden ist; dann wertet ihn ein Import aus oder er wird
  gelöscht.

<br>

### 3.10 Api (Festgelegt)

**Ziel:** Basisklasse der Eingänge für Panel-Befehle (Regeln siehe 1.12).
Jede abgeleitete Klasse bekommt ihren Service per Injection und hat eine
Methode je WebSocket-Befehl.

```
Connection  (Protocol)                             framework/api/connection.py
    Methoden:  None                                send_result(int msg_id, JsonValueType result)
               None                                send_error(int msg_id, str code, str message)

Api  (abstrakt)                                    framework/api/api.py
    Methoden:  async None                          _answer(Connection connection, Msg msg, Callable[[], Awaitable[JsonValueType]] call)

ApiDevice  : Api                                   items/device/item_device__api.py
    Member:    ServiceDevice                       _service_device
    Methoden:  je heutigem Befehl eine Methode (Connection connection, Msg msg):
               device/assign, device/assign_person, device/set_area, device/set_labels,
               device/create, device/delete, device/merge, device/unmerge,
               device/update_info, device/set_description

ApiPanel  : Api                                    panel/api_panel.py
    Member:    ServicePanel                        _service_panel
    Methoden:  async None                          data(Connection connection, Msg msg)
```

`Connection` ist ein Protocol (C#: Interface) mit den zwei Methoden von HAs
`ActiveConnection`, die `_answer()` braucht; so bleibt die Api ohne HA prüfbar.
`Msg` ist `dict[str, Any]`.

Die Befehle von `ApiDevice` folgen den Methoden von `ServiceDevice`; die
vollständige Liste entsteht bei der Umsetzung.

**Anmeldung der Befehle:** HA verlangt die Anmeldung einmal beim Laden
(`async_setup`), die Api-Objekte entstehen aber erst beim Einrichten
(`async_setup_entry`). Deshalb trägt jede Api-Methode den Decorator
`command(name, schema)` (`framework/api/api_command.py`, wie heute
`_command()`):

```python
class ApiDevice(Api):
    @command("device/set_labels", {"device_ids": list, Optional("add"): list, …})
    async def set_labels(self, connection, msg): …
```

Das Schema bleibt ohne HA: Schlüssel → Typ, ein einfacher Schlüssel ist
Pflicht, `Optional("…")` (eigener Marker in `api_command.py`) darf fehlen,
`| None` erlaubt `null`. Bei der Anmeldung wird daraus `vol.Required` bzw.
`vol.Optional`; fehlt ein Pflichtfeld, antwortet HA mit `invalid_format`.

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
               Callable[[Coroutine[Any, Any, None]], object]   _create_task
               dict[str, asyncio.TimerHandle]      _pending
    Methoden:  None                                start()
               None                                stop()
               None                                _call(Callable[[], Awaitable[None]] call)
               None                                _call_delayed(str key, Callable[[], Awaitable[None]] call)

ListenerDevice  : Listener                         items/device/item_device__listener.py
    Member:    ServiceDevice                       _service_device
    Methoden:  None                                _on_device_registry_updated(Event event)

ListenerSystem  : Listener                         framework/listener/listener_system.py
    Member:    Listen                              _listen_started
               Listen                              _listen_daily
               tuple[Callable[[], Awaitable[None]], ...]   _maintenance
               tuple[Listener, ...]                _listeners
    Methoden:  None                                start()
               None                                stop()
               None                                _on_started()
               None                                _on_daily()
```

`Listen` = `Callable[[Callable[[], None]], Callable[[], None]]` (Rückruf
anmelden, Abmelde-Funktion zurück). `_listen_started` (`async_at_started`),
`_listen_daily` (täglicher Zeitgeber) und `_maintenance`
(`ServiceDevice.discard_expired`, `ServiceEntity.discard_expired`) kommen per
Injection; so hängt das Framework weder von HA noch von `items/` ab. Jeder
Wartungsaufruf läuft als eigener Task, ein Fehler im einen hält den anderen
nicht auf.

- `start()` (abstrakt) meldet die Events an, `stop()` meldet sie ab (beim Entladen)
  und verwirft wartende verzögerte Aufrufe; dafür hält `_unsubscribes` die
  Abmelde-Funktionen von HA, `_pending` die wartenden Aufrufe je Schlüssel.
- `_create_task` startet den Service-Aufruf als Task, per Injection (C#:
  `Func<Task, object>`): `DeviceManager` übergibt `hass.async_create_task`,
  damit HA die Tasks kennt und beim Herunterfahren auf sie wartet; ein Test
  `asyncio.create_task`. Verzögert wird mit `loop.call_later` (wie HAs
  `async_call_later`).
- Member und Methoden von `ListenerArea`, `ListenerFloor`, `ListenerPerson`
  und `ListenerLabel` stehen in 2.5 bis 2.8.

**`ListenerSystem`:** Eingang für alles ohne Item – Start von HA und
täglicher Zeitgeber. Es startet als einziger Listener direkt in
`DeviceManager.start()` und startet die übrigen (`_listeners`) selbst.

- `start()` – meldet sich bei HA an: `async_at_started` (HA fertig
  gestartet; bei laufendem HA, z. B. Neuladen der Integration, sofort) und
  ein täglicher Zeitgeber.
- `_on_started()`:
  1. alle übrigen Listener starten (`listener.start()`),
  2. `await self._service_device.discard_expired()` und
     `await self._service_entity.discard_expired()`.
- **Der erste volle Abgleich ist der Rahmen von `discard_expired()`:** Jeder
  Durchlauf führt alle Syncs aus, auch wenn die Work nichts zu tun hat. Die
  Syncs räumen dabei auch auf, was sich geändert hat, während der Device
  Manager nicht lief (heute `async_sync_all(purge_unknown=True)`).
- **Erst Listener, dann Abgleich:** keine Lücke; Events während des
  Abgleichs warten auf den Lock und laufen danach.
- **Events vor dem Start** hört niemand (keine Merkvariable `_started` wie
  heute); was in der Zeit passiert, holt der erste Abgleich nach.
- `_on_daily()` – dieselben beiden Aufrufe einmal am Tag: abgelaufene Daten
  entfernen, nebenbei alles abgleichen.
- `stop()` – erst alle übrigen Listener abmelden, dann sich selbst.
- **Schutz in `SyncPerson` (`ready`) bleibt:** Die Api ist ab dem
  Einrichten erreichbar; ein Befehl aus dem Panel vor dem Ende des
  HA-Starts führt im Rahmen auch `SyncPerson` aus (siehe 2.7.2).

<br>

### 3.12 DeviceManager (Festgelegt)

**Ziel:** Composition Root – erzeugt beim Einrichten alle dauerhaften
Objekte, verbindet sie per Injection und räumt beim Entladen auf.

```
DeviceManager                                      device_manager.py
    Member:    HomeAssistant                       _hass
               str                                 _config_entry_id
               SourceFile                          _source_file
               tuple[Api, ...]                     _apis
               ListenerSystem | None               _listener_system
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
    manager = DeviceManager(hass=hass, config_entry_id=entry.entry_id)   # für eigene Geräte (3.2)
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
1. Quellen           SourceFile (await load()), HA-Registries, Notifier, ConflictGuard
2. SaveLoadAdapter   SaveLoadAdapterDevice(device_registry, source_file) …
3. Syncs             SyncEntity, SyncPerson, SyncArea, SyncLabel   (Reihenfolge zählt, 1.11)
4. Services          ServiceDevice(lock, syncs, save_load_adapter_device, …) …
5. Eingänge          ApiDevice(service_device) …, ListenerDevice(service_device) …,
                     ListenerSystem(service_device, service_entity, listeners)
6. Listener starten  listener_system.start(); die übrigen startet es, sobald HA fertig ist (3.11)
7. Erster Start      service_category.create_defaults(), wenn keine Kategorien da sind (2.4.1)
```

- Lock und Liste der Syncs legt `DeviceManager` einmal an; alle Services
  bekommen dieselben (1.9, 1.11), zusammen mit `notify_updated`
  (`hass.bus.async_fire(EVENT_UPDATED)`) als TypedDict `_Frame`.
- Aus HA per Injection: `create_task` = `hass.async_create_task`, `now` =
  `dt_util.utcnow`, `is_started` = `hass.state is CoreState.running`,
  `listen_started` = `async_at_started`, `listen_daily` =
  `async_track_time_interval` (1 Tag), Bus = `EventBusHa`. **Jeder Rückruf
  an HA trägt `@callback`**, sonst ruft HA ihn in einem fremden Thread auf
  und `create_task` scheitert; `EventBusHa` und die Hilfen in
  `device_manager.py` erledigen das. Entitäten-Registry = `EntityRegistryHa`:
  HA lehnt `entity_category` als Text ab, die Hülle macht daraus ein
  `EntityCategory`; Items und SaveLoadAdapter bleiben beim Text.
  Geräte-Registry: `devices` wird nur durchlaufen (`Iterable[DeviceEntry]`),
  nachgeschlagen wird über `async_get`; den Zugriff über die ID als
  Verzeichnis hat HA abgekündigt (Warnung im Log, 0.18.5). Ebenso liest
  `_integration_of` am Gerät `config_entry_id`, nicht das abgekündigte
  `primary_config_entry`. `disabled_by` nimmt HA bei Geräten als Text an, also auch als `EnumDeviceEntryDisabler`
  (in HA getestet, 0.18.7).
  `maintenance` = `discard_expired` von
  Gerät und Entität, Versionsnummer aus `async_get_integration`,
  Integrationsnamen aus `async_get_integrations`; `ConflictGuard(5, 30)`.
- `api()` vor `start()` oder nach `stop()` → `KeyError`. `DeviceManager`
  braucht HA und wird erst in Testebene 3 geprüft.
- Behalten werden nur die Objekte, die später noch gebraucht werden: das
  Dateiobjekt, die Apis (für die Befehle, `api()`) und `ListenerSystem`
  (zum Abmelden; es hält die übrigen Listener). Alles andere hängt an ihnen.
- Dependency Injection von Hand, ohne Container (C#: Objekte in
  `Program.cs` selbst mit `new` verbinden statt `services.AddSingleton()`).
  Bei unserer Größe übersichtlicher als ein Container.

**`stop()`:** `listener_system.stop()` meldet alle Listener ab (verzögerte
Aufrufe abbrechen), danach `await source_file.flush()`, damit ausstehende Änderungen
sofort auf die Platte kommen.

**Überschreib-Mechanik:** Die heutige `OverrideEngine` entfällt; ihre Teile
stehen in Item, Info, `SyncEntity` und `ConflictGuard` (siehe 3.14.3). Der
Import von Device Tools ist zurückgestellt (siehe 9).

<br>

### 3.13 Notifier (Festgelegt)

**Ziel:** Nachrichten an den Nutzer als HA-Benachrichtigung (Glocke in der
Seitenleiste, `persistent_notification`). Sie bleibt, bis man sie
wegklickt, auch wenn das Panel nicht offen ist.

```
Notifier  (Protocol)                               framework/notifier/notifier.py
    Methoden:  None                                notify(str notification_id, str title, str message)
               None                                dismiss(str notification_id)

NotifierHa                                         framework/notifier/notifier_ha.py
    Member:    HomeAssistant                       _hass
    Methoden:  None                                notify(str notification_id, str title, str message)
               None                                dismiss(str notification_id)
```

- **Protocol und HA-Klasse:** `Notifier` ist ein Protocol (C#: Interface);
  Services kennen nur dieses. `NotifierHa` erfüllt es, ohne zu erben, und
  ruft `persistent_notification.async_create` / `async_dismiss`. Sie entsteht
  mit der Umstellung (wie `StoreSourceFile`); Tests übergeben einen
  Test-Notifier. So bleiben die Services ohne HA prüfbar.
- **Warum eine eigene Klasse:** Services greifen nicht direkt auf HA zu
  (1.5). Der `Notifier` kapselt die Benachrichtigungen, ähnlich wie
  `SourceFile` die Datei. Er liest und speichert nichts und ist deshalb
  weder Item noch SaveLoadAdapter.
- **Injection:** `DeviceManager` legt ihn in Stufe 1 einmal an und gibt ihn
  den Services, die ihn brauchen (vorerst `ServiceLabel`, siehe 2.8.3).
- **Feste `notification_id`** je Anlass: Eine neue Nachricht zum selben Anlass
  ersetzt die alte, statt sich zu stapeln.


<br>

### 3.14 ConflictGuard und TimestampHistory (Festgelegt)

**Ziel:** Schutz vor einem Hin und Her mit einem anderen Werkzeug, das
dieselben Werte in HA steuert (z. B. Device Tools oder eine Automation): Wir
überschreiben einen Wert, das andere Werkzeug setzt ihn zurück, wir
überschreiben wieder … Ohne Schutz liefe das endlos und belastete HA. Heute
`_fighting()` und `given_up` in `overrides.py`.

```
TimestampHistory                                   framework/timestamp_history/timestamp_history.py
    Member:    int                                 _limit
               float                               _window_seconds
               deque[float]                        _timestamps
    Getter:    bool                                limit_exceeded
    Methoden:  None                                register(float now)
               None                                clear()

ConflictGuard                                      framework/conflict_guard/conflict_guard.py
    Member:    int                                 _limit
               float                               _window_seconds
               dict[str, TimestampHistory]         _histories
               set[str]                            _given_up
    Getter:    frozenset[str]                      given_up
    Methoden:  bool                                register(str target_key)
               bool                                is_given_up(str target_key)
               None                                clear()
```

<br>

#### 3.14.1 TimestampHistory

Allgemeiner Baustein ohne fachliches Wissen: Zeitstempel in einem gleitenden
Zeitfenster sammeln und sagen, ob es zu viele sind (C#: Sliding-Window-
Zähler). Kennt weder Ziel noch Konflikt und ist deshalb auch anderswo
einsetzbar (z. B. Nachrichten drosseln).

- `_timestamps` ist eine Warteschlange (`collections.deque`, C#:
  `Queue<double>`): Neue Zeitstempel kommen hinten dazu, veraltete fallen
  vorne heraus.
- `register(now)` – Zeitstempel anhängen, dann vorne alle entfernen, die
  älter als `_window_seconds` sind.
- `limit_exceeded` – mehr als `_limit` Zeitstempel im Fenster.
- `clear()` – alles vergessen.
- **Die Zeit kommt als Parameter**, damit Tests sie vorgeben können, statt
  zu warten.

<br>

#### 3.14.2 ConflictGuard

Der fachliche Teil: entscheidet, wann ein Ziel aufgegeben wird.

- **Schlüssel** ist Art und ID des Ziels als Text (`"device:<id>"`,
  `"entity:<id>"`). Gespeichert werden je Schlüssel nur die Zeitstempel,
  keine Werte – die stehen weiter im Item (`InfoOverridden`).
- `register(target_key)` – holt die `TimestampHistory` zum Schlüssel (legt
  sie beim ersten Mal an, mit `_limit` = 5 und `_window_seconds` = 30) und
  ruft `register(time.monotonic())`. Ist danach `limit_exceeded`, kommt der
  Schlüssel in `_given_up`. Liefert `False`, wenn das Ziel aufgegeben ist.
- **„Aufgegeben“ gehört dem `ConflictGuard`**, nicht der
  `TimestampHistory`: Das Fenster leert sich von selbst wieder, aufgegeben
  bleibt das Ziel bis zum Neustart der Integration.
- `is_given_up(target_key)` – für die SaveLoadAdapter und `SyncEntity`.
- `given_up` – alle aufgegebenen Schlüssel, für die Übersicht im Panel.

**Einsatz:**

1. `ListenerDevice` / `ListenerEntity` melden eine fremde Änderung an
   `ServiceDevice.handle_info_changed` / `ServiceEntity.handle_info_changed`.
2. Der Service ruft zuerst `register(…)`. Bei `True` weiter wie gewohnt
   (`accept_external_info`, unser Sollwert geht zurück nach HA).
3. Bei `False`: Der fremde Wert bleibt in HA stehen, unser Sollwert bleibt
   in unserer Datei. Der Service zeigt einmalig über den `Notifier` eine
   Nachricht (feste ID `device_manager_conflict_<schlüssel>`), z. B. „Gerät
   ‚Küchenlicht' wird ständig von außen zurückgesetzt – steuert noch ein
   anderes Werkzeug diese Werte?“
4. Für aufgegebene Ziele schreiben `SaveLoadAdapterDevice` /
   `SaveLoadAdapterEntity` nichts nach HA, und `SyncEntity` lässt sie aus.

**Lebensdauer:** Eine Instanz für alle, angelegt von `DeviceManager` in
Stufe 1 und per Injection an `ServiceDevice`, `ServiceEntity`, die beiden
SaveLoadAdapter, `SyncEntity` und `ServicePanel` gegeben. Nur im
Arbeitsspeicher: Nach einem Neustart von HA oder der Integration ist alles
leer, aufgegebene Ziele werden wieder überschrieben.

<br>

#### 3.14.3 Was aus der `OverrideEngine` wird

Die `OverrideEngine` entfällt als Klasse. Ihre Teile:

| heute | im Konzept |
|---|---|
| Sollwerte der Geräteinformationen (`attrs`) | `InfoOverridden` am Gerät (2.1.4, 3.5) |
| Gerät und Kategorie einer Entität | Info-Member der Entität, `DEVICE_PINNED` (2.3) |
| Zusammenfassen (`merge_from`) | `MERGED_INTO_ID`, `SyncEntity` |
| Wache: fremde Änderung → Original, Sollwert zurück | Listener → `accept_external_info` → Rahmen (1.9), danach `apply_overridden` |
| Sollwerte nach dem Start erneut setzen | `ListenerSystem` (`started`) → `apply_all_overridden` von Gerät und Entität |
| Freigabe: Original zurückschreiben | `reset()` am Info |
| verzögertes Speichern (`SAVE_DELAY`) | verzögertes Speichern in `SourceFile` (3.9) |
| Hin-und-her-Schutz (`_fighting`, `given_up`) | `ConflictGuard`, `TimestampHistory` |
| Übersicht `overview()` / `status()` | Ansicht im `ServicePanel` (3.3) |
| Schalter `active`, `release_all`, `_prune`, `absorb_own_devices`, Sperre bei Device-Tools-Einträgen | Umstieg von Device Tools (9) |

Im neuen Konzept ist Überschreiben immer an; zurückgenommen wird je Info
über `reset()`.

**Soll gegen Ist (Festgelegt):** Neben uns schreibt die Integration selbst
in diese Werte, z. B. setzt Shelly beim (Neu-)Laden `device_id` seiner
Entitäten wieder auf sein Gerät. `save()` schreibt nur Geändertes und sieht
das nicht, wenn die Integration das schon bekannte Original setzt. Deshalb
gibt es `apply_overridden(item)` in `SaveLoadAdapterDevice` /
`SaveLoadAdapterEntity`: jede überschriebene Info, deren Wert in HA abweicht,
nach HA schreiben (aufgegebene Ziele ausgenommen). Aufgerufen wird es nur
dort, wo eine Integration gewirkt haben kann: einmal nach dem Start
(`apply_all_overridden`, bevor unsere Listener liefen), bei `update`
(`handle_info_changed`) und bei `create` (`handle_returned`). Eigene
Aktionen im Panel schreiben weiter nur Geändertes.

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
    DEVICE_TOOLS

EnumSubareaMode                                    items/settings/item_settings__enum_subarea_mode.py
    PREFIXED
    OWN_NAME
    LABEL
    NONE

EnumManagedLabelKind                               items/label/item_label__enum_managed_label_kind.py
    PERSON
    CATEGORY
    SUB_AREA
```

<br>

### 4.2 Framework

```
MemberKey[T]                                       framework/item/member_key.py
    Member:    EnumMemberSource                    source
               str                                 name

MemberKeySettable[T]  : MemberKey[T]               framework/item/member_key_settable.py

Item  (abstrakt)                                   framework/item/item.py
    Konstanten: ClassVar[str]                                 ITEM_NAME
    Member:    str                                            id
               dict[MemberKey[object], Member[object]]        _members
    Getter:    T                                              get[T](MemberKey[T] key)
               dict[MemberKey[object], object]                changes(EnumMemberSource source)
               dict[str, JsonValueType]                       changes_json(EnumMemberSource source)
    Methoden:  None                                           set[T](MemberKeySettable[T] key, T value)
               None                                           accept_changes()
               Member[T]                                      _add_member[T](MemberKey[T] key, T start, ConverterJson[T] | None converter)
               Member[T]                                      _member[T](MemberKey[T] key)

ItemDeletable  : Item  (abstrakt)                  framework/item/item_deletable.py
    Konstanten: int                                DELETED_KEEP_DAYS = 30
               MemberKey[datetime | None]          DELETED_AT
    Getter:    bool                                exists
    Methoden:  bool                                is_expired(datetime now)
               bool                                mark_deleted(datetime now)
               bool                                restore()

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
    Member:    type[Item]                          _item_class  (Klassenattribut, aus dem Typparameter)
    Getter:    str                                 _item_name   (= _item_class.ITEM_NAME)
    Methoden:  T                                   load(str id)
               list[T]                             load_many(list[str] ids)
               list[T]                             load_all()
               bool                                exists(str id)
               None                                save(T item)
               T                                   _read(str id)
               list[T]                             _read_all()
               None                                _write(T item)

Service  (abstrakt)                                framework/service/service.py
    Member:    asyncio.Lock                        _lock
               tuple[Sync, ...]                    _syncs
               Callable[[], None]                  _notify_updated
    Methoden:  async R                             _run[R](Callable[[], Awaitable[R]] work)

Sync  (abstrakt)                                   framework/sync/sync.py
    Methoden:  async None                          run()

Connection  (Protocol)                             framework/api/connection.py
    Methoden:  None                                send_result(int msg_id, JsonValueType result)
               None                                send_error(int msg_id, str code, str message)

Api  (abstrakt)                                    framework/api/api.py
    Methoden:  async None                          _answer(Connection connection, Msg msg, Callable[[], Awaitable[JsonValueType]] call)

Listener  (abstrakt)                               framework/listener/listener.py
    Member:    list[Callable[[], None]]            _unsubscribes
               Callable[[Coroutine[Any, Any, None]], object]   _create_task
               dict[str, asyncio.TimerHandle]      _pending
    Methoden:  None                                start()
               None                                stop()
               None                                _call(Callable[[], Awaitable[None]] call)
               None                                _call_delayed(str key, Callable[[], Awaitable[None]] call)

ListenerSystem  : Listener                         framework/listener/listener_system.py
    Member:    ServiceDevice                       _service_device
               ServiceEntity                       _service_entity
               tuple[Listener, ...]                _listeners
    Methoden:  None                                start()
               None                                stop()
               async None                          _on_started()
               async None                          _on_daily()

Store  (Protocol)                                  framework/source/store.py
    Methoden:  async dict[str, JsonValueType] | None   async_load()
               None                                    async_delay_save(Callable[[], dict[str, JsonValueType]] data_func, float delay)
               async None                              async_save(dict[str, JsonValueType] data)

SourceFile                                         framework/source/source_file.py
    Member:    Store                                                              _store
               dict[EnumSourceFileSection, dict[str, dict[str, JsonValueType]]]   _data
    Getter:    dict[str, JsonValueType] | None                                    entry(EnumSourceFileSection section, str id)
               dict[str, dict[str, JsonValueType]]                                section(EnumSourceFileSection section)
    Methoden:  None                                                               set_values(EnumSourceFileSection section, str id, dict[str, JsonValueType] values)
               None                                                               remove_values(EnumSourceFileSection section, str id, list[str] keys)
               None                                                               remove_entry(EnumSourceFileSection section, str id)
               async None                                                         load()
               async None                                                         flush()

StoreSourceFile  : Store                           framework/source/store_source_file.py
    Member:    HomeAssistant                       _hass
               MigrationVersion2                   _migration
    Methoden:  async dict[str, JsonValueType]      _async_migrate_func(int old_major_version, int old_minor_version, dict[str, JsonValueType] old_data)

MigrationVersion2                                  framework/source/migration_version_2.py
    Member:    DeviceRegistry                      _device_registry
               AreaRegistry                        _area_registry
    Methoden:  dict[str, JsonValueType]            migrate(dict[str, JsonValueType] old_data)

Error  (abstrakt)                                  framework/error/error.py
    Member:    str                                 code
               str                                 message

ErrorNotFound   : Error                            framework/error/error_not_found.py
ErrorRule       : Error                            framework/error/error_rule.py
ErrorRelation   : Error                            framework/error/error_relation.py
ErrorSource     : Error                            framework/error/error_source.py

Notifier  (Protocol)                               framework/notifier/notifier.py
    Methoden:  None                                notify(str notification_id, str title, str message)
               None                                dismiss(str notification_id)

NotifierHa                                         framework/notifier/notifier_ha.py
    Member:    HomeAssistant                       _hass
    Methoden:  None                                notify(str notification_id, str title, str message)
               None                                dismiss(str notification_id)

checked_name  (Funktion)                           framework/naming/checked_name.py
               str                                 checked_name(str name)
               Name ohne Leerraum am Rand; leer → ErrorRule("name_empty"),
               mehr als NAME_MAX_LENGTH (50) Zeichen → ErrorRule("name_too_long").
               Für alle Items mit Namen; Funktion, weil manche Namen vor dem Item geprüft werden.

unique_name  (Funktion)                            framework/naming/unique_name.py
               str                                 unique_name(str name, Iterable[str] taken)

TimestampHistory                                   framework/timestamp_history/timestamp_history.py
    Member:    int                                 _limit
               float                               _window_seconds
               deque[float]                        _timestamps
    Getter:    bool                                limit_exceeded
    Methoden:  None                                register(float now)
               None                                clear()

ConflictGuard                                      framework/conflict_guard/conflict_guard.py
    Member:    int                                 _limit
               float                               _window_seconds
               dict[str, TimestampHistory]         _histories
               set[str]                            _given_up
    Getter:    frozenset[str]                      given_up
    Methoden:  bool                                register(str target_key)
               bool                                is_given_up(str target_key)
               None                                clear()
```

<br>

### 4.3 Info

```
Info  (abstrakt)                                   items/info/info.py
    Member:    str | None                          value
    Getter:    bool                                can_reset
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
DeviceMemberKey                                    items/device/item_device__member_key.py
    HA:        MemberKey[str]                      NAME
               MemberKey[str | None]               NAME_BY_USER
               MemberKeySettable[str | None]       AREA_ID
               MemberKey[str | None]               VIA_DEVICE_ID
               MemberKey[str | None]               CONFIGURATION_URL
               MemberKey[frozenset[str]]           LABEL_IDS
               MemberKey[EnumDeviceEntryDisabler | None] DISABLED_BY
               MemberKey[str | None]               INTEGRATION_ID
    DM:        MemberKeySettable[str | None]       CATEGORY_ID
               MemberKey[str | None]               MERGED_INTO_ID
               MemberKeySettable[str | None]       PERSON_ID
               MemberKeySettable[str | None]       SUB_AREA_ID
               MemberKey[datetime | None]          DELETED_AT
               MemberKeySettable[str | None]       DESCRIPTION
    Info:      MemberKey[Info]                     MANUFACTURER
               MemberKey[Info]                     MODEL
               MemberKey[Info]                     MODEL_ID
               MemberKey[Info]                     SW_VERSION
               MemberKey[Info]                     HW_VERSION
               MemberKey[Info]                     SERIAL_NUMBER
               tuple[MemberKey[Info], ...]         INFOS

ItemDevice  : ItemDeletable                        items/device/item_device.py
    Getter:    str | None                          effective_area
               str                                 display_name
               bool                                disabled
               bool                                is_own
               bool                                can_delete
               bool                                can_enable
               bool                                is_merged
               bool                                can_set_info(MemberKey[Info] key)
    Geerbt:    exists, is_expired, mark_deleted, restore (ItemDeletable, 3.4)
    Methoden:  None                                rename(str name)
               None                                reset_name()
               None                                add_labels(frozenset[str] label_ids)
               None                                remove_labels(frozenset[str] label_ids)
               None                                enable()
               None                                disable()
               None                                merge_into(str target_id)
               None                                unmerge()
               None                                set_info(MemberKey[Info] key, str | None value)
               None                                reset_info(MemberKey[Info] key)
               None                                accept_external_info(MemberKey[Info] key, str | None value)

ServiceDevice  : ServiceDeletable[ItemDevice]      items/device/item_device__service.py
    Member:    SaveLoadAdapterDevice               _save_load_adapter_device
               SaveLoadAdapterEntity               _save_load_adapter_entity
               SaveLoadAdapterArea                 _save_load_adapter_area
               SaveLoadAdapterSubArea              _save_load_adapter_sub_area
               SaveLoadAdapterCategory             _save_load_adapter_category
               SaveLoadAdapterPerson               _save_load_adapter_person
               SaveLoadAdapterLabel                _save_load_adapter_label
               ConflictGuard                       _conflict_guard
               Notifier                            _notifier
               Callable[[], datetime]              _now
    Methoden:  async None                          assign_category(list[str] device_ids, str | None category_id)
               async None                          assign_person(list[str] device_ids, str | None person_id)
               async None                          set_area(list[str] device_ids, str | None target)
               async None                          set_labels(list[str] device_ids, frozenset[str] add, frozenset[str] remove)
               async None                          merge(str target_id, list[str] source_ids)
               async None                          unmerge(str source_id)
               async ItemDevice                    create_own(str name, str | None manufacturer, str | None model,
                                                              str | None category_id, str | None area_id,
                                                              str | None person_id, str | None label_id)
               async None                          delete(str device_id)
               async None                          update_info(str device_id, str key, str | None value, bool reset)
               async None                          set_description(str device_id, str | None description)
               async None                          handle_removed(str device_id)
               async None                          handle_returned(str device_id)
               async None                          handle_info_changed(str device_id, list[MemberKey[Info]] keys)
               async None                          handle_area_changed(str device_id)
               async None                          discard_expired()

ApiDevice  : Api                                   items/device/item_device__api.py
    Member:    ServiceDevice                       _service_device
    Methoden:  je heutigem Befehl eine Methode (Connection connection, Msg msg):
               device/assign, device/assign_person, device/set_area, device/set_labels,
               device/create, device/delete, device/merge, device/unmerge,
               device/update_info, device/set_description

ListenerDevice  : Listener                         items/device/item_device__listener.py
    Member:    ServiceDevice                       _service_device
    Methoden:  None                                _on_device_registry_updated(Event event)
```

<br>

### 4.5 Entity

```
EntityMemberKey                                    items/entity/item_entity__member_key.py
    HA:        MemberKey[str]                      ENTITY_ID
               MemberKey[str | None]               NAME
               MemberKey[str | None]               ORIGINAL_NAME
               MemberKey[str | None]               ICON
               MemberKey[str | None]               ORIGINAL_ICON
               MemberKey[frozenset[str]]           LABEL_IDS
               MemberKey[EnumRegistryEntryDisabler | None] DISABLED_BY
               MemberKey[str | None]               HIDDEN_BY
    DM:        MemberKeySettable[bool]             DEVICE_PINNED
               MemberKey[datetime | None]          DELETED_AT
    Info:      MemberKey[Info]                     DEVICE_ID
               MemberKey[Info]                     ENTITY_CATEGORY

ItemEntity  : ItemDeletable                        items/entity/item_entity.py
    Getter:    str | None                          display_name
               str | None                          display_icon
               bool                                disabled
               bool                                hidden
               str | None                          home_device_id
               bool                                can_set_info(MemberKey[Info] key)
    Geerbt:    exists, is_expired, mark_deleted, restore (ItemDeletable, 3.4)
    Methoden:  None                                add_labels(frozenset[str] label_ids)
               None                                remove_labels(frozenset[str] label_ids)
               None                                set_info(MemberKey[Info] key, str | None value)
               None                                reset_info(MemberKey[Info] key)
               None                                accept_external_info(MemberKey[Info] key, str | None value)

SaveLoadAdapterEntity  : SaveLoadAdapterDeletable[ItemEntity, EntityEntry]   items/entity/item_entity__save_load_adapter.py
    Member:    EntityRegistry                      _entity_registry
               SourceFile                          _source_file
               ConflictGuard                       _conflict_guard
    Methoden:  list[ItemEntity]                    load_by_entity_ids(list[str] entity_ids)
               list[ItemEntity]                    load_by_device(str device_id)
               str | None                          ha_info(str id, MemberKey[Info] key)
               None                                discard(ItemEntity entity)

ServiceEntity  : ServiceDeletable[ItemEntity]      items/entity/item_entity__service.py
    Member:    SaveLoadAdapterEntity               _save_load_adapter_entity
               SaveLoadAdapterDevice               _save_load_adapter_device
               SaveLoadAdapterLabel                _save_load_adapter_label
               ConflictGuard                       _conflict_guard
               Notifier                            _notifier
    Methoden:  async None                          move(list[str] entity_ids, str device_id)
               async None                          set_labels(list[str] entity_ids, frozenset[str] add, frozenset[str] remove)
               async None                          handle_removed()
               async None                          handle_returned(str entity_id)
               async None                          handle_info_changed(str entity_id, list[MemberKey[Info]] keys)
               async None                          discard_expired()

ApiEntity  : Api                                   items/entity/item_entity__api.py
    Member:    ServiceEntity                       _service_entity
    Methoden:  async None                          move(Connection connection, Msg msg)
               async None                          set_labels(Connection connection, Msg msg)

ListenerEntity  : Listener                         items/entity/item_entity__listener.py
    Member:    ServiceEntity                       _service_entity
    Methoden:  None                                _on_entity_registry_updated(Event event)
```

<br>

### 4.6 Category

```
CategoryMemberKey                                  items/category/item_category__member_key.py
    DM:        MemberKey[str]                      NAME
               MemberKeySettable[str]              ICON
               MemberKey[str | None]               PARENT_ID
               MemberKeySettable[int]              POSITION
               MemberKeySettable[str | None]       COLOR
               MemberKeySettable[bool | None]      HA_LABEL
               MemberKeySettable[bool | None]      OFFER_AREAS
               MemberKeySettable[bool | None]      OFFER_LABELS
               MemberKeySettable[bool | None]      OFFER_PERSONS
    Gruppen:   frozenset[MemberKeySettable[bool | None]]  OFFERS

ItemCategory  : Item                               items/category/item_category.py
    Getter:    bool                                is_top_level
               bool                                effective_ha_label(tuple[ItemCategory, ...] ancestors)
               str | None                          effective_color(tuple[ItemCategory, ...] ancestors, str | None default)
               bool                                effective_offer(MemberKeySettable[bool | None] key, tuple[ItemCategory, ...] ancestors)
    Methoden:  None                                rename(str name)
               None                                move_to(str | None parent_id, int position)

SaveLoadAdapterCategory  : SaveLoadAdapter[ItemCategory]   items/category/item_category__save_load_adapter.py
    Member:    SourceFile                          _source_file
    Methoden:  list[ItemCategory]                  load_children(str | None parent_id)
               tuple[ItemCategory, ...]            load_ancestors(str category_id)
               ItemCategory                        create(str name, str | None icon, str | None parent_id, int position)
               None                                remove(ItemCategory category)

ServiceCategory  : Service                         items/category/item_category__service.py
    Member:    SaveLoadAdapterCategory             _save_load_adapter_category
               SaveLoadAdapterDevice               _save_load_adapter_device
    Methoden:  async ItemCategory                  create(str name, str | None icon, str | None parent_id, dict[str, JsonValueType] values)
               async ItemCategory                  update(str category_id, dict[str, JsonValueType] values)
               async None                          move(str category_id, str | None parent_id, int | None index)
               async None                          delete(str category_id)
               async None                          create_defaults()

ApiCategory  : Api                                 items/category/item_category__api.py
    Member:    ServiceCategory                     _service_category
    Methoden:  async None                          create(Connection connection, Msg msg)
               async None                          update(Connection connection, Msg msg)
               async None                          move(Connection connection, Msg msg)
               async None                          delete(Connection connection, Msg msg)
```

<br>

### 4.7 Area

```
AreaMemberKey                                      items/area/item_area__member_key.py
    HA:        MemberKey[str]                      NAME
               MemberKeySettable[str | None]       ICON
               MemberKeySettable[str | None]       FLOOR_ID

ItemArea  : Item                                   items/area/item_area.py
    Methoden:  None                                rename(str name)

SubAreaMemberKey                                   items/area/item_sub_area__member_key.py
    DM:        MemberKeySettable[str]              PARENT_ID
               MemberKeySettable[str | None]       HA_AREA_ID
               MemberKey[str]                      NAME
               MemberKeySettable[str | None]       ICON
               MemberKeySettable[str | None]       COLOR
               MemberKeySettable[str | None]       HA_NAME

ItemSubArea  : Item                                items/area/item_sub_area.py
    Getter:    bool                                is_area
               str                                 ha_base_name(str parent_name, EnumSubareaMode mode)
               bool                                is_renamed_in_ha(str current_name)
    Methoden:  None                                rename(str name)

SaveLoadAdapterArea  : SaveLoadAdapter[ItemArea]   items/area/item_area__save_load_adapter.py
    Member:    AreaRegistry                        _area_registry
    Methoden:  ItemArea                            create(str name, str | None icon, str | None floor_id)
               None                                remove(ItemArea area)

SaveLoadAdapterSubArea  : SaveLoadAdapter[ItemSubArea]   items/area/item_sub_area__save_load_adapter.py
    Member:    SourceFile                          _source_file
    Methoden:  list[ItemSubArea]                   load_children(str parent_id)
               ItemSubArea | None                  find_by_ha_area(str ha_area_id)
               ItemSubArea                         create(str parent_id, str name, str | None icon, str | None color)
               None                                remove(ItemSubArea sub_area)

ServiceArea  : Service                             items/area/item_area__service.py
    Member:    SaveLoadAdapterArea                 _save_load_adapter_area
               SaveLoadAdapterSubArea              _save_load_adapter_sub_area
               SaveLoadAdapterFloor                _save_load_adapter_floor
               SaveLoadAdapterDevice               _save_load_adapter_device
               SaveLoadAdapterSettings             _save_load_adapter_settings
    Methoden:  async ItemArea                      create(str name, str | None icon, str | None floor_id)
               async None                          update(str area_id, dict[str, JsonValueType] values)
               async None                          delete(str area_id, bool delete_subs)
               async None                          move(str id, str | None parent_id, dict[str, JsonValueType] values)
               async ItemSubArea                   create_sub(str parent_id, str name, str | None icon, str | None color)
               async None                          update_sub(str sub_area_id, dict[str, JsonValueType] values)
               async None                          delete_sub(str sub_area_id)
               async None                          handle_changed(str ha_area_id)
               async None                          handle_removed(str ha_area_id)

SyncArea  : Sync                                   items/area/item_area__sync.py
    Member:    SaveLoadAdapterArea                 _save_load_adapter_area
               SaveLoadAdapterSubArea              _save_load_adapter_sub_area
               SaveLoadAdapterDevice               _save_load_adapter_device
               SaveLoadAdapterSettings             _save_load_adapter_settings

ApiArea  : Api                                     items/area/item_area__api.py
    Member:    ServiceArea                         _service_area
    Methoden:  async None                          create(Connection connection, Msg msg)
               async None                          update(Connection connection, Msg msg)
               async None                          delete(Connection connection, Msg msg)
               async None                          move(Connection connection, Msg msg)
               async None                          create_sub(Connection connection, Msg msg)
               async None                          update_sub(Connection connection, Msg msg)
               async None                          delete_sub(Connection connection, Msg msg)

ListenerArea  : Listener                           items/area/item_area__listener.py
    Member:    EventBus                            _bus
               ServiceArea                         _service_area
    Methoden:  None                                _on_area_registry_updated(Event event)
```

<br>

### 4.8 Floor

```
FloorMemberKey                                     items/floor/item_floor__member_key.py
    HA:        MemberKey[str]                      NAME
               MemberKeySettable[str | None]       ICON
               MemberKeySettable[int | None]       LEVEL

ItemFloor  : Item                                  items/floor/item_floor.py
    Methoden:  None                                rename(str name)

SaveLoadAdapterFloor  : SaveLoadAdapter[ItemFloor]   items/floor/item_floor__save_load_adapter.py
    Member:    FloorRegistry                       _floor_registry
    Methoden:  bool                                exists(str floor_id)
               ItemFloor                           create(str name, str | None icon, int | None level)
               None                                remove(ItemFloor floor)

ServiceFloor  : Service                            items/floor/item_floor__service.py
    Member:    SaveLoadAdapterFloor                _save_load_adapter_floor
    Methoden:  async ItemFloor                     create(str name, str | None icon, int | None level)
               async None                          update(str floor_id, dict[str, JsonValueType] values)
               async None                          delete(str floor_id)
               async None                          handle_changed(str floor_id)

ApiFloor  : Api                                    items/floor/item_floor__api.py
    Member:    ServiceFloor                        _service_floor
    Methoden:  async None                          create(Connection connection, Msg msg)
               async None                          update(Connection connection, Msg msg)
               async None                          delete(Connection connection, Msg msg)

ListenerFloor  : Listener                          items/floor/item_floor__listener.py
    Member:    EventBus                            _bus
               ServiceFloor                        _service_floor
    Methoden:  None                                _on_floor_registry_updated(Event event)
```

<br>

### 4.9 Person

```
PersonMemberKey                                    items/person/item_person__member_key.py
    HA:        MemberKey[str]                      NAME
               MemberKey[str | None]               PICTURE
               MemberKey[str | None]               ICON
    DM:        MemberKeySettable[str | None]       COLOR
               MemberKeySettable[str | None]       OWN_ICON

ItemPerson  : Item                                 items/person/item_person.py
    Getter:    str | None                          display_icon

SaveLoadAdapterPerson  : SaveLoadAdapter[ItemPerson]   items/person/item_person__save_load_adapter.py
    Member:    StateMachine                        _states
               Callable[[], bool]                  _is_started
               SourceFile                          _source_file
    Getter:    bool                                ready
    Methoden:  bool                                exists(str person_id)
               ItemPerson                          load_or_new(str person_id)
               list[str]                           stored_ids()
               None                                discard(str person_id)

ServicePerson  : Service                           items/person/item_person__service.py
    Member:    SaveLoadAdapterPerson               _save_load_adapter_person
               SaveLoadAdapterDevice               _save_load_adapter_device
    Methoden:  async None                          update(str person_id, dict[str, JsonValueType] values)
               async None                          handle_changed(str person_id)
               async None                          handle_removed(str person_id)

SyncPerson  : Sync                                 items/person/item_person__sync.py
    Member:    SaveLoadAdapterPerson               _save_load_adapter_person
               SaveLoadAdapterDevice               _save_load_adapter_device
               bool                                _done

ApiPerson  : Api                                   items/person/item_person__api.py
    Member:    ServicePerson                       _service_person
    Methoden:  async None                          update(Connection connection, Msg msg)

ListenerPerson  : Listener                         items/person/item_person__listener.py
    Member:    EventBus                            _bus
               ServicePerson                       _service_person
    Methoden:  None                                _on_state_changed(Event event)
```

<br>

### 4.10 Label

```
LabelMemberKey                                     items/label/item_label__member_key.py
    HA:        MemberKey[str]                      NAME
               MemberKeySettable[str | None]       ICON
               MemberKeySettable[str | None]       COLOR
               MemberKeySettable[str | None]       DESCRIPTION
    DM:        MemberKey[EnumManagedLabelKind | None]  MANAGED_KIND
               MemberKey[str | None]               MANAGED_TARGET_ID
               MemberKey[bool]                     CREATED

ItemLabel  : Item                                  items/label/item_label.py
    Getter:    bool                                is_managed
               bool                                has_own_description
    Methoden:  None                                rename(str name)
               None                                manage(EnumManagedLabelKind kind, str target_id, bool created)
               None                                release()

LabelWanted  (neu)                                 items/label/item_label__wanted.py
    Member:    EnumManagedLabelKind                kind
               str                                 target_id
               str                                 base_name
               str | None                          icon
               str | None                          color
               frozenset[str]                      device_ids

SaveLoadAdapterLabel  : SaveLoadAdapter[ItemLabel]   items/label/item_label__save_load_adapter.py
    Member:    LabelRegistry                       _label_registry
               SourceFile                          _source_file
    Methoden:  list[ItemLabel]                     load_managed()
               ItemLabel                           create(str name, str | None icon, str | None color, str | None description)
               None                                remove(ItemLabel label)
               None                                discard(str label_id)
               list[str]                           stored_ids()
               tuple[EnumManagedLabelKind, str] | None  stored_target(str label_id)

ServiceLabel  : Service                            items/label/item_label__service.py
    Member:    SaveLoadAdapterLabel                _save_load_adapter_label
               SaveLoadAdapterPerson               _save_load_adapter_person
               SaveLoadAdapterCategory             _save_load_adapter_category
               SaveLoadAdapterSubArea              _save_load_adapter_sub_area
               Notifier                            _notifier
    Methoden:  async ItemLabel                     create(str name, str | None icon, str | None color, str | None description)
               async None                          update(str label_id, dict[str, JsonValueType] values)
               async None                          delete(str label_id)
               async None                          handle_removed(str label_id)

SyncLabel  : Sync                                  items/label/item_label__sync.py
    Member:    SaveLoadAdapterLabel                _save_load_adapter_label
               SaveLoadAdapterDevice               _save_load_adapter_device
               SaveLoadAdapterPerson               _save_load_adapter_person
               SaveLoadAdapterCategory             _save_load_adapter_category
               SaveLoadAdapterSubArea              _save_load_adapter_sub_area
               SaveLoadAdapterSettings             _save_load_adapter_settings
    Methoden:  list[LabelWanted]                   _wanted()

ApiLabel  : Api                                    items/label/item_label__api.py
    Member:    ServiceLabel                        _service_label
    Methoden:  async None                          create(Connection connection, Msg msg)
               async None                          update(Connection connection, Msg msg)
               async None                          delete(Connection connection, Msg msg)

ListenerLabel  : Listener                          items/label/item_label__listener.py
    Member:    ServiceLabel                        _service_label
    Methoden:  None                                _on_label_registry_updated(Event event)
```

<br>

### 4.11 Syncs und Services ohne Item

```
SyncEntity  : Sync                                 items/entity/item_entity__sync.py
    Member:    SaveLoadAdapterEntity               _save_load_adapter_entity
               SaveLoadAdapterDevice               _save_load_adapter_device
               ConflictGuard                       _conflict_guard

SyncPerson  : Sync                                 items/person/item_person__sync.py
    Member:    SaveLoadAdapterPerson               _save_load_adapter_person
               SaveLoadAdapterDevice               _save_load_adapter_device
               bool                                _done

SyncArea  : Sync                                   items/area/item_area__sync.py
    Member:    SaveLoadAdapterArea                 _save_load_adapter_area
               SaveLoadAdapterSubArea              _save_load_adapter_sub_area
               SaveLoadAdapterDevice               _save_load_adapter_device
               SaveLoadAdapterSettings             _save_load_adapter_settings

SyncLabel  : Sync                                  items/label/item_label__sync.py
    Member:    SaveLoadAdapterLabel                _save_load_adapter_label
               SaveLoadAdapterDevice               _save_load_adapter_device
               SaveLoadAdapterPerson               _save_load_adapter_person
               SaveLoadAdapterCategory             _save_load_adapter_category
               SaveLoadAdapterSubArea              _save_load_adapter_sub_area
               SaveLoadAdapterSettings             _save_load_adapter_settings

ServicePanel  : Service                            panel/service_panel.py
    Member:    SaveLoadAdapterDevice               _save_load_adapter_device
               SaveLoadAdapterEntity               _save_load_adapter_entity
               SaveLoadAdapterCategory             _save_load_adapter_category
               SaveLoadAdapterArea                 _save_load_adapter_area
               SaveLoadAdapterSubArea              _save_load_adapter_sub_area
               SaveLoadAdapterFloor                _save_load_adapter_floor
               SaveLoadAdapterLabel                _save_load_adapter_label
               SaveLoadAdapterPerson               _save_load_adapter_person
               SaveLoadAdapterSettings             _save_load_adapter_settings
               ConflictGuard                       _conflict_guard
    Methoden:  async dict[str, JsonValueType]      build()

ApiPanel  : Api                                    panel/api_panel.py
    Member:    ServicePanel                        _service_panel
    Methoden:  async None                          data(Connection connection, Msg msg)
```

<br>

### 4.12 Settings

```
SettingsMemberKey                                  items/settings/item_settings__member_key.py
    DM:        MemberKeySettable[EnumSubareaMode]  SUBAREA_MODE
               MemberKeySettable[str | None]       SUBAREA_COLOR
               MemberKeySettable[bool]             PERSON_LABELS
               MemberKeySettable[bool]             CATEGORY_LABELS
               MemberKeySettable[str | None]       CATEGORY_COLOR
               MemberKeySettable[bool]             SHOW_COUNTS

ItemSettings  : Item                               items/settings/item_settings.py
    Getter:    bool                                subareas_are_areas

SaveLoadAdapterSettings  : SaveLoadAdapter[ItemSettings]   items/settings/item_settings__save_load_adapter.py
    Member:    SourceFile                          _source_file
    Methoden:  ItemSettings                        load_main()

ServiceSettings  : Service                         items/settings/item_settings__service.py
    Member:    SaveLoadAdapterSettings             _save_load_adapter_settings
               SaveLoadAdapterSubArea              _save_load_adapter_sub_area
               SaveLoadAdapterLabel                _save_load_adapter_label
               SaveLoadAdapterDevice               _save_load_adapter_device
               SaveLoadAdapterArea                 _save_load_adapter_area
    Getter:    list[str]                           preview(dict[str, JsonValueType] values)
    Methoden:  async ItemSettings                  update(dict[str, JsonValueType] values)

ApiSettings  : Api                                 items/settings/item_settings__api.py
    Member:    ServiceSettings                     _service_settings
    Methoden:  async None                          preview(Connection connection, Msg msg)
               async None                          update(Connection connection, Msg msg)
```

<br>

### 4.13 Composition Root

```
DeviceManager                                      device_manager.py
    Member:    HomeAssistant                       _hass
               str                                 _config_entry_id
               SourceFile                          _source_file
               tuple[Api, ...]                     _apis
               ListenerSystem | None               _listener_system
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
   unsere Datei, ein Abschnitt je SaveLoadAdapter; auf die Platte schreibt
   sie sich verzögert selbst, wie HA seine Registries (siehe 3.9).
4. ~~**Settings**~~ **Festgelegt:** normales Item mit fester ID `"main"`,
   Umwandeln der Unterbereiche durch `SyncArea`, Zustände der Ansicht nur im
   Browser (siehe 2.2).
5. ~~**Ordner außerhalb von `items/`**~~ **Festgelegt:** `DeviceManager`
   liegt neben `__init__.py`; Bausteine ohne Item bekommen einen Ordner
   neben `items/`, benannt nach der Sache (`panel/`, siehe 1.8).
6. ~~**Regel für Konstruktoren**~~ **Festgelegt:** neun Regeln, u. a.
   `super().__init__` zuerst, nur Schlüsselwort-Parameter, Felder nur im
   Konstruktor, jedes Feld mit Typ (siehe 1.13).
7. ~~**Migrationsweg**~~ **Teilweise festgelegt:** Umstellung des
   Speicherformats siehe 3.9.1; Import aus Device Tools wird vorerst nicht
   angeboten, Rest zurückgestellt (siehe 9, „Migration und Umstieg von
   Device Tools“).
8. ~~**Teststrategie**~~ **Festgelegt** (siehe 1.14, wird beim ersten Item
   überprüft): was getestet wird (Regeln der Items, Info-Wechsel,
   Converter hin und zurück, Anmeldung der Member, Rahmen und Syncs) und
   welche Prüfwerkzeuge verpflichtend laufen (`mypy`/`pyright` für Typen und
   `Final`, Pylint für Felder außerhalb des Konstruktors, `pycodestyle` für
   die Ausrichtung der Parameter, `ruff check` für den übrigen Stil).

Alle Items sind beschrieben: Device, Settings, Entity, Category, Area mit
Unterbereichen, Floor, Person und Label (2.1–2.8).

---

<br>

## 9. Für später

Themen, die bewusst zurückgestellt sind. Sie werden erst entschieden, wenn
das Grundkonzept steht.

<br>

### Migration und Umstieg von Device Tools

**Status:** Zurückgestellt. Der Import aus Device Tools wird den Nutzern
vorerst **nicht angeboten**. Die Vorbereitung im Quellcode darf bleiben; die
Daten dazu bewahrt der Abschnitt `device_tools` (3.9.1).

**Stand heute:**
- **Import-Assistent** im Panel (Bestandsaufnahme von Device Tools, Import,
  Erkennung des Neustarts nach dem Entfernen über `BOOT_KEY`).
- **Überschreib-Mechanik** (`OverrideEngine`): im neuen Konzept
  eingeordnet (3.14.3). Offen für den Umstieg bleiben der Schalter `active`,
  `release_all` (alle Originale zurückschreiben, evtl. später als „Alles
  zurücksetzen“ vor dem Deinstallieren), `_prune`, `absorb_own_devices` und
  die Sperre bei Einträgen von Device Tools.
- **Daten zum Umstieg** in unserer Datei: unverändert im Abschnitt
  `device_tools`, ebenso nicht aktive Überschreibungen (3.9.1).
- **Umstellung des Speicherformats:** festgelegt (3.9.1).
- ~~**Umbau vom heutigen Code**~~ **Festgelegt:** daneben neu aufbauen, am
  Ende auf einmal umschalten (Variante A):
  1. Neuer Code in `framework/`, `items/`, `panel/`, `device_manager.py`
     neben den heutigen Dateien; die Integration läuft bis zum Umschalten
     mit dem alten Code weiter.
  2. Reihenfolge, jeweils mit Tests (1.14): Framework → Category (erstes
     Item, prüft Framework und Teststrategie) → Settings, Person, Floor,
     Area mit SubArea, Device, Entity, Label → Syncs, `ServicePanel`,
     `DeviceManager`, `MigrationVersion2`.
     Braucht ein Service den SaveLoadAdapter eines anderen Items (z. B.
     `ServiceCategory` den `SaveLoadAdapterDevice`), entsteht er erst nach
     diesem Item; vorher nur Item und eigener SaveLoadAdapter. Kein halber
     Service, kein Ersatz-Protocol nur für die Reihenfolge.
  3. Umschalten: `__init__.py` startet `DeviceManager`, die alten Dateien
     (`store.py`, `ha_sync.py`, `managed_labels.py`, `overrides.py`,
     `api.py`, `panel_data.py` …) werden gelöscht; beim ersten Start stellt
     3.9.1 die Datei um.
  4. Das Frontend bleibt dabei unverändert: gleiche Namen der WebSocket-Befehle,
     `ServicePanel.build()` liefert dieselbe Datenstruktur wie heute
     `panel_data.py`. Neue Befehle (z. B. `floor/*`) kommen danach.
     Ausnahmen: Klappzustand der Kategorien ins `localStorage` (2.2.3).
     Ohne Gegenstück im neuen Code und deshalb beim Umschalten im Frontend
     auszublenden: Schalter „Überschreiben ein/aus“ der ⇄-Übersicht
     (`overrides/set_active`) und Import-Assistent (`device_tools/*`), weil
     der Import vorerst nicht angeboten wird (siehe oben).
  Schrittweise ginge nicht sauber, weil die Datei auf einmal von Version 1
  auf 2 umgestellt wird und `ha_sync.py` / `managed_labels.py` über alle
  Items greifen.

**Zu entscheiden:**
- Ob und wann ein Import aus Device Tools doch angeboten wird; dann wertet er
  den Abschnitt `device_tools` aus, sonst wird dieser gelöscht.
- Davon abhängig: Ordner für den Import (1.8) und sein Einbau in
  `DeviceManager` (3.12).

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
  umschreiben in `merged_into_id` je Quelle (festgelegt in 3.9.1,
  `MigrationVersion2`).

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

<br>

### Tests

- **Automatische Prüfung auf GitHub** (GitHub Actions): `mypy`, `pylint`,
  `ruff check` und `pytest` bei jedem Push, sobald das Projekt veröffentlicht
  wird (siehe 1.14).
