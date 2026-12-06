# Redis key conventions

Use Redis for ephemeral/cache data only; PostgreSQL remains the source of truth for pricing. Set `REDIS_URL=redis://localhost:6379/0`.

| Owner | Key pattern | TTL | Purpose |
|---|---|---:|---|
| api-gateway | `gateway:ratelimit:{subject}` | 60s | Rate-limit counters |
| cart-service | `cart:{customerId}` | 24h | Active cart snapshot |
| pricing-service | `pricing:{productId}:{region}` | 5m | Computed price cache |

Use namespaced keys, explicit TTLs, and versioned cache payloads. Never store payment card data or credentials in Redis. Invalidate pricing keys when price-rule events are consumed.
