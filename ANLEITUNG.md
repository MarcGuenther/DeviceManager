# Device Manager – Stufe 1 (Gerüst)

Dieses Paket enthält eine lauffähige Home-Assistant-Integration, die einen
Eintrag **Device Manager** in der Seitenleiste anlegt. Das Panel zeigt, dass die
Verbindung zwischen Oberfläche und Python-Backend funktioniert.

## Inhalt

```
custom_components/device_manager/
├── manifest.json            Name, Version, Abhängigkeiten
├── const.py                 Konstanten (Name, Icon, URLs)
├── __init__.py              Einstieg: Panel anlegen, Backend-Befehl bereitstellen
├── config_flow.py           Einrichtungsdialog in der Oberfläche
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
   - Änderungen an `device-manager-panel.js`: Datei auf die VM kopieren und im
     Browser Strg+F5 drücken. Ein Neustart ist nicht nötig.
   - Änderungen an `.py`-Dateien: Datei kopieren und Home Assistant neu
     starten (oder unter Entwicklerwerkzeuge → YAML → „Neu laden“ der
     Integration, falls verfügbar).
4. Fehlermeldungen findest du unter Einstellungen → System → Protokolle.

## Falls etwas nicht funktioniert

- **Integration taucht nicht in der Suche auf:** Ordnername und Pfad prüfen,
  Home Assistant neu starten, Browser-Cache leeren.
- **Panel zeigt „Fehler bei der Verbindung zum Backend“:** Protokolle
  ansehen und die Meldung an mich weitergeben.
- **Du bist kein Administrator:** Das Panel ist bewusst nur für Admins
  sichtbar.

## Wie es weitergeht

- **Stufe 2:** Eigene Geräte anlegen, Entitäten zuordnen, Bilder zuweisen,
  alles rückgängig machbar.
- **Stufe 3:** Entity-IDs umbenennen mit Suche, Vorschau und Backup.
