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

if (Get-Command uv -ErrorAction SilentlyContinue) {
    & uv run odyssey-lab @PassThruArgs
} else {
    & python -m odyssey @PassThruArgs
}
