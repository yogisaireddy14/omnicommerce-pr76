# recommendation-service

**Language:** python  
**Domain:** intelligence  
**Purpose:** Personalized product recommendations

## Local run
See the root README for prerequisites and run commands. This service intentionally runs independently; no Docker is required.

## ChangeRadar signals
- API contract: `/health` and `/api/v1/recommendation`
- Dependencies: product-service, review-analysis-service
- Add tests for API behavior and dependency failures before production use.


## Troubleshooting
Set PORT explicitly; check the database URL in `.env` before starting.
