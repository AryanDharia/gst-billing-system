# GST Billing Application

A robust, production-ready GST Billing and Invoicing web application built with Flask, SQLAlchemy, Alembic, and ReportLab. It features dual GST tax treatment (Intrastate CGST + SGST vs. Interstate IGST), Decimal-precision monetary arithmetic, persistent invoice numbering and archiving, session-based cart management, customer directory, and automated PDF invoice generation.

---

## Features

- **Central Tax Engine**:
  - Automatically determines **Intrastate** (CGST + SGST split 50/50) vs. **Interstate** (100% IGST) based on seller and customer state.
  - Strict Python `Decimal` arithmetic preventing floating-point rounding errors.
  - Line-item and order-level discount support (Percentage or Flat ₹).
- **Persistent Database**:
  - Full relational persistence using SQLAlchemy 2.x and SQLite (PostgreSQL compatible).
  - Version-controlled schema migrations with Alembic / Flask-Migrate.
  - Historical snapshots of products and rates inside invoice line items (`InvoiceItem`).
- **Product & Customer Management**:
  - Complete CRUD for inventory items (SKU, HSN/SAC code, price, GST rate, stock quantity).
  - Customer directory tracking billing address, state of supply, and GSTIN.
  - Direct customer invoice history and ledger view.
- **Cart & Billing Workflow**:
  - Session-based shopping cart with server-side price verification and quantity validation.
  - Safe POST mutation endpoints (`/cart/add`, `/cart/update`, `/cart/remove`, `/cart/clear`).
  - Invoice generation with guaranteed sequential, persistent invoice numbering (`INV-YYYY-XXXXX`).
  - Stock auto-deduction upon invoice finalization.
- **Production-Ready PDF Invoicing**:
  - Automated PDF tax invoice generation powered by ReportLab Platypus.
  - Multi-page safety, dynamic word wrapping for product descriptions, and clean GST tax breakdown tables.
- **Security & Integrity**:
  - CSRF protection across all forms (`Flask-WTF`).
  - Strict server-side price validation (client-submitted prices are ignored).
  - Environment-driven configuration via `python-dotenv`.

---

## Tech Stack

- **Backend Framework**: Flask 3.x
- **Database & ORM**: SQLite (development) / PostgreSQL (production), Flask-SQLAlchemy 3.x, SQLAlchemy 2.x
- **Database Migrations**: Alembic, Flask-Migrate
- **Forms & CSRF Security**: Flask-WTF, WTForms
- **PDF Generation Engine**: ReportLab 4.x
- **Configuration**: python-dotenv
- **Testing**: pytest

---

## Project Structure

```text
gst_billing_app/
│
├── app/
│   ├── __init__.py               # Application factory & extension setup
│   │
│   ├── models/                   # SQLAlchemy database models
│   │   ├── __init__.py
│   │   ├── business.py           # Seller / business entity
│   │   ├── product.py            # Product & inventory model
│   │   ├── customer.py           # Customer model
│   │   ├── invoice.py            # Invoice header & totals model
│   │   └── invoice_item.py       # Invoice line-item snapshot model
│   │
│   ├── routes/                   # Modular blueprint route handlers
│   │   ├── __init__.py
│   │   ├── main.py               # Billing workflow, cart, preview
│   │   ├── products.py           # Product catalog CRUD
│   │   ├── customers.py          # Customer directory & history
│   │   └── invoices.py           # Invoice archiving & PDF downloads
│   │
│   ├── services/                 # Business logic & services layer
│   │   ├── __init__.py
│   │   ├── tax_service.py        # Central decimal tax engine
│   │   ├── invoice_service.py    # Invoice calculation & persistence
│   │   └── pdf_service.py        # ReportLab PDF invoice generation
│   │
│   ├── templates/                # Jinja2 templates (Tailwind CSS)
│   │   ├── base.html             # Main layout & navigation
│   │   ├── index.html            # Quick billing & product catalog
│   │   ├── cart.html             # Cart & customer checkout
│   │   ├── confirm.html          # Invoice preview & save
│   │   ├── products/             # Product management views
│   │   ├── customers/            # Customer directory views
│   │   └── invoices/             # Invoice history views
│   │
│   └── static/                   # Static assets (CSS/JS/images)
│
├── migrations/                   # Alembic database migrations
├── tests/                        # Automated pytest suite
│   ├── conftest.py
│   ├── test_tax_service.py
│   ├── test_invoice_service.py
│   ├── test_products.py
│   ├── test_customers.py
│   └── test_cart.py
│
├── config.py                     # Configuration profiles
├── run.py                        # Application entry point & CLI commands
├── requirements.txt              # Production and testing dependencies
├── .env.example                  # Environment configuration template
├── .gitignore                    # Git exclusions
└── README.md                     # Documentation
```

---

## Local Setup Guide

### 1. Clone & Set Up Virtual Environment

```bash
# Clone the repository
git clone <repository-url>
cd gst_billing_app

# Create virtual environment
python -m venv .venv

# Activate virtual environment
# Windows (PowerShell):
.\.venv\Scripts\Activate.ps1
# Linux / macOS:
source .venv/bin/activate
```

### 2. Install Dependencies

```bash
pip install -r requirements.txt
```

### 3. Configure Environment Variables

Copy the `.env.example` file to `.env`:

```bash
cp .env.example .env
```

Edit `.env` to configure your business/seller settings:

```env
FLASK_ENV=development
SECRET_KEY=your-secure-random-secret-key
DATABASE_URL=sqlite:///gst_billing.db

SELLER_NAME="A K Dharia & Co."
SELLER_GSTIN="27AACPD1661L1ZU"
SELLER_STATE="Maharashtra"
SELLER_ADDRESS="Building No. 13/15 Darayasthan Street, Office - 15 1st Floor, Vadgadi Masjid Bunder, Mumbai - 400003, Maharashtra"
SELLER_PHONE="9869465462"
SELLER_EMAIL="contact@akdharia.com"
```

### 4. Initialize Database & Run Migrations

```bash
# Apply migrations to create database schema
flask --app run.py db upgrade

# Initialize default seller business records
flask --app run.py init-db
```

---

## Running the Application

### Option A: One-Click Launcher (Windows)
Double-click `start_app.bat` (or `run.bat`).
It will automatically launch the Flask development server and open `http://127.0.0.1:5000/` directly in your default web browser!

### Option B: Terminal / Command Prompt
```bash
python run.py
```

Or using the Flask CLI:

```bash
flask --app run.py run --debug
```

The application will be accessible at: `http://127.0.0.1:5000/`

---

## Running Automated Tests

Run the complete test suite with `pytest`:

```bash
pytest
```

To run with verbose output:

```bash
pytest -v
```

---

## Production Deployment Notes

To deploy to production with PostgreSQL:
1. Update `DATABASE_URL` in `.env` to:
   ```env
   DATABASE_URL=postgresql+psycopg2://user:password@localhost:5432/gst_billing
   ```
2. Set `FLASK_ENV=production`.
3. Set a strong `SECRET_KEY`.
4. Serve using a WSGI server such as Gunicorn:
   ```bash
   gunicorn -w 4 -b 0.0.0.0:8000 run:app
   ```
