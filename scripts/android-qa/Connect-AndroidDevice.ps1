[CmdletBinding()]
param([string]$Serial)
. (Join-Path $PSScriptRoot 'Common.ps1')
$adb = Get-ShiftShieldAdb
$listing = @(& $adb devices)
if ($LASTEXITCODE -ne 0) { throw 'ADB could not list devices.' }
$physical = @($listing | ForEach-Object {
    if ($_ -match '^([^\s]+)\s+device\s*$' -and $Matches[1] -notlike 'emulator-*') { $Matches[1] }
})
if (!$Serial -and $physical.Count -eq 1) { $Serial = $physical[0] }
if (!$Serial -or $physical -notcontains $Serial) {
    $listing | Write-Host
    throw 'Connect and unlock a physical phone, approve USB debugging, and run again. Supply -Serial when multiple devices are online.'
}
foreach ($port in 8081, 8002) {
    & $adb -s $Serial reverse "tcp:$port" "tcp:$port"
    if ($LASTEXITCODE -ne 0) { throw "ADB reverse failed for port $port." }
}
& $adb -s $Serial reverse --list
if ($LASTEXITCODE -ne 0) { throw 'Could not verify ADB reverse rules.' }
