# cart-service

**Language:** node  
**Domain:** commerce  
**Purpose:** Shopping cart management

## Local run
See the root README for prerequisites and run commands. This service intentionally runs independently; no Docker is required.

## ChangeRadar signals
- API contract: `/health` and `/api/v1/cart`
- Dependencies: product-service, pricing-service, inventory-service
- Add tests for API behavior and dependency failures before production use.


## Pricing response
Reads `state` (formerly `status`) from pricing-service GET /api/v1/pricing/{id}.
