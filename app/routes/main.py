import datetime
from decimal import Decimal
from flask import (
    Blueprint,
    render_template,
    request,
    redirect,
    url_for,
    session,
    send_file,
    flash,
    current_app,
)
from app import db
from app.models.business import Business
from app.models.product import Product
from app.models.invoice import Invoice
from app.services.invoice_service import (
    InvoiceService,
    amount_to_words_inr,
    generate_qr_code_data_uri,
    compute_hsn_breakdown,
)
from app.services.pdf_service import generate_invoice_pdf
from app.services.tax_service import to_decimal, quantize_money

main_bp = Blueprint("main", __name__)


def get_current_business():
    """Retrieve primary seller business entity from DB or create from config defaults."""
    biz = Business.query.first()
    if not biz:
        biz = Business(
            name=current_app.config.get("SELLER_NAME", "A K Dharia & Co."),
            gstin=current_app.config.get("SELLER_GSTIN", "27AACPD1661L1ZU"),
            state=current_app.config.get("SELLER_STATE", "Maharashtra"),
            address=current_app.config.get("SELLER_ADDRESS", ""),
            phone=current_app.config.get("SELLER_PHONE", ""),
            email=current_app.config.get("SELLER_EMAIL", ""),
        )
        db.session.add(biz)
        db.session.commit()
    return biz


def get_cart_session():
    """Retrieve or initialize session cart dictionary."""
    if "cart" not in session or not isinstance(session["cart"], dict):
        session["cart"] = {}
    return session["cart"]


def get_customer_session():
    """Retrieve or initialize customer dictionary in session."""
    if "customer" not in session or not isinstance(session["customer"], dict):
        session["customer"] = {
            "name": "",
            "phone": "",
            "email": "",
            "gstin": "",
            "state": "",
            "billing_address": ""
        }
    return session["customer"]


def get_discount_session():
    """Retrieve or initialize discount dictionary in session."""
    if "discount" not in session or not isinstance(session["discount"], dict):
        session["discount"] = {"type": "none", "value": "0.00"}
    return session["discount"]


@main_bp.route("/")
def home():
    """Home view: lists products with fast add-to-cart."""
    db_products = Product.query.filter_by(active=True).order_by(Product.id.asc()).all()
    # Provide dictionary format compatible with existing index.html: {sku: {name, price, gst}}
    products_dict = {
        p.sku: {
            "id": p.id,
            "sku": p.sku,
            "name": p.name,
            "price": p.price,
            "gst": p.gst_rate,
            "stock_quantity": p.stock_quantity,
            "unit": p.unit
        }
        for p in db_products
    }
    return render_template("index.html", products=products_dict, db_products=db_products)


@main_bp.route("/add_product", methods=["POST"])
def add_product():
    """Preserves legacy form endpoint for adding product."""
    pid = request.form.get("pid", "").strip()
    name = request.form.get("name", "").strip()
    price = request.form.get("price", "").strip()
    gst = request.form.get("gst", "18.00").strip()

    if not pid or not name or not price:
        flash("Product ID, name, and price are required.", "error")
        return redirect(url_for("main.home"))

    if Product.query.filter_by(sku=pid).first():
        flash(f"Product '{pid}' already exists.", "error")
        return redirect(url_for("main.home"))

    try:
        product = Product(
            sku=pid,
            name=name,
            price=quantize_money(price),
            gst_rate=to_decimal(gst, default="18.00"),
            stock_quantity=100,
            active=True
        )
        db.session.add(product)
        db.session.commit()
        flash(f"Product '{name}' added successfully.", "success")
    except Exception as e:
        db.session.rollback()
        flash(f"Error adding product: {str(e)}", "error")

    return redirect(url_for("main.home"))


@main_bp.route("/add_to_cart", methods=["POST"])
@main_bp.route("/cart/add", methods=["POST"])
def add_to_cart():
    """Add product to session cart with server-side validation."""
    pid = request.form.get("pid", "").strip()
    try:
        qty = int(request.form.get("qty", 1))
        if qty <= 0:
            flash("Quantity must be at least 1.", "error")
            return redirect(request.referrer or url_for("main.home"))
    except ValueError:
        flash("Invalid quantity specified.", "error")
        return redirect(request.referrer or url_for("main.home"))

    # Look up product in database
    product = None
    if pid.isdigit():
        product = db.session.get(Product, int(pid))
    if not product:
        product = Product.query.filter_by(sku=pid).first()

    if not product or not product.active:
        flash("Selected product does not exist or is inactive.", "error")
        return redirect(request.referrer or url_for("main.home"))

    cart = get_cart_session()
    current_qty = cart.get(str(product.id), {}).get("qty", 0)
    cart[str(product.id)] = {"qty": current_qty + qty}
    session["cart"] = cart
    session.modified = True

    flash(f"Added {qty} × {product.name} to cart.", "success")
    return redirect(request.referrer or url_for("main.home"))


@main_bp.route("/cart")
def view_cart():
    """Displays cart contents and calculates tax totals."""
    cart = get_cart_session()
    customer = get_customer_session()
    discount = get_discount_session()
    biz = get_current_business()
    seller_state = biz.state
    buyer_state = customer.get("state", "").strip() or seller_state

    calc = InvoiceService.calculate_cart_summary(
        cart_dict=cart,
        seller_state=seller_state,
        buyer_state=buyer_state,
        discount_type=discount.get("type", "none"),
        discount_value=discount.get("value", 0)
    )

    items = calc["items"]
    # Provide backward-compatible item shapes: id, name, price, gst, qty, total
    formatted_items = [
        {
            "id": it["product_id"],
            "sku": it["sku"],
            "name": it["name"],
            "price": it["unit_price"],
            "gst": it["tax_amount"],
            "gst_rate": it["gst_rate"],
            "qty": it["quantity"],
            "total": it["total"]
        }
        for it in items
    ]

    return render_template(
        "cart.html",
        items=formatted_items,
        subtotal=calc["taxable_value"],
        raw_subtotal=calc["raw_subtotal"],
        gst=calc["total_tax"],
        cgst=calc["cgst"],
        sgst=calc["sgst"],
        igst=calc["igst"],
        discount=calc["discount_amount"],
        discount_type=discount.get("type", "none"),
        discount_value=discount.get("value", 0),
        total=calc["grand_total"],
        customer=customer
    )


@main_bp.route("/cart/update", methods=["POST"])
def update_cart_post():
    """Secure POST endpoint to increment, decrement, or remove an item in the cart."""
    pid = request.form.get("pid", "").strip()
    action = request.form.get("action", "")

    cart = get_cart_session()
    if pid in cart:
        if action == "inc":
            cart[pid]["qty"] += 1
        elif action == "dec":
            cart[pid]["qty"] -= 1
        elif action == "remove":
            cart.pop(pid, None)

        if pid in cart and cart[pid]["qty"] <= 0:
            cart.pop(pid, None)

        session["cart"] = cart
        session.modified = True

    return redirect(url_for("main.view_cart"))


@main_bp.route("/update_cart/<pid>/<action>", methods=["GET", "POST"])
def update_cart(pid, action):
    """Legacy endpoint supporting cart mutation redirects."""
    cart = get_cart_session()
    if pid in cart:
        if action == "inc":
            cart[pid]["qty"] += 1
        elif action == "dec":
            cart[pid]["qty"] -= 1
        elif action == "remove":
            cart.pop(pid, None)

        if pid in cart and cart[pid]["qty"] <= 0:
            cart.pop(pid, None)

        session["cart"] = cart
        session.modified = True

    return redirect(url_for("main.view_cart"))


@main_bp.route("/cart/remove", methods=["POST"])
def remove_from_cart():
    """POST endpoint to remove an item from the cart."""
    pid = request.form.get("pid", "").strip()
    cart = get_cart_session()
    if pid in cart:
        cart.pop(pid, None)
        session["cart"] = cart
        session.modified = True
    return redirect(url_for("main.view_cart"))


@main_bp.route("/cart/clear", methods=["POST"])
@main_bp.route("/clear_cart", methods=["GET", "POST"])
def clear_cart():
    """Clear all items in cart."""
    session["cart"] = {}
    session.modified = True
    flash("Cart cleared.", "info")
    return redirect(url_for("main.view_cart"))


@main_bp.route("/apply_discount", methods=["POST"])
def apply_discount():
    """Apply discount to cart with validation."""
    disc_type = request.form.get("type", "none").strip()
    raw_val = request.form.get("value", "0").strip()

    try:
        val = to_decimal(raw_val)
        if val < Decimal("0.00"):
            val = Decimal("0.00")
        if disc_type == "percent" and val > Decimal("100.00"):
            val = Decimal("100.00")
    except Exception:
        val = Decimal("0.00")

    session["discount"] = {"type": disc_type, "value": str(val)}
    session.modified = True
    return redirect(url_for("main.view_cart"))


@main_bp.route("/save_customer", methods=["POST"])
def save_customer():
    """Save customer details in session and navigate to bill preview."""
    customer = get_customer_session()
    for field in ["name", "phone", "email", "gstin", "state", "billing_address"]:
        customer[field] = request.form.get(field, "").strip()

    session["customer"] = customer
    session.modified = True

    if not customer["name"]:
        flash("Customer name is required.", "error")
        return redirect(url_for("main.view_cart"))
    if not customer["state"]:
        flash("Customer state is required for GST determination.", "error")
        return redirect(url_for("main.view_cart"))

    return redirect(url_for("main.bill"))


@main_bp.route("/bill")
def bill():
    """Render checkout bill confirmation page."""
    cart = get_cart_session()
    if not cart:
        flash("Cart is empty.", "warning")
        return redirect(url_for("main.home"))

    customer = get_customer_session()
    discount = get_discount_session()

    biz = get_current_business()
    seller_state = biz.state
    seller_name = biz.name
    seller_gstin = biz.gstin

    seller_details = {
        "name": biz.name,
        "gstin": biz.gstin,
        "state": biz.state,
        "address": biz.address or "",
        "phone": biz.phone or "",
        "email": biz.email or "",
    }

    calc = InvoiceService.calculate_cart_summary(
        cart_dict=cart,
        seller_state=seller_state,
        buyer_state=customer.get("state") or seller_state,
        discount_type=discount.get("type", "none"),
        discount_value=discount.get("value", 0)
    )

    formatted_items = [
        {
            "id": it["product_id"],
            "sku": it["sku"],
            "name": it["name"],
            "hsn_sac": it["hsn_sac"],
            "unit": it.get("unit") or "PCS",
            "price": it["unit_price"],
            "taxable_value": it["taxable_value"],
            "gst": it["tax_amount"],
            "gst_rate": it["gst_rate"],
            "qty": it["quantity"],
            "total": it["total"]
        }
        for it in calc["items"]
    ]

    now = datetime.datetime.now()
    invoice_no = f"INV-PREVIEW-{now:%Y%m%d%H%M}"
    date_str = now.strftime("%d %b %Y")
    due_date_str = (now + datetime.timedelta(days=30)).strftime("%d %b %Y")

    is_interstate = (calc["igst"] > 0)
    hsn_breakdown, hsn_totals = compute_hsn_breakdown(calc["items"], is_interstate=is_interstate)
    amount_in_words = amount_to_words_inr(calc["grand_total"])
    total_qty = sum((it["quantity"] for it in calc["items"]), 0)

    # Online verification QR (pointing to invoice list / verification)
    verify_url = request.host_url.rstrip("/") + url_for("invoices.index")
    qr_code_b64 = generate_qr_code_data_uri(verify_url)

    transport_details = {
        "transporter_name": "Standard Road Dispatch",
        "vehicle_no": "DL-01-AB-1024",
        "dispatch_date": date_str,
        "place_of_supply": customer.get("state") or seller_state,
    }

    return render_template(
        "confirm.html",
        items=formatted_items,
        subtotal=calc["raw_subtotal"],
        raw_subtotal=calc["raw_subtotal"],
        taxable_value=calc["taxable_value"],
        gst=calc["total_tax"],
        cgst=calc["cgst"],
        sgst=calc["sgst"],
        igst=calc["igst"],
        discount=calc["discount_amount"],
        round_off=Decimal("0.00"),
        total=calc["grand_total"],
        total_qty=total_qty,
        customer=customer,
        invoice_no=invoice_no,
        date=date_str,
        due_date=due_date_str,
        seller=seller_details,
        seller_name=seller_name,
        seller_gstin=seller_gstin,
        seller_state=seller_state,
        is_interstate=is_interstate,
        hsn_breakdown=hsn_breakdown,
        hsn_totals=hsn_totals,
        amount_in_words=amount_in_words,
        qr_code_b64=qr_code_b64,
        verify_url=verify_url,
        transport_details=transport_details,
    )


@main_bp.route("/confirm_invoice", methods=["POST"])
def confirm_invoice():
    """Persists invoice and items into database and cleans session cart."""
    cart = get_cart_session()
    if not cart:
        flash("Cart is empty.", "error")
        return redirect(url_for("main.home"))

    customer_data = get_customer_session()
    discount_data = get_discount_session()
    biz = get_current_business()
    seller_state = biz.state

    try:
        invoice = InvoiceService.create_invoice(
            customer_data=customer_data,
            cart_dict=cart,
            seller_state=seller_state,
            discount_type=discount_data.get("type", "none"),
            discount_value=discount_data.get("value", 0),
            business_id=biz.id
        )

        # Clear cart and discount from session
        session["cart"] = {}
        session["discount"] = {"type": "none", "value": "0.00"}
        session["last_invoice_id"] = invoice.id
        session.modified = True

        flash(f"Invoice {invoice.invoice_number} generated and saved successfully!", "success")
        return redirect(url_for("invoices.view", invoice_id=invoice.id))
    except Exception as e:
        flash(f"Failed to generate invoice: {str(e)}", "error")
        return redirect(url_for("main.bill"))


@main_bp.route("/download_pdf")
def download_pdf():
    """Download PDF for the current session bill or last generated invoice."""
    # Check if a recent invoice exists
    last_id = session.get("last_invoice_id")
    if last_id:
        invoice = db.session.get(Invoice, last_id)
        if invoice:
            return redirect(url_for("invoices.download_pdf", invoice_id=invoice.id))

    # Otherwise generate draft PDF from session cart
    cart = get_cart_session()
    if not cart:
        flash("Cart is empty.", "warning")
        return redirect(url_for("main.home"))

    customer = get_customer_session()
    discount = get_discount_session()
    biz = get_current_business()
    seller_details = {
        "name": biz.name,
        "gstin": biz.gstin,
        "state": biz.state,
        "address": biz.address or "",
        "phone": biz.phone or "",
        "email": biz.email or "",
    }

    calc = InvoiceService.calculate_cart_summary(
        cart_dict=cart,
        seller_state=seller_details["state"],
        buyer_state=customer.get("state") or seller_details["state"],
        discount_type=discount.get("type", "none"),
        discount_value=discount.get("value", 0)
    )

    now = datetime.datetime.now()
    inv_data = {
        "invoice_no": f"DRAFT-{now:%Y%m%d%H%M%S}",
        "date": now.strftime("%d-%m-%Y %H:%M:%S"),
        "customer": customer,
        "subtotal": calc["raw_subtotal"],
        "taxable_value": calc["taxable_value"],
        "discount": calc["discount_amount"],
        "cgst": calc["cgst"],
        "sgst": calc["sgst"],
        "igst": calc["igst"],
        "total": calc["grand_total"],
        "items": calc["items"]
    }

    pdf_stream = generate_invoice_pdf(inv_data, seller_details)
    return send_file(
        pdf_stream,
        as_attachment=True,
        download_name="invoice.pdf",
        mimetype="application/pdf"
    )


@main_bp.route("/settings", methods=["GET", "POST"])
@main_bp.route("/business", methods=["GET", "POST"])
def business_settings():
    """Settings view to manage and update seller name and business details."""
    biz = get_current_business()
    if request.method == "POST":
        name = (request.form.get("name") or "").strip()
        gstin = (request.form.get("gstin") or "").strip().upper()
        state = (request.form.get("state") or "").strip()
        address = (request.form.get("address") or "").strip()
        phone = (request.form.get("phone") or "").strip()
        email = (request.form.get("email") or "").strip()

        if not name:
            flash("Business / Seller Name is required.", "error")
            return render_template("settings.html", business=biz)
        if not state:
            flash("Business State is required for GST determination.", "error")
            return render_template("settings.html", business=biz)
        if not gstin:
            flash("Business GSTIN is required.", "error")
            return render_template("settings.html", business=biz)

        biz.name = name
        biz.gstin = gstin
        biz.state = state
        biz.address = address
        biz.phone = phone
        biz.email = email

        db.session.commit()
        flash(f"Seller details updated successfully to '{biz.name}'!", "success")
        return redirect(url_for("main.business_settings"))

    return render_template("settings.html", business=biz)


@main_bp.route("/reset-all-data", methods=["POST"])
def reset_all_data():
    """Complete reset: Clears all products, customers, invoices, and cart session."""
    from app.models.invoice_item import InvoiceItem
    from app.models.customer import Customer
    InvoiceItem.query.delete()
    Invoice.query.delete()
    Customer.query.delete()
    Product.query.delete()

    session["cart"] = {}
    session["discount"] = {"type": "none", "value": "0.00"}
    session["customer"] = {}
    session.pop("last_invoice_id", None)
    session.modified = True

    db.session.commit()
    flash("Complete system reset! All products, customers, and invoices have been cleared.", "warning")
    return redirect(url_for("main.business_settings"))
