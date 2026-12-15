[CmdletBinding()]
param([switch]$ListDevices)
. (Join-Path $PSScriptRoot 'Common.ps1')
Write-Host "Project $ShiftShieldMobile"
Get-PSDrive -PSProvider FileSystem | Select-Object Name, Root, @{Name='FreeGiB';Expression={[Math]::Round($_.Free / 1GB, 2)}}
try {
    $node = Get-ShiftShieldNode
    & $node --version
    Write-Host $node
} catch { Write-Warning $_.Exception.Message }

$studio = Join-Path $env:ProgramFiles 'Android/Android Studio'
$jdks = @($env:JAVA_HOME, (Join-Path $studio 'jbr'))
$jdks += @(Get-ChildItem (Join-Path $env:USERPROFILE '.jdks') -Directory -ErrorAction SilentlyContinue | Select-Object -ExpandProperty FullName)
foreach ($jdk in $jdks | Where-Object { $_ } | Select-Object -Unique) {
    $java = Join-Path $jdk 'bin/java.exe'
    if (Test-Path -LiteralPath $java) { Write-Host $jdk; & $java -version }
}
try {
    $sdk = Get-ShiftShieldSdk
    Write-Host "SDK $sdk"
    foreach ($entry in @('platform-tools/adb.exe', 'cmdline-tools/latest/bin/sdkmanager.bat',
        'platforms/android-37/android.jar', 'build-tools/37.0.0/package.xml',
        'ndk/27.1.12297006/source.properties', 'cmake/3.22.1/bin/cmake.exe', 'cmake/3.30.5/bin/cmake.exe')) {
        $present = Test-Path -LiteralPath (Join-Path $sdk $entry)
        Write-Host "$entry  installed=$present"
    }
    if ($ListDevices) { & (Get-ShiftShieldAdb) devices -l }
} catch { Write-Warning $_.Exception.Message }
