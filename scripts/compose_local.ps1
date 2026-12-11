param(
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]] $ComposeArgs
)

$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$pointerFile = Join-Path $projectRoot '.env'
$entry = Get-Content -LiteralPath $pointerFile |
    Where-Object { $_ -match '^MP_LOCAL_ENV_FILE=' } |
    Select-Object -First 1
if (-not $entry) { throw 'Falta MP_LOCAL_ENV_FILE en .env local.' }
$envFile = $entry.Substring('MP_LOCAL_ENV_FILE='.Length)
$protectedRoot = [System.IO.Path]::GetFullPath(
    (Join-Path $env:LOCALAPPDATA 'MP_INT_02')
)
$resolved = [System.IO.Path]::GetFullPath($envFile)
if (-not $resolved.StartsWith(
    $protectedRoot + [System.IO.Path]::DirectorySeparatorChar,
    [System.StringComparison]::OrdinalIgnoreCase
)) { throw 'El archivo de entorno debe estar en AppData\Local\MP_INT_02.' }
if (-not (Test-Path -LiteralPath $resolved -PathType Leaf)) {
    throw 'No existe el archivo de entorno protegido.'
}
if (-not (Get-Acl -LiteralPath $resolved).AreAccessRulesProtected) {
    throw 'El archivo de entorno no tiene ACL protegida.'
}

$previous = $env:MP_LOCAL_ENV_FILE
$env:MP_LOCAL_ENV_FILE = $resolved
Push-Location $projectRoot
try {
    & docker compose -p mpint02integration -f compose.yaml --env-file $resolved @ComposeArgs
    $result = $LASTEXITCODE
} finally {
    Pop-Location
    $env:MP_LOCAL_ENV_FILE = $previous
}
exit $result
