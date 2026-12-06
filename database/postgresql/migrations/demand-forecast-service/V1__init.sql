-- Database: demand-forecast-service (database-per-service)
CREATE TABLE IF NOT EXISTS demand_forecasts (id UUID PRIMARY KEY, product_id UUID NOT NULL, forecast_date DATE NOT NULL, predicted_quantity NUMERIC(12,2) NOT NULL, model_version VARCHAR(80) NOT NULL, UNIQUE(product_id, forecast_date, model_version));
