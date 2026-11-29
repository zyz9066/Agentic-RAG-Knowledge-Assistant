$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

$pythonPath = $env:PYTHONPATH
if ([string]::IsNullOrWhiteSpace($pythonPath)) {
    $env:PYTHONPATH = $PSScriptRoot
} else {
    $env:PYTHONPATH = "$PSScriptRoot$([IO.Path]::PathSeparator)$pythonPath"
}

Write-Host "Starting Agentic RAG Knowledge Assistant..."
Write-Host "Loading the server; wait for the 'Uvicorn running on' URL."
uv run --locked python -m app.server
$exitCode = $LASTEXITCODE
Write-Host "Server process exited with code $exitCode."
exit $exitCode
