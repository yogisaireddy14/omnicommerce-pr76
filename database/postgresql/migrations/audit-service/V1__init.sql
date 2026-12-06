-- Database: audit-service (database-per-service)
CREATE TABLE IF NOT EXISTS audit_events (id UUID PRIMARY KEY, actor_id VARCHAR(120), aggregate_type VARCHAR(80) NOT NULL, aggregate_id VARCHAR(120) NOT NULL, action VARCHAR(120) NOT NULL, payload JSONB NOT NULL, occurred_at TIMESTAMPTZ NOT NULL DEFAULT now());
