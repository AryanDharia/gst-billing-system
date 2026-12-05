import os
import sys
import pytest
from decimal import Decimal

# Add backend/ to Python path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "backend")))

from app import create_app, db
from app.models.business import Business
from app.models.product import Product
from app.models.customer import Customer


@pytest.fixture
def app():
    """Create and configure a clean testing app instance."""
    app = create_app("testing")

    with app.app_context():
        db.create_all()

        # Seed test seller business
        biz = Business(
            name="A K Dharia & Co.",
            gstin="27AACPD1661L1ZU",
            state="Maharashtra",
            address="Mumbai, Maharashtra",
            phone="9869465462",
            email="contact@akdharia.com"
        )
        db.session.add(biz)
        db.session.commit()

        yield app

        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    """Test client for HTTP requests."""
    return app.test_client()


@pytest.fixture
def sample_product(app):
    """Sample product fixture in database."""
    with app.app_context():
        p = Product(
            sku="PRD-101",
            name="Industrial Valve",
            price=Decimal("1000.00"),
            gst_rate=Decimal("18.00"),
            stock_quantity=50,
            unit="pcs",
            active=True
        )
        db.session.add(p)
        db.session.commit()
        return db.session.get(Product, p.id)


@pytest.fixture
def sample_customer(app):
    """Sample customer fixture in database."""
    with app.app_context():
        c = Customer(
            name="Rahul Sharma",
            phone="9876543210",
            email="rahul@example.com",
            gstin="27ABCDE1234F1Z5",
            state="Maharashtra",
            billing_address="Pune, Maharashtra"
        )
        db.session.add(c)
        db.session.commit()
        return db.session.get(Customer, c.id)
