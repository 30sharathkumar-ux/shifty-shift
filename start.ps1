$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
function Test-ShiftShieldDatabase {
  $client = [System.Net.Sockets.TcpClient]::new()
  try { $client.Connect('127.0.0.1',55439); return $true } catch { return $false } finally { $client.Dispose() }
}
if (!$env:DATABASE_URL -and !(Test-ShiftShieldDatabase)) {
  Start-Process node -ArgumentList db.mjs -WindowStyle Hidden -RedirectStandardOutput pg.log -RedirectStandardError pgerr.log
  for ($i=0; $i -lt 90 -and !(Test-ShiftShieldDatabase); $i++) { Start-Sleep -Seconds 1 }
  if (!(Test-ShiftShieldDatabase)) { throw 'Database startup failed. Check pgerr.log.' }
}
if (!(Test-Path mobile/dist/index.html)) {
  npm.cmd --prefix mobile run build
  if ($LASTEXITCODE) { throw 'Web export failed' }
}
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
