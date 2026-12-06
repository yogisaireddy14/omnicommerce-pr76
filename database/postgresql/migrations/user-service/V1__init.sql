-- Database: user-service (database-per-service)
CREATE TABLE IF NOT EXISTS users (id UUID PRIMARY KEY, email VARCHAR(320) UNIQUE NOT NULL, display_name VARCHAR(160) NOT NULL, status VARCHAR(24) NOT NULL DEFAULT 'ACTIVE', created_at TIMESTAMPTZ NOT NULL DEFAULT now());
