[CmdletBinding()]
param()
. (Join-Path $PSScriptRoot 'Common.ps1')
$node = Get-ShiftShieldNode
$cli = Join-Path $ShiftShieldMobile 'node_modules/expo/bin/cli'
if (!(Test-Path -LiteralPath $cli)) { throw 'Run npm ci in mobile first.' }
$android = Join-Path $ShiftShieldMobile 'android'
if (Test-Path -LiteralPath $android) {
    if (!(Test-Path -LiteralPath (Join-Path $android 'settings.gradle'))) {
        throw 'Android exists without Gradle settings. Review it before regenerating.'
    }
    Write-Host "Preserving the existing Android project at $android"
    return
}
Set-ShiftShieldExpoEnvironment
$env:CI = '1'
$manifest = Join-Path $ShiftShieldMobile 'package.json'
$original = [IO.File]::ReadAllBytes($manifest)
Push-Location $ShiftShieldMobile
try {
    & $node $cli prebuild --platform android --no-install --no-clean --skip-dependency-update react,react-native
    if ($LASTEXITCODE -ne 0) { throw "Expo prebuild failed with code $LASTEXITCODE." }
} finally {
    # Expo changes launch scripts when it generates a folder.
    [IO.File]::WriteAllBytes($manifest, $original)
    Pop-Location
}
