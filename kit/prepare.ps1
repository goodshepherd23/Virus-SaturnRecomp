# Headless setup for RecompLauncher (see recomplauncher.json). Virus.exe does not use this.
# Takes the disc (.cue) and the Saturn BIOS the player picked in the launcher and runs setup.ps1 with both,
# so nothing opens a file picker. Prints "progress <0-1> <text>" lines.
param(
    [Parameter(Mandatory = $true)][string]$Disc,
    [Parameter(Mandatory = $true)][string]$Bios,
    [Parameter(Mandatory = $true)][string]$Install,
    [Parameter(Mandatory = $true)][string]$Local
)
$ErrorActionPreference = 'Stop'
function Progress($p, $t) { Write-Host ("progress {0} {1}" -f $p, $t) }
function Fail($m) { [Console]::Error.WriteLine($m); exit 1 }

# The same data folder Virus.exe uses: next to it when portable.txt exists.
$Data = if (Test-Path -LiteralPath (Join-Path $Install 'portable.txt')) { $Install } else { Join-Path $Local 'Virus-SaturnRecomp' }
New-Item -ItemType Directory -Force -Path $Data | Out-Null

Progress 0.02 'Checking the BIOS and disc'
if (-not (Test-Path -LiteralPath $Bios -PathType Leaf)) { Fail 'The BIOS file is missing.' }
if ((Get-Item -LiteralPath $Bios).Length -ne 524288) { Fail 'That BIOS is not 512 KB. Pick a Sega Saturn BIOS dump (.bin).' }
if (-not (Test-Path -LiteralPath $Disc -PathType Leaf)) { Fail 'The disc image is missing.' }
if ([IO.Path]::GetExtension($Disc).ToLowerInvariant() -ne '.cue') {
    Fail 'Pick the .cue of Virus disc 1 (CUE/BIN). The English disc is made from its raw tracks, so .chd and .iso cannot be used.'
}

# Discs 2 and 3 are optional; the launcher passes them as VIRUS_DISC2 / VIRUS_DISC3 when chosen.
$more = @{}   # named parameters for setup.ps1 (a hashtable: an array would bind positionally in-process)
foreach ($n in 2, 3) {
    $p = [Environment]::GetEnvironmentVariable("VIRUS_DISC$n")
    if ($p -and $p -notmatch '\{input:') {
        if (-not (Test-Path -LiteralPath $p -PathType Leaf) -or [IO.Path]::GetExtension($p).ToLowerInvariant() -ne '.cue') {
            Fail "Disc $n must be the .cue of Virus disc $n (CUE/BIN)."
        }
        $more["Disc$n"] = $p
    }
}

Progress 0.1 'Building the runtime and making the English discs (this takes a while the first time)'
# Run setup.ps1 in this PowerShell rather than starting a second, hidden one.
$global:LASTEXITCODE = 0
& (Join-Path $Install 'kit\setup.ps1') -Root $Install -Data $Data -Disc $Disc -Bios $Bios @more
if ($LASTEXITCODE -ne 0) { Fail "Setup failed (exit $LASTEXITCODE). See setup.log in $Data." }
Progress 1 'Ready'
exit 0
