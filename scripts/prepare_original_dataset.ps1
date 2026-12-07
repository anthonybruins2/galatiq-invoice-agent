# Copy the official case invoices locally. This script does not print file contents.
$ErrorActionPreference = 'Stop'
$repo = Split-Path $PSScriptRoot
Set-Location $repo
$clone = Join-Path $env:TEMP 'galatiq-case-invoices-readonly'
if (Test-Path -LiteralPath $clone) { throw "Clone directory already exists: $clone" }
git clone --depth 1 https://github.com/galatiq-ai/galatiq-case-invoices.git $clone
$revision = git -C $clone rev-parse HEAD
$source = Join-Path $clone 'data\invoices'
$destination = Join-Path $repo 'data\invoices'
if ((Get-ChildItem -LiteralPath $destination -File -ErrorAction SilentlyContinue | Measure-Object).Count -gt 0) {
    throw "Refusing to overwrite files already in $destination"
}
New-Item -ItemType Directory -Force -Path $destination | Out-Null
$files = Get-ChildItem -LiteralPath $source -File | Sort-Object Name
if ($files.Count -ne 20) { throw "Expected 20 invoice files and found $($files.Count)." }
foreach ($file in $files) {
    Copy-Item -LiteralPath $file.FullName -Destination (Join-Path $destination $file.Name)
}
$recordDir = Join-Path $env:LOCALAPPDATA 'acme-invoice-agent\runtime'
New-Item -ItemType Directory -Force -Path $recordDir | Out-Null
$sourceRecord = Join-Path $recordDir 'original-dataset-source.json'
@{
    repository = 'https://github.com/galatiq-ai/galatiq-case-invoices'
    revision = $revision
    copied_at = (Get-Date).ToUniversalTime().ToString('o')
    destination = $destination
    file_count = $files.Count
} | ConvertTo-Json | Set-Content -LiteralPath $sourceRecord -Encoding utf8
Write-Output "Copied 20 files from revision $revision"
Write-Output "Source record: $sourceRecord"
Write-Output 'Next: .\.venv\Scripts\python.exe scripts\heldout_eval.py manifest --invoice-dir data\invoices --source-record <source record> --output <manifest>'
