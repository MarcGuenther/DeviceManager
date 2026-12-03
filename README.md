# Device Manager

Eigene Geräteverwaltung für Home Assistant mit eigenem Eintrag in der Seitenleiste.

**Status:** Version 0.12 – Seitenleiste mit Gruppierungen, Zuordnungen, eingebetteter Geräteseite und Einstellungen zur Abbildung in Home Assistant.

## Funktionen

- **Kategorien** (eigene Hauptsortierung, nur im Device Manager): beliebig tiefer Baum,
  Drag & Drop, Icon-Auswahl von Home Assistant, „Geräte anbieten für …“ je Ansicht.
- **Bereiche** (Home Assistant): nach Etagen gegliedert; anlegen, bearbeiten, löschen,
  eine Ebene Unterbereiche („Schlafzimmer · Bett links“), per Ziehen oder Dialog umhängen.
- **Labels** (Home Assistant): anlegen, bearbeiten (Farbe, Icon, Beschreibung), löschen.
- **Personen**: anlegen, Farbe vergeben, Geräte zuordnen; jede Person erscheint in
  Home Assistant als Label in ihrer Farbe.
- **Zuordnen**: Ziehen (auch mehrere markierte Geräte), „Verschieben nach …“ oder
  Plus-Fenster – jeweils mit Rückgängig.
- **Geräteseite**: Ein Klick auf ein Gerät zeigt rechts die Geräteseite von Home Assistant.
- **Einstellungen** (Zahnrad): Unterbereiche als Bereich mit/ohne Hauptbereich im Namen oder
  als Label; Personen und Kategorien wahlweise als Labels; gleiche Namen bekommen Zähler.

> **Achtung:** Bereiche, Labels und Personen-Labels werden direkt in Home Assistant
> geändert. Vor dem ersten Einsatz ein Backup anlegen.

## Installation über den Home-Assistant-Marketplace

1. In Home Assistant: Einstellungen → **Marketplace** → **Add from link**.
2. Die URL dieses GitHub-Repositories eintragen und den Hinweis zu den Risiken bestätigen.
3. **Device Manager** installieren und Home Assistant neu starten.
4. Einstellungen → Geräte & Dienste → Integration hinzufügen → **Device Manager**.

Ausführliche Anleitung (manuelle Installation, Entwicklung): [ANLEITUNG.md](ANLEITUNG.md)
