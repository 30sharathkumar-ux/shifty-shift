[CmdletBinding()]
param([switch]$SeedOnly)
. (Join-Path $PSScriptRoot 'Common.ps1')
$python = Join-Path $ShiftShieldBackend '.venv/Scripts/python.exe'
if (!(Test-Path -LiteralPath $python)) { throw 'Create backend/.venv with Python 3.12 and install backend/requirements.txt.' }
if (!$SeedOnly) { Confirm-ShiftShieldPortFree 8002 }
Push-Location $ShiftShieldBackend
try {
    $arguments = @('-m', 'scripts.android_qa')
    if ($SeedOnly) { $arguments += '--seed-only' }
    & $python @arguments
    if ($LASTEXITCODE -ne 0) { throw "QA backend exited with code $LASTEXITCODE." }
} finally { Pop-Location }
