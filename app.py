import os
import logging
from flask import Flask

# Enable debug logging
logging.basicConfig(level=logging.DEBUG)

# Create the app
app = Flask(__name__)
app.secret_key = os.environ.get("SESSION_SECRET", "dev-secret-key-change-in-production")

# In-memory storage for MVP
app.config['ORDERS'] = {}
app.config['CUSTOMERS'] = {}
app.config['PAYMENTS'] = {}
app.config['PRODUCTS'] = {
    'STEEL001': {'name': 'Steel Beam 10ft', 'price': 150.00, 'unit': 'each', 'description': 'Heavy-duty steel beam for construction', 'category': 'Steel', 'active': True},
    'CONCRETE01': {'name': 'Concrete Mix 50lb', 'price': 12.50, 'unit': 'bag', 'description': 'Premium concrete mix for foundations', 'category': 'Concrete', 'active': True},
    'LUMBER01': {'name': '2x4 Pine Lumber 8ft', 'price': 8.99, 'unit': 'piece', 'description': 'Quality pine lumber for framing', 'category': 'Lumber', 'active': True},
    'REBAR01': {'name': 'Rebar #4 Grade 60', 'price': 3.75, 'unit': 'foot', 'description': 'Reinforcement bar for concrete', 'category': 'Steel', 'active': True},
    'PLYWOOD01': {'name': 'Plywood Sheet 4x8', 'price': 45.00, 'unit': 'sheet', 'description': 'High-grade plywood sheet', 'category': 'Lumber', 'active': True}
}
# Keep MATERIALS for backward compatibility with existing order creation
app.config['MATERIALS'] = app.config['PRODUCTS']

# Initialize counters
app.config['ORDER_COUNTER'] = 1000
app.config['PAYMENT_COUNTER'] = 1000
app.config['CUSTOMER_COUNTER'] = 1000
app.config['PRODUCT_COUNTER'] = 1

# Import routes after app creation
from routes import *

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
