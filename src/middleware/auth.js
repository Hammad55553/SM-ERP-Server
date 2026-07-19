/**
 * JWT Authentication Middleware with Multi-Shop Tenant Isolation
 */
const authMiddleware = (req, res, next) => {
  const token = req.header('Authorization');

  if (!token) {
    return res.status(401).json({ message: "No Authorization token, access denied." });
  }

  try {
    // JWT verification logic here (e.g. const decoded = jwt.verify(token, process.env.JWT_SECRET))
    // Mock decryption payload:
    const decodedPayload = {
      userId: 'user_123',
      shopId: 'shop_001', // This shop_id is embedded in the user's token upon login
      role: 'admin'
    };

    // Attach user and shop details securely to request object
    req.userId = decodedPayload.userId;
    req.shopId = decodedPayload.shopId; // Strictly isolate data access
    req.role = decodedPayload.role;

    next();
  } catch (err) {
    res.status(401).json({ message: "Token validation failed, access unauthorized." });
  }
};

module.exports = authMiddleware;
