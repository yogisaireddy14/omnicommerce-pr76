# OmniCommerce – Cross-language ChangeRadar playground

A deliberately interconnected 20-service marketplace used to validate ChangeRadar code-impact analysis, dependency mapping, risk scoring, test generation, and post-deployment monitoring. This is a local development starter, not a production-ready commerce system. No Docker is required.

## Stack
- 6 Java / Spring Boot services (Java 17, Maven)
- 4 Python / FastAPI services (Python 3.10+)
- 4 Node.js / Express services (Node 18+)
- 3 Go / Gin services (Go 1.22+)
- 3 C# / ASP.NET Core services (.NET 8)

## Repository layout
```
services/<service-name>/     # independently runnable microservice
contracts/events/            # shared integration event schemas
docs/                        # architecture, dependency graph, scenarios
scripts/                     # local orchestration helpers
```

## Run locally (no Docker)
Install the runtimes above. Each service has its own manifest and can be started independently. Example commands from a service directory:
- Java: `mvn spring-boot:run`
- Python: `python -m pip install -r requirements.txt && uvicorn main:app --reload --port <PORT>`
- Node: `npm install && npm start`
- Go: `go mod tidy && go run .`
- .NET: `dotnet run`

Every service exposes `GET /health`, a versioned resource GET route, and a POST command route. Ports are recorded in each `service.json`. These starter endpoints are intentionally lightweight so you can first validate repository ingestion and cross-project dependency detection. Database ownership, starter schemas/migrations, and per-service environment templates are now included under `database/` and each service directory. The starter HTTP handlers are not yet wired to database repositories; implement drivers/repositories and integration tests as the next step. Auth, Kafka/RabbitMQ and full domain logic remain incremental work.

## Databases (native local install; no Docker)
See `database/README.md` for PostgreSQL, MongoDB, Redis, Elasticsearch, Neo4j and ClickHouse ownership, ports, migration starters, and Windows-friendly native setup guidance. Each service has `database.json` and `.env.example`. Service ports are unique and listed in `service.json`.

## ChangeRadar integration
1. Point ChangeRadar at this repository root (or connect a Git repository containing it).
2. Ingest all `services/**` plus `contracts/**` and `docs/**`.
3. Use `docs/dependency-graph.mmd` as a ground-truth dependency map for evaluation.
4. Run the change scenarios in `docs/changeradar-scenarios.md` as controlled PRs.
5. Compare detected impacted services against each scenario's expected impact list.

## Important limitations
The services are runnable scaffolds with representative endpoints, not a fully implemented commerce platform. Service-to-service edges are declared in metadata and architecture docs; some are intended event-driven dependencies rather than live HTTP calls. The event JSON schemas are starter shapes and should be tightened before using them as enforcement contracts.
