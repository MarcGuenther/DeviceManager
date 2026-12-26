---
schema: Arbeitsregeln
schema_version: 1.0
---

## Prüfen mit check.ps1

**Bezug:** `commits.md › Abgleich vor dem Commit`
**Art:** Ergänzung
**Regel:** Vor jedem Commit, der Code ändert, läuft zusätzlich `.\check.ps1`
aus der Projektwurzel (ruff, pycodestyle, mypy, pylint, pytest,
`node --check`, `node --test`) und gibt `OK` aus.

## Version bei jeder Änderung

**Bezug:** `commits.md › Commit je Schritt`
**Art:** Ergänzung
**Regel:** Jeder Commit, der Code ändert, erhöht die letzte Stelle der
Version in `manifest.json` (0.21.11 → 0.21.12), damit Home Assistant das
Panel nicht aus dem Cache lädt. Die mittlere Stelle erhöht nur der Nutzer,
wenn er eine Veröffentlichung freigibt. Commits nur an `workflow/` oder an
Dokumenten erhöhen nichts.

## Test in Home Assistant beim Nutzer

**Bezug:** `tests.md › Prüfkriterien`
**Art:** Ergänzung
**Regel:** Home Assistant lässt sich unter Windows nicht installieren; was
echtes Home Assistant braucht, prüft der Nutzer in seiner Instanz. Claude
nennt dafür je Änderung kurz, was zu testen ist.

## Werkzeuge

**Bezug:** `commits.md › Über den Skill`
**Art:** Ergänzung
**Regel:** git steht nicht im PATH:
`C:\Users\marcg\AppData\Local\GitHubDesktop\app-3.7.1\resources\app\git\cmd\git.exe`.
Python 3.13 liegt in `.venv`, Node.js unter `C:\Program Files\nodejs`. Eine
Commit-Nachricht mit mehreren Zeilen geht über eine Datei (`git commit -F`).

## Einrichten der .venv

**Bezug:** `tests.md › Alle Tests`
**Art:** Ergänzung
**Regel:** Die `.venv` steht nicht im Repository. Fehlt sie, wird sie in der
Projektwurzel mit Python 3.13 angelegt (`py -3.13 -m venv .venv`) und bekommt
die Werkzeuge für `check.ps1`: `.venv\Scripts\python.exe -m pip install ruff
pycodestyle mypy pylint pytest pytest-asyncio`.

## Veröffentlichen als GitHub-Release

**Bezug:** `commits.md › Pushen`
**Art:** Ergänzung
**Regel:** Eine freigegebene Version wird als GitHub-Release mit Tag
veröffentlicht, `v` und die Version aus `manifest.json`, z. B. `v0.22.0`; ein
Tag allein genügt nicht. HACS und der Marketplace zeigen dann die
Versionsnummer und die Versionshinweise, und nicht jeder Commit wird zum
Update.
