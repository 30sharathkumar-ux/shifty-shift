[CmdletBinding()]
param([string]$Serial, [switch]$SkipDevice)
. (Join-Path $PSScriptRoot 'Common.ps1')
$null = Get-ShiftShieldNode
if (!(Test-Path -LiteralPath (Join-Path $ShiftShieldMobile 'node_modules/expo/bin/cli'))) {
    throw 'Run npm ci in mobile first.'
}
if (!(Test-Path -LiteralPath (Join-Path $ShiftShieldBackend '.venv/Scripts/python.exe'))) {
    throw 'Create backend/.venv and install backend/requirements.txt first.'
}
Confirm-ShiftShieldPortFree 8002
Confirm-ShiftShieldPortFree 8081
if (!$SkipDevice) {
    & (Join-Path $PSScriptRoot 'Connect-AndroidDevice.ps1') -Serial $Serial
}
$logs = Join-Path $ShiftShieldQa ('logs/' + (Get-Date -Format 'yyyyMMdd-HHmmss-fff'))
New-Item -ItemType Directory -Path $logs -Force | Out-Null
$shell = (Get-Process -Id $PID).Path
foreach ($service in @('Start-QaBackend', 'Start-AndroidMetro')) {
    $path = Join-Path $PSScriptRoot "$service.ps1"
    $launch = @{
        FilePath = $shell
        ArgumentList = @('-NoProfile', '-File', ('"{0}"' -f $path))
        WindowStyle = 'Hidden'
        PassThru = $true
        RedirectStandardOutput = Join-Path $logs "$service.log"
        RedirectStandardError = Join-Path $logs "$service.error.log"
    }
    $process = Start-Process @launch
    Write-Host "$service launcher PID $($process.Id)"
}
Write-Host "Check startup logs at $logs"
Write-Host 'Backend health  http://127.0.0.1:8002/api/v1/health'
Write-Host 'Metro status    http://127.0.0.1:8081/status'
