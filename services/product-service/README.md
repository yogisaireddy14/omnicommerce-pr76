# product-service

**Language:** java  
**Domain:** catalog  
**Purpose:** Product catalog and product information

## Local run
See the root README for prerequisites and run commands. This service intentionally runs independently; no Docker is required.

## ChangeRadar signals
- API contract: `/health` and `/api/v1/product`
- Dependencies: search-service, recommendation-service
- Add tests for API behavior and dependency failures before production use.
