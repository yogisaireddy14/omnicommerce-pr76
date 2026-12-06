# review-service

**Language:** node  
**Domain:** engagement  
**Purpose:** Product reviews and ratings

## Local run
See the root README for prerequisites and run commands. This service intentionally runs independently; no Docker is required.

## ChangeRadar signals
- API contract: `/health` and `/api/v1/review`
- Dependencies: review-analysis-service, product-service
- Add tests for API behavior and dependency failures before production use.
