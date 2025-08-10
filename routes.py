from flask import render_template, request, redirect, url_for, flash, jsonify, make_response
from datetime import datetime
from app import app
from models import Customer, Order, OrderItem, Payment, Product, InventoryMovement
from pdf_generator import generate_invoice_pdf
from email_service import EmailService
import logging

@app.route('/')
def index():
    """Dashboard showing order statistics"""
    orders = app.config['ORDERS']
    
    stats = {
        'total_orders': len(orders),
        'created': len([o for o in orders.values() if o.status == 'CREATED']),
        'processed': len([o for o in orders.values() if o.status == 'PROCESSED']),
        'shipped': len([o for o in orders.values() if o.status == 'SHIPPED']),
        'billed': len([o for o in orders.values() if o.status in ['BILLED', 'PAID']]),
        'paid': len([o for o in orders.values() if o.status == 'PAID']),
        'total_revenue': sum(o.total_with_tax for o in orders.values() if o.status in ['BILLED', 'PAID']),
        'total_outstanding': sum(o.remaining_balance for o in orders.values() if o.status in ['BILLED', 'PAID'] and o.remaining_balance > 0)
    }
    
    # Recent orders for dashboard
    recent_orders = sorted(orders.values(), key=lambda x: x.created_date, reverse=True)[:5]
    
    return render_template('index.html', stats=stats, recent_orders=recent_orders)

@app.route('/orders')
def orders_list():
    """List all orders with filtering options"""
    orders = app.config['ORDERS']
    status_filter = request.args.get('status', 'ALL')
    
    filtered_orders = orders.values()
    if status_filter != 'ALL':
        filtered_orders = [o for o in orders.values() if o.status == status_filter]
    
    # Sort by created date, newest first
    filtered_orders = sorted(filtered_orders, key=lambda x: x.created_date, reverse=True)
    
    return render_template('orders_list.html', orders=filtered_orders, 
                         current_filter=status_filter)

@app.route('/create_order', methods=['GET', 'POST'])
def create_order():
    """Create a new customer order"""
    if request.method == 'GET':
        # Pass customers and materials to template
        customers = app.config['CUSTOMERS']
        materials = app.config['MATERIALS']
        return render_template('create_order.html', customers=customers, materials=materials)
        
    if request.method == 'POST':
        try:
            # Generate order ID
            order_id = f"ORD-{app.config['ORDER_COUNTER']:06d}"
            app.config['ORDER_COUNTER'] += 1
            
            # Get or create customers from form data
            customers = app.config['CUSTOMERS']
            
            # Check if using existing customer or creating new one
            existing_customer_id = request.form.get('existing_customer')
            
            if existing_customer_id and existing_customer_id in customers:
                # Use existing customer
                sold_to = customers[existing_customer_id]
                # Update order count for existing customer
                sold_to.order_count += 1
            else:
                # Create new customer from form data
                app.config['CUSTOMER_COUNTER'] += 1
                customer_id = f"CUST{app.config['CUSTOMER_COUNTER']:04d}"
                
                sold_to = Customer(
                    customer_id=customer_id,
                    name=request.form['sold_to_name'],
                    address=request.form['sold_to_address'],
                    city=request.form['sold_to_city'],
                    postal_code=request.form['sold_to_postal'],
                    country=request.form['sold_to_country'],
                    email=request.form.get('sold_to_email', ''),
                    phone=request.form.get('sold_to_phone', '')
                )
                
                # Store new customer
                customers[customer_id] = sold_to
            
            # Ship-to (can be same as sold-to)
            if request.form.get('same_as_sold_to'):
                ship_to = sold_to
            else:
                ship_to = Customer(
                    customer_id=f"CUST-{len(app.config['CUSTOMERS']) + 2:04d}",
                    name=request.form['ship_to_name'],
                    address=request.form['ship_to_address'],
                    city=request.form['ship_to_city'],
                    postal_code=request.form['ship_to_postal'],
                    country=request.form['ship_to_country']
                )
            
            # Bill-to (can be same as sold-to)
            if request.form.get('same_bill_as_sold_to'):
                bill_to = sold_to
            else:
                bill_to = Customer(
                    customer_id=f"CUST-{len(app.config['CUSTOMERS']) + 3:04d}",
                    name=request.form['bill_to_name'],
                    address=request.form['bill_to_address'],
                    city=request.form['bill_to_city'],
                    postal_code=request.form['bill_to_postal'],
                    country=request.form['bill_to_country']
                )
            
            # Note: sold_to customer already stored above if new
            # ship_to and bill_to use same customer for MVP
            
            # Create order
            order = Order(order_id, sold_to, ship_to, bill_to)
            
            # Add line items and reserve inventory
            materials = app.config['MATERIALS']
            products = app.config['PRODUCTS']
            item_count = int(request.form.get('item_count', 0))
            
            # Track stock reservations for potential rollback
            stock_reservations = []
            
            for i in range(item_count):
                material_id = request.form.get(f'material_{i}')
                quantity = int(request.form.get(f'quantity_{i}', 0))
                
                if material_id and quantity > 0:
                    # Check if product exists in new inventory system
                    if material_id in products:
                        product = products[material_id]
                        
                        # Check stock availability
                        if not product.can_fulfill_quantity(quantity):
                            # Rollback any previous reservations
                            for prev_id, prev_qty in stock_reservations:
                                products[prev_id].release_reserved_stock(prev_qty)
                            
                            flash(f'Insufficient stock for {product.name}. Available: {product.available_quantity()}, Required: {quantity}', 'danger')
                            return redirect(url_for('create_order'))
                        
                        # Reserve stock
                        if product.reserve_stock(quantity):
                            stock_reservations.append((material_id, quantity))
                            
                            # Record inventory movement
                            movement = InventoryMovement(
                                product_code=material_id,
                                movement_type="RESERVED",
                                quantity=quantity,
                                reference=order_id,
                                notes=f"Stock reserved for order {order_id}",
                                user="System"
                            )
                            app.config['INVENTORY_MOVEMENTS'][movement.movement_id] = movement
                        
                        # Create order item
                        item = OrderItem(
                            material_id=material_id,
                            material_name=product.name,
                            quantity=quantity,
                            unit_price=product.price
                        )
                        order.add_item(item)
                    else:
                        # Fallback to old materials system for backward compatibility
                        material = materials.get(material_id)
                        if material:
                            item = OrderItem(
                                material_id=material_id,
                                material_name=material['name'],
                                quantity=quantity,
                                unit_price=material['price']
                            )
                            order.add_item(item)
            
            # Store order
            app.config['ORDERS'][order_id] = order
            
            flash(f'Order {order_id} created successfully!', 'success')
            return redirect(url_for('view_order', order_id=order_id))
            
        except Exception as e:
            logging.error(f"Error creating order: {str(e)}")
            flash(f'Error creating order: {str(e)}', 'danger')
    
    # This shouldn't be reached due to the GET handler above
    return redirect(url_for('create_order'))

@app.route('/order/<order_id>')
def view_order(order_id):
    """View order details"""
    order = app.config['ORDERS'].get(order_id)
    if not order:
        flash('Order not found!', 'danger')
        return redirect(url_for('orders_list'))
    
    return render_template('view_order.html', order=order)

@app.route('/process_orders', methods=['GET', 'POST'])
def process_orders():
    """Process orders - convert created orders to processed/shipping"""
    orders = app.config['ORDERS']
    
    if request.method == 'POST':
        action = request.form.get('action')
        order_ids = request.form.getlist('order_ids')
        
        success_count = 0
        
        for order_id in order_ids:
            order = orders.get(order_id)
            if order:
                if action == 'process' and order.process_order():
                    success_count += 1
                elif action == 'ship' and order.ship_order():
                    # Consume reserved stock when order is shipped
                    products = app.config['PRODUCTS']
                    for item in order.items:
                        if item.material_id in products:
                            product = products[item.material_id]
                            product.consume_stock(item.quantity)
                            
                            # Record inventory movement
                            movement = InventoryMovement(
                                product_code=item.material_id,
                                movement_type="OUT",
                                quantity=item.quantity,
                                reference=order_id,
                                notes=f"Stock consumed for shipped order {order_id}",
                                user="System"
                            )
                            app.config['INVENTORY_MOVEMENTS'][movement.movement_id] = movement
                    success_count += 1
        
        if success_count > 0:
            flash(f'Successfully {action}ed {success_count} order(s)!', 'success')
        else:
            flash(f'No orders were {action}ed. Check order status.', 'warning')
    
    # Get orders that can be processed or shipped
    created_orders = [o for o in orders.values() if o.status == 'CREATED']
    processed_orders = [o for o in orders.values() if o.status == 'PROCESSED']
    
    return render_template('process_orders.html', 
                         created_orders=created_orders,
                         processed_orders=processed_orders)

@app.route('/billing', methods=['GET', 'POST'])
def billing():
    """Generate billing documents for shipped orders"""
    orders = app.config['ORDERS']
    
    if request.method == 'POST':
        action = request.form.get('action')
        order_ids = request.form.getlist('order_ids')
        
        if action == 'bill':
            success_count = 0
            
            for order_id in order_ids:
                order = orders.get(order_id)
                if order and order.bill_order():
                    success_count += 1
            
            if success_count > 0:
                flash(f'Successfully billed {success_count} order(s)!', 'success')
            else:
                flash('No orders were billed. Check order status.', 'warning')
    
    # Get orders that can be billed
    shipped_orders = [o for o in orders.values() if o.status == 'SHIPPED']
    billed_orders = [o for o in orders.values() if o.status == 'BILLED']
    
    return render_template('billing.html', 
                         shipped_orders=shipped_orders,
                         billed_orders=billed_orders)

@app.route('/invoice/<order_id>/pdf')
def download_invoice_pdf(order_id):
    """Generate and download PDF invoice"""
    order = app.config['ORDERS'].get(order_id)
    if not order:
        flash('Order not found!', 'danger')
        return redirect(url_for('orders_list'))
    
    if order.status != 'BILLED':
        flash('Only billed orders can have PDF invoices generated!', 'warning')
        return redirect(url_for('view_order', order_id=order_id))
    
    try:
        pdf_content = generate_invoice_pdf(order)
        
        response = make_response(pdf_content)
        response.headers['Content-Type'] = 'application/pdf'
        response.headers['Content-Disposition'] = f'attachment; filename=invoice_{order_id}.pdf'
        
        return response
    except Exception as e:
        logging.error(f"Error generating PDF: {str(e)}")
        flash(f'Error generating PDF: {str(e)}', 'danger')
        return redirect(url_for('view_order', order_id=order_id))

@app.route('/invoice/<order_id>/preview')
def preview_invoice_pdf(order_id):
    """Preview PDF invoice in browser"""
    order = app.config['ORDERS'].get(order_id)
    if not order:
        flash('Order not found!', 'danger')
        return redirect(url_for('orders_list'))
    
    if order.status != 'BILLED':
        flash('Only billed orders can have PDF invoices generated!', 'warning')
        return redirect(url_for('view_order', order_id=order_id))
    
    try:
        pdf_content = generate_invoice_pdf(order)
        
        response = make_response(pdf_content)
        response.headers['Content-Type'] = 'application/pdf'
        response.headers['Content-Disposition'] = f'inline; filename=invoice_{order_id}.pdf'
        
        return response
    except Exception as e:
        logging.error(f"Error generating PDF: {str(e)}")
        flash(f'Error generating PDF: {str(e)}', 'danger')
        return redirect(url_for('view_order', order_id=order_id))

@app.route('/api/materials')
def api_materials():
    """API endpoint to get materials for dynamic loading"""
    return jsonify(app.config['MATERIALS'])

@app.route('/mass_process', methods=['POST'])
def mass_process():
    """Mass process all orders that can be processed"""
    orders = app.config['ORDERS']
    action = request.form.get('action')
    
    success_count = 0
    total_count = 0
    
    if action == 'process_all':
        # Process all CREATED orders
        for order in orders.values():
            if order.status == 'CREATED':
                total_count += 1
                if order.process_order():
                    success_count += 1
    
    elif action == 'ship_all':
        # Ship all PROCESSED orders
        for order in orders.values():
            if order.status == 'PROCESSED':
                total_count += 1
                if order.ship_order():
                    success_count += 1
    
    elif action == 'bill_all':
        # Bill all SHIPPED orders
        for order in orders.values():
            if order.status == 'SHIPPED':
                total_count += 1
                if order.bill_order():
                    success_count += 1
    
    if success_count > 0:
        flash(f'Successfully {action.replace("_all", "ed")} {success_count} out of {total_count} order(s)!', 'success')
    else:
        flash(f'No orders were {action.replace("_all", "ed")}. Check order statuses.', 'warning')
    
    # Redirect back to appropriate page
    if action == 'process_all' or action == 'ship_all':
        return redirect(url_for('process_orders'))
    else:
        return redirect(url_for('billing'))

@app.route('/payments')
def payments():
    """Payment collection page"""
    orders = app.config['ORDERS']
    payments = app.config['PAYMENTS']
    
    # Get billed orders that are not fully paid
    billed_orders = [o for o in orders.values() if o.status in ['BILLED', 'PAID']]
    unpaid_orders = [o for o in billed_orders if o.remaining_balance > 0]
    paid_orders = [o for o in billed_orders if o.payment_status == 'PAID']
    
    # Calculate payment statistics
    payment_stats = {
        'total_outstanding': sum(o.remaining_balance for o in unpaid_orders),
        'total_paid': sum(o.amount_paid for o in billed_orders),
        'unpaid_count': len(unpaid_orders),
        'paid_count': len(paid_orders)
    }
    
    return render_template('payments.html', 
                         unpaid_orders=unpaid_orders,
                         paid_orders=paid_orders,
                         payment_stats=payment_stats)

@app.route('/add_payment/<order_id>', methods=['POST'])
def add_payment(order_id):
    """Add payment to an order"""
    orders = app.config['ORDERS']
    payments = app.config['PAYMENTS']
    
    order = orders.get(order_id)
    if not order:
        flash('Order not found!', 'danger')
        return redirect(url_for('payments'))
    
    try:
        payment_amount = float(request.form.get('amount', 0))
        payment_method = request.form.get('payment_method', 'CASH')
        reference_number = request.form.get('reference_number', '')
        notes = request.form.get('notes', '')
        
        if payment_amount <= 0:
            flash('Payment amount must be greater than zero!', 'warning')
            return redirect(url_for('payments'))
        
        if payment_amount > order.remaining_balance:
            flash('Payment amount cannot exceed remaining balance!', 'warning')
            return redirect(url_for('payments'))
        
        # Create payment record
        payment_id = f"PAY{app.config['PAYMENT_COUNTER']}"
        app.config['PAYMENT_COUNTER'] += 1
        
        payment = Payment(payment_id, order_id, payment_amount, payment_method)
        payment.complete_payment(reference_number, notes)
        payments[payment_id] = payment
        
        # Update order
        order.add_payment(payment_amount)
        
        flash(f'Payment of ${payment_amount:.2f} added successfully to order {order_id}!', 'success')
        
    except ValueError:
        flash('Invalid payment amount!', 'danger')
    except Exception as e:
        logging.error(f"Error adding payment: {str(e)}")
        flash('Error processing payment. Please try again.', 'danger')
    
    return redirect(url_for('payments'))

@app.route('/bulk_email_invoices', methods=['POST'])
def bulk_email_invoices():
    """Send invoices via email in bulk"""
    orders = app.config['ORDERS']
    email_service = EmailService()
    
    # Check if email service is configured
    if not email_service.configured:
        flash('Email service not configured. Please set up email credentials in environment variables.', 'warning')
        return redirect(url_for('billing'))
    
    # Get orders to email
    selected_orders = request.form.getlist('order_ids')
    if not selected_orders:
        flash('No orders selected for email!', 'warning')
        return redirect(url_for('billing'))
    
    # Prepare email data
    orders_data = []
    for order_id in selected_orders:
        order = orders.get(order_id)
        if order and order.status == 'BILLED':
            # Generate PDF
            try:
                pdf_content = generate_invoice_pdf(order)
                orders_data.append({
                    'email': order.bill_to.email if order.bill_to.email else order.sold_to.email,
                    'order_id': order.order_id,
                    'customer_name': order.bill_to.name,
                    'pdf_content': pdf_content,
                    'total_amount': order.total_with_tax
                })
            except Exception as e:
                logging.error(f"Error generating PDF for order {order_id}: {str(e)}")
                continue
    
    if not orders_data:
        flash('No valid orders found for email sending!', 'warning')
        return redirect(url_for('billing'))
    
    # Filter out orders without email addresses
    orders_with_email = [od for od in orders_data if od['email']]
    if len(orders_with_email) != len(orders_data):
        skipped = len(orders_data) - len(orders_with_email)
        flash(f'Skipped {skipped} order(s) due to missing email addresses.', 'warning')
    
    if not orders_with_email:
        flash('No orders have valid email addresses!', 'warning')
        return redirect(url_for('billing'))
    
    # Send emails
    results = email_service.send_bulk_invoice_emails(orders_with_email)
    
    # Update orders to mark invoices as sent
    for order_data in orders_with_email:
        order = orders.get(order_data['order_id'])
        if order:
            order.mark_invoice_sent()
    
    # Show results
    if results['success'] > 0:
        flash(f'Successfully sent {results["success"]} invoice email(s)!', 'success')
    
    if results['failed'] > 0:
        flash(f'Failed to send {results["failed"]} email(s). Check logs for details.', 'warning')
        for error in results['errors'][:3]:  # Show first 3 errors
            flash(f'Error: {error}', 'danger')
    
    return redirect(url_for('billing'))

# Customer Master Data Management Routes
@app.route('/customers')
def customers():
    """Display customer master data"""
    customers = app.config['CUSTOMERS']
    return render_template('customers.html', customers=customers)

@app.route('/customers/save', methods=['POST'])
def save_customer():
    """Save or update customer data"""
    customers = app.config['CUSTOMERS']
    
    customer_id = request.form.get('customer_id')
    name = request.form.get('name', '').strip()
    email = request.form.get('email', '').strip()
    phone = request.form.get('phone', '').strip()
    tax_id = request.form.get('tax_id', '').strip()
    address = request.form.get('address', '').strip()
    city = request.form.get('city', '').strip()
    state = request.form.get('state', '').strip()
    postal_code = request.form.get('postal_code', '').strip()
    country = request.form.get('country', '').strip()
    
    if not all([name, address, city, country]):
        flash('Please fill in all required fields (Name, Address, City, Country).', 'danger')
        return redirect(url_for('customers'))
    
    # Generate new customer ID if creating new customer
    if not customer_id:
        app.config['CUSTOMER_COUNTER'] += 1
        customer_id = f"CUST{app.config['CUSTOMER_COUNTER']:04d}"
        action = "added"
    else:
        action = "updated"
    
    # Create or update customer
    customer = Customer(
        customer_id=customer_id,
        name=name,
        address=address,
        city=city,
        postal_code=postal_code,
        country=country,
        email=email,
        phone=phone,
        state=state,
        tax_id=tax_id
    )
    
    # Preserve order count if updating existing customer
    if customer_id in customers:
        customer.order_count = customers[customer_id].order_count
    
    customers[customer_id] = customer
    flash(f'Customer "{name}" has been {action} successfully.', 'success')
    return redirect(url_for('customers'))

@app.route('/customers/delete', methods=['POST'])
def delete_customer():
    """Delete a customer"""
    customers = app.config['CUSTOMERS']
    orders = app.config['ORDERS']
    
    customer_id = request.form.get('customer_id')
    
    if customer_id not in customers:
        flash('Customer not found.', 'danger')
        return redirect(url_for('customers'))
    
    # Check if customer has orders
    customer_orders = [o for o in orders.values() if o.sold_to.customer_id == customer_id]
    if customer_orders:
        flash(f'Cannot delete customer with existing orders ({len(customer_orders)} orders found).', 'warning')
        return redirect(url_for('customers'))
    
    customer_name = customers[customer_id].name
    del customers[customer_id]
    flash(f'Customer "{customer_name}" has been deleted.', 'success')
    return redirect(url_for('customers'))

# Product Master Data Management Routes
@app.route('/products')
def products():
    """Display product master data"""
    products = app.config['PRODUCTS']
    return render_template('products.html', products=products)

@app.route('/products/save', methods=['POST'])
def save_product():
    """Save or update product data"""
    products = app.config['PRODUCTS']
    
    original_code = request.form.get('original_code', '').strip()
    code = request.form.get('code', '').strip().upper()
    name = request.form.get('name', '').strip()
    description = request.form.get('description', '').strip()
    category = request.form.get('category', '').strip()
    price = request.form.get('price', '').strip()
    unit = request.form.get('unit', '').strip()
    sku = request.form.get('sku', '').strip()
    barcode = request.form.get('barcode', '').strip()
    active = 'active' in request.form
    
    # Inventory fields
    stock_quantity = request.form.get('stock_quantity', '0').strip()
    min_stock_level = request.form.get('min_stock_level', '0').strip()
    max_stock_level = request.form.get('max_stock_level', '0').strip()
    
    if not all([code, name, unit]) or not price:
        flash('Please fill in all required fields (Code, Name, Price, Unit).', 'danger')
        return redirect(url_for('products'))
    
    try:
        price = float(price)
        if price < 0:
            raise ValueError("Price cannot be negative")
        
        stock_quantity = int(stock_quantity) if stock_quantity else 0
        min_stock_level = int(min_stock_level) if min_stock_level else 0
        max_stock_level = int(max_stock_level) if max_stock_level else 0
        
        if stock_quantity < 0 or min_stock_level < 0 or max_stock_level < 0:
            raise ValueError("Stock quantities cannot be negative")
        
    except ValueError as e:
        flash(f'Please enter valid values: {str(e)}', 'danger')
        return redirect(url_for('products'))
    
    # Check for duplicate code (unless updating existing)
    if original_code != code and code in products:
        flash(f'Product code "{code}" already exists.', 'danger')
        return redirect(url_for('products'))
    
    # Create or update product
    is_new_product = not original_code or original_code not in products
    
    if is_new_product:
        product = Product(
            code=code,
            name=name,
            price=price,
            unit=unit,
            description=description,
            category=category,
            sku=sku,
            barcode=barcode,
            active=active,
            stock_quantity=stock_quantity,
            min_stock_level=min_stock_level,
            max_stock_level=max_stock_level
        )
        action = "added"
        
        # Create initial inventory movement if stock > 0
        if stock_quantity > 0:
            movement = InventoryMovement(
                product_code=code,
                movement_type="IN",
                quantity=stock_quantity,
                reference="INITIAL_STOCK",
                notes="Initial stock entry",
                user="System"
            )
            app.config['INVENTORY_MOVEMENTS'][movement.movement_id] = movement
    else:
        # Update existing product
        existing_product = products[original_code]
        
        # Ensure we have a Product object, not a dict
        if not hasattr(existing_product, 'stock_quantity'):
            flash('Product data error. Please refresh the page and try again.', 'danger')
            return redirect(url_for('products'))
        
        old_stock = existing_product.stock_quantity
        
        # Update product attributes
        existing_product.name = name
        existing_product.description = description
        existing_product.category = category
        existing_product.price = price
        existing_product.unit = unit
        existing_product.sku = sku
        existing_product.barcode = barcode
        existing_product.active = active
        existing_product.min_stock_level = min_stock_level
        existing_product.max_stock_level = max_stock_level
        
        # Handle stock quantity changes
        if stock_quantity != old_stock:
            existing_product.stock_quantity = stock_quantity
            
            if stock_quantity > old_stock:
                # Stock increase
                increase = stock_quantity - old_stock
                movement = InventoryMovement(
                    product_code=code,
                    movement_type="IN",
                    quantity=increase,
                    reference="STOCK_ADJUSTMENT",
                    notes=f"Stock adjustment: increased by {increase}",
                    user="System"
                )
            else:
                # Stock decrease
                decrease = old_stock - stock_quantity
                movement = InventoryMovement(
                    product_code=code,
                    movement_type="ADJUSTMENT",
                    quantity=decrease,
                    reference="STOCK_ADJUSTMENT",
                    notes=f"Stock adjustment: decreased by {decrease}",
                    user="System"
                )
            app.config['INVENTORY_MOVEMENTS'][movement.movement_id] = movement
        
        product = existing_product
        action = "updated"
    
    # If updating and code changed, remove old entry
    if original_code and original_code != code and original_code in products:
        del products[original_code]
    
    products[code] = product
    
    # Update MATERIALS for backward compatibility
    app.config['MATERIALS'][code] = {
        'name': name,
        'price': price,
        'unit': unit,
        'description': description,
        'category': category,
        'active': active
    }
    
    flash(f'Product "{name}" ({code}) has been {action} successfully.', 'success')
    return redirect(url_for('products'))

@app.route('/products/delete', methods=['POST'])
def delete_product():
    """Delete a product"""
    products = app.config['PRODUCTS']
    
    product_code = request.form.get('product_code')
    
    if product_code not in products:
        flash('Product not found.', 'danger')
        return redirect(url_for('products'))
    
    product_name = products[product_code].name
    del products[product_code]
    
    # Remove from MATERIALS for backward compatibility
    if product_code in app.config['MATERIALS']:
        del app.config['MATERIALS'][product_code]
    
    flash(f'Product "{product_name}" ({product_code}) has been deleted.', 'success')
    return redirect(url_for('products'))

# Inventory Management Routes
@app.route('/inventory')
def inventory():
    """Display inventory overview with stock levels"""
    products = app.config['PRODUCTS']
    
    # Filter to only include Product objects (skip any legacy dict entries)
    product_objects = {k: v for k, v in products.items() if hasattr(v, 'is_low_stock')}
    
    # Categorize products by stock status
    low_stock_products = [p for p in product_objects.values() if p.is_low_stock() and p.active]
    out_of_stock_products = [p for p in product_objects.values() if p.is_out_of_stock() and p.active]
    
    # Calculate total inventory value
    total_inventory_value = sum(p.stock_quantity * p.price for p in product_objects.values() if p.active)
    
    return render_template('inventory.html', 
                         products=product_objects,
                         low_stock_products=low_stock_products,
                         out_of_stock_products=out_of_stock_products,
                         total_inventory_value=total_inventory_value)

@app.route('/inventory/movements')
def inventory_movements():
    """Display inventory movement history"""
    movements = app.config['INVENTORY_MOVEMENTS']
    products = app.config['PRODUCTS']
    
    # Sort movements by timestamp, newest first
    sorted_movements = sorted(movements.values(), key=lambda x: x.timestamp, reverse=True)
    
    return render_template('inventory_movements.html', 
                         movements=sorted_movements, 
                         products=products)

@app.route('/inventory/adjust', methods=['POST'])
def adjust_inventory():
    """Adjust product inventory levels"""
    products = app.config['PRODUCTS']
    
    product_code = request.form.get('product_code')
    adjustment_type = request.form.get('adjustment_type')  # IN, OUT, ADJUSTMENT
    quantity = request.form.get('quantity', '').strip()
    reference = request.form.get('reference', '').strip()
    notes = request.form.get('notes', '').strip()
    
    if not all([product_code, adjustment_type, quantity]):
        flash('Please fill in all required fields.', 'danger')
        return redirect(url_for('inventory'))
    
    try:
        quantity = int(quantity)
        if quantity <= 0:
            raise ValueError("Quantity must be greater than 0")
    except ValueError:
        flash('Please enter a valid positive quantity.', 'danger')
        return redirect(url_for('inventory'))
    
    if product_code not in products:
        flash('Product not found.', 'danger')
        return redirect(url_for('inventory'))
    
    product = products[product_code]
    
    # Ensure we have a Product object, not a dict
    if not hasattr(product, 'add_stock'):
        flash('Product data error. Please refresh the page.', 'danger')
        return redirect(url_for('inventory'))
    
    # Apply inventory adjustment
    if adjustment_type == 'IN':
        product.add_stock(quantity)
        flash(f'Added {quantity} units to {product.name} inventory.', 'success')
    elif adjustment_type == 'OUT':
        if product.stock_quantity < quantity:
            flash(f'Cannot remove {quantity} units. Only {product.stock_quantity} units available.', 'danger')
            return redirect(url_for('inventory'))
        product.consume_stock(quantity)
        flash(f'Removed {quantity} units from {product.name} inventory.', 'success')
    elif adjustment_type == 'ADJUSTMENT':
        # Direct adjustment to specific quantity
        old_quantity = product.stock_quantity
        product.stock_quantity = quantity
        product.last_stock_update = datetime.now()
        flash(f'Adjusted {product.name} inventory from {old_quantity} to {quantity} units.', 'success')
    
    # Record the movement
    movement = InventoryMovement(
        product_code=product_code or "",
        movement_type=adjustment_type or "ADJUSTMENT",
        quantity=quantity,
        reference=reference or "MANUAL_ADJUSTMENT",
        notes=notes or "",
        user="Admin"  # In real app, this would be the logged-in user
    )
    app.config['INVENTORY_MOVEMENTS'][movement.movement_id] = movement
    
    return redirect(url_for('inventory'))

@app.route('/inventory/low-stock-report')
def low_stock_report():
    """Generate low stock report"""
    products = app.config['PRODUCTS']
    
    # Filter to only include Product objects (skip any legacy dict entries)
    product_objects = {k: v for k, v in products.items() if hasattr(v, 'is_low_stock')}
    
    low_stock_products = [
        p for p in product_objects.values() 
        if p.is_low_stock() and p.active
    ]
    
    out_of_stock_products = [
        p for p in product_objects.values() 
        if p.is_out_of_stock() and p.active
    ]
    
    return render_template('low_stock_report.html', 
                         low_stock_products=low_stock_products,
                         out_of_stock_products=out_of_stock_products)
