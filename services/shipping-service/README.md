# shipping-service

**Language:** go  
**Domain:** fulfillment  
**Purpose:** Shipment creation and tracking

## Local run
See the root README for prerequisites and run commands. This service intentionally runs independently; no Docker is required.

## ChangeRadar signals
- API contract: `/health` and `/api/v1/shipping`
- Dependencies: notification-service, audit-service
- Add tests for API behavior and dependency failures before production use.
