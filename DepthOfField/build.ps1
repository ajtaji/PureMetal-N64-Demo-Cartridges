# PureMetal tech demo: depth of field from the Z buffer
# build.ps1 - builds the demo's cartridge, DepthOfField.z64
#
#   .\build.ps1 [-Out <folder>] [-Forge <PureMetalForge.exe>]
#
#   -Out   where the cartridge and everything made on the way goes; without it this folder
#   -Forge PureMetalForge.exe; without it the one on the PATH
# 1. the meshes and the textures (dof_assets.py: Python with Pillow and numpy)   2. the two fonts (tools/pmfont.py beside the compiler)   3. the program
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
& python -I dof_assets.py $Out
if ($LASTEXITCODE -ne 0) { throw "the meshes and textures were not made" }
$tool = Join-Path (Split-Path $Forge) "tools\pmfont.py"
& python -I $tool Lato-Regular.ttf (Join-Path $Out "dof_small.pmft") --size 11 --range 0x20-0x7E --style 0=FFFFFFFF --style 1=FFD040FF | Out-Null
if ($LASTEXITCODE -ne 0) { throw "the font did not build" }
& python -I $tool Lato-Regular.ttf (Join-Path $Out "dof_title.pmft") --size 14 --range 0x20-0x7E --style 0=FFD040FF | Out-Null
if ($LASTEXITCODE -ne 0) { throw "the title's font did not build" }
# (the compiler is a windowed program: PowerShell waits for it and sees its exit code only when it is started this way.
#  It looks for the cartridge's files beside the program first, then beside the output: they are there)
$bin = Join-Path $Out "DepthOfField.bin"
Remove-Item (Join-Path $Out "DepthOfField.z64") -ErrorAction SilentlyContinue
$fp = Start-Process -FilePath $Forge -ArgumentList '--compile','depth_of_field.n64','-o',"`"$bin`"" -NoNewWindow -Wait -PassThru
if ($fp.ExitCode -ne 0) { throw "the demo did not compile" }
"built " + (Join-Path $Out "DepthOfField.z64")
