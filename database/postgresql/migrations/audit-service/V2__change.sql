-- audit-service V2
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_audit_aggregate ON audit_events(aggregate_type, aggregate_id);
