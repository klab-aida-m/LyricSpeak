param([int]$Port = 8765)
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $projectRoot
$ace = Join-Path $projectRoot '.tools\bin\acemusic.exe'
if (-not (Test-Path -LiteralPath $ace)) { throw 'Run scripts/setup.ps1 first.' }
$env:ACE_MUSIC_URL = 'http://127.0.0.1:23765'
$env:ACEMUSIC_HOST = $env:ACE_MUSIC_URL
& $ace service start --port 23765 --models (Join-Path $projectRoot '.runtime\data\acemusic\models') --out (Join-Path $projectRoot 'outputs\windows') --precision int4 --staged
if ($LASTEXITCODE -ne 0) { throw 'ACE Music startup failed. Check the service log.' }
python app.py --port $Port
