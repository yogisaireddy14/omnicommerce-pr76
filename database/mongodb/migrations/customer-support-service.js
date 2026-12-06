// MongoDB indexes for customer-support-service; select the service database before running.
db.support_tickets.createIndex({customerId: 1, status: 1, createdAt: -1});
