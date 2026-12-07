# Starts Longshot and watches the log until it crashes or finishes loading resources, then closes the game.
param([int]$TimeoutSec = 150, [string]$Build = '')
$ErrorActionPreference = 'Stop'
# Longshot's newest build folder unless -Build names one, and its game program: longshot-game.exe in builds from
# Longshot's newer builder, longshot.exe before that.
if (-not $Build) {
    # Longshot's folder where the app looks for one: your user folder, then the root of each fixed drive.
    $stable = @(Join-Path $env:USERPROFILE 'LongshotLauncher-data') +
        @([IO.DriveInfo]::GetDrives() | Where-Object { $_.DriveType -eq 'Fixed' -and $_.IsReady } |
            ForEach-Object { Join-Path $_.RootDirectory.FullName 'LongshotLauncher-data' }) |
        ForEach-Object { Join-Path $_ 'builds\stable' } | Where-Object { Test-Path $_ } | Select-Object -First 1
    if (-not $stable) { throw 'No Longshot builds\stable folder found: name a build with -Build' }
    $Build = (Get-ChildItem $stable -Directory |
        Sort-Object { [version]($_.Name.TrimStart('v')) } | Select-Object -Last 1).FullName
}
$exe = @('longshot-game.exe', 'longshot.exe') | ForEach-Object { Join-Path $Build $_ } |
    Where-Object { Test-Path $_ } | Select-Object -First 1
$running = { @(Get-CimInstance Win32_Process | Where-Object { $_.ExecutablePath -like "$Build\*" }) }
if ((& $running).Count) {
    "BUSY: a Longshot game is already running, so I won't touch it"
    exit
}
$log = Join-Path $Build 'logs\longshot_log.txt'
$start = Get-Date
Start-Process -FilePath $exe -WorkingDirectory $Build | Out-Null
$result = 'TIMEOUT'
while (((Get-Date) - $start).TotalSeconds -lt $TimeoutSec) {
    Start-Sleep -Seconds 1
    if ((Test-Path $log) -and ((Get-Item $log).LastWriteTime -gt $start)) {
        $text = Get-Content $log -Raw
        if ($text -match 'FATAL') {
            $result = 'CRASH'
            break
        }
        if ($text -match 'texts: mals/') {
            Start-Sleep -Seconds 5
            $text = Get-Content $log -Raw
            if ($text -match 'FATAL') {
                $result = 'CRASH (late)'
            } else {
                $result = 'BOOTED'
            }
            break
        }
    }
}
# The launcher starts a second exe in bin, so we close every process under the build folder. Nothing ran there
# before we started, we checked.
& $running | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
"$result after $([int]((Get-Date) - $start).TotalSeconds)s"
if (Test-Path $log) {
    Select-String -Path $log -Pattern 'FATAL|guest backtrace' |
        Select-Object -First 2 |
        ForEach-Object { $_.Line.Substring(0, [Math]::Min(160, $_.Line.Length)) }
}
