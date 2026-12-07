param(
    [switch]$Challenge, [switch]$Contrast, [switch]$Agent, [switch]$Stress,
    [string]$Model = 'mistral/mistral-small-latest'
)

$ErrorActionPreference = 'Stop'
$inspectPath = Join-Path $PSScriptRoot '.venv\Scripts\inspect.exe'
if (-not (Test-Path -LiteralPath $inspectPath)) {
    throw 'Install Inspect AI in the project .venv before running this script.'
}

$secret = Read-Host 'Paste your Mistral API key, then press Enter' -AsSecureString
if ($secret.Length -eq 0) {
    $secret.Dispose()
    throw 'No key was entered. Run the script again and paste the key at the prompt.'
}

$previousKey = $env:MISTRAL_API_KEY
Push-Location -LiteralPath $PSScriptRoot
try {
    $env:MISTRAL_API_KEY = [System.Net.NetworkCredential]::new('', $secret).Password.Trim()
    if (-not $env:MISTRAL_API_KEY) {
        throw 'The key cannot contain only whitespace.'
    }
    if ($Stress) {
        & $inspectPath eval inspect_tasks.py@healthcare_stress --model $Model
    } elseif ($Agent) {
        & $inspectPath eval inspect_tasks.py@healthcare_agent_workflow --model $Model
    } elseif ($Contrast) {
        & $inspectPath eval inspect_tasks.py@healthcare_contrast --model $Model
    } elseif ($Challenge) {
        & $inspectPath eval inspect_tasks.py@healthcare_challenge --model $Model
    } else {
        & $inspectPath eval inspect_tasks.py@healthcare --model $Model -T robustness=true
    }
    if ($LASTEXITCODE -ne 0) {
        throw "Inspect exited with code $LASTEXITCODE."
    }
} finally {
    $env:MISTRAL_API_KEY = $previousKey
    $secret.Dispose()
    Pop-Location
}
