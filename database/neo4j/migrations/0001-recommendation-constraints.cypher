// Recommendation graph constraints and indexes
CREATE CONSTRAINT customer_id IF NOT EXISTS FOR (c:Customer) REQUIRE c.id IS UNIQUE;
CREATE CONSTRAINT product_id IF NOT EXISTS FOR (p:Product) REQUIRE p.id IS UNIQUE;
CREATE INDEX product_category IF NOT EXISTS FOR (p:Product) ON (p.category);
// Relationships: (Customer)-[:VIEWED|PURCHASED|RATED]->(Product)
