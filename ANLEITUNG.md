# Device Manager – Anleitung

Home-Assistant-Integration mit einem eigenen Eintrag **Device Manager** in der
Seitenleiste. Links stehen alle Geräte, gruppiert nach Kategorien, Bereichen,
Labels oder Personen (Umschalter oben links). Rechts erscheint die Geräteseite
von Home Assistant für das angeklickte Gerät.

## Was wird wo gespeichert?

| Was | Wo |
|---|---|
| Kategorien, Gerät → Kategorie, Gerät → Person, Farben und Icons der Personen, Unterbereiche, Einstellungen | eigene Datei `config/.storage/device_manager` (im HA-Backup enthalten) |
| Bereiche, Unterbereiche, Etage, Gerät → Bereich | direkt in Home Assistant |
| Labels, Gerät → Label | direkt in Home Assistant |
| Personen-Labels (je Person mit Geräten ein Label in ihrer Farbe und mit ihrem Icon) | direkt in Home Assistant, vom Device Manager automatisch gepflegt |

**Vor dem ersten Einsatz ein Backup von Home Assistant anlegen**, da Bereiche
und Labels direkt geändert werden.

## Inhalt

```
custom_components/device_manager/
├── manifest.json            Name, Version, Abhängigkeiten
├── const.py                 Konstanten (Name, Icon, URLs, Speicher)
├── __init__.py              Einstieg: Daten laden, Panel anlegen, Abgleich starten
├── config_flow.py           Einrichtungsdialog in der Oberfläche
├── store.py                 Eigene Daten (Kategorien, Zuordnungen)
├── ha_sync.py               Alles, was in Home Assistant schreibt
├── api.py                   WebSocket-Befehle für das Panel
├── brand/                   Logo
├── frontend/
│   └── device-manager-panel.js  Die Oberfläche in der Seitenleiste
└── translations/
    ├── de.json
    └── en.json
```

## Installation auf deiner Home-Assistant-VM (Proxmox)

1. **Zugriff auf den Konfigurationsordner herstellen.** Am einfachsten über
   das Add-on **Samba share** (Einstellungen → Add-ons → Add-on-Store).
   Danach siehst du im Windows-Explorer unter `\\<IP-deines-HA>\config` den
   Konfigurationsordner. Alternativ geht das Add-on
   **Advanced SSH & Web Terminal** oder **File editor**.
2. **Ordner kopieren:** Kopiere den Ordner `custom_components/device_manager`
   aus diesem Paket nach `\\<IP-deines-HA>\config\custom_components\`.
   Existiert `custom_components` noch nicht, lege ihn an. Danach muss
   `config\custom_components\device_manager\manifest.json` existieren.
3. **Home Assistant neu starten** (Einstellungen → System → oben rechts
   Ein/Aus-Symbol → Neu starten).
4. **Integration hinzufügen:** Einstellungen → Geräte & Dienste →
   „Integration hinzufügen“ → nach **Device Manager** suchen → bestätigen.
5. Browserseite neu laden (Strg+F5). In der Seitenleiste erscheint
   **Device Manager**.

## Entwickeln mit Visual Studio Code

1. Installiere Python (Version 3.13 oder neuer) und in VS Code die Erweiterung
   „Python“.
2. Öffne den Ordner dieses Pakets in VS Code. So bekommst du
   Syntaxhervorhebung und Fehlermarkierung.
3. Nach jeder Änderung:
   - Version in `manifest.json` erhöhen. Das Panel wird mit `?v=<Version>`
     geladen; ohne neue Version kann der Browser die alte Datei aus dem Cache nehmen.
   - Änderungen an `device-manager-panel.js`: Datei auf die VM kopieren und im
     Browser Strg+F5 drücken.
   - Änderungen an `.py`-Dateien: Datei kopieren und Home Assistant neu
     starten (oder unter Entwicklerwerkzeuge → YAML → „Neu laden“ der
     Integration, falls verfügbar).
4. Fehlermeldungen findest du unter Einstellungen → System → Protokolle.

## Falls etwas nicht funktioniert

- **Integration taucht nicht in der Suche auf:** Ordnername und Pfad prüfen,
  Home Assistant neu starten, Browser-Cache leeren.
- **Panel zeigt „Fehler beim Laden“:** Protokolle ansehen und die Meldung
  weitergeben.
- **Icon-Auswahl oder Geräteseite erscheinen nicht:** Beide werden über interne
  Wege von Home Assistant nachgeladen. Klappt das nach einem HA-Update nicht
  mehr, erscheint ein Textfeld für das Icon bzw. die Geräteseite als iframe.
- **Du bist kein Administrator:** Das Panel ist bewusst nur für Admins
  sichtbar.

## Update (Knopf oben rechts, links neben dem Zahnrad)

Steht eine neue Version bereit (Punkt am Knopf), installiert ein Klick sie nach
kurzer Rückfrage sofort und startet Home Assistant danach neu; die Seite lädt
anschließend von selbst neu. Ohne Update öffnet der Knopf den Standard-Dialog
der Update-Entität. Installiert wird wie „Erneut installieren“ im
Marketplace (interner HACS-Befehl `hacs/repository/download`; klappt er nicht,
ersatzweise der Dienst `update.install`), danach `homeassistant.restart`.
Voraussetzung: Installation über HACS bzw. den Marketplace.

Wann eine neue Version erkannt wird, bestimmt HACS (regelmäßig und beim
Start). Sofort nachsehen lassen: in HACS beim Device Manager „Informationen
aktualisieren“. Empfehlung: Versionen als GitHub-Release mit Tag (z. B.
`v0.13.0`) veröffentlichen – dann zeigt HACS echte Versionsnummern und die
Versionshinweise, und nicht jeder Commit wird zum Update.

## Einstellungen (Zahnrad oben rechts)

Hier legst du fest, wie der Device Manager seine Festlegungen in Home
Assistant abbildet:

- **Unterbereiche:** als eigener Bereich „Schlafzimmer · Bett links“, als
  eigener Bereich „Bett links“ oder als Label „Bett links“ (das Gerät steht
  dann im Bereich „Schlafzimmer“). Für Labels gibt es eine Standardfarbe;
  jeder Unterbereich kann eine eigene haben. Beim Umstellen werden vorhandene
  Unterbereiche umgewandelt – vorher zeigt eine Vorschau, was sich ändert.
- **Personen als Labels:** ein/aus. Aus entfernt die Personen-Labels.
- **Kategorien als Labels:** ein/aus, dazu je Kategorie das Häkchen „Als
  Label in Home Assistant“ (Unterkategorien erben es). Ein Gerät trägt die
  Labels seiner ganzen Kategorie-Kette. Standardfarbe + eigene Farbe je
  Kategorie.

Labels des Device Managers erscheinen nicht in der Label-Ansicht, tragen in
HA eine kurze Beschreibung („Device Manager: Personenlabel“,
„… Kategorielabel“, „… Unterbereichslabel“) und existieren
nur, solange mindestens ein Gerät sie trägt.

**Gleiche Namen:** Der erste behält seinen Namen, weitere bekommen „ 2“, „ 3“.
Löst sich ein Konflikt auf, rücken die Zähler nach. Fremde Bereiche und
Labels werden nie umbenannt oder übernommen.

## Bedienung in Kürze

- **Mehrfachauswahl:** Strg-Klick markiert einzelne Geräte, Shift-Klick einen
  Bereich. Markierte Geräte zieht man gemeinsam; Escape hebt die Markierung auf.
- **Bereiche umhängen:** Bereichskopf auf einen Hauptbereich ziehen (wird
  Unterbereich), auf eine Etage oder „Ohne Etage“ (wird Hauptbereich dort).
  Alternativ im Bearbeiten-Dialog das Feld „Hauptbereich“.
- **Rückgängig:** Nach jeder Zuordnung (Kategorie, Bereich, Label, Person)
  bietet die Meldung unten einige Sekunden lang „Rückgängig“.

## Bekannte Grenzen

- Personen löschen geht nur in Home Assistant (Einstellungen → Personen).
  Anlegen geht im Device Manager (ohne Benutzerkonto und Geräte-Tracker).
  Wird eine Person gelöscht, entfernt der Device Manager automatisch ihre
  Geräte-Zuordnungen und ihre Farbe; die Geräte stehen dann unter „Ohne Person“.
- Labels des Device Managers (Personen, Kategorien, Unterbereiche) pflegt er
  selbst: Von Hand in HA vergebene, entfernte oder umbenannte setzt er beim
  nächsten Abgleich zurück.
- Links auf der eingebetteten Geräteseite (z. B. zu Automationen) führen aus
  dem Device Manager heraus; der Zurück-Pfeil schließt nur die Geräteseite.
- Abweichende Bereiche einzelner Entitäten werden nicht angezeigt.

## Wie es weitergeht

- Eigene Geräte anlegen, Entitäten zuordnen, Bilder zuweisen.
- Entity-IDs umbenennen mit Suche, Vorschau und Backup.
