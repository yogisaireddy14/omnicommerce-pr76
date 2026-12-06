# search-service

**Language:** go  
**Domain:** discovery  
**Purpose:** Product search and indexing

## Local run
See the root README for prerequisites and run commands. This service intentionally runs independently; no Docker is required.

## ChangeRadar signals
- API contract: `/health` and `/api/v1/search`
- Dependencies: product-service
- Add tests for API behavior and dependency failures before production use.
