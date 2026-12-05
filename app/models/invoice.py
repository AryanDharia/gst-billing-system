from datetime import datetime, timezone
from decimal import Decimal
from app import db


def utc_now():
    return datetime.now(timezone.utc)


class Invoice(db.Model):
    """Invoice model representing finalized billing transaction."""
    __tablename__ = "invoices"

    id = db.Column(db.Integer, primary_key=True)
    business_id = db.Column(db.Integer, db.ForeignKey("businesses.id"), nullable=True)
    invoice_number = db.Column(db.String(50), unique=True, nullable=False, index=True)
    customer_id = db.Column(db.Integer, db.ForeignKey("customers.id"), nullable=True)
    invoice_date = db.Column(db.DateTime, default=utc_now, nullable=False)

    subtotal = db.Column(db.Numeric(12, 2), nullable=False, default=Decimal("0.00"))
    discount = db.Column(db.Numeric(12, 2), nullable=False, default=Decimal("0.00"))
    taxable_value = db.Column(db.Numeric(12, 2), nullable=False, default=Decimal("0.00"))
    cgst = db.Column(db.Numeric(12, 2), nullable=False, default=Decimal("0.00"))
    sgst = db.Column(db.Numeric(12, 2), nullable=False, default=Decimal("0.00"))
    igst = db.Column(db.Numeric(12, 2), nullable=False, default=Decimal("0.00"))
    cess = db.Column(db.Numeric(12, 2), nullable=False, default=Decimal("0.00"))
    grand_total = db.Column(db.Numeric(12, 2), nullable=False, default=Decimal("0.00"))

    payment_status = db.Column(db.String(20), nullable=False, default="PAID")
    payment_method = db.Column(db.String(20), nullable=False, default="CASH")
    notes = db.Column(db.Text, nullable=True)

    created_at = db.Column(db.DateTime, default=utc_now, nullable=False)
    updated_at = db.Column(db.DateTime, default=utc_now, onupdate=utc_now, nullable=False)

    # Relationships
    business = db.relationship("Business", back_populates="invoices")
    customer = db.relationship("Customer", back_populates="invoices")
    items = db.relationship("InvoiceItem", back_populates="invoice", cascade="all, delete-orphan", lazy=True)
