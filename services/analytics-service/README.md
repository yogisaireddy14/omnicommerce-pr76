# analytics-service

**Language:** go  
**Domain:** intelligence  
**Purpose:** Business event aggregation

## Local run
See the root README for prerequisites and run commands. This service intentionally runs independently; no Docker is required.

## ChangeRadar signals
- API contract: `/health` and `/api/v1/analytics`
- Dependencies: order-service, payment-service, inventory-service, shipping-service, loyalty-service
- Add tests for API behavior and dependency failures before production use.
