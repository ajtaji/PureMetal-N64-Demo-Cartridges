# PureMetal tech demo: the ocean
#
# build.ps1 - builds the demo's cartridge, Ocean.z64
#
#   .\build.ps1 [-Out <folder>] [-Forge <PureMetalForge.exe>] [-FontTool <pmfont.py>]
#
#   -Out       where the cartridge and everything made on the way goes; without it this folder
#   -Forge     PureMetalForge.exe; without it the one on the PATH
#   -FontTool  the tool that makes the two fonts; without it tools\pmfont.py beside the compiler
# 1. the sea's tables, the meshes, the pictures (oc_assets.py: Python with numpy and Pillow)   2. the two fonts (tools/pmfont.py beside the compiler)
# 3. the check that texts, files and memory fit (oc_check.py)   4. the program
param([string]$Out = $PSScriptRoot, [string]$Forge = "", [string]$FontTool = "")
$ErrorActionPreference = "Stop"
if ($Forge -eq "") {
  if (Get-Command PureMetalForge.exe -ErrorAction SilentlyContinue) { $Forge = (Get-Command PureMetalForge.exe).Source }
  else { throw "PureMetalForge.exe was not found: put it on the PATH or pass -Forge <path>" }
}
$Forge = (Resolve-Path $Forge).Path
if ($FontTool -eq "") { $FontTool = Join-Path (Split-Path $Forge) "tools\pmfont.py" }
$tool = (Resolve-Path $FontTool).Path
New-Item -ItemType Directory -Force $Out | Out-Null
$Out = (Resolve-Path $Out).Path
Set-Location $PSScriptRoot
& python -I oc_assets.py $Out
if ($LASTEXITCODE -ne 0) { throw "the tables were not made" }
& python -I $tool (Join-Path $PSScriptRoot "Lato-Regular.ttf") (Join-Path $Out "oc_small.pmft") --size 11 --range 0x20-0x7E --style 0=FFFFFFFF --style 1=FFD040FF | Out-Null
if ($LASTEXITCODE -ne 0) { throw "the font did not build" }
& python -I $tool (Join-Path $PSScriptRoot "Lato-Regular.ttf") (Join-Path $Out "oc_title.pmft") --size 14 --range 0x20-0x7E --style 0=FFD040FF | Out-Null
if ($LASTEXITCODE -ne 0) { throw "the title's font did not build" }
& python -I oc_check.py $Out (Split-Path $tool)
if ($LASTEXITCODE -ne 0) { throw "a text, a file or the memory map does not fit" }
$bin = Join-Path $Out "Ocean.bin"
Remove-Item (Join-Path $Out "Ocean.z64") -ErrorAction SilentlyContinue
$fp = Start-Process -FilePath $Forge -ArgumentList '--compile','ocean.n64','-o',"`"$bin`"" -NoNewWindow -Wait -PassThru
if ($fp.ExitCode -ne 0) { throw "the demo did not compile" }
"built " + (Join-Path $Out "Ocean.z64")
