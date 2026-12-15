$ErrorActionPreference = 'Stop'
$ShiftShieldRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../..')).Path
$ShiftShieldMobile = Join-Path $ShiftShieldRoot 'mobile'
$ShiftShieldBackend = Join-Path $ShiftShieldRoot 'backend'
$ShiftShieldQa = Join-Path $ShiftShieldRoot '.qa'

function Get-ShiftShieldSdk {
    foreach ($path in @($env:ANDROID_HOME, $env:ANDROID_SDK_ROOT, (Join-Path $env:LOCALAPPDATA 'Android/Sdk'))) {
        if ($path -and (Test-Path -LiteralPath $path -PathType Container)) {
            return (Resolve-Path -LiteralPath $path).Path
        }
    }
    throw 'Android SDK was not found. Install it through Android Studio SDK Manager or set ANDROID_HOME.'
}

function Get-ShiftShieldAdb {
    $file = Join-Path (Get-ShiftShieldSdk) 'platform-tools/adb.exe'
    if (!(Test-Path -LiteralPath $file)) { throw 'Install Android SDK Platform-Tools in SDK Manager.' }
    return $file
}

function Get-ShiftShieldNode {
    $application = Get-Command node.exe -CommandType Application
    $version = & $application.Source --version
    if ($version -notmatch '^v(22|24)\.(\d+)\.(\d+)$') { throw "Unsupported Node.js $version. Check mobile/package.json." }
    $major = [int]$Matches[1]
    $minor = [int]$Matches[2]
    if (($major -eq 22 -and $minor -lt 24) -or ($major -eq 24 -and $minor -lt 13)) {
        throw "Unsupported Node.js $version. Check mobile/package.json."
    }
    return $application.Source
}

function Set-ShiftShieldExpoEnvironment {
    $env:EXPO_NO_DOTENV = '1'
    $env:EXPO_NO_TELEMETRY = '1'
    $env:EXPO_OFFLINE = '1'
    $env:EXPO_PUBLIC_ANDROID_SMS_SHARE = 'true'
    $env:EXPO_PUBLIC_API_BASE_URL = 'http://127.0.0.1:8002/api/v1'
    $env:EXPO_PUBLIC_GMAIL_FIXTURE_WEB = 'false'
}

function Confirm-ShiftShieldPortFree ([int]$Port) {
    $occupied = [System.Net.NetworkInformation.IPGlobalProperties]::GetIPGlobalProperties().GetActiveTcpListeners() |
        Where-Object Port -eq $Port
    if ($occupied) { throw "Port $Port is in use. Check which service owns it before starting another." }
}
