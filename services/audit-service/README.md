# audit-service

**Language:** dotnet  
**Domain:** operations  
**Purpose:** Compliance and business audit trail

## Local run
See the root README for prerequisites and run commands. This service intentionally runs independently; no Docker is required.

## ChangeRadar signals
- API contract: `/health` and `/api/v1/audit`
- Dependencies: No synchronous dependencies declared
- Add tests for API behavior and dependency failures before production use.
