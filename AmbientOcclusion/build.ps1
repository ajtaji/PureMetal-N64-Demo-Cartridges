# PureMetal tech demo: ambient occlusion
#
# Screen-space ambient occlusion: Martin Mittring, "Finding Next Gen: CryEngine 2" (Crytek), 2007. This program is an
# independent implementation in PureMetal for the Nintendo 64, made from the public description of the idea.
#
# build.ps1 - builds the demo's cartridge, AmbientOcclusion.z64
#
#   .\build.ps1 [-Out <folder>] [-Forge <PureMetalForge.exe>]
#
#   -Out     where the cartridge and everything made on the way goes; without it this folder
#   -Forge   PureMetalForge.exe; without it the one on the PATH
# 1. the courtyard's meshes and textures (ao_assets.py: Python with Pillow and numpy)   2. the fonts (tools/pmfont.py beside the compiler)   3. the program
param([string]$Out = $PSScriptRoot, [string]$Forge = "")
$ErrorActionPreference = "Stop"
if ($Forge -eq "") {
  if (Get-Command PureMetalForge.exe -ErrorAction SilentlyContinue) { $Forge = (Get-Command PureMetalForge.exe).Source }
  else { throw "PureMetalForge.exe was not found: put it on the PATH or pass -Forge <path>" }
}
$Forge = (Resolve-Path $Forge).Path
New-Item -ItemType Directory -Force $Out | Out-Null
$Out = (Resolve-Path $Out).Path
Set-Location $PSScriptRoot
& python -I ao_assets.py $Out
if ($LASTEXITCODE -ne 0) { throw "the courtyard was not made" }
$tool = Join-Path (Split-Path $Forge) "tools\pmfont.py"
& python -I $tool "Lato-Regular.ttf" (Join-Path $Out "ao_small.pmft") --size 11 --range 0x20-0x7E --style 0=FFFFFFFF --style 1=FFD040FF | Out-Null
if ($LASTEXITCODE -ne 0) { throw "the font did not build" }
& python -I $tool "Lato-Regular.ttf" (Join-Path $Out "ao_title.pmft") --size 14 --range 0x20-0x7E --style 0=FFD040FF | Out-Null
if ($LASTEXITCODE -ne 0) { throw "the title's font did not build" }
# (the compiler is a windowed program: PowerShell waits for it and sees its exit code only when it is started this way.
#  It looks for the cartridge's files beside the program first, then beside the output: they are there)
$bin = Join-Path $Out "AmbientOcclusion.bin"
Remove-Item (Join-Path $Out "AmbientOcclusion.z64") -ErrorAction SilentlyContinue
$fp = Start-Process -FilePath $Forge -ArgumentList '--compile','ambient_occlusion.n64','-o',"`"$bin`"" -NoNewWindow -Wait -PassThru
if ($fp.ExitCode -ne 0) { throw "the demo did not compile" }
"built " + (Join-Path $Out "AmbientOcclusion.z64")
