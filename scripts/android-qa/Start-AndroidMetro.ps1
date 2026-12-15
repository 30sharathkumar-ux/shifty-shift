[CmdletBinding()]
param([switch]$Clear)
. (Join-Path $PSScriptRoot 'Common.ps1')
$node = Get-ShiftShieldNode
$cli = Join-Path $ShiftShieldMobile 'node_modules/expo/bin/cli'
if (!(Test-Path -LiteralPath $cli)) { throw 'Run npm ci in mobile first.' }
Confirm-ShiftShieldPortFree 8081
Set-ShiftShieldExpoEnvironment
Push-Location $ShiftShieldMobile
try {
    $arguments = @('start', '--dev-client', '--localhost', '--port', '8081')
    if ($Clear) { $arguments += '--clear' }
    & $node $cli @arguments
    if ($LASTEXITCODE -ne 0) { throw "Metro exited with code $LASTEXITCODE." }
} finally { Pop-Location }
