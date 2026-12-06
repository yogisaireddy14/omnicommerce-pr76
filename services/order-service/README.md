# order-service

**Language:** java  
**Domain:** commerce  
**Purpose:** Order creation and lifecycle

## Local run
See the root README for prerequisites and run commands. This service intentionally runs independently; no Docker is required.

## ChangeRadar signals
- API contract: `/health` and `/api/v1/order`
- Dependencies: user-service, cart-service, pricing-service, inventory-service, fraud-detection-service, payment-service, shipping-service, notification-service, loyalty-service, audit-service
- Add tests for API behavior and dependency failures before production use.


## Pricing response
Reads `state` (formerly `status`) from pricing-service GET /api/v1/pricing/{id}.
