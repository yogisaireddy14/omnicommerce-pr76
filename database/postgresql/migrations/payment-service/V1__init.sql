-- Database: payment-service (database-per-service)
CREATE TABLE IF NOT EXISTS payments (id UUID PRIMARY KEY, order_id UUID NOT NULL, provider_reference VARCHAR(160), amount NUMERIC(12,2) NOT NULL, currency CHAR(3) NOT NULL, status VARCHAR(32) NOT NULL, created_at TIMESTAMPTZ NOT NULL DEFAULT now());
