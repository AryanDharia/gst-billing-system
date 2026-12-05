from app import db
from app.models.customer import Customer


def test_create_customer_success(client, app):
    """Test creating a customer."""
    res = client.post("/customers/create", data={
        "name": "Ajay Mehta",
        "phone": "9812345678",
        "email": "ajay@mehta.com",
        "state": "Gujarat",
        "gstin": "24ABCDE9876F1Z2",
        "billing_address": "Ahmedabad, Gujarat"
    }, follow_redirects=True)

    assert res.status_code == 200
    with app.app_context():
        c = Customer.query.filter_by(email="ajay@mehta.com").first()
        assert c is not None
        assert c.name == "Ajay Mehta"
        assert c.state == "Gujarat"
        assert c.gstin == "24ABCDE9876F1Z2"


def test_edit_customer(client, app, sample_customer):
    """Test updating customer information."""
    res = client.post(f"/customers/{sample_customer.id}/edit", data={
        "name": "Rahul S. Sharma",
        "phone": "9988776655",
        "email": "rahul.updated@example.com",
        "state": "Maharashtra",
        "gstin": "27ABCDE1234F1Z5",
        "billing_address": "Navi Mumbai, Maharashtra"
    }, follow_redirects=True)

    assert res.status_code == 200
    with app.app_context():
        updated = db.session.get(Customer, sample_customer.id)
        assert updated.name == "Rahul S. Sharma"
        assert updated.phone == "9988776655"
        assert updated.billing_address == "Navi Mumbai, Maharashtra"


def test_search_customer(client, app, sample_customer):
    """Test customer search by name."""
    res = client.get("/customers/?q=Rahul")
    assert res.status_code == 200
    assert b"Rahul Sharma" in res.data
