-- product-service V2
ALTER TABLE products ALTER COLUMN sku TYPE UUID USING gen_random_uuid();
