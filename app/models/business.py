from datetime import datetime, timezone
from app import db


def utc_now():
    return datetime.now(timezone.utc)


class Business(db.Model):
    """Business model representing seller / enterprise details."""
    __tablename__ = "businesses"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    gstin = db.Column(db.String(20), nullable=False)
    state = db.Column(db.String(100), nullable=False)
    address = db.Column(db.Text, nullable=True)
    phone = db.Column(db.String(50), nullable=True)
    email = db.Column(db.String(120), nullable=True)

    created_at = db.Column(db.DateTime, default=utc_now, nullable=False)
    updated_at = db.Column(db.DateTime, default=utc_now, onupdate=utc_now, nullable=False)

    # Relationships
    products = db.relationship("Product", back_populates="business", lazy=True)
    customers = db.relationship("Customer", back_populates="business", lazy=True)
    invoices = db.relationship("Invoice", back_populates="business", lazy=True)

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "gstin": self.gstin,
            "state": self.state,
            "address": self.address,
            "phone": self.phone,
            "email": self.email,
        }
