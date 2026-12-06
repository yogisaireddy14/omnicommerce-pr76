const express = require('express');
const app = express();
app.use(express.json());
const SERVICE = 'notification-service';
app.get('/health', (_req, res) => res.json({ service: SERVICE, status: 'UP' }));
app.get('/api/v1/notification/:id', (req, res) => res.json({ service: SERVICE, id: req.params.id, status: 'FOUND' }));
app.post('/api/v1/notification', (req, res) => { if (!req.body.channel) return res.status(422).json({ error: 'channel is required' }); return res.status(202).json({ service: SERVICE, accepted: true, payload: req.body }));
const port = process.env.PORT || 8110;
app.listen(port, () => console.log(`${SERVICE} listening on ${port}`));
