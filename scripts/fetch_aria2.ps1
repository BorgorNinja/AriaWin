param(
    [string]$Version = "1.37.0",
    [string]$OutDir = "$PSScriptRoot\..\bin"
)

$ErrorActionPreference = "Stop"

New-Item -ItemType Directory -Force -Path $OutDir | Out-Null
$TargetExe = Join-Path $OutDir "aria2c.exe"

if (Test-Path $TargetExe) {
    Write-Host "aria2c.exe already exists at $TargetExe"
    exit 0
}

$ZipName = "aria2-$Version-win-64bit-build1.zip"
$Url = "https://github.com/aria2/aria2/releases/download/release-$Version/$ZipName"
$TempZip = Join-Path $env:TEMP $ZipName
$TempExtract = Join-Path $env:TEMP "aria2-extract-$Version"

Write-Host "Downloading $Url ..."
Invoke-WebRequest -Uri $Url -OutFile $TempZip -UseBasicParsing

if (Test-Path $TempExtract) {
    Remove-Item -Recurse -Force $TempExtract
}

Expand-Archive -Path $TempZip -DestinationPath $TempExtract -Force
$Found = Get-ChildItem -Path $TempExtract -Recurse -Filter "aria2c.exe" | Select-Object -First 1

if (-not $Found) {
    throw "aria2c.exe not found inside $ZipName"
}

Copy-Item -Path $Found.FullName -Destination $TargetExe -Force
Remove-Item -Force $TempZip -ErrorAction SilentlyContinue
Remove-Item -Recurse -Force $TempExtract -ErrorAction SilentlyContinue

Write-Host "Installed aria2c.exe to $TargetExe"
