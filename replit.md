# Overview

This is a Flask-based ERP (Enterprise Resource Planning) system designed for order management and billing operations. The application provides a complete order lifecycle management system, allowing users to create customer orders, process them through various stages (Created → Processed → Shipped → Billed), and generate PDF invoices for completed orders.

The system features a dashboard with order statistics, order creation with customer information management, batch processing capabilities, and PDF invoice generation. It's built as an MVP with in-memory storage for rapid prototyping and demonstration purposes.

# User Preferences

Preferred communication style: Simple, everyday language.

# System Architecture

## Frontend Architecture
- **Template Engine**: Jinja2 templates with Bootstrap 5 dark theme for responsive UI
- **Styling**: Custom CSS with Bootstrap Icons for a modern, professional interface
- **JavaScript**: Client-side form validation and interactive elements for better user experience
- **Layout**: Base template with consistent navigation and responsive design patterns

## Backend Architecture
- **Framework**: Flask web framework with modular route organization
- **Application Structure**: Separated concerns with dedicated modules for routes, models, and PDF generation
- **Data Models**: Python classes for Customer, Order, and OrderItem entities with dictionary serialization
- **Session Management**: Flask sessions with configurable secret key for security

## Data Storage
- **Storage Type**: In-memory dictionaries for MVP implementation (ORDERS, CUSTOMERS, MATERIALS)
- **Data Persistence**: No persistent storage - data resets on application restart
- **Material Catalog**: Pre-populated materials dictionary with pricing information
- **Order Counter**: Incremental order ID generation starting from 1000

## Authentication and Authorization
- **Security**: Basic session secret key configuration
- **Access Control**: No authentication system implemented - open access application
- **Session Management**: Flask's built-in session handling for user state

## Order Management Workflow
- **Order Lifecycle**: Four-stage process (CREATED → PROCESSED → SHIPPED → BILLED)
- **Batch Operations**: Multiple order processing and shipping capabilities
- **Customer Data**: Support for different billing addresses (Sold To, Ship To, Bill To)
- **Line Items**: Dynamic order items with material selection and quantity management

## PDF Generation
- **Library**: ReportLab for professional invoice PDF generation
- **Document Structure**: Structured invoice layout with company branding and itemized billing
- **File Handling**: In-memory PDF generation with direct download capability

# External Dependencies

## Python Packages
- **Flask**: Web framework for routing, templating, and request handling
- **ReportLab**: PDF generation library for creating professional invoices
- **Python Standard Library**: datetime, typing, logging, os, io modules

## Frontend Libraries
- **Bootstrap 5**: CSS framework with dark theme for responsive design
- **Bootstrap Icons**: Icon library for consistent UI elements
- **Replit Bootstrap Theme**: Custom dark theme optimized for the development environment

## Development Tools
- **Logging**: Python's built-in logging for debug information
- **Environment Variables**: OS environment variable support for configuration
- **Development Server**: Flask's built-in development server with debug mode

## Future Integration Points
The architecture is designed to easily accommodate:
- **Database Integration**: Ready to replace in-memory storage with persistent database
- **Authentication Systems**: Structure supports adding user management and access control
- **External APIs**: Modular design allows integration with payment processors, shipping APIs, or inventory systems
- **File Storage**: PDF generation can be extended to cloud storage solutions