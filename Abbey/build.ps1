# PureMetal tech demo: Abbey
#
# build.ps1 - builds the demo's cartridge, Abbey.z64
#
#   .\build.ps1 [-Out <folder>] [-Forge <PureMetalForge.exe>] [-FontTool <pmfont.py>]
#
#   -Out       where the cartridge and everything made on the way goes; without it this folder
#   -Forge     PureMetalForge.exe; without it the one on the PATH
#   -FontTool  the tool that makes the two fonts; without it tools\pmfont.py beside the compiler
# 1. the court, the walk, the passage, the hall, the fourth act's carving and its painted wall (Python with numpy and Pillow)   2. the two fonts   3. the program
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
foreach ($part in "ab_assets", "ab_walk", "ab_passage", "ab_hall", "ab_carve", "ab_wall", "ab_sdf", "ab_nave") {
  & python -I "$part.py" $Out
  if ($LASTEXITCODE -ne 0) { throw "$part.py made nothing" }
}
$lato = Join-Path $PSScriptRoot "Lato-Regular.ttf"
& python -I $tool $lato (Join-Path $Out "ab_small.pmft") --size 11 --range 0x20-0x7E --style 0=FFFFFFFF --style 1=FFD040FF | Out-Null
if ($LASTEXITCODE -ne 0) { throw "the font was not made" }
& python -I $tool $lato (Join-Path $Out "ab_title.pmft") --size 14 --range 0x20-0x7E --style 0=FFD040FF | Out-Null
if ($LASTEXITCODE -ne 0) { throw "the title's font was not made" }
# (the compiler is a windowed program: PowerShell waits for it and sees its exit code only when it is started this way.
#  It looks for the cartridge's files beside the program first, then beside the output: they are there)
$bin = Join-Path $Out "Abbey.bin"
Remove-Item (Join-Path $Out "Abbey.z64") -ErrorAction SilentlyContinue
$fp = Start-Process -FilePath $Forge -ArgumentList '--compile','abbey.n64','-o',"`"$bin`"" -NoNewWindow -Wait -PassThru
if ($fp.ExitCode -ne 0) { throw "the demo did not compile" }
"built " + (Join-Path $Out "Abbey.z64")
