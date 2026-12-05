from datetime import datetime, timezone
from app import db


def utc_now():
    return datetime.now(timezone.utc)


class Customer(db.Model):
    """Customer model for billing and tax calculations."""
    __tablename__ = "customers"

    id = db.Column(db.Integer, primary_key=True)
    business_id = db.Column(db.Integer, db.ForeignKey("businesses.id"), nullable=True)
    name = db.Column(db.String(200), nullable=False)
    phone = db.Column(db.String(50), nullable=True)
    email = db.Column(db.String(120), nullable=True)
    gstin = db.Column(db.String(20), nullable=True)
    billing_address = db.Column(db.Text, nullable=True)
    shipping_address = db.Column(db.Text, nullable=True)
    state = db.Column(db.String(100), nullable=False)

    created_at = db.Column(db.DateTime, default=utc_now, nullable=False)
    updated_at = db.Column(db.DateTime, default=utc_now, onupdate=utc_now, nullable=False)

    # Relationships
    business = db.relationship("Business", back_populates="customers")
    invoices = db.relationship("Invoice", back_populates="customer", lazy=True)

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "phone": self.phone,
            "email": self.email,
            "gstin": self.gstin,
            "billing_address": self.billing_address,
            "shipping_address": self.shipping_address,
            "state": self.state,
        }
