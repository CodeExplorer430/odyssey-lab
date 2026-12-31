<#
.SYNOPSIS
    Launches the Odyssey Security Lab Desktop Workbench on Windows.
#>
param(
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]]$PassThruArgs
)

$ErrorActionPreference = "Stop"
$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot "..\..")
Set-Location $RepoRoot

$VenvBin = Join-Path $RepoRoot ".venv\Scripts\odyssey-lab.exe"
if (Test-Path $VenvBin) {
    & $VenvBin @PassThruArgs
} elseif (Get-Command odyssey-lab -ErrorAction SilentlyContinue) {
    & odyssey-lab @PassThruArgs
} elseif (Get-Command uv -ErrorAction SilentlyContinue) {
    & uv run --extra gui --extra documents odyssey-lab @PassThruArgs
} else {
    & python -m odyssey @PassThruArgs
}
