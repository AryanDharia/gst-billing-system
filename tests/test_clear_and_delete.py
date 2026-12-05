from decimal import Decimal
from app import db
from app.models.product import Product
from app.models.customer import Customer
from app.models.invoice import Invoice
from app.services.invoice_service import InvoiceService


def test_delete_individual_product(client, app, sample_product):
    """Test deleting an individual product."""
    res = client.post(f"/products/{sample_product.id}/delete", follow_redirects=True)
    assert res.status_code == 200
    with app.app_context():
        assert db.session.get(Product, sample_product.id) is None


def test_clear_all_inventory(client, app, sample_product):
    """Test clearing all inventory items."""
    res = client.post("/products/clear-all", follow_redirects=True)
    assert res.status_code == 200
    with app.app_context():
        assert Product.query.count() == 0


def test_delete_individual_customer(client, app, sample_customer):
    """Test deleting an individual customer."""
    res = client.post(f"/customers/{sample_customer.id}/delete", follow_redirects=True)
    assert res.status_code == 200
    with app.app_context():
        assert db.session.get(Customer, sample_customer.id) is None


def test_clear_all_customers(client, app, sample_customer):
    """Test clearing all customer directory entries."""
    res = client.post("/customers/clear-all", follow_redirects=True)
    assert res.status_code == 200
    with app.app_context():
        assert Customer.query.count() == 0


def test_delete_individual_invoice(client, app, sample_product, sample_customer):
    """Test deleting a single invoice and cascading its items."""
    with app.app_context():
        p = db.session.get(Product, sample_product.id)
        c = db.session.get(Customer, sample_customer.id)
        invoice = InvoiceService.create_invoice(
            customer_data={"id": c.id, "name": c.name, "state": c.state},
            cart_dict={str(p.id): {"qty": 1}},
            seller_state="Maharashtra"
        )
        inv_id = invoice.id

    res = client.post(f"/invoices/{inv_id}/delete", follow_redirects=True)
    assert res.status_code == 200
    with app.app_context():
        assert db.session.get(Invoice, inv_id) is None


def test_clear_all_invoices(client, app, sample_product, sample_customer):
    """Test clearing all invoice history."""
    with app.app_context():
        p = db.session.get(Product, sample_product.id)
        c = db.session.get(Customer, sample_customer.id)
        InvoiceService.create_invoice(
            customer_data={"id": c.id, "name": c.name, "state": c.state},
            cart_dict={str(p.id): {"qty": 1}},
            seller_state="Maharashtra"
        )
        assert Invoice.query.count() >= 1

    res = client.post("/invoices/clear-all", follow_redirects=True)
    assert res.status_code == 200
    with app.app_context():
        assert Invoice.query.count() == 0


def test_reset_all_data(client, app, sample_product, sample_customer):
    """Test wiping all products, customers, and invoices in one step."""
    with app.app_context():
        p = db.session.get(Product, sample_product.id)
        c = db.session.get(Customer, sample_customer.id)
        InvoiceService.create_invoice(
            customer_data={"id": c.id, "name": c.name, "state": c.state},
            cart_dict={str(p.id): {"qty": 1}},
            seller_state="Maharashtra"
        )

    res = client.post("/reset-all-data", follow_redirects=True)
    assert res.status_code == 200
    with app.app_context():
        assert Product.query.count() == 0
        assert Customer.query.count() == 0
        assert Invoice.query.count() == 0
