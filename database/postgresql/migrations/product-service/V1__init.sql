-- Database: product-service (database-per-service)
CREATE TABLE IF NOT EXISTS products (id UUID PRIMARY KEY, sku VARCHAR(80) UNIQUE NOT NULL, name VARCHAR(240) NOT NULL, description TEXT, price_amount NUMERIC(12,2) NOT NULL CHECK(price_amount >= 0), currency CHAR(3) NOT NULL DEFAULT 'INR', active BOOLEAN NOT NULL DEFAULT true, created_at TIMESTAMPTZ NOT NULL DEFAULT now());
