from datetime import datetime
from typing import Dict, List, Optional

class Customer:
    def __init__(self, customer_id: str, name: str, address: str, city: str, 
                 postal_code: str, country: str, email: str = "", phone: str = "", 
                 state: str = "", tax_id: str = ""):
        self.customer_id = customer_id
        self.name = name
        self.address = address
        self.city = city
        self.postal_code = postal_code
        self.country = country
        self.email = email
        self.phone = phone
        self.state = state
        self.tax_id = tax_id
        self.order_count = 0  # Track number of orders for this customer
        self.created_date = datetime.now()
    
    def to_dict(self):
        return {
            'customer_id': self.customer_id,
            'name': self.name,
            'address': self.address,
            'city': self.city,
            'postal_code': self.postal_code,
            'country': self.country,
            'email': self.email,
            'phone': self.phone,
            'state': self.state,
            'tax_id': self.tax_id,
            'order_count': self.order_count,
            'created_date': self.created_date.isoformat() if self.created_date else None
        }

class Product:
    def __init__(self, code: str, name: str, price: float, unit: str, 
                 description: str = "", category: str = "", sku: str = "", 
                 barcode: str = "", active: bool = True, stock_quantity: int = 0,
                 min_stock_level: int = 0, max_stock_level: int = 0):
        self.code = code
        self.name = name
        self.description = description
        self.category = category
        self.price = price
        self.unit = unit
        self.sku = sku
        self.barcode = barcode
        self.active = active
        self.stock_quantity = stock_quantity
        self.min_stock_level = min_stock_level
        self.max_stock_level = max_stock_level
        self.reserved_quantity = 0  # Stock reserved for pending orders
        self.created_date = datetime.now()
        self.last_stock_update = datetime.now()
    
    def available_quantity(self):
        """Returns available stock (total stock minus reserved)"""
        return max(0, self.stock_quantity - self.reserved_quantity)
    
    def is_low_stock(self):
        """Check if product is below minimum stock level"""
        return self.stock_quantity <= self.min_stock_level and self.min_stock_level > 0
    
    def is_out_of_stock(self):
        """Check if product is completely out of stock"""
        return self.available_quantity() <= 0
    
    def can_fulfill_quantity(self, quantity: int):
        """Check if we can fulfill a specific quantity"""
        return self.available_quantity() >= quantity
    
    def reserve_stock(self, quantity: int):
        """Reserve stock for an order"""
        if self.can_fulfill_quantity(quantity):
            self.reserved_quantity += quantity
            return True
        return False
    
    def release_reserved_stock(self, quantity: int):
        """Release reserved stock (e.g., when order is cancelled)"""
        self.reserved_quantity = max(0, self.reserved_quantity - quantity)
    
    def consume_stock(self, quantity: int):
        """Consume stock (e.g., when order is shipped)"""
        if quantity <= self.reserved_quantity:
            self.reserved_quantity -= quantity
        self.stock_quantity = max(0, self.stock_quantity - quantity)
        self.last_stock_update = datetime.now()
    
    def add_stock(self, quantity: int):
        """Add stock (e.g., when receiving inventory)"""
        self.stock_quantity += quantity
        self.last_stock_update = datetime.now()
    
    def to_dict(self):
        return {
            'code': self.code,
            'name': self.name,
            'description': self.description,
            'category': self.category,
            'price': self.price,
            'unit': self.unit,
            'sku': self.sku,
            'barcode': self.barcode,
            'active': self.active,
            'stock_quantity': self.stock_quantity,
            'min_stock_level': self.min_stock_level,
            'max_stock_level': self.max_stock_level,
            'reserved_quantity': self.reserved_quantity,
            'available_quantity': self.available_quantity(),
            'is_low_stock': self.is_low_stock(),
            'is_out_of_stock': self.is_out_of_stock(),
            'created_date': self.created_date.isoformat() if self.created_date else None,
            'last_stock_update': self.last_stock_update.isoformat() if self.last_stock_update else None
        }

class InventoryMovement:
    def __init__(self, product_code: str, movement_type: str, quantity: int, 
                 reference: str = "", notes: str = "", user: str = "System"):
        self.movement_id = f"INV-{datetime.now().strftime('%Y%m%d-%H%M%S')}-{product_code}"
        self.product_code = product_code
        self.movement_type = movement_type  # IN, OUT, ADJUSTMENT, RESERVED, RELEASED
        self.quantity = quantity
        self.reference = reference  # Order ID, PO number, etc.
        self.notes = notes
        self.user = user
        self.timestamp = datetime.now()
    
    def to_dict(self):
        return {
            'movement_id': self.movement_id,
            'product_code': self.product_code,
            'movement_type': self.movement_type,
            'quantity': self.quantity,
            'reference': self.reference,
            'notes': self.notes,
            'user': self.user,
            'timestamp': self.timestamp.isoformat()
        }

class OrderItem:
    def __init__(self, material_id: str, material_name: str, quantity: int, 
                 unit_price: float, line_total: float = None):
        self.material_id = material_id
        self.material_name = material_name
        self.quantity = quantity
        self.unit_price = unit_price
        self.line_total = line_total or (quantity * unit_price)
    
    def to_dict(self):
        return {
            'material_id': self.material_id,
            'material_name': self.material_name,
            'quantity': self.quantity,
            'unit_price': self.unit_price,
            'line_total': self.line_total
        }

class Payment:
    def __init__(self, payment_id: str, order_id: str, amount: float, 
                 payment_method: str, payment_date: datetime = None, status: str = "PENDING"):
        self.payment_id = payment_id
        self.order_id = order_id
        self.amount = amount
        self.payment_method = payment_method  # CASH, CREDIT_CARD, BANK_TRANSFER, CHECK
        self.payment_date = payment_date or datetime.now()
        self.status = status  # PENDING, COMPLETED, FAILED
        self.reference_number = ""
        self.notes = ""
    
    def complete_payment(self, reference_number: str = "", notes: str = ""):
        self.status = "COMPLETED"
        self.reference_number = reference_number
        self.notes = notes
        self.payment_date = datetime.now()
        return True
    
    def fail_payment(self, notes: str = ""):
        self.status = "FAILED"
        self.notes = notes
        return True
    
    def to_dict(self):
        return {
            'payment_id': self.payment_id,
            'order_id': self.order_id,
            'amount': self.amount,
            'payment_method': self.payment_method,
            'payment_date': self.payment_date.isoformat() if self.payment_date else None,
            'status': self.status,
            'reference_number': self.reference_number,
            'notes': self.notes
        }

class Order:
    def __init__(self, order_id: str, sold_to: Customer, ship_to: Customer = None, 
                 bill_to: Customer = None):
        self.order_id = order_id
        self.sold_to = sold_to
        self.ship_to = ship_to or sold_to
        self.bill_to = bill_to or sold_to
        self.items: List[OrderItem] = []
        self.status = "CREATED"  # CREATED, PROCESSED, SHIPPED, BILLED, PAID
        self.created_date = datetime.now()
        self.processed_date = None
        self.shipped_date = None
        self.billed_date = None
        self.paid_date = None
        self.order_total = 0.0
        self.tax_rate = 0.08  # 8% tax
        self.tax_amount = 0.0
        self.total_with_tax = 0.0
        self.payment_status = "UNPAID"  # UNPAID, PARTIAL, PAID
        self.amount_paid = 0.0
        self.invoice_sent = False
        self.invoice_sent_date = None
    
    def add_item(self, item: OrderItem):
        self.items.append(item)
        self._calculate_totals()
    
    def _calculate_totals(self):
        self.order_total = sum(item.line_total for item in self.items)
        self.tax_amount = self.order_total * self.tax_rate
        self.total_with_tax = self.order_total + self.tax_amount
    
    def process_order(self):
        if self.status == "CREATED":
            self.status = "PROCESSED"
            self.processed_date = datetime.now()
            return True
        return False
    
    def ship_order(self):
        if self.status == "PROCESSED":
            self.status = "SHIPPED"
            self.shipped_date = datetime.now()
            return True
        return False
    
    def bill_order(self):
        if self.status == "SHIPPED":
            self.status = "BILLED"
            self.billed_date = datetime.now()
            return True
        return False
    
    def add_payment(self, payment_amount: float):
        """Add payment and update payment status"""
        self.amount_paid += payment_amount
        
        if self.amount_paid >= self.total_with_tax:
            self.payment_status = "PAID"
            self.status = "PAID"
            self.paid_date = datetime.now()
        elif self.amount_paid > 0:
            self.payment_status = "PARTIAL"
        
        return True
    
    def mark_invoice_sent(self):
        """Mark invoice as sent via email"""
        self.invoice_sent = True
        self.invoice_sent_date = datetime.now()
        return True
    
    @property
    def remaining_balance(self):
        """Calculate remaining balance to be paid"""
        return max(0, self.total_with_tax - self.amount_paid)
    
    def to_dict(self):
        return {
            'order_id': self.order_id,
            'sold_to': self.sold_to.to_dict(),
            'ship_to': self.ship_to.to_dict(),
            'bill_to': self.bill_to.to_dict(),
            'items': [item.to_dict() for item in self.items],
            'status': self.status,
            'created_date': self.created_date.isoformat() if self.created_date else None,
            'processed_date': self.processed_date.isoformat() if self.processed_date else None,
            'shipped_date': self.shipped_date.isoformat() if self.shipped_date else None,
            'billed_date': self.billed_date.isoformat() if self.billed_date else None,
            'paid_date': self.paid_date.isoformat() if self.paid_date else None,
            'order_total': self.order_total,
            'tax_rate': self.tax_rate,
            'tax_amount': self.tax_amount,
            'total_with_tax': self.total_with_tax,
            'payment_status': self.payment_status,
            'amount_paid': self.amount_paid,
            'remaining_balance': self.remaining_balance,
            'invoice_sent': self.invoice_sent,
            'invoice_sent_date': self.invoice_sent_date.isoformat() if self.invoice_sent_date else None
        }
