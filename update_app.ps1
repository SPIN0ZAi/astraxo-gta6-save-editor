# Safe update of the GTA6 Save Editor:
#   1. builds the new version into build_out\next (the running app and its files are not touched),
#   2. with -WaitIdle, waits until no user's save is in progress (fresh app, or the last upload finished and nothing
#      happened for -IdleMinutes),
#   3. swaps the new version into build_out\dist\GTA6SaveEditor, rolling back if anything fails,
#   4. if the app was open, opens it again through the desktop shortcut (same as a double-click).
# Since 0.3.1 the editor in build_out\dist is the owner build: tools\build_editor.ps1 -Kind owner makes it in
# build_out\next. This script installs nothing else (tools\check_kind.ps1, before anything is stopped or moved; a build
# straight from the tree is neither kind), and never replaces an owner build that waits in build_out\next, not even one
# whose other checks fail (check_kind.ps1 exit 3).
# Since 0.4.0 every build, owner and user alike, also carries the neon_* engine modules and the 0.4.0 data ($neonData
# below): the data files and pictures of engine\neon (nothing else of that folder: no tool, no test), engine\tested.json,
# engine\gun_kits.json, engine\neon_catalog_pins.json and NOTICE.md. tools\compare_build.py checks a build against
# exactly this list (NEON_FILES, NEON_PIC_DIRS, DATA_040) and every picture against its credit entry ('neon data').
# Usage: powershell -ExecutionPolicy Bypass -File update_app.ps1 [-WaitIdle] [-IdleMinutes 3] [-MaxWaitHours 8]
param([switch]$WaitIdle, [switch]$BuildOnly, [switch]$SwapOnly, [switch]$NoReopen, [switch]$AstraXO, [int]$IdleMinutes = 3, [int]$MaxWaitHours = 8)
$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$next = Join-Path $root 'build_out\next'
$live = Join-Path $root 'build_out\dist\GTA6SaveEditor'
$old  = Join-Path $root 'build_out\dist\GTA6SaveEditor.old'
$lnk  = Join-Path ([Environment]::GetFolderPath('Desktop')) 'GTA6 Save Editor.lnk'
function Say($m) { Write-Output ("[{0:HH:mm:ss}] {1}" -f (Get-Date), $m) }

# 1. Build aside (-SwapOnly: install the build that already waits in build_out\next).
if ($SwapOnly) {
    if (-not (Test-Path "$next\GTA6SaveEditor\GTA6SaveEditor.exe")) { Say 'nothing waits in build_out\next'; exit 1 }
    Say 'installing the build that waits in build_out\next'
} else {
Say 'building into build_out\next'
if (Test-Path "$next\GTA6SaveEditor\GTA6SaveEditor.exe") {     # an owner build waiting to be installed is never deleted
    & (Join-Path $root 'tools\check_kind.ps1') -Build "$next\GTA6SaveEditor" -Kind owner | Out-Null
    if ($LASTEXITCODE -ne 1) {     # 0 the owner build, 3 the owner build with a failed check, 2 cannot tell: all kept
        Say 'NOT BUILDING: build_out\next holds the owner build waiting to be installed (or its kind cannot be checked, or one of its other checks failed). Install it with tools\install_when_stopped.ps1, or move it away first.'
        exit 1
    }
}
# 0.4.0 data, the same for both kinds (only engine\build_kind.py tells them apart). PyInstaller reads each source as a
# pattern, so '*.webp' takes every picture right in that folder; each one must have its credit entry (compare_build.py).
$neonData = @('engine\neon\NOTICE.md;engine\neon', 'engine\neon\vehicles.json;engine\neon', 'engine\neon\weapons.json;engine\neon',
    'engine\neon\garments.json;engine\neon', 'engine\neon\garments_extra.json;engine\neon', 'engine\neon\clothes_ids.json;engine\neon', 'engine\neon\outfit_presets.json;engine\neon',
    # 2026-12-08 (0.8.4): the Save Garage data files; before 0.8.4 no build carried them (0.6.5's police variants, named
    # outfits and PS5 wardrobe lists ran only from the source tree)
    'engine\neon\police_variants.json;engine\neon', 'engine\neon\named_outfits.json;engine\neon', 'engine\neon\story_looks.json;engine\neon', 'engine\neon\garment_families.json;engine\neon', 'engine\neon\wardrobe_ps5.json;engine\neon', 'engine\neon\standouts.json;engine\neon',
    'engine\neon\car_parts.json;engine\neon', 'engine\neon\car_editor.json;engine\neon', 'engine\neon\car_looks.json;engine\neon', 'engine\neon\wraps.json;engine\neon', 
    # 2026-12-16 cars (Trial): kept parts and measured cars (fit check), own parts, places, part names, height and wheel words
    'engine\neon\car_kept.json;engine\neon', 'engine\neon\car_geometry.json;engine\neon', 'engine\neon\car_own_more.json;engine\neon', 'engine\neon\car_places.json;engine\neon', 'engine\neon\car_names.json;engine\neon', 'engine\neon\stance.json;engine\neon', 'engine\neon\LICENSE-Apache-2.0.txt;engine\neon',
    'engine\neon\pictures\CREDITS.txt;engine\neon\pictures', 'engine\neon\pictures\vehicles\*.webp;engine\neon\pictures\vehicles',
    'engine\neon\pictures\weapons\CREDITS.txt;engine\neon\pictures\weapons', 'engine\neon\pictures\weapons\index.json;engine\neon\pictures\weapons',
    'engine\neon\pictures\weapons\*.webp;engine\neon\pictures\weapons',
    'engine\rims\rims.json;engine\rims', 'engine\rims\mods.json;engine\rims', 'engine\rims\thumbs\*.webp;engine\rims\thumbs',
    'engine\rims\cars.json;engine\rims', 'engine\rims\cars\*.webp;engine\rims\cars',
    'engine\rims\modpics.json;engine\rims', 'engine\rims\mods\*.webp;engine\rims\mods',
    'engine\rims\clothes.json;engine\rims', 'engine\rims\clothes_items.json;engine\rims', 'engine\rims\clothes\*.webp;engine\rims\clothes',
    'engine\rims\outfits.json;engine\rims', 'engine\rims\outfits\*.webp;engine\rims\outfits',
    'engine\rims\wear_proof.json;engine\rims',   # 2026-12-16 Trial: ways of wearing real saves prove (engine/wear_proof.py)
    'engine\rims\tattoos.json;engine\rims', 'engine\rims\tattoos\CREDITS.txt;engine\rims\tattoos', 'engine\rims\tattoos\*.webp;engine\rims\tattoos',   # 2026-12-13 Trial: tattoo pictures (via Game8.co)
    'engine\rims\hair.json;engine\rims', 'engine\rims\hair\CREDITS.txt;engine\rims\hair', 'engine\rims\hair\*.webp;engine\rims\hair',   # 2026-12-14 Trial: hairstyle pictures (via Game8.co)
    'engine\rims\shared_builds.json;engine\rims', 'engine\rims\shared\*.webp;engine\rims\shared',   # 0.8.9 Trial: shared builds (share codes)
    'engine\standouts\CREDITS.txt;engine\standouts', 'engine\standouts\*.webp;engine\standouts',   # 0.8.4: standout photos (DKSus17 via Save Garage)
    'engine\neon_catalog_pins.json;engine', 'engine\tested.json;engine', 'engine\gun_kits.json;engine', 'engine\garment_names.json;engine', 'engine\range_medals.json;engine', 'NOTICE.md;.')
$missing = @($neonData | ForEach-Object { ($_ -split ';')[0] } | Where-Object { -not (Test-Path (Join-Path $root $_)) })
if ($missing.Count) { Say "BUILD FAILED: $($missing -join ', ') missing (0.4.0 data); the running app was not touched"; exit 1 }
if (Test-Path $next) { Remove-Item $next -Recurse -Force }
Push-Location $root
try {
    $pyArgs = @('-m', 'PyInstaller', 'engine\main.py', '--name', 'GTA6SaveEditor', '--noconsole', '--onedir', '--noconfirm', '--clean',
        '--distpath', 'build_out\next', '--workpath', 'build_out\work_next', '--specpath', 'build_out\spec_next', '--paths', 'engine',
        '--add-data', "$root\vendor;vendor", '--add-data', "$root\ui;ui", '--add-data', "$root\engine\workers;engine\workers", '--add-data', "$root\engine\unlocks.json;engine",
        '--add-data', "$root\LICENSE;.", '--add-data', "$root\NOTICE-SaveGarage;.", '--add-data', "$root\README.md;.",
        '--hidden-import', 'app', '--hidden-import', 'money', '--hidden-import', 'garlic', '--hidden-import', 'qr', '--hidden-import', 'sqlite3',
        '--hidden-import', 'ipaddress', '--hidden-import', 'select', '--hidden-import', 'uuid', '--hidden-import', 'dataclasses',
        '--hidden-import', 'tempfile', '--hidden-import', 'argparse', '--hidden-import', 'contextlib', '--hidden-import', 'stat',
        '--hidden-import', 'zipfile', '--hidden-import', 'psutil', '--collect-all', 'cryptography', '--icon', "$root\assets\astraxo.ico")
    foreach ($d in $neonData) { $pyArgs += @('--add-data', "$root\$d") }
    $pyArgs += @('--hidden-import', 'neon_catalog', '--hidden-import', 'neon_vehicles', '--hidden-import', 'neon_weapons', '--hidden-import', 'neon_outfits', '--hidden-import', 'save_doctor', '--hidden-import', 'sgpics')
    $pyArgs += @('--exclude-module', 'PIL')     # Pillow: only neon_catalog.py's offline picture tools (--provenance, --small) use it
    if ($AstraXO) { $pyArgs += @('--add-data', "$root\astraxo_only.flag;.") }   # editor runs inside a signed-in Astra XO only
    $ErrorActionPreference = 'Continue'
    & python @pyArgs 2>&1 | Out-Null
    $code = $LASTEXITCODE
    $ErrorActionPreference = 'Stop'
} finally { Pop-Location }
if ($code -ne 0 -or -not (Test-Path "$next\GTA6SaveEditor\GTA6SaveEditor.exe")) { Say "BUILD FAILED (exit $code); the running app was not touched"; exit 1 }
Say 'build ok'
}
if ($BuildOnly) { Say 'build only: the new version waits in build_out\next; run again without -BuildOnly to install it'; exit 0 }

# Only the owner build goes into build_out\dist (the owner's own editor): a user build, or one straight from the tree,
# would refuse every edited upload under Astra XO 1.6.35. Checked before waiting, stopping or moving anything.
& (Join-Path $root 'tools\check_kind.ps1') -Build "$next\GTA6SaveEditor" -Kind owner
$kindCode = $LASTEXITCODE
if ($kindCode -eq 3) { Say 'NOT INSTALLING: build_out\next holds the owner build, but another of its checks failed (the FAIL lines above). Move it away, fix what they name, and make it again with tools\build_editor.ps1 -Kind owner.'; exit 1 }
if ($kindCode -ne 0) { Say 'NOT INSTALLING: build_out\next does not hold the owner build. Make it with tools\build_editor.ps1 -Kind owner, then run this with -SwapOnly.'; exit 1 }

# 2. Wait until no user's save is in progress.
# The editor answers /api/ping without a key (everything else needs the key Astra XO started it with). Its port is in
# running.json (Astra XO may pick another free port); 46606 is the usual one.
function Get-AppPorts {
    $ports = @()
    try { $ports += [int](Get-Content (Join-Path $env:USERPROFILE 'GTA6SaveEditor\running.json') -Raw | ConvertFrom-Json).port } catch { }
    if ($ports -notcontains 46606) { $ports += 46606 }
    return $ports
}
# Every editor that answers (normally one). An editor from before Astra XO has no /api/ping: its /api/state says the same.
function Get-AppStates {
    $out = @()
    foreach ($p in Get-AppPorts) {
        try { $out += Invoke-RestMethod ("http://127.0.0.1:{0}/api/ping" -f $p) -TimeoutSec 3; continue } catch { }
        try {
            $s = Invoke-RestMethod ("http://127.0.0.1:{0}/api/state" -f $p) -TimeoutSec 3
            $out += [pscustomobject]@{ mode = 'standalone'; busy = ($s.job.status -eq 'running'); readyToUpload = $s.readyToUpload; job = $s.job }
        } catch { }
    }
    return $out
}
function Get-AppState { $all = @(Get-AppStates); if ($all.Count) { $all[0] } else { $null } }
function Test-Idle($s) {
    foreach ($e in @(Get-AppStates)) {
        if ($e.busy -or $e.readyToUpload) { return $false }
        if ($e.job.kind -and -not ($e.job.kind -eq 'upload' -and $e.job.status -eq 'done') -and $e.job.status -ne 'error') { return $false }
    }
    return $true                                        # nothing open, or every open editor is idle
}
if ($WaitIdle) {
    Say "waiting until the app is idle for $IdleMinutes minute(s)"
    $deadline = (Get-Date).AddHours($MaxWaitHours); $since = $null
    while ($true) {
        if ((Get-Date) -gt $deadline) { Say 'gave up waiting; new version stays in build_out\next'; exit 2 }
        if (Test-Idle (Get-AppState)) { if (-not $since) { $since = Get-Date } } else { $since = $null }
        if ($since -and ((Get-Date) - $since).TotalMinutes -ge $IdleMinutes) { break }
        Start-Sleep -Seconds 15
    }
} elseif (-not (Test-Idle (Get-AppState))) { Say 'app is busy; not swapping (use -WaitIdle)'; exit 3 }

# 3. Swap, with rollback.
$before = Get-AppState
$wasOpen = [bool](Get-Process GTA6SaveEditor -ErrorAction SilentlyContinue)
$inAstra = $before -and $before.mode -eq 'astraxo'      # Astra XO started it: Astra XO starts the new one by itself
Get-Process GTA6SaveEditor -ErrorAction SilentlyContinue | Stop-Process -Force
for ($i = 0; $i -lt 40 -and (Get-Process GTA6SaveEditor -ErrorAction SilentlyContinue); $i++) { Start-Sleep -Milliseconds 500 }
Start-Sleep -Seconds 1
try {
    if (Test-Path $old) { Remove-Item $old -Recurse -Force }
    Move-Item $live $old
    try { Move-Item "$next\GTA6SaveEditor" $live }
    catch { Move-Item $old $live; throw }
    Say 'swapped in the new version (previous one kept in build_out\dist\GTA6SaveEditor.old)'
} catch { Say "SWAP FAILED: $($_.Exception.Message); the previous version is still in place" }

# 4. Reopen like a double-click on the desktop icon (an editor that ran inside Astra XO is restarted by Astra XO).
if ($inAstra) { Say 'the editor ran inside Astra XO: Astra XO starts the new version when its PS5 page needs it' }
elseif ($NoReopen) { Say 'not reopened (-NoReopen)' }
elseif ($wasOpen) {
    Start-Process explorer.exe -ArgumentList ('"{0}"' -f $lnk)
    for ($i = 0; $i -lt 30 -and -not (Get-AppState); $i++) { Start-Sleep 1 }
    $s = Get-AppState
    if ($s) { Say ("app reopened ({0})" -f $s.mode) } else { Say 'APP DID NOT REOPEN' ; exit 4 }
}
Say 'done'
