# Prüft den neuen Code mit ruff, mypy, pylint und pytest, das Panel mit
# node --check und node --test (Class Scheme.md, 1.14).
# Gibt bei Erfolg nur "OK" aus, sonst nur die Meldungen der fehlgeschlagenen Werkzeuge.
# Aufruf aus der Projektwurzel:  .\check.ps1

$ErrorActionPreference = 'Continue'
Set-Location $PSScriptRoot
$bin = Join-Path $PSScriptRoot '.venv\Scripts'

$package = 'custom_components\device_manager'
$sources = @($package)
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
# Nur die Ausrichtung der Parameter (Skill code-style-python); alles andere prüft ruff.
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

# Panel (JavaScript): Syntax aller Dateien, dann die Tests unter tests/javascript.
# Node steht nach der Installation erst in neuen Shells im PATH, daher auch der
# Standardpfad.
$node = (Get-Command node -ErrorAction SilentlyContinue).Source
if (-not $node -and (Test-Path 'C:\Program Files\nodejs\node.exe')) { $node = 'C:\Program Files\nodejs\node.exe' }
if (-not $node) {
    '== node =='
    'Node.js nicht gefunden (winget install OpenJS.NodeJS.LTS)'
    $failed = $true
} else {
    $scripts = Get-ChildItem "$package\javascript" -Recurse -Filter *.js
    Invoke-Check 'node --check' { foreach ($file in $scripts) { & $node --check $file.FullName; if ($LASTEXITCODE) { break } } }
    if (Test-Path 'tests\javascript') {
        Invoke-Check 'node --test' { & $node --test --test-reporter=dot 'tests/javascript/**/*.test.mjs' }
    }
}

if ($failed) { exit 1 }
'OK'
exit 0
