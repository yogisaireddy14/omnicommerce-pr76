-- Database: pricing-service (database-per-service)
CREATE TABLE IF NOT EXISTS price_rules (id UUID PRIMARY KEY, product_id UUID, rule_type VARCHAR(32) NOT NULL, amount NUMERIC(12,2) NOT NULL, currency CHAR(3) NOT NULL DEFAULT 'INR', starts_at TIMESTAMPTZ, ends_at TIMESTAMPTZ, active BOOLEAN NOT NULL DEFAULT true);
