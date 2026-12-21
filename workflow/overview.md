---
schema: Steckbrief
schema_version: 1.0
tasks: github
---

## Ziel

Geräte in Home Assistant übersichtlich ordnen und pflegen: eigene
Kategorien als Hauptsortierung, Bereiche mit Unterbereichen, Labels und
Personen zuordnen, eigene Geräte anlegen, Informationen fremder Geräte
überschreiben und Geräte zusammenfassen. Ersetzt die Integration Device
Tools.

## Einsatz

Als Integration in Home Assistant (Installation über HACS bzw. den
Marketplace) mit eigenem Eintrag Device Manager in der Seitenleiste, nur für
Administratoren sichtbar. Bedient am Rechner im Browser mit Maus und
Tastatur (Ziehen und Ablegen, Mehrfachauswahl). Was der Device Manager für
Home Assistant festlegt, bildet er dort selbst ab (Bereiche, Labels) und hält
es per Abgleich aktuell.

## Nutzer

Administratoren einer Home-Assistant-Instanz, zuerst der Entwickler selbst
für seine eigene Instanz; veröffentlicht über GitHub für alle, die ihn über
HACS installieren.

## Abgrenzung

- Steuert keine Geräte und baut keine Automationen.
- Home Assistant bleibt Herr über seine eigenen Daten: Fremde Bereiche und
  Labels werden nie umbenannt oder übernommen, nur die eigenen gepflegt.
- Personen löschen geht nur in Home Assistant.
- Kein Import aus Device Tools für andere Nutzer (vorerst nicht angeboten).
- Automationen, die auf alte Geräte-IDs verweisen, werden nur aufgelistet,
  nie umgeschrieben.
