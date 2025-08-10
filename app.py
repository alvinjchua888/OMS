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
app.config['MATERIALS'] = {
    'MAT001': {'name': 'Widget A', 'price': 10.50},
    'MAT002': {'name': 'Widget B', 'price': 15.75},
    'MAT003': {'name': 'Component X', 'price': 25.00},
    'MAT004': {'name': 'Assembly Y', 'price': 45.25},
    'MAT005': {'name': 'Service Hours', 'price': 75.00}
}

# Initialize counters
app.config['ORDER_COUNTER'] = 1000
app.config['PAYMENT_COUNTER'] = 1000

# Import routes after app creation
from routes import *

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
