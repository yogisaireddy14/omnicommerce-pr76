-- Database: shipping-service (database-per-service)
CREATE TABLE IF NOT EXISTS shipments (id UUID PRIMARY KEY, order_id UUID NOT NULL, carrier VARCHAR(80), tracking_number VARCHAR(120), status VARCHAR(32) NOT NULL, created_at TIMESTAMPTZ NOT NULL DEFAULT now());
