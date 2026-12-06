-- inventory-service V2
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_res_order ON stock_reservations(order_id);
