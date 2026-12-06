$ErrorActionPreference = "Stop"
$services = @("recommendation-service", "fraud-detection-service", "demand-forecast-service", "review-analysis-service")
foreach ($service in $services) {
  $dir = Join-Path $PSScriptRoot "../services/$service"
  Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$dir'; python -m pip install -r requirements.txt; uvicorn main:app --host 127.0.0.1 --port 8007"
}
