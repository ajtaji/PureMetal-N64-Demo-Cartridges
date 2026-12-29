# PureMetal tech demo: the grand hall
#
# The idea shown here - mega textures on the Nintendo 64: a picture far larger than the 4 KB texture memory, kept
# as mipmap levels cut into pieces that fit it and loaded as the view needs them - was demonstrated on real
# hardware by James Lambert in "megatextures", his entry for the 2023 N64brew game jam (video: "How I implemented
# MegaTextures on real Nintendo 64 hardware"). This program is an independent implementation in PureMetal, made
# from the public description of the idea. It contains none of his code, tools or art.
# build.ps1 - builds the demo's cartridge, GrandHall.z64
#
#   .\build.ps1 [-StandIn | -Pack <mega.mtx>] [-Out <folder>] [-Forge <PureMetalForge.exe>]
#
#   (neither)  the hall's real pack: drawn by ..\MegaTexture\mt_gen.py (Python with Pillow and numpy) into the output
#              folder when it is not there yet. Delete mega.mtx there to have it drawn again
#   -StandIn   the stand-in pack of ..\MegaTexture\mt_testpack.py (Python alone, a second or two)
#   -Pack      a pack that is already made; it is copied into the output folder
#   -Out       where the cartridge and everything made on the way goes; without it this folder
#   -Forge     PureMetalForge.exe; without it the one on the PATH
# 1. the hall's pack, checked   2. the teapot, its reflection made from that pack, the sparks (gh_assets.py)
# 3. the two fonts (tools/pmfont.py beside the compiler)   4. the program
param([switch]$StandIn, [string]$Pack = "",
      [string]$Out = $PSScriptRoot, [string]$Forge = "")
$ErrorActionPreference = "Stop"
if ($StandIn -and $Pack) { throw "give -StandIn or -Pack, not both" }
if ($Forge -eq "") {
  if (Get-Command PureMetalForge.exe -ErrorAction SilentlyContinue) { $Forge = (Get-Command PureMetalForge.exe).Source }
  else { throw "PureMetalForge.exe was not found: put it on the PATH or pass -Forge <path>" }
}
$Forge = (Resolve-Path $Forge).Path
if ($Pack) { $Pack = (Resolve-Path $Pack).Path }
New-Item -ItemType Directory -Force $Out | Out-Null
$Out = (Resolve-Path $Out).Path
Set-Location $PSScriptRoot
$hall = Join-Path $PSScriptRoot "..\MegaTexture"
$mtx = Join-Path $Out "mega.mtx"
# this file stands beside a mega.mtx that is not the hall's real pack: the next plain build must not take it for one
$other = Join-Path $Out "mega.other"
if ($StandIn) {
  Set-Content $other "the stand-in pack"
  & python -I (Join-Path $hall "mt_testpack.py") $mtx
} elseif ($Pack) {
  if ($Pack -ne $mtx) { Set-Content $other "a pack given with -Pack"; Copy-Item $Pack $mtx -Force }
  & python -I (Join-Path $hall "mt_testpack.py") --verify $mtx
} else {
  if ((Test-Path $other) -or -not (Test-Path $mtx)) {
    Remove-Item $mtx -ErrorAction SilentlyContinue
    & python -I (Join-Path $hall "mt_gen.py") --out $Out
    if ($LASTEXITCODE -ne 0) { Remove-Item $mtx -ErrorAction SilentlyContinue; throw "the pack was not drawn" }
    Remove-Item $other -ErrorAction SilentlyContinue
  }
  & python -I (Join-Path $hall "mt_gen.py") --verify $mtx
}
if ($LASTEXITCODE -ne 0) { throw "the pack is not right" }
& python -I gh_assets.py $mtx $Out
if ($LASTEXITCODE -ne 0) { throw "the teapot, its reflection or the sparks were not made" }
$tool = Join-Path (Split-Path $Forge) "tools\pmfont.py"
& python -I $tool (Join-Path $hall "Lato-Regular.ttf") (Join-Path $Out "gh_small.pmft") --size 11 --range 0x20-0x7E --style 0=FFFFFFFF --style 1=FFD040FF | Out-Null
if ($LASTEXITCODE -ne 0) { throw "the font did not build" }
& python -I $tool (Join-Path $hall "Lato-Regular.ttf") (Join-Path $Out "gh_title.pmft") --size 14 --range 0x20-0x7E --style 0=FFD040FF | Out-Null
if ($LASTEXITCODE -ne 0) { throw "the title's font did not build" }
# (the compiler is a windowed program: PowerShell waits for it and sees its exit code only when it is started this way.
#  It looks for the cartridge's files beside the program first, then beside the output: they are there)
$bin = Join-Path $Out "GrandHall.bin"
Remove-Item (Join-Path $Out "GrandHall.z64") -ErrorAction SilentlyContinue
$fp = Start-Process -FilePath $Forge -ArgumentList '--compile','grand_hall.n64','-o',"`"$bin`"" -NoNewWindow -Wait -PassThru
if ($fp.ExitCode -ne 0) { throw "the demo did not compile" }
"built " + (Join-Path $Out "GrandHall.z64")
