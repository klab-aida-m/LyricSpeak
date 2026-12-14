param([switch]$SkipModels)
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $projectRoot
$binDir = Join-Path $projectRoot '.tools\bin'
$ace = Join-Path $binDir 'acemusic.exe'
$models = Join-Path $projectRoot '.runtime\data\acemusic\models'
$env:UV_CACHE_DIR = Join-Path $projectRoot '.runtime\uv-cache-windows'
New-Item -ItemType Directory -Force $binDir | Out-Null
if (-not (Test-Path -LiteralPath $ace)) {
    $base = 'https://github.com/ACE-Music/ACE-Music-V1-Flash/releases/download/v0.1.2'
    $archive = Join-Path $binDir 'acemusic-windows-amd64.zip'
    $ProgressPreference = 'SilentlyContinue'
    Invoke-WebRequest -UseBasicParsing "$base/acemusic-windows-amd64.zip" -OutFile $archive
    Invoke-WebRequest -UseBasicParsing "$base/acemusic-windows-amd64.zip.sha256" -OutFile "$archive.sha256"
    $expected = ((Get-Content "$archive.sha256" -Raw).Trim() -split '\s+')[0]
    if ((Get-FileHash -LiteralPath $archive -Algorithm SHA256).Hash -ine $expected) { throw 'ACE Music archive checksum mismatch.' }
    Expand-Archive -LiteralPath $archive -DestinationPath $binDir -Force
}
& $ace setup --models $models --precision int4
if ($LASTEXITCODE -ne 0) { throw 'ACE Music setup failed.' }
if (-not $SkipModels) {
    & $ace download --models $models --precision int4
    if ($LASTEXITCODE -ne 0) { throw 'Model download failed. Run setup.ps1 again to resume.' }
}
Write-Host 'Setup complete. Run: powershell -ExecutionPolicy Bypass -File scripts/start.ps1'
