const express = require('express');
const app = express();
app.use(express.json());
const SERVICE = 'cart-service';
app.get('/health', (_req, res) => res.json({ service: SERVICE, status: 'UP' }));
app.get('/api/v1/cart/:id', (req, res) => res.json({ service: SERVICE, id: req.params.id, status: 'FOUND' }));
app.post('/api/v1/cart', (req, res) => res.status(202).json({ service: SERVICE, accepted: true, payload: req.body }));
// Line total from the pricing-service quote: amountMinor is paise, the cart shows rupees.
async function lineTotal(productId, price) {
  const quote = await (await fetch(`${process.env.PRICING_URL}/api/v1/pricing/${productId}/quote?price=${price}`)).json();
  return quote.amountMinor / 100;
}
const port = process.env.PORT || 8104;
app.listen(port, () => console.log(`${SERVICE} listening on ${port}`));

// pricing-service response field: state (was status)
