# notification-service

**Language:** node  
**Domain:** engagement  
**Purpose:** Email, SMS and push notification orchestration

## Local run
See the root README for prerequisites and run commands. This service intentionally runs independently; no Docker is required.

## ChangeRadar signals
- API contract: `/health` and `/api/v1/notification`
- Dependencies: user-service
- Add tests for API behavior and dependency failures before production use.
