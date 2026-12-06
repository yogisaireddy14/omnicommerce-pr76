const express = require('express');
const app = express();
app.use(express.json());
const SERVICE = 'api-gateway';
app.get('/health', (_req, res) => res.json({ service: SERVICE, status: 'UP' }));
app.get('/api/v1/api-gateway/:id', (req, res) => res.json({ service: SERVICE, id: req.params.id, status: 'FOUND' }));
app.post('/api/v1/api-gateway', (req, res) => res.status(202).json({ service: SERVICE, accepted: true, payload: req.body }));
const port = process.env.PORT || 8102;
app.listen(port, () => console.log(`${SERVICE} listening on ${port}`));
