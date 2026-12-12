# Prüft den neuen Code mit ruff, mypy, pylint und pytest (Class Scheme.md, 1.14).
# Gibt bei Erfolg nur "OK" aus, sonst nur die Meldungen der fehlgeschlagenen Werkzeuge.
# Aufruf aus der Projektwurzel:  .\check.ps1

$ErrorActionPreference = 'Continue'
Set-Location $PSScriptRoot
$bin = Join-Path $PSScriptRoot '.venv\Scripts'

$package = 'custom_components\device_manager'
$candidates = @("$package\framework", "$package\items", "$package\panel", "$package\device_manager.py")
$sources = @($candidates | Where-Object { Test-Path $_ })
$tests = @('tests' | Where-Object { Test-Path $_ })
$all = $sources + $tests

if ($all.Count -eq 0) {
    'OK (noch kein neuer Code)'
    exit 0
}

$failed = $false

function Invoke-Check([string]$name, [scriptblock]$command, [int[]]$okCodes = @(0)) {
    $output = & $command 2>&1 | ForEach-Object { "$_" } | Out-String
    if ($okCodes -notcontains $LASTEXITCODE) {
        "== $name =="
        $output.TrimEnd()
        $script:failed = $true
    }
}

Invoke-Check 'ruff' { & "$bin\ruff.exe" check --quiet --output-format concise @all }
# Nur die Ausrichtung der Parameter (1.1); alles andere prüft ruff.
# pycodestyle liest pyproject.toml nicht, daher die Einstellungen hier.
Invoke-Check 'pycodestyle' { & "$bin\pycodestyle.exe" --select=E12,E13 --max-line-length=120 @all }
Invoke-Check 'mypy' { & "$bin\mypy.exe" --no-error-summary --hide-error-context @all }
if ($sources.Count -gt 0) {
    Invoke-Check 'pylint' { & "$bin\pylint.exe" @sources }
}
if ($tests.Count -gt 0) {
    # Exit-Code 5 heißt "keine Tests gefunden" und ist kein Fehler.
    Invoke-Check 'pytest' { & "$bin\pytest.exe" --tb=short } @(0, 5)
}

if ($failed) { exit 1 }
'OK'
exit 0
