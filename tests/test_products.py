from decimal import Decimal
from app import db
from app.models.product import Product


def test_create_product_success(client, app):
    """Test creating a new product persists in database."""
    res = client.post("/products/create", data={
        "sku": "PRD-202",
        "name": "Steel Flange",
        "price": "2500.00",
        "gst_rate": "18.00",
        "hsn_sac": "7307",
        "stock_quantity": "25",
        "unit": "pcs"
    }, follow_redirects=True)

    assert res.status_code == 200
    with app.app_context():
        p = Product.query.filter_by(sku="PRD-202").first()
        assert p is not None
        assert p.name == "Steel Flange"
        assert p.price == Decimal("2500.00")
        assert p.gst_rate == Decimal("18.00")
        assert p.stock_quantity == 25
        assert p.active is True


def test_create_product_negative_price_fails(client, app):
    """Test that creating a product with negative price fails."""
    res = client.post("/products/create", data={
        "sku": "BAD-001",
        "name": "Invalid Item",
        "price": "-50.00",
        "gst_rate": "18.00"
    }, follow_redirects=True)

    assert res.status_code == 200
    with app.app_context():
        assert Product.query.filter_by(sku="BAD-001").first() is None


def test_edit_product(client, app, sample_product):
    """Test modifying product fields."""
    res = client.post(f"/products/{sample_product.id}/edit", data={
        "name": "Updated Valve Name",
        "price": "1250.00",
        "gst_rate": "12.00",
        "stock_quantity": "80",
        "active": "1"
    }, follow_redirects=True)

    assert res.status_code == 200
    with app.app_context():
        updated = db.session.get(Product, sample_product.id)
        assert updated.name == "Updated Valve Name"
        assert updated.price == Decimal("1250.00")
        assert updated.gst_rate == Decimal("12.00")
        assert updated.stock_quantity == 80


def test_delete_product(client, app, sample_product):
    """Test product deletion."""
    res = client.post(f"/products/{sample_product.id}/delete", follow_redirects=True)
    assert res.status_code == 200

    with app.app_context():
        p = db.session.get(Product, sample_product.id)
        assert p is None


def test_search_products(client, app, sample_product):
    """Test searching products by query term."""
    res = client.get("/products/?q=Valve")
    assert res.status_code == 200
    assert b"Industrial Valve" in res.data

    res_empty = client.get("/products/?q=NonExistentKeywordXYZ")
    assert res_empty.status_code == 200
    assert b"No products found" in res_empty.data
