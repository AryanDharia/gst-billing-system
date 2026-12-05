from decimal import Decimal
from app import db
from app.models.invoice import Invoice
from app.models.product import Product


def test_add_to_cart_and_view(client, app, sample_product):
    """Test adding an item to the session cart."""
    res = client.post("/cart/add", data={
        "pid": str(sample_product.id),
        "qty": "2"
    }, follow_redirects=True)

    assert res.status_code == 200

    # View cart
    cart_res = client.get("/cart")
    assert cart_res.status_code == 200
    assert b"Industrial Valve" in cart_res.data
    # 2 * 1000 = 2000 subtotal
    assert b"2000.00" in cart_res.data


def test_client_cannot_tamper_with_price(client, app, sample_product):
    """Verify that cart calculates price strictly from database, ignoring any submitted price."""
    # Attempt to post a malicious price
    client.post("/cart/add", data={
        "pid": str(sample_product.id),
        "qty": "1",
        "price": "1.00"  # Hacker attempting to buy for 1 Rs
    }, follow_redirects=True)

    cart_res = client.get("/cart")
    assert cart_res.status_code == 200
    # Must use DB price 1000.00
    assert b"1000.00" in cart_res.data


def test_invalid_quantity_rejected(client, app, sample_product):
    """Test that zero or negative quantity is rejected."""
    res = client.post("/cart/add", data={
        "pid": str(sample_product.id),
        "qty": "-5"
    }, follow_redirects=True)

    assert res.status_code == 200
    assert b"Quantity must be at least 1" in res.data


def test_update_cart_post(client, app, sample_product):
    """Test incrementing and decrementing cart quantities."""
    client.post("/cart/add", data={"pid": str(sample_product.id), "qty": "1"})

    # Increment
    client.post("/cart/update", data={"pid": str(sample_product.id), "action": "inc"})
    with client.session_transaction() as sess:
        assert sess["cart"][str(sample_product.id)]["qty"] == 2

    # Decrement
    client.post("/cart/update", data={"pid": str(sample_product.id), "action": "dec"})
    with client.session_transaction() as sess:
        assert sess["cart"][str(sample_product.id)]["qty"] == 1


def test_remove_from_cart(client, app, sample_product):
    """Test removing an item from the cart."""
    client.post("/cart/add", data={"pid": str(sample_product.id), "qty": "1"})
    client.post("/cart/remove", data={"pid": str(sample_product.id)})

    with client.session_transaction() as sess:
        assert str(sample_product.id) not in sess["cart"]


def test_clear_cart(client, app, sample_product):
    """Test clearing all items in the cart."""
    client.post("/cart/add", data={"pid": str(sample_product.id), "qty": "3"})
    client.post("/cart/clear")

    with client.session_transaction() as sess:
        assert len(sess["cart"]) == 0


def test_apply_discount(client, app, sample_product):
    """Test applying percentage discount to cart."""
    client.post("/cart/add", data={"pid": str(sample_product.id), "qty": "1"})
    client.post("/apply_discount", data={"type": "percent", "value": "10"})

    cart_res = client.get("/cart")
    assert cart_res.status_code == 200
    # 10% discount on 1000 = 100.00
    assert b"100.00" in cart_res.data


def test_full_checkout_and_invoice_confirmation_flow(client, app, sample_product):
    """
    Test entire flow:
    Add to Cart -> Save Customer -> Bill Preview -> Confirm Invoice -> Download PDF
    """
    # 1. Add product to cart
    client.post("/cart/add", data={"pid": str(sample_product.id), "qty": "2"})

    # 2. Save customer
    save_res = client.post("/save_customer", data={
        "name": "Reliance Enterprises",
        "phone": "9820098200",
        "email": "procurement@reliance.com",
        "state": "Maharashtra",
        "gstin": "27AAACR1234F1Z8"
    }, follow_redirects=True)
    assert save_res.status_code == 200
    assert b"Invoice No:" in save_res.data

    # 3. Confirm & Save Invoice
    confirm_res = client.post("/confirm_invoice", follow_redirects=True)
    assert confirm_res.status_code == 200
    assert b"generated and saved successfully" in confirm_res.data

    with app.app_context():
        inv = Invoice.query.first()
        assert inv is not None
        assert inv.invoice_number.startswith("INV-")
        assert inv.grand_total == Decimal("2360.00")
        assert inv.cgst == Decimal("180.00")
        assert inv.sgst == Decimal("180.00")

        # 4. Download PDF
        pdf_res = client.get(f"/invoices/{inv.id}/pdf")
        assert pdf_res.status_code == 200
        assert pdf_res.content_type == "application/pdf"
        assert len(pdf_res.data) > 1000
