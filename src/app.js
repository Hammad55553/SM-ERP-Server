const express = require('express');
const cors = require('cors');

const app = express();

// Middlewares
app.use(cors());
app.use(express.json());

// Base Route
app.get('/', (req, res) => {
  res.json({ message: "Welcome to SM-ERP API Gateway." });
});

// Modular Routes Registration Placeholders
// app.use('/api/v1/accounting', require('./modules/accounting/accounting.routes'));
// app.use('/api/v1/stock', require('./modules/stock/stock.routes'));

module.exports = app;
