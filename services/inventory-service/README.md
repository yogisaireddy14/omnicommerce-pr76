# inventory-service

**Language:** java  
**Domain:** supply  
**Purpose:** Stock levels and reservations

## Local run
See the root README for prerequisites and run commands. This service intentionally runs independently; no Docker is required.

## ChangeRadar signals
- API contract: `/health` and `/api/v1/inventory`
- Dependencies: demand-forecast-service, audit-service
- Add tests for API behavior and dependency failures before production use.
