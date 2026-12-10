# Capture ONLY the WoW game window so Claude can see the game (not the rest of your desktop).
# Read-only: takes a picture, never sends input. Output: .shots\latest.png (git-ignored).
# Exits with an error if WoW isn't running or is minimized - it never falls back to the full screen.
param([string]$Out = (Join-Path $PSScriptRoot "..\.shots\latest.png"), [double]$Scale = 0.6)
Add-Type -AssemblyName System.Drawing
Add-Type @"
using System; using System.Runtime.InteropServices;
public class W { [StructLayout(LayoutKind.Sequential)] public struct R { public int L, T, Ri, B; }
  [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out R r);
  [DllImport("user32.dll")] public static extern bool IsIconic(IntPtr h); }
"@
$p = Get-Process | Where-Object { $_.ProcessName -match '^Wow' -and $_.MainWindowHandle -ne 0 } | Select-Object -First 1
if (-not $p) { Write-Error "WoW isn't running (no game window found)."; exit 1 }
if ([W]::IsIconic($p.MainWindowHandle)) { Write-Error "WoW is minimized."; exit 1 }
$r = New-Object W+R; [void][W]::GetWindowRect($p.MainWindowHandle, [ref]$r)
$w = $r.Ri - $r.L; $h = $r.B - $r.T
$full = New-Object System.Drawing.Bitmap $w, $h
$g = [System.Drawing.Graphics]::FromImage($full)
$g.CopyFromScreen($r.L, $r.T, 0, 0, $full.Size)
$small = New-Object System.Drawing.Bitmap $full, ([int]($w * $Scale)), ([int]($h * $Scale))
New-Item -ItemType Directory -Force (Split-Path $Out) | Out-Null
$small.Save($Out, [System.Drawing.Imaging.ImageFormat]::Png)
$g.Dispose(); $full.Dispose(); $small.Dispose()
Write-Output (Resolve-Path $Out)
