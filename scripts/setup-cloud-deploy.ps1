# One-time GCP setup for Tasky (Cloud Deploy + Cloud Run + Cloud SQL)
# Run from repo root in Git Bash or WSL:
#   export GCP_PROJECT_ID=your-project-id
#   export GEMINI_API_KEY=your-key
#   bash scripts/setup-cloud-deploy.sh

param(
    [Parameter(Mandatory=$true)]
    [string]$ProjectId,
    [string]$Region = "us-central1",
    [string]$GeminiApiKey = ""
)

$ErrorActionPreference = "Stop"
$env:GCP_PROJECT_ID = $ProjectId
$env:GCP_REGION = $Region
if ($GeminiApiKey) { $env:GEMINI_API_KEY = $GeminiApiKey }

Write-Host "Setting up Tasky on GCP project: $ProjectId" -ForegroundColor Cyan
bash "$PSScriptRoot/setup-cloud-deploy.sh"
