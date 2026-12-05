from decimal import Decimal
from app import db
from app.models.product import Product
from app.models.customer import Customer
from app.services.invoice_service import (
    InvoiceService,
    amount_to_words_inr,
    generate_qr_code_data_uri,
    compute_hsn_breakdown,
)
from app.services.pdf_service import generate_invoice_pdf


def test_amount_to_words_inr():
    assert amount_to_words_inr(0) == "Indian Rupees Zero Only"
    assert amount_to_words_inr(100) == "Indian Rupees One Hundred Only"
    assert amount_to_words_inr(15420) == "Indian Rupees Fifteen Thousand Four Hundred Twenty Only"
    assert "Fifty Paise" in amount_to_words_inr("15420.50")
    assert "One Crore" in amount_to_words_inr("12345678.00")


def test_generate_qr_code_data_uri():
    data_uri = generate_qr_code_data_uri("http://localhost:5000/invoices/1")
    assert data_uri.startswith("data:image/png;base64,")
    assert len(data_uri) > 100


def test_compute_hsn_breakdown_intrastate():
    items = [
        {"hsn_sac": "8471", "gst_rate": Decimal("18.00"), "taxable_value": Decimal("1000.00"), "tax_amount": Decimal("180.00")},
        {"hsn_sac": "8471", "gst_rate": Decimal("18.00"), "taxable_value": Decimal("500.00"), "tax_amount": Decimal("90.00")},
        {"hsn_sac": "8504", "gst_rate": Decimal("12.00"), "taxable_value": Decimal("200.00"), "tax_amount": Decimal("24.00")},
    ]
    breakdown, totals = compute_hsn_breakdown(items, is_interstate=False)
    assert len(breakdown) == 2
    assert totals["taxable_value"] == Decimal("1700.00")
    assert totals["cgst_amount"] == Decimal("147.00")
    assert totals["sgst_amount"] == Decimal("147.00")
    assert totals["total_tax_amount"] == Decimal("294.00")


def test_compute_hsn_breakdown_interstate():
    items = [
        {"hsn_sac": "8471", "gst_rate": Decimal("18.00"), "taxable_value": Decimal("1000.00"), "tax_amount": Decimal("180.00")},
    ]
    breakdown, totals = compute_hsn_breakdown(items, is_interstate=True)
    assert len(breakdown) == 1
    assert totals["igst_amount"] == Decimal("180.00")
    assert totals["cgst_amount"] == Decimal("0.00")


def test_invoice_web_template_render(client, app, sample_product, sample_customer):
    # Add to cart
    client.post("/cart/add", data={"pid": str(sample_product.id), "qty": "3"})

    # Save customer & proceed to bill
    res = client.post("/save_customer", data={
        "name": sample_customer.name,
        "phone": sample_customer.phone,
        "email": sample_customer.email,
        "state": sample_customer.state,
        "billing_address": "123 Commercial Hub, Mumbai",
    }, follow_redirects=True)
    assert res.status_code == 200

    html = res.data.decode("utf-8")
    assert "TAX INVOICE" in html
    assert "ORIGINAL FOR RECIPIENT" in html
    assert "Transport Details:" in html
    assert "Verify Bill Online:" in html
    assert "Authorized Signatory" in html
    assert "Amount Chargeable (in words):" in html
    assert "HSN/SAC" in html
    assert "Amount Payable:" in html
    assert "data:image/png;base64," in html

    # Confirm invoice
    confirm_res = client.post("/confirm_invoice", follow_redirects=True)
    assert confirm_res.status_code == 200
    confirm_html = confirm_res.data.decode("utf-8")
    assert "Transport Details:" in confirm_html
    assert "Verify Bill Online:" in confirm_html


def test_invoice_pdf_generation(app, sample_product, sample_customer):
    with app.app_context():
        p = db.session.get(Product, sample_product.id)
        c = db.session.get(Customer, sample_customer.id)
        inv = InvoiceService.create_invoice(
            customer_data={"id": c.id, "name": c.name, "state": c.state},
            cart_dict={str(p.id): {"qty": 2}},
            seller_state="Maharashtra"
        )

        seller = {
            "name": "Test Company",
            "gstin": "27TEST1234F1Z1",
            "state": "Maharashtra",
            "address": "Test Address",
            "phone": "9999999999",
            "email": "test@test.com"
        }
        pdf_stream = generate_invoice_pdf(inv, seller, verify_url="http://test.com/invoices/1")
        pdf_bytes = pdf_stream.getvalue()
        assert len(pdf_bytes) > 1000
        assert pdf_bytes.startswith(b"%PDF")
