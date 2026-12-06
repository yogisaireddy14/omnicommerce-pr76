// MongoDB indexes for review-analysis-service; select the service database before running.
db.review_analysis.createIndex({reviewId: 1, sentiment: 1});
