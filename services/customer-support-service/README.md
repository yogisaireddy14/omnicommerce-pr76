# customer-support-service

**Language:** dotnet  
**Domain:** operations  
**Purpose:** Customer support tickets

## Local run
See the root README for prerequisites and run commands. This service intentionally runs independently; no Docker is required.

## ChangeRadar signals
- API contract: `/health` and `/api/v1/customer-support`
- Dependencies: order-service, user-service, audit-service
- Add tests for API behavior and dependency failures before production use.


## Troubleshooting
Set PORT explicitly; check the database URL in `.env` before starting.
