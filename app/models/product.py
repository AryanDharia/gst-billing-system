from datetime import datetime, timezone
from decimal import Decimal
from app import db


def utc_now():
    return datetime.now(timezone.utc)


class Product(db.Model):
    """Product model for inventory and billing items."""
    __tablename__ = "products"

    id = db.Column(db.Integer, primary_key=True)
    business_id = db.Column(db.Integer, db.ForeignKey("businesses.id"), nullable=True)
    sku = db.Column(db.String(50), unique=True, nullable=False, index=True)
    name = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=True)
    hsn_sac = db.Column(db.String(20), nullable=True)
    price = db.Column(db.Numeric(12, 2), nullable=False)
    gst_rate = db.Column(db.Numeric(5, 2), nullable=False, default=Decimal("18.00"))
    stock_quantity = db.Column(db.Integer, nullable=False, default=0)
    unit = db.Column(db.String(20), nullable=False, default="pcs")
    active = db.Column(db.Boolean, nullable=False, default=True)

    created_at = db.Column(db.DateTime, default=utc_now, nullable=False)
    updated_at = db.Column(db.DateTime, default=utc_now, onupdate=utc_now, nullable=False)

    # Relationships
    business = db.relationship("Business", back_populates="products")
    invoice_items = db.relationship("InvoiceItem", back_populates="product", lazy=True)

    def to_dict(self):
        return {
            "id": self.id,
            "sku": self.sku,
            "name": self.name,
            "description": self.description,
            "hsn_sac": self.hsn_sac,
            "price": float(self.price) if self.price is not None else 0.0,
            "gst_rate": float(self.gst_rate) if self.gst_rate is not None else 0.0,
            "stock_quantity": self.stock_quantity,
            "unit": self.unit,
            "active": self.active,
        }
