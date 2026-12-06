const express = require('express');
const app = express();
app.use(express.json());
const SERVICE_NAME = 'review-service';
app.get('/health', (_req, res) => res.json({ service: SERVICE_NAME, status: 'UP' }));
app.get('/api/v1/review/:id', (req, res) => res.json({ service: SERVICE_NAME, id: req.params.id, status: 'FOUND' }));
app.post('/api/v1/review', (req, res) => res.status(202).json({ service: SERVICE_NAME, accepted: true, payload: req.body }));
const port = process.env.PORT || 8117;
app.listen(port, () => console.log(`${SERVICE_NAME} listening on ${port}`));
