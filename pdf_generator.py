from reportlab.lib.pagesizes import letter, A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.platypus.flowables import HRFlowable
from io import BytesIO
from datetime import datetime

def generate_invoice_pdf(order):
    """Generate PDF invoice for a billed order"""
    buffer = BytesIO()
    
    # Create the PDF document
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=72,
        leftMargin=72,
        topMargin=72,
        bottomMargin=18
    )
    
    # Container for the 'Flowable' objects
    elements = []
    
    # Get styles
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=18,
        spaceAfter=30,
        textColor=colors.HexColor('#2c3e50')
    )
    
    header_style = ParagraphStyle(
        'CustomHeader',
        parent=styles['Heading2'],
        fontSize=14,
        spaceAfter=12,
        textColor=colors.HexColor('#34495e')
    )
    
    # Invoice header
    invoice_title = Paragraph(f"INVOICE - {order.order_id}", title_style)
    elements.append(invoice_title)
    
    # Invoice details table
    invoice_data = [
        ['Invoice Date:', order.billed_date.strftime('%Y-%m-%d') if order.billed_date else 'N/A'],
        ['Order Date:', order.created_date.strftime('%Y-%m-%d')],
        ['Shipped Date:', order.shipped_date.strftime('%Y-%m-%d') if order.shipped_date else 'N/A'],
        ['Order ID:', order.order_id],
        ['Status:', order.status]
    ]
    
    invoice_table = Table(invoice_data, colWidths=[2*inch, 3*inch])
    invoice_table.setStyle(TableStyle([
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
    ]))
    
    elements.append(invoice_table)
    elements.append(Spacer(1, 20))
    
    # Customer Information
    elements.append(Paragraph("CUSTOMER INFORMATION", header_style))
    
    # Customer details table - using Paragraph objects for proper formatting
    customer_data = [
        ['Sold To:', 'Ship To:', 'Bill To:'],
        [
            Paragraph(f"{order.sold_to.name}<br/>{order.sold_to.address}<br/>{order.sold_to.city}, {order.sold_to.postal_code}<br/>{order.sold_to.country}", styles['Normal']),
            Paragraph(f"{order.ship_to.name}<br/>{order.ship_to.address}<br/>{order.ship_to.city}, {order.ship_to.postal_code}<br/>{order.ship_to.country}", styles['Normal']),
            Paragraph(f"{order.bill_to.name}<br/>{order.bill_to.address}<br/>{order.bill_to.city}, {order.bill_to.postal_code}<br/>{order.bill_to.country}", styles['Normal'])
        ]
    ]
    
    customer_table = Table(customer_data, colWidths=[2.5*inch, 2.5*inch, 2.5*inch])
    customer_table.setStyle(TableStyle([
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('GRID', (0, 0), (-1, -1), 1, colors.black),
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#f8f9fa')),
    ]))
    
    elements.append(customer_table)
    elements.append(Spacer(1, 20))
    
    # Line items
    elements.append(Paragraph("ORDER ITEMS", header_style))
    
    # Prepare line items data
    items_data = [['Material ID', 'Description', 'Quantity', 'Unit Price', 'Line Total']]
    
    for item in order.items:
        items_data.append([
            item.material_id,
            item.material_name,
            str(item.quantity),
            f"${item.unit_price:.2f}",
            f"${item.line_total:.2f}"
        ])
    
    # Add totals
    items_data.append(['', '', '', 'Subtotal:', f"${order.order_total:.2f}"])
    items_data.append(['', '', '', f'Tax ({order.tax_rate*100:.1f}%):', f"${order.tax_amount:.2f}"])
    items_data.append(['', '', '', 'Total:', f"${order.total_with_tax:.2f}"])
    
    items_table = Table(items_data, colWidths=[1.5*inch, 2.5*inch, 1*inch, 1.5*inch, 1.5*inch])
    items_table.setStyle(TableStyle([
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('ALIGN', (2, 1), (2, -1), 'CENTER'),  # Quantity column centered
        ('ALIGN', (3, 0), (-1, -1), 'RIGHT'),  # Price columns right-aligned
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTNAME', (0, -3), (-1, -1), 'Helvetica-Bold'),  # Totals in bold
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('GRID', (0, 0), (-1, -4), 1, colors.black),
        ('GRID', (3, -3), (-1, -1), 1, colors.black),
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#f8f9fa')),
        ('BACKGROUND', (3, -1), (-1, -1), colors.HexColor('#e8f5e8')),  # Total row highlight
        ('LINEBELOW', (0, -4), (-1, -4), 2, colors.black),  # Line above totals
    ]))
    
    elements.append(items_table)
    elements.append(Spacer(1, 30))
    
    # Footer
    elements.append(HRFlowable(width="100%", thickness=1, color=colors.grey))
    elements.append(Spacer(1, 12))
    
    footer_text = f"Invoice generated on {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}<br/>Thank you for your business!"
    footer = Paragraph(footer_text, styles['Normal'])
    elements.append(footer)
    
    # Build PDF
    doc.build(elements)
    
    # Get the value of the BytesIO buffer and return it
    pdf_content = buffer.getvalue()
    buffer.close()
    
    return pdf_content
