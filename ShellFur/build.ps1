# PureMetal tech demo: ShellFur
#
# build.ps1 - builds the demo's cartridge, ShellFur.z64
#
#   .\build.ps1 [-Out <folder>] [-Forge <PureMetalForge.exe>] [-FontTool <pmfont.py>]
#
#   -Out       where the cartridge and everything made on the way goes; without it this folder
#   -Forge     PureMetalForge.exe; without it the one on the PATH
#   -FontTool  the tool that makes the two fonts; without it tools\pmfont.py beside the compiler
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

& python -I sf_assets.py $Out
if ($LASTEXITCODE -ne 0) { throw "sf_assets.py made nothing" }

$lato = Join-Path $PSScriptRoot "Lato-Regular.ttf"
& python -I $tool $lato (Join-Path $Out "sf_small.pmft") --size 11 --range 0x20-0x7E --style 0=FFFFFFFF --style 1=FFD040FF | Out-Null
if ($LASTEXITCODE -ne 0) { throw "sf_small.pmft was not made" }
& python -I $tool $lato (Join-Path $Out "sf_title.pmft") --size 14 --range 0x20-0x7E --style 0=FFD040FF | Out-Null
if ($LASTEXITCODE -ne 0) { throw "sf_title.pmft was not made" }

$bin = Join-Path $Out "ShellFur.bin"
Remove-Item (Join-Path $Out "ShellFur.z64") -ErrorAction SilentlyContinue
$fp = Start-Process -FilePath $Forge -ArgumentList '--compile','shellfur.n64','-o',"`"$bin`"" -NoNewWindow -Wait -PassThru
if ($fp.ExitCode -ne 0) { throw "the demo did not compile" }
"built " + (Join-Path $Out "ShellFur.z64")
