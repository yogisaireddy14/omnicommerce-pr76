# fraud-detection-service

**Language:** python  
**Domain:** intelligence  
**Purpose:** Transaction risk scoring

## Local run
See the root README for prerequisites and run commands. This service intentionally runs independently; no Docker is required.

## ChangeRadar signals
- API contract: `/health` and `/api/v1/fraud-detection`
- Dependencies: user-service, order-service
- Add tests for API behavior and dependency failures before production use.
