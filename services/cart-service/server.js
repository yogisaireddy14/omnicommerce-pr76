const express = require('express');
const app = express();
app.use(express.json());
const SERVICE = 'cart-service';
app.get('/health', (_req, res) => res.json({ service: SERVICE, status: 'UP' }));
app.get('/api/v1/cart/:id', (req, res) => res.json({ service: SERVICE, id: req.params.id, status: 'FOUND' }));
app.post('/api/v1/cart', (req, res) => res.status(202).json({ service: SERVICE, accepted: true, payload: req.body }));
const port = process.env.PORT || 8104;
app.listen(port, () => console.log(`${SERVICE} listening on ${port}`));

// pricing-service response field: state (was status)
