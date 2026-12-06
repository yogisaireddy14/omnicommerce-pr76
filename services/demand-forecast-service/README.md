# demand-forecast-service

**Language:** python  
**Domain:** intelligence  
**Purpose:** Inventory demand forecasting

## Local run
See the root README for prerequisites and run commands. This service intentionally runs independently; no Docker is required.

## ChangeRadar signals
- API contract: `/health` and `/api/v1/demand-forecast`
- Dependencies: analytics-service, product-service
- Add tests for API behavior and dependency failures before production use.


## Troubleshooting
Set PORT explicitly; check the database URL in `.env` before starting.
