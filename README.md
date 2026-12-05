# GST Billing System

A Flask-based GST billing and invoicing web application with SQLite/SQLAlchemy persistence, Decimal-precision tax calculations (CGST/SGST and IGST), and ReportLab PDF generation.

## Features

- **GST Tax Engine**: Automatically applies Intrastate (CGST + SGST) or Interstate (IGST) based on seller and customer states using Python `Decimal`.
- **Product & Customer Management**: Full CRUD for products (SKU, HSN/SAC, price, GST rate, stock) and customers (GSTIN, state, billing/shipping addresses).
- **Billing & Cart**: Session-based cart with server-side price validation, discount support (% or flat), and sequential invoice numbering (`INV-YYYY-XXXXX`).
- **Tax Invoice & PDF**: Printable A4 tax invoice view with HSN breakdown, amount in words, transport details, online verification QR code, and ReportLab PDF export.
- **Seller Settings**: Configurable business name, GSTIN, state, and contact details.

## Project Structure

```text
gst-billing-system/
├── backend/
│   ├── app/
│   │   ├── models/          # SQLAlchemy models (Business, Product, Customer, Invoice, InvoiceItem)
│   │   ├── routes/          # Flask blueprints (main, products, customers, invoices)
│   │   └── services/        # Tax engine, invoice logic, PDF generator
│   └── config.py            # App configuration profiles
├── frontend/
│   └── templates/           # Jinja2 HTML templates (Tailwind CSS)
├── tests/                   # Automated pytest suite
├── .env.example             # Environment variable template
├── .gitignore
├── requirements.txt
├── run.py                   # Application entry point
└── start_app.bat            # Windows one-click launcher
```

## Setup & Installation

1. **Clone the repository**
   ```bash
   git clone https://github.com/AryanDharia/gst-billing-system.git
   cd gst-billing-system
   ```

2. **Create and activate a virtual environment**
   ```bash
   python -m venv .venv
   # Windows:
   .venv\Scripts\activate
   # Linux/macOS:
   source .venv/bin/activate
   ```

3. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

4. **Configure environment (optional)**
   ```bash
   cp .env.example .env
   ```

## Running the Application

- **Windows (one-click)**: Double-click `start_app.bat` to start the server and open `http://127.0.0.1:5000` in your default browser.
- **Command line**:
  ```bash
  python run.py
  ```
  Then open `http://127.0.0.1:5000`.

## Running Tests

```bash
python -m pytest
```
