# OmniCommerce polyglot persistence (native local setup; no Docker)

Each service owns its database/schema. Services must not query another service's tables directly; use its API or events. The SQL/NoSQL files here are migration starters, not a migration runner. Apply them with the native vendor CLI or your team's migration tool.

## Database ownership

| Engine | Services | Local port |
|---|---|---:|
| PostgreSQL | user, product, order, payment, inventory, pricing, fraud-detection, demand-forecast, notification, shipping, loyalty, audit | 5432 |
| MongoDB | review, review-analysis, customer-support | 27017 |
| Redis | api-gateway, cart, pricing | 6379 |
| Elasticsearch | search | 9200 |
| Neo4j | recommendation | 7687 (Bolt), 7474 (Browser) |
| ClickHouse | analytics | 8123 (HTTP), 9000 (native) |

## Install and start natively

Install community/server editions using each vendor's Windows installer or package manager; register/start each as a Windows service. No Docker is required. Start only the engines needed for the service being tested.

- PostgreSQL: create role `omni` and databases `user_service`, `product_service`, `order_service`, `payment_service`, `inventory_service`, `pricing_service`, `fraud_detection_service`, `demand_forecast_service`, `notification_service`, `shipping_service`, `loyalty_service`, `audit_service`; apply matching `migrations/<service>/V1__init.sql` with `psql`.
- MongoDB: start `mongod`; select each service database and run its JS migration with `mongosh < database/mongodb/migrations/<service>.js`.
- Redis: start `redis-server`; inspect conventions in `redis/README.md`.
- Elasticsearch: start the node and apply `0001-products.json` as index mapping for `products`.
- Neo4j: start the DBMS and run the Cypher migration in Neo4j Browser or `cypher-shell`.
- ClickHouse: start server and apply `0001-commerce-events.sql` with `clickhouse-client`.

## Environment

Copy each service's `.env.example` to `.env` and replace local credentials. Never commit `.env`. The generated connection strings are examples; the current HTTP starter handlers do not yet open database connections. Add the appropriate driver/repository layer and integration tests before treating persistence as implemented.

## ChangeRadar database-change scenarios

1. Rename `orders.status` or change its allowed values; trace order, payment, shipping, notification, analytics and support consumers through API/event contracts.
2. Change `products.sku` uniqueness or type; trace search indexing and catalog consumers.
3. Change review document `productId` to `product_id`; trace review-analysis and recommendation ingestion.
4. Change Redis cart payload version; test cart read/write compatibility and gateway aggregation.
5. Change Elasticsearch `price` mapping; test search indexing and filtering.
6. Change Neo4j `PURCHASED` relationship properties; test recommendation query compatibility.
7. Change ClickHouse event `occurred_at` precision/type; test analytics ingestion and dashboards.

## Important

These are development schemas and local connection templates. No production secrets, HA, backups, TLS, access-control hardening, migration orchestration, or fully wired repository implementations are included. Each service's `database.json` records ownership for ChangeRadar ingestion.
