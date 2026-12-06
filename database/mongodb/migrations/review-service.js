// MongoDB indexes for review-service; select the service database before running.
db.reviews.createIndex({productId: 1, customerId: 1, createdAt: -1});
