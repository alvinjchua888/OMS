import os
import smtplib
import logging
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.application import MIMEApplication
from typing import List, Dict

class EmailService:
    def __init__(self):
        # SMTP Configuration - works with Gmail, Outlook, Yahoo, etc.
        self.smtp_server = os.environ.get('SMTP_SERVER', 'smtp.gmail.com')
        self.smtp_port = int(os.environ.get('SMTP_PORT', '587'))
        self.email_username = os.environ.get('EMAIL_USERNAME')
        self.email_password = os.environ.get('EMAIL_PASSWORD')
        self.from_email = os.environ.get('FROM_EMAIL', self.email_username)
        
        if not all([self.email_username, self.email_password]):
            logging.warning("Email credentials not configured. Set EMAIL_USERNAME and EMAIL_PASSWORD environment variables.")
        
        self.configured = bool(self.email_username and self.email_password)
    
    def send_invoice_email(self, to_email: str, order_id: str, customer_name: str, 
                          pdf_content: bytes, order_total: float) -> bool:
        """Send invoice email with PDF attachment using SMTP"""
        if not self.configured:
            logging.error("Email service not configured - missing credentials")
            return False
        
        try:
            # Create email message
            msg = MIMEMultipart('alternative')
            msg['From'] = self.from_email
            msg['To'] = to_email
            msg['Subject'] = f"Invoice for Order {order_id}"
            
            # Create HTML and text content
            html_content = f"""
            <html>
            <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
                <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
                    <h2 style="color: #2c3e50; border-bottom: 2px solid #3498db; padding-bottom: 10px;">
                        Invoice for Order {order_id}
                    </h2>
                    
                    <p>Dear {customer_name},</p>
                    
                    <p>Thank you for your business! Please find attached your invoice for order {order_id}.</p>
                    
                    <div style="background-color: #f8f9fa; padding: 20px; border-radius: 8px; margin: 20px 0; border-left: 4px solid #3498db;">
                        <h3 style="margin-top: 0; color: #2c3e50;">Order Summary:</h3>
                        <p style="margin: 5px 0;"><strong>Order ID:</strong> {order_id}</p>
                        <p style="margin: 5px 0;"><strong>Total Amount:</strong> <span style="color: #27ae60; font-size: 1.2em;">${order_total:.2f}</span></p>
                    </div>
                    
                    <p style="background-color: #fff3cd; padding: 15px; border-radius: 5px; border-left: 4px solid #ffc107;">
                        <strong>Payment Terms:</strong> Please remit payment within 30 days of invoice date.
                    </p>
                    
                    <p>If you have any questions about this invoice, please don't hesitate to contact us.</p>
                    
                    <div style="margin-top: 30px; padding-top: 20px; border-top: 1px solid #eee;">
                        <p style="margin: 0;">Best regards,<br>
                        <strong>Your Company Name</strong><br>
                        <small style="color: #666;">Automated invoice delivery system</small></p>
                    </div>
                </div>
            </body>
            </html>
            """
            
            text_content = f"""
Invoice for Order {order_id}

Dear {customer_name},

Thank you for your business! Please find attached your invoice for order {order_id}.

Order Summary:
Order ID: {order_id}
Total Amount: ${order_total:.2f}

Payment Terms: Please remit payment within 30 days of invoice date.

If you have any questions about this invoice, please don't hesitate to contact us.

Best regards,
Your Company Name
Automated invoice delivery system
            """
            
            # Attach HTML and text parts
            html_part = MIMEText(html_content, 'html')
            text_part = MIMEText(text_content, 'plain')
            msg.attach(text_part)
            msg.attach(html_part)
            
            # Add PDF attachment
            pdf_attachment = MIMEApplication(pdf_content, _subtype='pdf')
            pdf_attachment.add_header('Content-Disposition', 'attachment', filename=f'invoice_{order_id}.pdf')
            msg.attach(pdf_attachment)
            
            # Send email via SMTP
            server = smtplib.SMTP(self.smtp_server, self.smtp_port)
            server.starttls()
            server.login(self.email_username, self.email_password)
            server.send_message(msg)
            server.quit()
            
            logging.info(f"Invoice email sent successfully to {to_email} for order {order_id}")
            return True
            
        except Exception as e:
            logging.error(f"Error sending invoice email: {str(e)}")
            return False
    
    def send_bulk_invoice_emails(self, orders_data: List[Dict]) -> Dict[str, int]:
        """Send bulk invoice emails using SMTP"""
        results = {"success": 0, "failed": 0, "errors": []}
        
        if not self.configured:
            results["errors"].append("Email service not configured - missing credentials")
            return results
        
        for order_data in orders_data:
            try:
                success = self.send_invoice_email(
                    order_data["email"],
                    order_data["order_id"], 
                    order_data["customer_name"],
                    order_data["pdf_content"],
                    order_data["total_amount"]
                )
                
                if success:
                    results["success"] += 1
                else:
                    results["failed"] += 1
                    results["errors"].append(f"Failed to send email for order {order_data['order_id']}")
                    
            except Exception as e:
                results["failed"] += 1
                results["errors"].append(f"Error processing order {order_data.get('order_id', 'unknown')}: {str(e)}")
        
        return results
    
    def test_connection(self) -> bool:
        """Test SMTP connection"""
        if not self.configured:
            return False
        
        try:
            server = smtplib.SMTP(self.smtp_server, self.smtp_port)
            server.starttls()
            server.login(self.email_username, self.email_password)
            server.quit()
            logging.info("SMTP connection test successful")
            return True
        except Exception as e:
            logging.error(f"SMTP connection test failed: {str(e)}")
            return False