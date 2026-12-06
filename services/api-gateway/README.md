# api-gateway

**Language:** node  
**Domain:** edge  
**Purpose:** External API routing and aggregation

## Local run
See the root README for prerequisites and run commands. This service intentionally runs independently; no Docker is required.

## ChangeRadar signals
- API contract: `/health` and `/api/v1/api-gateway`
- Dependencies: user-service, product-service, cart-service, order-service, review-service
- Add tests for API behavior and dependency failures before production use.


## Troubleshooting
Set PORT explicitly; check the database URL in `.env` before starting.
