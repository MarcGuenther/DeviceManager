---
schema: Glossar
schema_version: 1.0
---

## Item

**Bedeutung:** Ein fachliches Objekt des Device Managers (Gerät, Entität,
Kategorie, Bereich, Unterbereich, Etage, Person, Label, Einstellungen) mit
allen seinen Membern und Regeln; die Klasse heißt `Item<Name>`, z. B.
`ItemDevice`.
**Abgrenzung:** Lebt nur einen Durchlauf. Nicht der Eintrag in einer
HA-Registry (`DeviceEntry`), aus dem der SaveLoadAdapter es baut.
**Alternativen:** CoreObject, Grundobjekt

## Member

**Bedeutung:** Ein gespeicherter Wert eines Items mit Startwert und aktuellem
Wert, sodass das Item weiß, was sich geändert hat.
**Abgrenzung:** Getter sind keine Member; sie werden aus Membern berechnet.

## Quelle

**Bedeutung:** Woher ein Member stammt und wohin er gespeichert wird: Home
Assistant (`HA`), unsere Datei (`DM`) oder Info (`INFO`).
**Abgrenzung:** Die Quelle legt der Schlüssel des Members fest, nicht die
Datei.

## Unsere Datei

**Bedeutung:** Die eigene Speicherdatei des Device Managers in Home
Assistant (`config/.storage/device_manager`), im Code `SourceFile`.
**Abgrenzung:** Nicht die Registries von Home Assistant.

## SaveLoadAdapter

**Bedeutung:** Einziger Zugang zu den Quellen: baut Items aus HA-Registry
und unserer Datei und schreibt geänderte Member in ihre Quelle zurück;
entscheidet nichts.
**Abgrenzung:** Immer der volle Name, nie „Adapter“ allein.
**Alternativen:** Repository

## Service

**Bedeutung:** Führt Befehle des Panels und Events von Home Assistant aus:
lässt Items laden, ruft ihre Methoden auf und lässt speichern, jede ändernde
Methode im Rahmen.
**Abgrenzung:** Services rufen sich nicht gegenseitig auf.

## Sync

**Bedeutung:** Gleicht Home Assistant an unsere Daten an (Soll gegen Ist);
läuft im Rahmen nach jeder Work.
**Abgrenzung:** Kein Eingang und kein eigener Rahmen; ein Service ist er
nicht.
**Alternativen:** Abgleich

## Api

**Bedeutung:** Eingang für Befehle des Panels: übersetzt einen
WebSocket-Befehl in einen Service-Aufruf und schickt Ergebnis oder Fehler
zurück.

## Listener

**Bedeutung:** Eingang für Events von Home Assistant: übersetzt ein Event in
einen Service-Aufruf.

## Durchlauf

**Bedeutung:** Die Bearbeitung eines Befehls aus dem Panel oder eines Events
aus Home Assistant, vom Laden der Items bis zum Speichern und den Syncs.

## Rahmen

**Bedeutung:** Die feste Abfolge um jede ändernde Methode eines Services:
Lock holen, Work, alle Syncs, Event `device_manager_updated`, Lock
freigeben.

## Work

**Bedeutung:** Der eigentliche Schritt einer ändernden Service-Methode in
der Mitte des Rahmens; ändert das Soll.
**Abgrenzung:** Ein Sync ändert das Ist, die Work das Soll.

## Panel

**Bedeutung:** Die Oberfläche des Device Managers in der Seitenleiste von
Home Assistant (JavaScript unter `javascript/frontend/`).
**Abgrenzung:** `panel/` im Python-Code liefert nur die Daten dafür.

## Kategorie

**Bedeutung:** Eigene Hauptsortierung der Geräte als beliebig tiefer Baum,
nur im Device Manager; auf Wunsch als Label in Home Assistant abgebildet.

## Bereich

**Bedeutung:** Ein Bereich (Area) von Home Assistant, nach Etagen
gegliedert.
**Alternativen:** Area, Hauptbereich

## Unterbereich

**Bedeutung:** Eine Ebene unter einem Bereich („Schlafzimmer · Bett
links“); je nach Einstellung als eigener Bereich mit oder ohne Hauptbereich
im Namen oder als Label in Home Assistant abgebildet.
**Alternativen:** SubArea

## Etage

**Bedeutung:** Eine Etage (Floor) von Home Assistant, unter der die Bereiche
stehen.
**Alternativen:** Floor

## Label

**Bedeutung:** Ein Label von Home Assistant an Geräten oder Entitäten.

## Gepflegtes Label

**Bedeutung:** Ein Label, das der Device Manager selbst anlegt und pflegt,
für Personen, Kategorien oder Unterbereiche; es trägt die Beschreibung
„Device Manager: …“ und existiert nur, solange ein Gerät es trägt.
**Abgrenzung:** Von Hand in Home Assistant vergebene Labels gleichen Namens
übernimmt er nie, er legt eigene mit Zähler an.

## Person

**Bedeutung:** Eine Person von Home Assistant, der Geräte zugeordnet werden;
auf Wunsch als gepflegtes Label in ihrer Farbe abgebildet.

## Eigenes Gerät

**Bedeutung:** Ein Gerät, das der Device Manager selbst in Home Assistant
anlegt (Kennung `device_manager`); alle seine Infos trägt der Nutzer ein.
**Abgrenzung:** Fremde Geräte gehören einer anderen Integration.

## Info

**Bedeutung:** Eine Information eines Geräts oder einer Entität (z. B.
Hersteller, Modell, Gerät der Entität), die im Device Manager überschrieben
werden kann.

## Überschreiben

**Bedeutung:** Einen Info-Wert eines fremden Geräts oder einer Entität durch
einen Sollwert ersetzen; das Original der Integration bleibt gespeichert,
und der Sollwert wird bei fremder Änderung wieder angewendet.
**Alternativen:** Override

## Zusammenfassen

**Bedeutung:** Ein Gerät auf ein anderes ziehen: Seine Entitäten hängen dann
am Ziel, das Quellgerät bleibt leer in Home Assistant und ist im Panel
ausgeblendet, bis man es trennt.
**Alternativen:** Merge, zusammenführen
