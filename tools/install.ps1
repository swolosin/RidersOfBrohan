# Installs RidersOfBrohan into WoW: Forever by linking the repo's addon folder
# into Interface\AddOns (a directory junction - no admin needed). Edits in the
# repo are live in game after /reload.
#   powershell -ExecutionPolicy Bypass -File tools\install.ps1
#   powershell -ExecutionPolicy Bypass -File tools\install.ps1 -Copy   # plain copy instead of a link
param(
    [string]$Wow = "C:\Program Files (x86)\World of Warcraft\_forever_",
    [switch]$Copy
)
$ErrorActionPreference = "Stop"
$src = Join-Path (Split-Path $PSScriptRoot -Parent) "RidersOfBrohan"
$addons = Join-Path $Wow "Interface\AddOns"
$dst = Join-Path $addons "RidersOfBrohan"

if (-not (Test-Path $addons)) { throw "AddOns folder not found: $addons" }

if (Test-Path $dst) {
    $item = Get-Item $dst -Force
    if ($item.LinkType -eq "Junction" -or $item.LinkType -eq "SymbolicLink") {
        Write-Host "Removing old link $dst"
        $item.Delete()
    } else {
        $backup = "$dst.bak-$(Get-Date -Format yyyyMMdd-HHmmss)"
        Write-Host "Existing folder moved to $backup"
        Move-Item $dst $backup
    }
}

if ($Copy) {
    Copy-Item $src $dst -Recurse
    Write-Host "Copied $src -> $dst"
} else {
    New-Item -ItemType Junction -Path $dst -Target $src | Out-Null
    Write-Host "Linked $dst -> $src"
}
Write-Host "Done. In game: enable 'Claude Guide' in the AddOns list (or /reload if already in game)."
