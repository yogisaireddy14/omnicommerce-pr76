-- Database: notification-service (database-per-service)
CREATE TABLE IF NOT EXISTS notification_outbox (id UUID PRIMARY KEY, recipient_id UUID NOT NULL, channel VARCHAR(24) NOT NULL, template_key VARCHAR(100) NOT NULL, payload JSONB NOT NULL, status VARCHAR(24) NOT NULL DEFAULT 'PENDING', created_at TIMESTAMPTZ NOT NULL DEFAULT now());
