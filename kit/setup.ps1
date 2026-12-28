# Virus in English (SaturnRecomp) setup.
#
# 1. Takes YOUR Saturn BIOS and YOUR Virus (Japan) disc 1 image (CUE/BIN).
# 2. Builds the SaturnRecomp runtime on this PC from the author's public source (pinned commit),
#    with the same runtime fixes as the Baroque kit.
# 3. Makes the English disc from your disc with kit\patch\apply.py. The kit holds only the English
#    text, its own 6x12 font and the new title-card lettering; everything else comes from your disc.
# Nothing from SaturnRecomp, the BIOS or the game is shipped in this kit.
#
# Run by Virus.exe when needed; safe to re-run. -Root is the app folder (the one with kit\). Your files
# and everything setup downloads go in -Data (RecompLauncher's data folder, or %LOCALAPPDATA%\Virus-SaturnRecomp).
param(
    [Parameter(Mandatory = $true)][string]$Root,
    [string]$Data,
    [string]$Disc,
    [string]$Disc2,
    [string]$Disc3,
    [string]$Bios,
    [switch]$Rebuild,
    [switch]$Repatch,
    [switch]$LauncherProgress   # prepare.ps1: also print RecompLauncher's "progress <0-1> <text>" lines
)
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

$Root = (Resolve-Path -LiteralPath $Root).ProviderPath
if (-not $Data) { $Data = $Root }
New-Item -ItemType Directory -Force -Path $Data | Out-Null
$Data = (Resolve-Path -LiteralPath $Data).ProviderPath
$KitVersion   = (Get-Content -LiteralPath "$Root\kit\runtime-version.txt" -Raw).Trim()
$PatchVersion = (Get-Content -LiteralPath "$Root\kit\patch-version.txt" -Raw).Trim()
$SaturnCommit = '26c9715e5493054b8a205aa31d73d8f125fdd8f5'
$SaturnZip    = "https://codeload.github.com/sonsegajp/SaturnRecomp/zip/$SaturnCommit"
# MSYS2 comes as its .tar.xz, unpacked by the official embeddable Python (python.exe is signed by the Python
# Software Foundation). Setup used to run MSYS2's self-extracting .exe, which is unsigned; some antivirus
# programs (Kaspersky's behaviour detection) stopped setup when a script started a downloaded unsigned .exe.
$MsysUrl      = 'https://github.com/msys2/msys2-installer/releases/download/2026-09-27/msys2-base-x86_64-20260927.tar.xz'
$MsysSha256   = 'ea2f31a0b6ade63914ce441ffb022f0f6aa96982bfefa2326460a26d5fb01322'
$PyEmbedUrl   = 'https://www.python.org/ftp/python/3.14.11/python-3.14.11-embed-amd64.zip'
$PyEmbedSha256 = '52b9775fe08eb7344068fb2ea161482cd78fdccbbe921603271cd60aaaec5964'
$Packages     = 'mingw-w64-x86_64-gcc mingw-w64-x86_64-SDL2 mingw-w64-x86_64-vulkan-headers mingw-w64-x86_64-vulkan-loader mingw-w64-x86_64-shaderc mingw-w64-x86_64-python patch'
# pl_mpeg (MIT, one header) decodes the cleaned-up movies inside the runtime.
$PlMpegCommit = 'c871f2be022ece7ef4f64230b4fb8e1fb9eb6023'
$PlMpegSha256 = '3a8cb30c83c2a1147719c30fe0c8b93da2987aa43140077c575b39aaa75fc2c9'
# ffmpeg makes the cleaned-up movies from your disc at setup; it is not part of the runtime.
$MoviePackages = 'mingw-w64-x86_64-ffmpeg'

$kit     = "$Root\kit"
$tools   = "$Data\tools"
$msys    = "$tools\msys64"
$bash    = "$msys\usr\bin\bash.exe"
$mingw   = "$msys\mingw64\bin"
$build   = "$Data\build"
$src     = "$build\SaturnRecomp"
$runtime = "$Data\runtime"
$game    = "$Data\game"
$english = "$Data\english"

New-Item -ItemType Directory -Force -Path $tools, $build, $runtime, $game, "$Data\bios" | Out-Null
Start-Transcript -LiteralPath "$Data\setup.log" -Force | Out-Null

function Step([string]$m) { Write-Host ''; Write-Host "== $m" -ForegroundColor Cyan }
# How far along setup is, for RecompLauncher. ("$at" always writes a decimal point; -f would follow the PC's language.)
function Progress([double]$at, [string]$m) { if ($LauncherProgress) { Write-Host "progress $at $m" } }
function Native([scriptblock]$b) { $old = $ErrorActionPreference; $ErrorActionPreference = 'Continue'; try { & $b } finally { $ErrorActionPreference = $old } }
function Fail([string]$m) { Write-Host ''; Write-Host "SETUP FAILED: $m" -ForegroundColor Red; Stop-Transcript | Out-Null; exit 1 }

function Pick-File([string]$title, [string]$filter) {
    Add-Type -AssemblyName System.Windows.Forms
    $owner = New-Object System.Windows.Forms.Form -Property @{ TopMost = $true; ShowInTaskbar = $false }
    $dlg = New-Object System.Windows.Forms.OpenFileDialog -Property @{ Title = $title; Filter = $filter }
    try { if ($dlg.ShowDialog($owner) -eq 'OK') { return $dlg.FileName } } finally { $owner.Dispose() }
    return $null
}

# ---------------------------------------------------------------- BIOS
Step 'Your Saturn BIOS'
$biosDst = "$Data\bios\saturn.bin"
if (-not $Bios -and -not (Test-Path -LiteralPath $biosDst)) {
    Write-Host 'Choose your own 512 KB Sega Saturn BIOS dump. A Japanese v1.01 BIOS is the one tested with Virus.'
    $Bios = Pick-File 'Choose your Sega Saturn BIOS (512 KB)' 'Saturn BIOS (*.bin)|*.bin|All files (*.*)|*.*'
    if (-not $Bios) { Fail 'No BIOS chosen.' }
}
if ($Bios) {
    if ((Get-Item -LiteralPath $Bios).Length -ne 524288) { Fail "That BIOS is not 524,288 bytes: $Bios" }
    Copy-Item -LiteralPath $Bios -Destination $biosDst -Force
}
Write-Host "BIOS: $biosDst"

# ---------------------------------------------------------------- disc
function Test-VirusCue([string]$cue, [int]$n = 1) {
    $dir = [IO.Path]::GetDirectoryName((Resolve-Path -LiteralPath $cue).Path)
    $files = @(foreach ($line in Get-Content -LiteralPath $cue) {
        if ($line -match '^\s*FILE\s+(?:"([^"]+)"|(\S+))\s+BINARY\s*$') { if ($Matches[1]) { $Matches[1] } else { $Matches[2] } } })
    if ($files.Count -eq 0) { throw "No FILE lines in $cue" }
    foreach ($f in $files) { if (-not (Test-Path -LiteralPath (Join-Path $dir $f) -PathType Leaf)) { throw "The CUE references a missing file: $f" } }
    if (-not ((Get-Content -LiteralPath $cue -Raw) -match 'MODE1/2352')) { throw 'Track 1 must be a raw MODE1/2352 .bin (a Redump-style CUE/BIN).' }
    $fs = [IO.File]::OpenRead((Join-Path $dir $files[0]))
    try { $buf = New-Object byte[] 96; $fs.Position = 16; [void]$fs.Read($buf, 0, 96) } finally { $fs.Close() }
    $hdr = [Text.Encoding]::ASCII.GetString($buf)
    if (-not $hdr.StartsWith('SEGA SEGASATURN')) { throw 'This is not a Sega Saturn disc image.' }
    if ($hdr.Substring(0x20, 8) -ne 'T-14304G') { throw "This disc is $($hdr.Substring(0x20, 10).Trim()), not Virus (T-14304G)." }
    if (-not $hdr.Contains("CD-$n/3")) { throw "This is not disc $n of Virus." }
}

Step 'Your Virus disc 1'
$stampPatch = "$english\.patch-version"
$haveEnglish = (Test-Path -LiteralPath "$english\Virus (English).cue") -and (Test-Path -LiteralPath $stampPatch) -and
               ((Get-Content -LiteralPath $stampPatch -Raw).Trim() -eq $PatchVersion)
if (-not $haveEnglish -or $Repatch -or $Disc) {
    if (-not $Disc) {
        $local = Get-ChildItem -LiteralPath "$Root\disc", "$Data\disc", $Root -ErrorAction SilentlyContinue |
                 Where-Object { $_.Extension -eq '.cue' } | Select-Object -First 1
        if ($local) { $Disc = $local.FullName }
    }
    if (-not $Disc) {
        Write-Host 'Choose your Virus (Japan) disc 1 image: its .cue file (with the .bin tracks beside it).'
        $Disc = Pick-File 'Choose your Virus disc 1 (.cue)' 'CUE sheet (*.cue)|*.cue'
        if (-not $Disc) { Fail 'No disc chosen.' }
    }
    try { Test-VirusCue $Disc } catch { Fail $_.Exception.Message }
    Write-Host "Disc: $Disc"
}

foreach ($f in 'console.bin') { if (-not (Test-Path -LiteralPath "$game\$f")) { Copy-Item -LiteralPath "$kit\game\$f" -Destination "$game\$f" } }
if (-not (Test-Path -LiteralPath "$Data\settings.ini")) { Copy-Item -LiteralPath "$kit\game\settings.ini" -Destination "$Data\settings.ini" }
Copy-Item -LiteralPath "$kit\game\game.toml.in" -Destination "$game\game.toml" -Force

$stamp = "$runtime\.kit-version"
$runtimeOk = -not $Rebuild -and (Test-Path -LiteralPath "$runtime\saturnwin.exe") -and (Test-Path -LiteralPath $stamp) -and
             ((Get-Content -LiteralPath $stamp -Raw).Trim() -eq $KitVersion)
$python = "$mingw\python.exe"

# ---------------------------------------------------------------- toolchain (compiler + Python)
$marker = "$tools\.packages"
if (-not $runtimeOk -or -not (Test-Path -LiteralPath $python) -or -not (Test-Path -LiteralPath $marker) -or
    (Get-Content -LiteralPath $marker -Raw).Trim() -ne $Packages) {
    Step 'Build tools (portable MSYS2 with GCC and Python, about 1 GB, kept in tools\)'
    if (-not (Test-Path -LiteralPath $bash)) {
        $txz = "$tools\msys2-base.tar.xz"; $pyzip = "$tools\python-embed.zip"; $pyembed = "$tools\python-embed"
        Write-Host 'Downloading MSYS2 2026-09-27...'
        Progress 0.1 'Downloading the build tools'
        Invoke-WebRequest $MsysUrl -OutFile $txz -UseBasicParsing
        if ((Get-FileHash -LiteralPath $txz -Algorithm SHA256).Hash -ne $MsysSha256) { Remove-Item -LiteralPath $txz; Fail 'MSYS2 download failed its checksum.' }
        Write-Host 'Downloading Python (embeddable, from python.org) to unpack it...'
        Invoke-WebRequest $PyEmbedUrl -OutFile $pyzip -UseBasicParsing
        if ((Get-FileHash -LiteralPath $pyzip -Algorithm SHA256).Hash -ne $PyEmbedSha256) { Remove-Item -LiteralPath $pyzip; Fail 'The Python download failed its checksum.' }
        if (Test-Path -LiteralPath $pyembed) { Remove-Item -LiteralPath $pyembed -Recurse -Force }
        Expand-Archive -LiteralPath $pyzip -DestinationPath $pyembed
        Write-Host 'Unpacking MSYS2...'
        Progress 0.13 'Unpacking the build tools'
        # Unpack beside tools\msys64 and move it into place only when complete, so an interrupted unpack
        # (closed window, full disk) is redone next time instead of passing the bash.exe check half-made.
        $unpack = "$tools\msys64.unpack"
        if (Test-Path -LiteralPath $unpack) { Remove-Item -LiteralPath $unpack -Recurse -Force }
        if (Test-Path -LiteralPath $msys) { Remove-Item -LiteralPath $msys -Recurse -Force }
        Native { & "$pyembed\python.exe" -I -c 'import sys, tarfile; tarfile.open(sys.argv[1]).extractall(sys.argv[2], filter=''tar'')' $txz $unpack 2>&1 | ForEach-Object { "$_" } }
        $unpacked = $LASTEXITCODE -eq 0 -and (Test-Path -LiteralPath "$unpack\msys64\usr\bin\bash.exe")
        Remove-Item -LiteralPath $txz, $pyzip -Force
        Remove-Item -LiteralPath $pyembed -Recurse -Force
        if (-not $unpacked) { Remove-Item -LiteralPath $unpack -Recurse -Force -ErrorAction SilentlyContinue; Fail 'MSYS2 did not unpack (is the disk full?).' }
        Move-Item -LiteralPath "$unpack\msys64" -Destination $msys
        Remove-Item -LiteralPath $unpack -Recurse -Force
        if (-not (Test-Path -LiteralPath $bash)) { Fail 'MSYS2 did not unpack.' }
    }
    Write-Host 'Installing the compiler, libraries and Python (this is the slow part)...'
    # On its first start MSYS2 makes its package keyring, then asks a public key server to refresh each key, with no
    # time limit: a server that accepts the connection and stays silent held setup here for good. The keys that come
    # with MSYS2, and later with its keyring package, are enough to check the packages, so leave the refresh out.
    $keyPost = "$msys\etc\post-install\07-pacman-key.post"
    if (Test-Path -LiteralPath $keyPost) {
        $post = [IO.File]::ReadAllText($keyPost)
        [IO.File]::WriteAllText($keyPost, ($post -replace '(?m)^[^\n]*pacman-key --refresh-keys[^\n]*\n', ''))
    }
    Progress 0.18 'Starting the build tools for the first time'
    Native { & $bash -lc 'true' 2>&1 | ForEach-Object { "$_" } }
    Progress 0.2 'Updating the build tools (download)'
    Native { & $bash -lc 'pacman -Syu --noconfirm' 2>&1 | Out-Null }
    Native { & $bash -lc 'pacman -Syu --noconfirm' 2>&1 | Out-Null }
    Progress 0.3 'Installing the compiler (large download, the slowest part)'
    Native { & $bash -lc "pacman -S --needed --noconfirm $Packages" 2>&1 | Select-Object -Last 3 | ForEach-Object { "$_" } }
    foreach ($exe in 'gcc.exe', 'glslc.exe', 'SDL2.dll', 'python.exe') { if (-not (Test-Path -LiteralPath "$mingw\$exe")) { Fail "The build tools are missing $exe." } }
    Set-Content -LiteralPath $marker -Value $Packages
}

# ---------------------------------------------------------------- runtime
if ($runtimeOk) {
    Step 'The runtime is already built for this version.'
} else {
    Step "SaturnRecomp source ($($SaturnCommit.Substring(0, 7)), from github.com/sonsegajp/SaturnRecomp)"
    Progress 0.5 'Downloading the runtime source'
    $zip = "$build\SaturnRecomp.zip"; $tmp = "$build\extract"
    Write-Host 'Downloading...'
    Invoke-WebRequest $SaturnZip -OutFile $zip -UseBasicParsing
    if (Test-Path -LiteralPath $tmp) { Remove-Item -LiteralPath $tmp -Recurse -Force }
    Expand-Archive -LiteralPath $zip -DestinationPath $tmp
    if (Test-Path -LiteralPath $src) { Remove-Item -LiteralPath $src -Recurse -Force }
    Move-Item -LiteralPath "$tmp\SaturnRecomp-$SaturnCommit" -Destination $src
    Remove-Item -LiteralPath $tmp, $zip -Recurse -Force
    Write-Host 'Applying the runtime fixes...'
    foreach ($p in Get-ChildItem -LiteralPath "$kit\patches" -Filter *.patch | Sort-Object Name) {
        Native { & "$msys\usr\bin\patch.exe" -p1 --forward --no-backup-if-mismatch -d $src -i $p.FullName 2>&1 | ForEach-Object { "$_" } }
        if ($LASTEXITCODE -ne 0) { Fail "Patch $($p.Name) did not apply." }
    }

    # libchdr is part of the patched runtime build (kit\libchdr.sha256 pins every file)
    Step 'libchdr'
    $chdrList = Get-Content -LiteralPath "$kit\libchdr.sha256"
    $chdrCommit = [regex]::Match($chdrList[0], '@ ([0-9a-f]{40})').Groups[1].Value
    $chdrFiles = @($chdrList | Where-Object { $_ -match '^[0-9a-f]{64}  ' } | ForEach-Object { , @($_.Substring(0, 64), $_.Substring(66)) })
    if (-not $chdrCommit -or -not $chdrFiles.Count) { Fail 'kit\libchdr.sha256 is not in the expected format.' }
    $chdr = "$tools\libchdr"
    function Test-Libchdr {
        foreach ($e in $chdrFiles) {
            $f = Join-Path $chdr $e[1]
            if (-not (Test-Path -LiteralPath $f) -or (Get-FileHash -LiteralPath $f -Algorithm SHA256).Hash.ToLowerInvariant() -ne $e[0]) { return $false }
        }
        return $true
    }
    if (-not (Test-Libchdr)) {
        Write-Host "Downloading libchdr $($chdrCommit.Substring(0, 7))..."
        $dl = "$build\libchdr-download"
        if (Test-Path -LiteralPath $dl) { Remove-Item -LiteralPath $dl -Recurse -Force }
        New-Item -ItemType Directory -Force -Path $dl | Out-Null
        Invoke-WebRequest "https://codeload.github.com/rtissera/libchdr/zip/$chdrCommit" -OutFile "$dl\libchdr.zip" -UseBasicParsing
        Expand-Archive -LiteralPath "$dl\libchdr.zip" -DestinationPath "$dl\x"
        $top = (Get-ChildItem "$dl\x" -Directory | Select-Object -First 1).FullName
        if (Test-Path -LiteralPath $chdr) { Remove-Item -LiteralPath $chdr -Recurse -Force }
        foreach ($e in $chdrFiles) {
            $from = Join-Path $top $e[1]
            if (-not (Test-Path -LiteralPath $from) -or (Get-FileHash -LiteralPath $from -Algorithm SHA256).Hash.ToLowerInvariant() -ne $e[0]) {
                Remove-Item -LiteralPath $dl -Recurse -Force; Fail "libchdr failed its checksum: $($e[1])"
            }
            $to = Join-Path $chdr $e[1]
            New-Item -ItemType Directory -Force -Path (Split-Path -Parent $to) | Out-Null
            Copy-Item -LiteralPath $from -Destination $to
        }
        Remove-Item -LiteralPath $dl -Recurse -Force
    }
    New-Item -ItemType Directory -Force -Path "$src\external" | Out-Null
    Copy-Item -LiteralPath $chdr -Destination "$src\external\libchdr" -Recurse -Force

    Step 'pl_mpeg'
    $plm = "$tools\pl_mpeg\pl_mpeg.h"
    if (-not (Test-Path -LiteralPath $plm) -or (Get-FileHash -LiteralPath $plm -Algorithm SHA256).Hash.ToLowerInvariant() -ne $PlMpegSha256) {
        Write-Host "Downloading pl_mpeg $($PlMpegCommit.Substring(0, 7))..."
        New-Item -ItemType Directory -Force -Path (Split-Path -Parent $plm) | Out-Null
        Invoke-WebRequest "https://raw.githubusercontent.com/phoboslab/pl_mpeg/$PlMpegCommit/pl_mpeg.h" -OutFile "$plm.part" -UseBasicParsing
        if ((Get-FileHash -LiteralPath "$plm.part" -Algorithm SHA256).Hash.ToLowerInvariant() -ne $PlMpegSha256) { Remove-Item -LiteralPath "$plm.part"; Fail 'pl_mpeg failed its checksum.' }
        Move-Item -LiteralPath "$plm.part" -Destination $plm -Force
    }
    New-Item -ItemType Directory -Force -Path "$src\external\pl_mpeg" | Out-Null
    Copy-Item -LiteralPath $plm -Destination "$src\external\pl_mpeg\pl_mpeg.h" -Force

    Step 'Building the runtime (a few minutes)'
    Progress 0.55 'Building the runtime'
    $env:PATH = "$mingw;$env:PATH"
    $env:SATURN_MINGW_BIN = $mingw
    foreach ($s in 'vdp1.comp', 'vdp2.comp', 'postprocess.comp', 'game_overlay.vert', 'game_overlay.frag') {
        Native { & "$mingw\glslc.exe" "$src\runner\shaders\$s" -O -o "$src\runner\shaders\$s.spv" }
        if ($LASTEXITCODE -ne 0) { Fail "Shader $s did not compile." }
    }
    # GCC names the profile after the whole source path, inside this folder, so that path is in the file's
    # path twice: keep the folder short, or a deep data folder passes Windows' 260 characters.
    $pgoRoot = "$build\pgo"
    if (Test-Path -LiteralPath $pgoRoot) { Remove-Item -LiteralPath $pgoRoot -Recurse -Force }
    $pgoDir = "$pgoRoot\" + (($src -replace ':', '~') -replace '/', '\')
    New-Item -ItemType Directory -Force -Path $pgoDir | Out-Null
    foreach ($g in Get-ChildItem -LiteralPath "$kit\pgo" -Filter *.gcda) {
        Copy-Item -LiteralPath $g.FullName -Destination "$pgoDir\out#runtime-build#obj#$($g.Name)"
    }
    Push-Location $src
    try {
        Native { & powershell -NoProfile -ExecutionPolicy Bypass -File "$src\tools\build_runtime.ps1" -Profile use -ProfileDir $pgoRoot 2>&1 | Out-Null }
        if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath "$src\out\runtime-build\saturnwin.exe")) {
            Write-Host 'The optimized build did not match this compiler; building the standard version instead.' -ForegroundColor Yellow
            Remove-Item -LiteralPath "$src\out\runtime-build" -Recurse -Force -ErrorAction SilentlyContinue
            Native { & powershell -NoProfile -ExecutionPolicy Bypass -File "$src\tools\build_runtime.ps1" -Profile off 2>&1 | Select-Object -Last 3 | ForEach-Object { "$_" } }
        } else { Write-Host 'Optimized (PGO) build OK.' }
    } finally { Pop-Location }
    if (-not (Test-Path -LiteralPath "$src\out\runtime-build\saturnwin.exe")) { Fail "The runtime did not build. See $Data\setup.log." }
    New-Item -ItemType Directory -Force -Path "$runtime\shaders" | Out-Null
    Copy-Item -LiteralPath "$src\out\runtime-build\saturnwin.exe" -Destination $runtime -Force
    Copy-Item -Path "$src\runner\shaders\*.spv" -Destination "$runtime\shaders" -Force
    Set-Content -LiteralPath $stamp -Value $KitVersion
}

# ---------------------------------------------------------------- runtime DLLs
# Current MSYS2 ships SDL2 as sdl2-compat, which loads SDL3.dll at run time (not an import, so it
# has to be named here); SDL3 in turn imports libiconv-2.dll. Copy every MinGW DLL the runtime needs,
# following import tables, so a newer MSYS2 cannot leave the game unable to start. Runs on every
# setup, which also repairs installs made before this was added.
function Get-Imports([string]$file) {
    $out = Native { & "$mingw\objdump.exe" -p $file 2>$null }
    @($out | Where-Object { $_ -match 'DLL Name:\s*(\S+)' } | ForEach-Object { ($_ -replace '.*DLL Name:\s*', '').Trim() })
}
$queue = New-Object System.Collections.Generic.Queue[string]
$seen = @{}
$queue.Enqueue("$runtime\saturnwin.exe")
foreach ($extra in 'SDL3.dll') { if (Test-Path -LiteralPath "$mingw\$extra") { $queue.Enqueue("$mingw\$extra") } }
while ($queue.Count) {
    $f = $queue.Dequeue()
    $name = [IO.Path]::GetFileName($f)
    if ($seen.ContainsKey($name.ToLowerInvariant())) { continue }
    $seen[$name.ToLowerInvariant()] = 1
    if ($f.StartsWith($mingw, [StringComparison]::OrdinalIgnoreCase)) { Copy-Item -LiteralPath $f -Destination $runtime -Force }
    foreach ($dll in Get-Imports $f) {
        # system DLLs are not in mingw64\bin; vulkan-1.dll is the GPU driver's loader, never shadow it
        if ($dll -ne 'vulkan-1.dll' -and (Test-Path -LiteralPath "$mingw\$dll")) { $queue.Enqueue("$mingw\$dll") }
    }
}
Remove-Item -LiteralPath "$runtime\vulkan-1.dll" -ErrorAction SilentlyContinue   # an earlier kit build copied it
Write-Host ('Runtime DLLs: ' + ((Get-ChildItem -LiteralPath $runtime -Filter *.dll | ForEach-Object Name) -join ', '))

# ---------------------------------------------------------------- English disc
if (-not $haveEnglish -or $Repatch -or $Disc) {
    Step 'Making the English disc from your disc (about a minute; needs ~550 MB free)'
    Progress 0.75 'Making the English disc'
    New-Item -ItemType Directory -Force -Path $english | Out-Null
    Remove-Item -LiteralPath $stampPatch -ErrorAction SilentlyContinue
    $env:PYTHONUTF8 = '1'
    Native { & $python -X utf8 "$kit\patch\apply.py" $Disc $english 2>&1 | ForEach-Object { "$_" } }
    if ($LASTEXITCODE -ne 0) { Fail 'The English disc could not be made (details above).' }
    Set-Content -LiteralPath $stampPatch -Value $PatchVersion
} else {
    Step 'The English disc is already made for this version.'
}

# ---------------------------------------------------------------- discs 2 and 3 (optional)
# Each is made when its Japanese disc is given (or was given before: the path is remembered in
# english\discN-source.txt) and the English copy is missing or from an older kit.
foreach ($n in 2, 3) {
    $explicit = if ($n -eq 2) { $Disc2 } else { $Disc3 }
    $given = $explicit
    $srcFile = "$english\disc$n-source.txt"
    $cueN = "$english\Virus (English) (Disc $n).cue"
    $stampN = "$english\.patch-version-disc$n"
    if (-not $given -and (Test-Path -LiteralPath $srcFile)) {
        $saved = (Get-Content -LiteralPath $srcFile -Raw).Trim()
        if (Test-Path -LiteralPath $saved -PathType Leaf) { $given = $saved }
    }
    if (-not $given -and $Disc -and $Disc -match 'Disc 1') {
        # Redump names: "...(Disc 1)\...(Disc 1).cue" sits beside "...(Disc 2)\...(Disc 2).cue"
        $guess = $Disc -replace 'Disc 1', "Disc $n"
        if ((Test-Path -LiteralPath $guess -PathType Leaf) -and $(try { Test-VirusCue $guess $n; $true } catch { $false })) {
            $given = $guess
            Write-Host "Found disc ${n} beside disc 1: $guess"
        }
    }
    $fresh = (Test-Path -LiteralPath $cueN) -and (Test-Path -LiteralPath $stampN) -and
             ((Get-Content -LiteralPath $stampN -Raw).Trim() -eq $PatchVersion)
    if ($given -and ($explicit -or -not $fresh -or $Repatch)) {
        try { Test-VirusCue $given $n } catch { Fail $_.Exception.Message }
        Step "Making English disc $n from your disc $n (about a minute; needs ~650 MB free)"
        Progress 0.8 "Making English disc $n"
        Remove-Item -LiteralPath $stampN -ErrorAction SilentlyContinue
        $env:PYTHONUTF8 = '1'
        Native { & $python -X utf8 "$kit\patch\apply.py" $given $english 2>&1 | ForEach-Object { "$_" } }
        if ($LASTEXITCODE -ne 0) { Fail "English disc $n could not be made (details above)." }
        Set-Content -LiteralPath $stampN -Value $PatchVersion
        Set-Content -LiteralPath $srcFile -Value $given
    }
    if (Test-Path -LiteralPath $cueN) { Write-Host "Disc ${n}: $cueN" }
}
# game.toml: the template, plus disc2/disc3 lines for the English discs that exist (F4 or the game swaps them)
$lines = (Get-Content -LiteralPath "$kit\game\game.toml.in") | ForEach-Object {
    $_
    if ($_ -match '^disc\s*=') {
        foreach ($n in 2, 3) {
            if (Test-Path -LiteralPath "$english\Virus (English) (Disc $n).cue") { "disc$n      = `"../english/Virus (English) (Disc $n).cue`"" }
        }
    }
}
Set-Content -LiteralPath "$game\game.toml" -Value $lines

# ---------------------------------------------------------------- cleaned-up movies (optional)
# ffmpeg decodes every movie on the English discs and keeps a cleaned, upscaled MPEG-1 copy in movies\.
# The runtime shows it in place of the game's own decode (setting "Movies"). Nothing here can stop
# the game: a movie that is not made is shown as on the disc, and any error only prints a warning.
function Read-Marker([string]$p) { if (Test-Path -LiteralPath $p) { "$(Get-Content -LiteralPath $p -Raw -Encoding UTF8)".Trim() } else { '' } }
try {
    $movies = "$Data\movies"
    $cues = @("$english\Virus (English).cue") + @(2, 3 | ForEach-Object { "$english\Virus (English) (Disc $_).cue" } | Where-Object { Test-Path -LiteralPath $_ })
    $movieStamp = ((Get-FileHash -LiteralPath "$kit\movies.py" -Algorithm SHA256).Hash + ' ' + ($cues -join '|'))
    $movieMarker = "$movies\.made"
    if ((Read-Marker $movieMarker) -eq $movieStamp) {
        Step 'The cleaned-up movies are already made.'
    } else {
        Step 'Cleaning up the movies (MPEG-1, about 2 to 3 minutes per disc the first time; about 850 MB for all three discs)'
        Progress 0.85 'Cleaning up the movies'
        $ffmpeg = "$mingw\ffmpeg.exe"
        $ffMarker = "$tools\.packages-movies"
        if (-not (Test-Path -LiteralPath $ffmpeg) -or (Read-Marker $ffMarker) -ne $MoviePackages) {
            Write-Host 'Installing ffmpeg into the build tools...'
            Native { & $bash -lc "pacman -S --needed --noconfirm $MoviePackages" 2>&1 | Select-Object -Last 3 | ForEach-Object { "$_" } }
            if (-not (Test-Path -LiteralPath $ffmpeg)) {
                # The package list from the first install can be too old to download from: update, then retry.
                Native { & $bash -lc 'pacman -Syu --noconfirm' 2>&1 | Out-Null }
                Native { & $bash -lc 'pacman -Syu --noconfirm' 2>&1 | Out-Null }
                Native { & $bash -lc "pacman -S --needed --noconfirm $MoviePackages" 2>&1 | Select-Object -Last 3 | ForEach-Object { "$_" } }
            }
            if (Test-Path -LiteralPath $ffmpeg) { Set-Content -LiteralPath $ffMarker -Value $MoviePackages -Encoding UTF8 }
        }
        if (Test-Path -LiteralPath $ffmpeg) {
            $env:PATH = "$mingw;$env:PATH"
            $movieArgs = @("$kit\movies.py", '--out', $movies, '--ext', 'AVI', '--ffmpeg', $ffmpeg)
            foreach ($c in $cues) { $movieArgs += @('--disc', $c) }
            Native { & $python -I -X utf8 @movieArgs 2>&1 | ForEach-Object { "$_" } }
            if ($LASTEXITCODE -eq 0) { Set-Content -LiteralPath $movieMarker -Value $movieStamp -Encoding UTF8 }
            else { Write-Host 'Some movies could not be cleaned up; those show as the original. Setup tries again next time.' -ForegroundColor Yellow }
        } else {
            Write-Host 'ffmpeg could not be installed; the game shows its own movies. Run setup again to retry.' -ForegroundColor Yellow
        }
    }
} catch {
    Write-Host "The movies could not be cleaned up ($($_.Exception.Message)); the game shows its own." -ForegroundColor Yellow
}
Write-Host ''
Write-Host 'Setup complete. Starting Virus...' -ForegroundColor Green
Stop-Transcript | Out-Null
exit 0
