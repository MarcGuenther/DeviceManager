# Device Manager

Eigene Geräteverwaltung für Home Assistant mit eigenem Eintrag in der Seitenleiste:
Geräte nach eigenen Kategorien, Bereichen, Labels und Personen ordnen, eigene Geräte
anlegen, Geräteinformationen überschreiben und Geräte zusammenfassen.

Links stehen alle Geräte als Baum, rechts erscheint die Seite des angeklickten Geräts.
Die Oberfläche gibt es nur auf Deutsch, und nur Administratoren sehen sie.

> **Achtung – vor dem ersten Einsatz ein Backup anlegen.** Der Device Manager ändert
> Bereiche, Labels, Geräte und Entitäten direkt in Home Assistant
> (Einstellungen → System → Backups).

**Inhalt:** [Funktionen](#funktionen) · [Installation](#installation) · [Updates](#updates) ·
[Bedienung](#bedienung) · [Einstellungen](#einstellungen) ·
[Was wird wo gespeichert?](#was-wird-wo-gespeichert) · [Bekannte Grenzen](#bekannte-grenzen) ·
[Hilfe bei Problemen](#hilfe-bei-problemen)

## Funktionen

**Ordnen**

- **Kategorien:** eigene Hauptsortierung als beliebig tiefer Baum, die es nur im Device
  Manager gibt; auf Wunsch erscheinen Kategorien in Home Assistant als Labels.
- **Bereiche** von Home Assistant, nach Etagen gegliedert: anlegen, bearbeiten, löschen
  und umhängen. Dazu eine Ebene **Unterbereiche**, z. B. „Schlafzimmer · Bett links“.
- **Labels** von Home Assistant: anlegen, bearbeiten (Name, Farbe, Icon, Beschreibung),
  löschen und **Geräten wie einzelnen Entitäten** zuordnen.
- **Personen:** anlegen, Farbe und Icon vergeben und Geräte zuordnen, höchstens eine Person
  je Gerät. Jede Person mit Geräten erscheint in Home Assistant als Label.

**Geräte bearbeiten**

- **Eigene Geräte** anlegen und löschen, z. B. für etwas, das keine Integration kennt; bei
  ihnen lassen sich auch „Verbunden über“ und der Gerätetyp (Gerät oder Dienst) festlegen.
- **Geräteinformationen überschreiben:** Name, Hersteller, Modell, Modell-ID, Firmware,
  Hardware-Version, Seriennummer und Konfigurations-URL; der ursprüngliche Wert lässt sich
  wiederherstellen.
- **Beschreibung:** eine eigene Notiz zu jedem Gerät.
- **Geräte zusammenfassen:** Alle Entitäten eines Geräts wandern zu einem anderen, auch
  solche, die erst später dazukommen. Das lässt sich wieder trennen.
- **Entitäten umhängen:** einzelne Entitäten einem anderen Gerät zuordnen.
- **Kategorie einer Entität ändern:** Konfiguration, Diagnose oder keine, wie auf der
  Geräteseite von Home Assistant.

**Überblick**

- **Geräteseite** mit Geräteinformation, Entitäten samt aktuellem Zustand, zugehörigen
  Automationen, Skripten und Szenen und der Aktivität der letzten 3 Tage.
- **Tabs** für geöffnete Geräte.
- **Übersicht der Überschreibungen:** überschriebene Geräteinformationen (außer dem Namen)
  und Entitäten mit ursprünglichem und gesetztem Wert, dazu eigene und zusammengefasste Geräte.

## Installation

### Über den Marketplace

1. In Home Assistant **Einstellungen → Marketplace** öffnen und oben rechts
   **Add from link** wählen.
2. `https://github.com/MarcGuenther/DeviceManager` eintragen und hinzufügen. Der Marketplace
   zeigt beim ersten Mal einen Hinweis zu den Risiken und verlangt eine Anmeldung bei GitHub.
3. **Device Manager** in der Liste öffnen, installieren und Home Assistant neu starten.
4. Weiter mit [Einrichten](#einrichten).

### Über HACS

Für ältere Versionen von Home Assistant, die noch keinen Marketplace haben, aber
[HACS](https://hacs.xyz):

1. HACS öffnen, oben rechts im Menü mit den drei Punkten **Custom repositories**
   wählen.
2. `https://github.com/MarcGuenther/DeviceManager` mit dem Typ **Integration** hinzufügen.
3. **Device Manager** herunterladen und Home Assistant neu starten.
4. Weiter mit [Einrichten](#einrichten).

### Von Hand

1. Zugriff auf den Konfigurationsordner von Home Assistant herstellen, z. B. über
   **Samba share**. Unter Windows liegt er dann unter `\\<IP-von-Home-Assistant>\config`.
2. Dieses Repository herunterladen (**Code → Download ZIP**) und daraus den Ordner
   `custom_components/device_manager` nach `config/custom_components/` kopieren. Fehlt
   `custom_components` dort, den Ordner anlegen.
3. Prüfen, dass es `config/custom_components/device_manager/manifest.json` gibt.
4. Home Assistant neu starten und weiter mit [Einrichten](#einrichten).

### Einrichten

1. **Einstellungen → Geräte & Dienste → Integration hinzufügen** wählen, nach
   **Device Manager** suchen und bestätigen. Angaben sind nicht nötig.
2. Die Seite im Browser neu laden (Strg + F5). In der Seitenleiste steht jetzt
   **Device Manager**.

Zum Anfang gibt es die Kategorien „Geräte“, „Hilfsgeräte“ und „Integrationen“. Sie lassen
sich umbenennen und löschen wie jede andere; alle Geräte stehen zunächst unter
„Nicht zugeordnet“.

## Updates

- **Im Device Manager:** Der Update-Knopf oben rechts zeigt einen Punkt, wenn eine neue
  Version bereitsteht. Ein Klick sucht nach der neuesten Version, installiert sie und
  **startet Home Assistant ohne weitere Rückfrage neu**. Abbrechen geht nur, solange noch
  gesucht wird; ohne neue Version passiert nichts.
- **In Home Assistant:** wie jedes andere Update unter **Einstellungen**, danach Home
  Assistant neu starten.
- **Von Hand installiert:** den Ordner `device_manager` durch den neuen ersetzen und Home
  Assistant neu starten. Der Update-Knopf funktioniert dann nicht.

Ein Klick auf Logo oder Name oben links öffnet die Seite des Device Managers im
Marketplace bzw. in HACS.

## Bedienung

### Ansichten und Baum

Oben links lässt sich die Gruppierung wechseln: **Kategorien**, **Bereiche**, **Labels** oder
**Personen**. Daneben legt der Knopf mit dem Plus eine neue Kategorie, einen Bereich, ein
Label oder eine Person an. Geräte ohne Zuordnung stehen unten unter „Nicht zugeordnet“,
„Ohne Bereich“, „Ohne Label“ bzw. „Ohne Person“.

Kategorien, Bereiche, Labels und Personen haben rechts ein Plus-Menü, einen Stift zum
Bearbeiten und, außer bei Personen, einen Papierkorb zum Löschen. Der Pfeil vor einem
Gerät klappt seine Entitäten auf; ein Klick auf eine Entität öffnet ihren Dialog von Home
Assistant.

### Geräte zuordnen

- **Ziehen:** ein Gerät auf eine Gruppe ziehen.
- **„Verschieben nach …“:** der Pfeil rechts am Gerät (Kategorien, Bereiche, Personen).
- **„Geräte hinzufügen …“** im Plus-Menü eines Bereichs, Labels oder einer Person: mehrere
  Geräte aus einer Liste wählen. Dort stehen nur Geräte aus Kategorien, bei denen im Dialog
  „Kategorie bearbeiten“ unter **„Geräte anbieten für …“** ein Haken gesetzt ist.
- **Mehrere Geräte:** Strg-Klick markiert einzelne, Umschalt-Klick alle dazwischen. Markierte
  Geräte zieht man gemeinsam; Escape hebt die Markierung auf.

Nach jeder Zuordnung bietet die Meldung unten einige Sekunden lang **„Rückgängig“**.

### Kategorien und Bereiche umhängen

- **Kategorie:** auf die Mitte einer anderen gezogen wird sie deren Unterkategorie, an den
  oberen oder unteren Rand gezogen steht sie davor oder dahinter. Dasselbe geht im Dialog über
  „Übergeordnete Kategorie“.
- **Bereich:** auf einen anderen Bereich gezogen wird er dessen Unterbereich, auf eine Etage
  oder „Ohne Etage“ gezogen ein eigenständiger Bereich dort. Dasselbe geht im Dialog über
  „Hauptbereich“ und „Etage“.

Beim Löschen einer Kategorie rücken ihre Unterkategorien eine Ebene nach oben, ihre Geräte
stehen danach unter „Nicht zugeordnet“.

### Labels an Geräten und Entitäten

In der Ansicht **Labels** steht ein Gerät unter jedem seiner Labels.

- Auf ein Label ziehen fügt es hinzu, mit gedrückter Umschalttaste wird vom bisherigen Label
  dorthin verschoben. Auf „Ohne Label“ ziehen entfernt das Label, unter dem gezogen wurde.
  Das gilt für Geräte und für Entitäten.
- Das Plus an einem Gerät oder einer Entität öffnet **„Labels zuordnen …“** mit allen Labels
  zum Anhaken.
- **„Entitäten zuordnen …“** im Plus-Menü eines Geräts, das unter einem Label steht, zeigt
  seine Entitäten zum Anhaken für dieses Label.

Grau steht ein Gerät unter einem Label, wenn nur Entitäten davon das Label tragen.

### Geräteseite

Ein Klick auf ein Gerät öffnet rechts seine Seite in einem Tab. Der Gerätename führt zur
Geräteseite von Home Assistant.

Der Stift an der Karte **Geräteinformation** öffnet „Geräteinformation bearbeiten“:

- Ein geänderter Wert ersetzt den der Integration, auch wenn sie ihn später neu setzt. Das
  Zeichen ⇄ im Dialog zeigt, dass ein Wert überschrieben ist.
- Der Knopf ↺ im Feld stellt den Wert der Integration wieder her.
- Der Zauberstab im Feld „Name“ bildet den Namen aus Hersteller und Modell, sobald beide
  ausgefüllt sind.
- „Beschreibung“ ist eine eigene Notiz; sie erscheint nur im Device Manager.
- „Konfigurations-URL“ ist bei allen Geräten änderbar und erscheint auf der Karte als Link
  „Öffnen“. Sie beginnt mit `http://`, `https://` oder `homeassistant://`; leer heißt kein Link.
- „Verbunden über“ und „Gerätetyp“ gibt es im Dialog nur bei [eigenen Geräten](#eigene-geräte).

### Eigene Geräte

**„Neues Gerät anlegen …“** im Plus-Menü einer Gruppe legt ein Gerät in Home Assistant an und
ordnet es gleich dieser Gruppe zu. Es hat zunächst keine Entitäten; sie lassen sich von
anderen Geräten darauf ziehen.

- **Gerätetyp:** „Gerät“ oder „Dienst“, z. B. für einen Wetterdienst; wählbar beim Anlegen und
  später in „Geräteinformation bearbeiten“.
- **Verbunden über:** das Gerät, über das dieses erreichbar ist, z. B. eine Bridge; wählbar in
  „Geräteinformation bearbeiten“. Wird das verbundene Gerät gelöscht, ist die Angabe wieder leer.

Bei Geräten anderer Integrationen legt beides die Integration fest.

Der Papierkorb auf der Geräteseite löscht ein eigenes Gerät. Seine Entitäten kehren zu ihrem
ursprünglichen Gerät zurück. Rückgängig machen lässt sich das nicht.

### Geräte zusammenfassen und trennen

Ein Gerät auf ein anderes ziehen und bestätigen: Alle Entitäten gehören danach zum Zielgerät.
Das leere Gerät bleibt in Home Assistant bestehen und verschwindet nur aus dem Baum.

Zum **Trennen** die Übersicht der Überschreibungen (⇄) öffnen und unter „Leere Geräte“ auf
**„Trennen“** klicken. Entitäten, die einzeln umgehängt wurden, bleiben dabei, wo sie sind.

### Entitäten umhängen und ihre Kategorie ändern

- **Anderes Gerät:** die Entität aus dem aufgeklappten Baum oder von der Geräteseite auf ein
  Gerät im Baum ziehen. Im Baum lassen sich mehrere mit Strg- oder Umschalt-Klick markieren.
  Das Zeichen ⇄ hinter dem Namen zeigt, dass die Entität hierher verschoben wurde.
- **Kategorie:** die Entität innerhalb ihres Geräts auf eine andere Gruppe ziehen, z. B. von
  „Sensoren“ nach „Diagnose“. Während des Ziehens sind die Gruppen, die nicht möglich sind,
  ausgegraut. Ohne die Kategorie Konfiguration oder Diagnose bestimmt die Art der Entität die
  Gruppe: Steuerelemente, Sensoren oder Ereignisse.

### Übersicht der Überschreibungen

Der Knopf ⇄ oben rechts öffnet **„Überschriebene Geräte und Entitäten“** mit den Gruppen
„Eigene Geräte“, „Geänderte Geräte“, „Entitäten ohne Gerät“ und „Leere Geräte“. Je Wert stehen
dort der ursprüngliche und der vom Device Manager gesetzte; weicht Home Assistant davon ab,
steht dessen Wert darunter. Ein geänderter Gerätename steht hier nicht: Er ist der eigene Name
des Geräts in Home Assistant.

## Einstellungen

Das Zahnrad oben rechts öffnet die Einstellungen. Jede Änderung gilt sofort. Ändert sich
dadurch etwas in Home Assistant, zeigt der Device Manager vorher, was, und wartet auf
**„Übernehmen“**.

**Allgemein**

- **Anzahlen anzeigen:** die Zahlen hinter den Überschriften.

**Abbildung in Home Assistant**

- **Kategorien als Labels:** Ein Gerät trägt die Labels seiner Kategorie und aller
  übergeordneten. Anfangs aus. Ist es an, legt im Dialog der Kategorie das Häkchen
  „Als Label in Home Assistant“ fest, welche mitmachen; Unterkategorien erben es.
- **Unterbereiche in Home Assistant:**

  | Auswahl | Beispiel: Gerät in „Schlafzimmer“, Unterbereich „Bett links“ |
  |---|---|
  | Ohne Zuordnung | Bereich „Schlafzimmer“; den Unterbereich gibt es nur im Device Manager |
  | Eigener Bereich mit Hauptbereich im Namen (Standard) | Bereich „Schlafzimmer · Bett links“ |
  | Eigener Bereich nur mit eigenem Namen | Bereich „Bett links“ |
  | Als Label | Bereich „Schlafzimmer“ und Label „Bett links“ |

- **Personen als Labels:** Jedes Gerät trägt das Label seiner Person. Anfangs an.

Für die Labels von Kategorien und Unterbereichen gibt es je eine Standardfarbe; jede Kategorie
und jeder Unterbereich kann eine eigene haben.

**Gepflegte Labels:** Die Labels für Personen, Kategorien und Unterbereiche legt der Device
Manager selbst an. In Home Assistant erkennt man sie an der Beschreibung „Device Manager: …“.
Es gibt sie nur, solange ein Gerät sie trägt, und sie fehlen in der Ansicht Labels.

**Gleiche Namen:** Gibt es einen Namen schon, bekommt der neue eine Ziffer („Bett links 2“).
Bereiche und Labels, die nicht vom Device Manager stammen, benennt er dafür nie um.
Zwei gleichnamige Kategorien auf derselben Ebene lehnt er ab.

## Was wird wo gespeichert?

| Was | Wo |
|---|---|
| Kategorien, Unterbereiche, Einstellungen, Farbe und Icon der Personen | Datei des Device Managers |
| Zuordnung der Geräte zu Kategorie, Unterbereich und Person, Beschreibung | Datei des Device Managers |
| Überschriebene Werte mit ihren ursprünglichen Werten, zusammengefasste Geräte | Datei des Device Managers; die Werte wirken direkt in Home Assistant |
| Bereiche, Labels, Personen, eigene Geräte, eigener Name eines Geräts | Home Assistant |
| Zuordnung zu Bereichen und Labels | Home Assistant |
| Ansicht, aufgeklappte Gruppen, Tabs, Breite des Baums | Browser |

Die Datei des Device Managers ist `config/.storage/device_manager`. Sie ist im Backup von Home
Assistant enthalten.

## Bekannte Grenzen

- **Ständiges Zurücksetzen:** Ändert ein anderes Werkzeug überschriebene Werte eines Geräts
  oder einer Entität mehr als 5-mal in 30 Sekunden, gibt der Device Manager dort auf und meldet
  es mit einer Benachrichtigung. Bis zum nächsten Neustart bleibt dann der fremde Wert stehen;
  der eigene bleibt gespeichert.
- **Gelöschte Geräte und Entitäten:** Verschwindet ein Gerät oder eine Entität aus Home
  Assistant, bleiben die Daten dazu 30 Tage erhalten und gelten wieder, wenn dasselbe Gerät
  bzw. dieselbe Entität zurückkommt. Bei eigenen Geräten, die im Device Manager gelöscht
  werden, sind sie sofort weg.
- **Personen** löschen und umbenennen geht nur in Home Assistant (Einstellungen → Personen).
  Mit einer gelöschten Person verschwinden ihre Zuordnungen sofort. Im Device Manager angelegte
  Personen haben kein Benutzerkonto und keinen Geräte-Tracker.
- **Etagen** lassen sich nur in Home Assistant anlegen, bearbeiten und löschen.
- **Gepflegte Labels** lassen sich nicht von Hand ändern: Der Device Manager stellt sie wieder
  her, auch wenn sie in Home Assistant gelöscht werden. Abschalten lassen sie sich in den
  Einstellungen, für einzelne Kategorien im Dialog der Kategorie.
- **Unterbereiche** gibt es nur eine Ebene tief. Wird der Bereich eines Unterbereichs in Home
  Assistant umbenannt oder gelöscht, übernimmt der Device Manager das.
- **Abweichende Bereiche einzelner Entitäten** zeigt der Device Manager nicht an.
- **Zusammenfassen und Umhängen** von Entitäten geht nur durch Ziehen, am besten mit der Maus
  am Rechner.
- **Entfernen der Integration:** Der Device Manager räumt dabei nicht auf. Seine Labels und die
  Bereiche der Unterbereiche bleiben in Home Assistant stehen.

## Hilfe bei Problemen

- **Der Device Manager taucht bei „Integration hinzufügen“ nicht auf:** Home Assistant neu
  starten und die Seite mit Strg + F5 neu laden. Bei der Installation von Hand den Pfad des
  Ordners prüfen.
- **Der Eintrag in der Seitenleiste fehlt:** Er ist nur für Administratoren sichtbar.
- **Nach einem Update sieht alles aus wie vorher:** die Seite mit Strg + F5 neu laden.
- **„Keine Update-Quelle gefunden“:** Der Update-Knopf braucht eine Installation über den
  Marketplace oder HACS.
- **„Geräte hinzufügen …“ ist ausgegraut:** Keine Kategorie bietet Geräte für diese Ansicht
  an, siehe [Geräte zuordnen](#geräte-zuordnen).
- **Statt der Icon-Auswahl erscheint ein Textfeld:** Den Namen des Icons direkt eingeben, z. B.
  `mdi:lightbulb`. Die Auswahl stammt aus Home Assistant und lässt sich nicht immer laden.
- **„Fehler beim Laden“ oder andere Fehler:** Unter Einstellungen → System → Protokolle steht
  meist mehr dazu.

Fehler und Wünsche bitte als [Issue auf GitHub](https://github.com/MarcGuenther/DeviceManager/issues)
melden, bei Fehlern mit der Meldung aus den Protokollen.
