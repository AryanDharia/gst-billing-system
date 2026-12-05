from decimal import Decimal
import pytest
from app import db
from app.models.invoice import Invoice
from app.models.product import Product
from app.services.invoice_service import InvoiceService, generate_next_invoice_number


def test_invoice_number_uniqueness_and_sequence(app):
    """Test invoice numbering generates sequential, unique invoice numbers."""
    with app.app_context():
        num1 = generate_next_invoice_number(2026)
        assert num1 == "INV-2026-00001"

        # Create dummy invoice with this number
        inv1 = Invoice(
            invoice_number=num1,
            subtotal=Decimal("100.00"),
            taxable_value=Decimal("100.00"),
            grand_total=Decimal("118.00")
        )
        db.session.add(inv1)
        db.session.commit()

        num2 = generate_next_invoice_number(2026)
        assert num2 == "INV-2026-00002"
        assert num1 != num2


def test_invoice_creation_and_stock_deduction(app, sample_product):
    """Test creating an invoice records invoice items and updates inventory."""
    with app.app_context():
        # Ensure fresh instance in current session
        p = db.session.get(Product, sample_product.id)
        initial_stock = p.stock_quantity

        customer_data = {
            "name": "Sunil Verma",
            "phone": "9998887776",
            "email": "sunil@example.com",
            "state": "Maharashtra",
            "gstin": "27AABCS1429B1ZB"
        }
        cart = {
            str(p.id): {"qty": 2}
        }

        invoice = InvoiceService.create_invoice(
            customer_data=customer_data,
            cart_dict=cart,
            seller_state="Maharashtra",
            discount_type="none",
            discount_value=Decimal("0.00")
        )

        assert invoice.id is not None
        assert invoice.invoice_number.startswith("INV-")
        assert len(invoice.items) == 1
        item = invoice.items[0]
        assert item.product_name_snapshot == "Industrial Valve"
        assert item.quantity == 2
        assert item.unit_price == Decimal("1000.00")
        assert item.taxable_value == Decimal("2000.00")
        assert item.tax_amount == Decimal("360.00")
        assert item.total == Decimal("2360.00")

        # Check invoice totals
        assert invoice.taxable_value == Decimal("2000.00")
        assert invoice.cgst == Decimal("180.00")
        assert invoice.sgst == Decimal("180.00")
        assert invoice.igst == Decimal("0.00")
        assert invoice.grand_total == Decimal("2360.00")

        # Verify stock was deducted
        db.session.refresh(p)
        assert p.stock_quantity == initial_stock - 2


def test_interstate_invoice_creation(app, sample_product):
    """Test creating an interstate invoice populates IGST correctly."""
    with app.app_context():
        p = db.session.get(Product, sample_product.id)
        customer_data = {
            "name": "Bangalore Tech Corp",
            "state": "Karnataka",
        }
        cart = {
            str(p.id): {"qty": 1}
        }

        invoice = InvoiceService.create_invoice(
            customer_data=customer_data,
            cart_dict=cart,
            seller_state="Maharashtra",
            discount_type="none",
            discount_value=Decimal("0.00")
        )

        assert invoice.cgst == Decimal("0.00")
        assert invoice.sgst == Decimal("0.00")
        assert invoice.igst == Decimal("180.00")
        assert invoice.grand_total == Decimal("1180.00")


def test_empty_cart_raises_error(app):
    """Test that creating an invoice with empty cart raises ValueError."""
    with app.app_context():
        customer_data = {"name": "Test", "state": "Maharashtra"}
        with pytest.raises(ValueError, match="Cannot generate invoice for an empty cart"):
            InvoiceService.create_invoice(
                customer_data=customer_data,
                cart_dict={},
                seller_state="Maharashtra"
            )


def test_missing_customer_state_raises_error(app, sample_product):
    """Test that missing customer state raises ValueError for GST calculation."""
    with app.app_context():
        customer_data = {"name": "Test", "state": ""}
        cart = {str(sample_product.id): {"qty": 1}}
        with pytest.raises(ValueError, match="Customer state is required"):
            InvoiceService.create_invoice(
                customer_data=customer_data,
                cart_dict=cart,
                seller_state="Maharashtra"
            )
