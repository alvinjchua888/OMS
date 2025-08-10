from flask import render_template, request, redirect, url_for, flash, jsonify, make_response
from app import app
from models import Customer, Order, OrderItem
from pdf_generator import generate_invoice_pdf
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
        'billed': len([o for o in orders.values() if o.status == 'BILLED']),
        'total_revenue': sum(o.total_with_tax for o in orders.values() if o.status == 'BILLED')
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
    if request.method == 'POST':
        try:
            # Generate order ID
            order_id = f"ORD-{app.config['ORDER_COUNTER']:06d}"
            app.config['ORDER_COUNTER'] += 1
            
            # Create customers from form data
            sold_to = Customer(
                customer_id=f"CUST-{len(app.config['CUSTOMERS']) + 1:04d}",
                name=request.form['sold_to_name'],
                address=request.form['sold_to_address'],
                city=request.form['sold_to_city'],
                postal_code=request.form['sold_to_postal'],
                country=request.form['sold_to_country'],
                email=request.form.get('sold_to_email', ''),
                phone=request.form.get('sold_to_phone', '')
            )
            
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
            
            # Store customers
            app.config['CUSTOMERS'][sold_to.customer_id] = sold_to
            if ship_to != sold_to:
                app.config['CUSTOMERS'][ship_to.customer_id] = ship_to
            if bill_to != sold_to:
                app.config['CUSTOMERS'][bill_to.customer_id] = bill_to
            
            # Create order
            order = Order(order_id, sold_to, ship_to, bill_to)
            
            # Add line items
            materials = app.config['MATERIALS']
            item_count = int(request.form.get('item_count', 0))
            
            for i in range(item_count):
                material_id = request.form.get(f'material_{i}')
                quantity = int(request.form.get(f'quantity_{i}', 0))
                
                if material_id and quantity > 0:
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
    
    materials = app.config['MATERIALS']
    return render_template('create_order.html', materials=materials)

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
