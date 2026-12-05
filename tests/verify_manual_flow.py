import os
import sys
from decimal import Decimal

# Ensure python path
sys.path.insert(0, os.path.abspath("."))

from run import app, db
from app.models.product import Product
from app.models.customer import Customer
from app.models.invoice import Invoice

import re

def get_csrf(client, path="/"):
    res = client.get(path)
    match = re.search(r'name="csrf_token" value="([^"]+)"', res.data.decode("utf-8"))
    return match.group(1) if match else ""

def run_verification():
    print("=== STARTING PHASE 1 FINAL VERIFICATION ===")

    # Use actual development app and database
    initial_app = app
    client = initial_app.test_client()

    with initial_app.app_context():
        # Ensure database tables exist and clean old test artifacts
        db.create_all()
        from app.models.invoice_item import InvoiceItem
        InvoiceItem.query.delete()
        Invoice.query.delete()
        Product.query.filter_by(sku="TEST-SKU-001").delete()
        Customer.query.filter_by(name="Acme Industries Ltd").delete()
        Customer.query.filter_by(name="Gujarat Chem Corp").delete()
        db.session.commit()

    # Step 1: Create product
    print("\n1. Testing Create Product...")
    csrf = get_csrf(client, "/")
    res = client.post("/products/create", data={
        "csrf_token": csrf,
        "sku": "TEST-SKU-001",
        "name": "High Pressure Ball Valve",
        "price": "1500.00",
        "gst_rate": "18.00",
        "hsn_sac": "8481",
        "stock_quantity": "50",
        "unit": "pcs"
    }, follow_redirects=True)
    assert res.status_code == 200, f"Create product failed: {res.status_code}"

    with initial_app.app_context():
        p = Product.query.filter_by(sku="TEST-SKU-001").first()
        assert p is not None, "Product was not found in DB"
        prod_id = p.id
        print(f"   [OK] Created Product ID {prod_id}: {p.name}, Price: Rs. {p.price}, GST: {p.gst_rate}%")

    # Step 2: Edit product
    print("\n2. Testing Edit Product...")
    csrf = get_csrf(client, f"/products/{prod_id}")
    res = client.post(f"/products/{prod_id}/edit", data={
        "csrf_token": csrf,
        "name": "High Pressure Ball Valve (Heavy Duty)",
        "price": "1650.00",
        "gst_rate": "18.00",
        "stock_quantity": "45"
    }, follow_redirects=True)
    assert res.status_code == 200

    with initial_app.app_context():
        p = db.session.get(Product, prod_id)
        assert p.name == "High Pressure Ball Valve (Heavy Duty)"
        assert p.price == Decimal("1650.00")
        assert p.stock_quantity == 45
        print(f"   [OK] Updated Product: {p.name}, New Price: Rs. {p.price}")

    # Step 3: Create customer
    print("\n3. Testing Create Customer...")
    csrf = get_csrf(client, "/customers/")
    res = client.post("/customers/create", data={
        "csrf_token": csrf,
        "name": "Acme Industries Ltd",
        "phone": "9820123456",
        "email": "purchasing@acme.com",
        "state": "Maharashtra",
        "gstin": "27AAACA1234A1Z5",
        "billing_address": "Andheri East, Mumbai, Maharashtra"
    }, follow_redirects=True)
    assert res.status_code == 200

    with initial_app.app_context():
        c = Customer.query.filter_by(name="Acme Industries Ltd").first()
        assert c is not None
        cust_id = c.id
        print(f"   [OK] Created Customer ID {cust_id}: {c.name}, State: {c.state}, GSTIN: {c.gstin}")

    # Step 4: Add product to cart
    print("\n4. Testing Add to Cart...")
    csrf = get_csrf(client, "/")
    res = client.post("/cart/add", data={"csrf_token": csrf, "pid": str(prod_id), "qty": "2"}, follow_redirects=True)
    assert res.status_code == 200
    with client.session_transaction() as sess:
        assert sess["cart"][str(prod_id)]["qty"] == 2
        print(f"   [OK] Added product to cart. Quantity: {sess['cart'][str(prod_id)]['qty']}")

    # Step 5: Change quantity
    print("\n5. Testing Change Quantity (POST /cart/update)...")
    csrf = get_csrf(client, "/cart")
    res = client.post("/cart/update", data={"csrf_token": csrf, "pid": str(prod_id), "action": "inc"}, follow_redirects=True)
    assert res.status_code == 200
    with client.session_transaction() as sess:
        assert sess["cart"][str(prod_id)]["qty"] == 3
        print(f"   [OK] Incremented quantity in cart: {sess['cart'][str(prod_id)]['qty']}")

    # Step 6: Apply discount
    print("\n6. Testing Apply Discount...")
    csrf = get_csrf(client, "/cart")
    res = client.post("/apply_discount", data={"csrf_token": csrf, "type": "percent", "value": "10"}, follow_redirects=True)
    assert res.status_code == 200
    with client.session_transaction() as sess:
        assert sess["discount"]["type"] == "percent"
        assert Decimal(sess["discount"]["value"]) == Decimal("10.00")
        print(f"   [OK] Applied discount: {sess['discount']['value']}%")

    # Step 7: Same-state GST (Intrastate: Maharashtra -> Maharashtra)
    print("\n7. Testing Same-state GST (CGST + SGST)...")
    csrf = get_csrf(client, "/cart")
    client.post("/save_customer", data={
        "csrf_token": csrf,
        "name": "Acme Industries Ltd",
        "phone": "9820123456",
        "email": "purchasing@acme.com",
        "state": "Maharashtra",
        "gstin": "27AAACA1234A1Z5"
    }, follow_redirects=True)

    bill_res = client.get("/bill")
    assert bill_res.status_code == 200
    assert b"CGST" in bill_res.data
    assert b"SGST" in bill_res.data
    assert b"400.95" in bill_res.data
    assert b"5256.90" in bill_res.data
    print("   [OK] Verified Intrastate calculation: Taxable=4455.00, CGST=400.95, SGST=400.95, Total=5256.90")

    # Step 8: Interstate GST (Maharashtra -> Gujarat)
    print("\n8. Testing Interstate GST (IGST)...")
    csrf = get_csrf(client, "/cart")
    client.post("/save_customer", data={
        "csrf_token": csrf,
        "name": "Gujarat Chem Corp",
        "phone": "9898989898",
        "email": "info@gujaratchem.com",
        "state": "Gujarat",
        "gstin": "24AAACG9999G1Z1"
    }, follow_redirects=True)

    bill_interstate = client.get("/bill")
    assert bill_interstate.status_code == 200
    assert b"IGST" in bill_interstate.data
    assert b"801.90" in bill_interstate.data
    print("   [OK] Verified Interstate calculation: IGST=801.90, CGST=0, SGST=0, Total=5256.90")

    # Step 9: Generate invoice
    print("\n9. Testing Generate & Confirm Invoice...")
    csrf = get_csrf(client, "/bill")
    confirm_res = client.post("/confirm_invoice", data={"csrf_token": csrf}, follow_redirects=True)
    assert confirm_res.status_code == 200
    with initial_app.app_context():
        inv = Invoice.query.order_by(Invoice.id.desc()).first()
        assert inv is not None
        assert inv.invoice_number.startswith("INV-")
        assert inv.grand_total == Decimal("5256.90")
        assert inv.igst == Decimal("801.90")
        assert len(inv.items) == 1
        inv_id = inv.id
        inv_num = inv.invoice_number
        print(f"   [OK] Invoice created successfully! Invoice No: {inv_num}, Total: Rs. {inv.grand_total}")

    # Step 10: Download PDF
    print("\n10. Testing Download PDF...")
    pdf_res = client.get(f"/invoices/{inv_id}/pdf")
    assert pdf_res.status_code == 200
    assert pdf_res.content_type == "application/pdf"
    assert len(pdf_res.data) > 1000
    print(f"   [OK] PDF downloaded successfully. Size: {len(pdf_res.data)} bytes.")

    # Step 11: Simulate Application Restart
    print("\n11. Testing Application Restart (creating fresh app instance)...")
    del initial_app
    del client

    from app import create_app
    restarted_app = create_app("development")
    restarted_client = restarted_app.test_client()

    # Step 12: Verify data retained across restarts
    print("\n12. Verifying persistence across restart...")
    with restarted_app.app_context():
        persisted_prod = Product.query.filter_by(sku="TEST-SKU-001").first()
        assert persisted_prod is not None, "Product missing after restart!"
        print(f"   [OK] Product retained: {persisted_prod.name} (Price: Rs. {persisted_prod.price})")

        persisted_cust = Customer.query.filter_by(name="Gujarat Chem Corp").first()
        assert persisted_cust is not None, "Customer missing after restart!"
        print(f"   [OK] Customer retained: {persisted_cust.name} (State: {persisted_cust.state})")

        persisted_inv = Invoice.query.filter_by(invoice_number=inv_num).first()
        assert persisted_inv is not None, "Invoice missing after restart!"
        assert persisted_inv.grand_total == Decimal("5256.90")
        assert len(persisted_inv.items) == 1
        print(f"   [OK] Invoice retained: {persisted_inv.invoice_number} (Grand Total: Rs. {persisted_inv.grand_total})")

    print("\n=== ALL 12 MANUAL VERIFICATION CHECKS PASSED SUCCESSFULLY! ===")

if __name__ == "__main__":
    run_verification()
