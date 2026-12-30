# PureMetal tech demo: Forward+, many lights in one forward pass
# build.ps1 - builds the demo's cartridge, ForwardPlus.z64
#
#   .\build.ps1 [-Out <folder>] [-Forge <PureMetalForge.exe>] [-FontTool <pmfont.py>]
#
#   -Out       where the cartridge and everything made on the way goes; without it this folder
#   -Forge     PureMetalForge.exe; without it the one on the PATH
#   -FontTool  the tool that makes the two fonts; without it tools\pmfont.py beside the compiler
# 1. the hall, its stone, the lights' ways (fp_assets.py: Python with Pillow and numpy)   2. the two fonts (tools/pmfont.py beside the compiler)
# 3. the tour worked out on the PC (fp_check.py): no list full, no buffer too small   4. the program
param([string]$Out = $PSScriptRoot, [string]$Forge = "", [string]$FontTool = "")
$ErrorActionPreference = "Stop"
if ($Forge -eq "") {
  if (Get-Command PureMetalForge.exe -ErrorAction SilentlyContinue) { $Forge = (Get-Command PureMetalForge.exe).Source }
  else { throw "PureMetalForge.exe was not found: put it on the PATH or pass -Forge <path>" }
}
$Forge = (Resolve-Path $Forge).Path
if ($FontTool -eq "") { $FontTool = Join-Path (Split-Path $Forge) "tools\pmfont.py" }
$FontTool = (Resolve-Path $FontTool).Path
New-Item -ItemType Directory -Force $Out | Out-Null
$Out = (Resolve-Path $Out).Path
Set-Location $PSScriptRoot
& python -I fp_assets.py $Out
if ($LASTEXITCODE -ne 0) { throw "the hall was not made" }
& python -I $FontTool Lato-Regular.ttf (Join-Path $Out "fp_small.pmft") --size 11 --range 0x20-0x7E --style 0=FFFFFFFF --style 1=FFD040FF | Out-Null
if ($LASTEXITCODE -ne 0) { throw "the font did not build" }
& python -I $FontTool Lato-Regular.ttf (Join-Path $Out "fp_title.pmft") --size 14 --range 0x20-0x7E --style 0=FFD040FF | Out-Null
if ($LASTEXITCODE -ne 0) { throw "the title's font did not build" }
$env:PMFONT_DIR = Split-Path $FontTool                 # fp_check.py measures the texts with the same tool
& python -I fp_check.py $Out
if ($LASTEXITCODE -ne 0) { throw "the check on the PC found a fault" }
# (the compiler is a windowed program: PowerShell waits for it and sees its exit code only when it is started this way.
#  It looks for the cartridge's files beside the program first, then beside the output: they are there)
$bin = Join-Path $Out "ForwardPlus.bin"
Remove-Item (Join-Path $Out "ForwardPlus.z64") -ErrorAction SilentlyContinue
$fp = Start-Process -FilePath $Forge -ArgumentList '--compile','forward_plus.n64','-o',"`"$bin`"" -NoNewWindow -Wait -PassThru
if ($fp.ExitCode -ne 0) { throw "the demo did not compile" }
"built " + (Join-Path $Out "ForwardPlus.z64")
