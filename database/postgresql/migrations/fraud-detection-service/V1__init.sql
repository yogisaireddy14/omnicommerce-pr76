-- Database: fraud-detection-service (database-per-service)
CREATE TABLE IF NOT EXISTS fraud_assessments (id UUID PRIMARY KEY, order_id UUID NOT NULL, risk_score NUMERIC(5,4) NOT NULL, decision VARCHAR(24) NOT NULL, reason_codes JSONB NOT NULL DEFAULT '[]', created_at TIMESTAMPTZ NOT NULL DEFAULT now());
