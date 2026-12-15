# Llena la base del aserradero con flask-db-datafaker usando datafaker/plan.toml.
# Uso (desde la raíz del repo, en PowerShell):
#   .\scripts\llenar_planta.ps1            # llena una vez
#   .\scripts\llenar_planta.ps1 -Stream    # además manda lecturas nuevas cada 5 s
param([switch]$Stream)
$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $PSScriptRoot
$plan = Join-Path $root "datafaker\plan.toml"

if (-not (Get-Command datafaker -ErrorAction SilentlyContinue)) {
    Write-Error "Falta datafaker. Instálalo con: pipx install flask-db-datafaker"
}

Push-Location (Join-Path $root "flask-app")
try {
    flask --app index planta init
    if ($env:PLANTA_DATABASE_URL) { $env:DATAFAKER_URL = $env:PLANTA_DATABASE_URL }
    else { $env:DATAFAKER_URL = (flask --app index planta url | Select-Object -Last 1) }

    foreach ($tabla in "lineas", "maquinas", "lecturas", "produccion", "alarmas") {
        datafaker fill $tabla --plan $plan
        if ($LASTEXITCODE -ne 0) { throw "datafaker falló llenando $tabla" }
    }

    if ($Stream) {
        Write-Host "Mandando 12 lecturas cada 5 segundos. Ctrl+C para parar."
        datafaker stream lecturas -n 12 -i 5 --plan $plan
    }
}
finally { Pop-Location }
