const dotenv = require('dotenv');
// Load environment variables
dotenv.config();

const app = require('./app');
const connectDB = require('./config/db');

const PORT = process.env.PORT || 5000;

// Initialize Database connection
connectDB().then(() => {
  // Start server
  app.listen(PORT, () => {
    console.log(`🚀 SM-ERP Backend Server is running in ${process.env.NODE_ENV || 'development'} mode on port ${PORT}`);
  });
}).catch(err => {
  console.error("Failed to start server due to Database connection error:", err.message);
  process.exit(1);
});
