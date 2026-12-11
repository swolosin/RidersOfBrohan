# Install or update the ClaudeGuide addon in WoW: Forever. Safe to re-run after `git pull`:
# your plan (Data\ClaudeNotes.lua) and companion status (Data\Companion.lua) are never overwritten.
#   powershell -ExecutionPolicy Bypass -File tools\install.ps1
#   powershell -ExecutionPolicy Bypass -File tools\install.ps1 -Wow "D:\Games\World of Warcraft\_forever_"
#   -NoEnv: don't save a custom WoW path to the user's environment (for testing)
param([string]$Wow = $(if ($env:WOW_FOREVER_DIR) { $env:WOW_FOREVER_DIR } else { "C:\Program Files (x86)\World of Warcraft\_forever_" }),
      [switch]$NoEnv)
$ErrorActionPreference = "Stop"
$root = Split-Path $PSScriptRoot -Parent
$src = Join-Path $root "ClaudeGuide"
$addons = Join-Path $Wow "Interface\AddOns"
$dst = Join-Path $addons "ClaudeGuide"
if (-not (Test-Path (Join-Path $Wow "Wow.exe")) -and -not (Test-Path $addons)) {
    throw "WoW: Forever not found at '$Wow'. Pass -Wow '<path to _forever_ folder>'."
}
New-Item -ItemType Directory -Force $addons | Out-Null
$item = Get-Item $dst -Force -ErrorAction SilentlyContinue
if ($item -and $item.LinkType) { $item.Delete() }            # old link -> replace with a real copy
$keep = @("ClaudeNotes.lua", "Companion.lua")
robocopy $src $dst /E /XF @keep /NFL /NDL /NJH /NJS /NP | Out-Null
if ($LASTEXITCODE -ge 8) { throw "Copy failed (robocopy $LASTEXITCODE)" }
foreach ($f in $keep) {                                        # first install only
    $d = Join-Path $dst "Data\$f"
    if (-not (Test-Path $d)) { Copy-Item (Join-Path $src "Data\$f") $d }
}
Write-Host "Addon installed: $dst"
if (-not $NoEnv -and $Wow -ne "C:\Program Files (x86)\World of Warcraft\_forever_" -and $env:WOW_FOREVER_DIR -ne $Wow) {
    setx WOW_FOREVER_DIR "$Wow" | Out-Null
    Write-Host "Saved WOW_FOREVER_DIR=$Wow (reopen terminals / AI apps to pick it up)."
}
if (Get-Command uv -ErrorAction SilentlyContinue) {
    & uv run --quiet --directory (Join-Path $root "mcp") wow-forever-guide-mcp --help | Out-Null
    if ($LASTEXITCODE -eq 0) { Write-Host "MCP server OK." } else { Write-Warning "MCP server failed to start - see SETUP.md." }
} else {
    Write-Warning "uv not installed yet (needed for the AI side) - see SETUP.md step 2."
}
Write-Host "Restart WoW fully, then type /cg in game."
