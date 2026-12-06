# ChangeRadar validation scenarios

Use one branch/PR per scenario. The expected impacted services below are a minimum target set, not an exhaustive list.

## Scenario 1 – Pricing response contract change (high blast radius)
Change `pricing-service` response from `{ amount, currency }` to `{ subtotal, tax, total, currency }` and update its API documentation.
Expected impact: `cart-service`, `order-service`, `payment-service`, `recommendation-service`, `analytics-service`, `api-gateway`.
Risk signals: shared contract change, multiple language consumers, monetary calculation regression.

## Scenario 2 – Product identifier migration
Change product identifier from integer-like SKU to UUID in `product-service` and its product event.
Expected impact: `cart-service`, `order-service`, `inventory-service`, `search-service`, `recommendation-service`, `review-service`, `demand-forecast-service`, `api-gateway`.
Risk signals: schema compatibility, search indexing, persisted references.

## Scenario 3 – Inventory reservation semantics
Change reservation API to require an idempotency key and return `PENDING`, `RESERVED`, or `REJECTED`.
Expected impact: `cart-service`, `order-service`, `demand-forecast-service`, `analytics-service`.
Risk signals: retry behavior, duplicate reservations, order consistency.

## Scenario 4 – Order event versioning
Add `shippingAddressId` and `customerTier` to `OrderCreated`; publish v2 while retaining v1 compatibility.
Expected impact: `payment-service`, `shipping-service`, `notification-service`, `analytics-service`, `loyalty-service`, `audit-service`, `fraud-detection-service`, `customer-support-service`.
Risk signals: event schema evolution and asynchronous consumer compatibility.

## Scenario 5 – Authentication token claim change
Rename `userId` to `sub` in the identity token contract.
Expected impact: `api-gateway`, `order-service`, `cart-service`, `loyalty-service`, `notification-service`, `customer-support-service`, `fraud-detection-service`.
Risk signals: authorization failures across language boundaries.

## Scenario 6 – Payment state machine change
Introduce `AUTHORIZED`, `CAPTURE_PENDING`, `CAPTURED`, `REFUND_PENDING`, and `REFUNDED` states.
Expected impact: `order-service`, `analytics-service`, `audit-service`, `notification-service`, `customer-support-service`.
Risk signals: state transition coverage, duplicate capture/refund, downstream reporting.

## Scenario 7 – Review moderation field change
Add `moderationStatus` and only expose approved reviews to recommendations.
Expected impact: `review-analysis-service`, `recommendation-service`, `product-service`.
Risk signals: data filtering and recommendation quality.

## Scenario 8 – Shipment tracking provider change
Replace carrier tracking payload with a normalized tracking event.
Expected impact: `order-service`, `notification-service`, `analytics-service`, `customer-support-service`, `audit-service`.
Risk signals: event mapping, customer notifications, support visibility.

## Scoring suggestion
For each scenario record: expected impacted services, detected impacted services, precision, recall, risk rating, generated test usefulness, and analysis latency. A simple service-level recall is `true-positive / (true-positive + false-negative)`.
