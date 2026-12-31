# PureMetal tech demo: normal mapping
#
# build.ps1 - builds the demo's cartridge, NormalMaps.z64
#
#   .\build.ps1 [-Out <folder>] [-Forge <PureMetalForge.exe>] [-FontTool <pmfont.py>]
#
#   -Out       where the cartridge and everything made on the way goes; without it this folder
#   -Forge     PureMetalForge.exe; without it the one on the PATH
#   -FontTool  the tool that makes the two fonts; without it tools\pmfont.py beside the compiler
# 1. the pictures (nm_art.py: Python with Pillow and numpy)   2. the two fonts (tools/pmfont.py beside the compiler)
# 3. does every text fit its place? (nm_text.py)              4. the program
# 5. does everything it loads fit its room? (nm_room.py)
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
& python -I nm_art.py $Out
if ($LASTEXITCODE -ne 0) { throw "the pictures were not made" }
& python -I $tool (Join-Path $PSScriptRoot "Lato-Regular.ttf") (Join-Path $Out "nm_small.pmft") --size 11 --range 0x20-0x7E --style 0=FFFFFFFF --style 1=FFD040FF | Out-Null
if ($LASTEXITCODE -ne 0) { throw "the font did not build" }
& python -I $tool (Join-Path $PSScriptRoot "Lato-Regular.ttf") (Join-Path $Out "nm_title.pmft") --size 14 --range 0x20-0x7E --style 0=FFD040FF | Out-Null
if ($LASTEXITCODE -ne 0) { throw "the title's font did not build" }
& python -I nm_text.py (Join-Path $Out "nm_small.pmft") (Join-Path $Out "nm_title.pmft") $tool
if ($LASTEXITCODE -ne 0) { throw "a text does not fit its place" }
# (the compiler is a windowed program: PowerShell waits for it and sees its exit code only when it is started this way.
#  It looks for the cartridge's files beside the program first, then beside the output: they are there)
$bin = Join-Path $Out "NormalMaps.bin"
Remove-Item (Join-Path $Out "NormalMaps.z64") -ErrorAction SilentlyContinue
$fp = Start-Process -FilePath $Forge -ArgumentList '--compile','normal_maps.n64','-o',"`"$bin`"" -NoNewWindow -Wait -PassThru
if ($fp.ExitCode -ne 0) { throw "the demo did not compile" }
& python -I nm_room.py $Out
if ($LASTEXITCODE -ne 0) { Remove-Item (Join-Path $Out "NormalMaps.z64"); throw "something does not fit the room it is loaded into" }
"built " + (Join-Path $Out "NormalMaps.z64")
