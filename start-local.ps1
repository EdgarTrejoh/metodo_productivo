param([switch]$ApplyReviewedMigrations)

$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if (-not (Test-Path .env.docker)) { throw 'Falta .env.docker del entorno aislado.' }

function Invoke-Compose {
    docker compose -p mpint02integration --env-file .env.docker -f compose.yaml @args
    if ($LASTEXITCODE -ne 0) { throw 'Falló Docker Compose. Revisa el estado de mpint02integration.' }
}

Invoke-Compose up -d db mailpit
Invoke-Compose build web finance maintenance
if ($ApplyReviewedMigrations) {
    Invoke-Compose run --rm --no-deps maintenance python manage.py migrate --noinput
    Invoke-Compose run --rm --no-deps maintenance python manage.py shell -c "exec(open('scripts/provision_local_roles.py').read())"
} else {
    Invoke-Compose run --rm --no-deps maintenance python manage.py migrate --check
}
Invoke-Compose up -d web finance

function Test-Http([string]$Url) {
    for ($attempt = 0; $attempt -lt 15; $attempt++) {
        try {
            $response = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 3
            if ($response.StatusCode -eq 200) { return }
        } catch { }
        Start-Sleep -Seconds 1
    }
    throw "El servicio no respondió HTTP 200: $Url"
}
Test-Http 'http://127.0.0.1:8777/health/'
Test-Http 'http://127.0.0.1:8778/'
$financeState = docker compose -p mpint02integration --env-file .env.docker -f compose.yaml ps --status running --services
if ($financeState -notcontains 'finance') { throw 'El conciliador financiero TEST no permanece activo.' }

$listener = $false
try {
    $listener = [bool](Get-CimInstance Win32_Process -Filter "Name = 'stripe.exe'" |
        Where-Object { $_.CommandLine -like '*127.0.0.1:8777/tienda/stripe/webhook/*' } |
        Select-Object -First 1)
} catch { }
Write-Output 'Portal: http://127.0.0.1:8777/  Admin: http://127.0.0.1:8777/backoffice/  Correo: http://127.0.0.1:8778/'
if ($listener) {
    Write-Output 'Stripe CLI: se detectó un listener para el webhook integrado.'
} else {
    Write-Output 'Stripe CLI: no se detectó un listener para el webhook integrado; las compras TEST requieren activarlo.'
}
