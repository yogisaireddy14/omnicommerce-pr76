# loyalty-service

**Language:** dotnet  
**Domain:** engagement  
**Purpose:** Rewards and membership points

## Local run
See the root README for prerequisites and run commands. This service intentionally runs independently; no Docker is required.

## ChangeRadar signals
- API contract: `/health` and `/api/v1/loyalty`
- Dependencies: user-service, audit-service
- Add tests for API behavior and dependency failures before production use.

## Tier rules
Gold after 10 orders.
