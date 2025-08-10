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
app.config['PRODUCTS'] = {}
app.config['INVENTORY_MOVEMENTS'] = {}
# Keep MATERIALS for backward compatibility with existing order creation
app.config['MATERIALS'] = app.config['PRODUCTS']

# Initialize counters
app.config['ORDER_COUNTER'] = 1000
app.config['PAYMENT_COUNTER'] = 1000
app.config['CUSTOMER_COUNTER'] = 1000
app.config['PRODUCT_COUNTER'] = 1

# Import routes after app creation
from routes import *

# Initialize sample data
def initialize_sample_data():
    """Initialize with some sample products and inventory for testing"""
    from models import Product, InventoryMovement
    
    # Create sample products with inventory
    sample_products = [
        Product('STEEL001', 'Steel Beam 10ft', 150.00, 'each', 
                'Heavy-duty steel beam for construction', 'Steel', 'SKU-STEEL001', '', True, 25, 5, 100),
        Product('CONCRETE01', 'Concrete Mix 50lb', 12.50, 'bag',
                'Premium concrete mix for foundations', 'Concrete', 'SKU-CONCRETE01', '', True, 150, 20, 500),
        Product('LUMBER01', '2x4 Pine Lumber 8ft', 8.99, 'piece',
                'Quality pine lumber for framing', 'Lumber', 'SKU-LUMBER01', '', True, 75, 10, 200),
        Product('REBAR01', 'Rebar #4 Grade 60', 3.75, 'foot',
                'Reinforcement bar for concrete', 'Steel', 'SKU-REBAR01', '', True, 200, 50, 1000),
        Product('PLYWOOD01', 'Plywood Sheet 4x8', 45.00, 'sheet',
                'High-grade plywood sheet', 'Lumber', 'SKU-PLYWOOD01', '', True, 30, 5, 100),
        Product('LOWSTOCK01', 'Low Stock Item', 25.00, 'each',
                'Test product for low stock alerts', 'Test', 'SKU-LOW01', '', True, 3, 10, 50),
        Product('OUTSTOCK01', 'Out of Stock Item', 35.00, 'each',
                'Test product for out of stock alerts', 'Test', 'SKU-OUT01', '', True, 0, 5, 25)
    ]
    
    for product in sample_products:
        app.config['PRODUCTS'][product.code] = product
        
        # Create initial inventory movement for products with stock
        if product.stock_quantity > 0:
            movement = InventoryMovement(
                product_code=product.code,
                movement_type="IN",
                quantity=product.stock_quantity,
                reference="INITIAL_STOCK",
                notes="Initial stock entry",
                user="System"
            )
            app.config['INVENTORY_MOVEMENTS'][movement.movement_id] = movement
        
        # Update MATERIALS for backward compatibility
        app.config['MATERIALS'][product.code] = {
            'name': product.name,
            'price': product.price,
            'unit': product.unit,
            'description': product.description,
            'category': product.category,
            'active': product.active
        }

# Initialize sample data on startup
initialize_sample_data()  # Always initialize to replace old data structure

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
