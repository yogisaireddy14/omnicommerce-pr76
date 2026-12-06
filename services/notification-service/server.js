const express = require('express');
const app = express();
app.use(express.json());
const SERVICE = 'notification-service';
const fs = require('fs');
const contact = Object.fromEntries(fs.readFileSync(__dirname + '/../../shared/config/customer-contact.properties', 'utf8')
  .split('\n').filter((l) => l.includes('=') && !l.startsWith('#')).map((l) => l.split('=')));
const EMAIL_FIELD = contact['customer.contact.email'];  // which user field holds the order-email address
app.get('/health', (_req, res) => res.json({ service: SERVICE, status: 'UP' }));
app.get('/api/v1/notification/:id', (req, res) => res.json({ service: SERVICE, id: req.params.id, status: 'FOUND' }));
app.post('/api/v1/notification', (req, res) => { if (!req.body.channel) return res.status(422).json({ error: 'channel is required' }); return res.status(202).json({ service: SERVICE, accepted: true, payload: req.body }));
const port = process.env.PORT || 8110;
app.listen(port, () => console.log(`${SERVICE} listening on ${port}`));
