# payment-service

**Language:** java  
**Domain:** commerce  
**Purpose:** Payment authorization, capture and refunds

## Local run
See the root README for prerequisites and run commands. This service intentionally runs independently; no Docker is required.

## ChangeRadar signals
- API contract: `/health` and `/api/v1/payment`
- Dependencies: fraud-detection-service, audit-service
- Add tests for API behavior and dependency failures before production use.
