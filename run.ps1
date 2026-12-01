$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

$envFile = Join-Path $PSScriptRoot ".env"
if (Test-Path -LiteralPath $envFile) {
    foreach ($line in Get-Content -LiteralPath $envFile) {
        $trimmed = $line.Trim()
        if (-not $trimmed -or $trimmed.StartsWith("#")) {
            continue
        }
        $separator = $trimmed.IndexOf("=")
        if ($separator -le 0) {
            continue
        }
        $name = $trimmed.Substring(0, $separator).Trim()
        $value = $trimmed.Substring($separator + 1).Trim()
        if ($name -and [string]::IsNullOrWhiteSpace((Get-Item "Env:$name" -ErrorAction SilentlyContinue).Value)) {
            [Environment]::SetEnvironmentVariable($name, $value, "Process")
        }
    }
}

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
