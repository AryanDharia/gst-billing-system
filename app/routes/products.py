from decimal import Decimal
from flask import Blueprint, render_template, request, redirect, url_for, flash
from app import db
from app.models.product import Product
from app.services.tax_service import to_decimal, quantize_money

products_bp = Blueprint("products", __name__)


@products_bp.route("/", methods=["GET"])
def index():
    search = request.args.get("q", "").strip()
    query = Product.query
    if search:
        query = query.filter(
            (Product.name.ilike(f"%{search}%")) |
            (Product.sku.ilike(f"%{search}%")) |
            (Product.hsn_sac.ilike(f"%{search}%"))
        )
    products = query.order_by(Product.id.desc()).all()
    return render_template("products/index.html", products=products, search=search)


@products_bp.route("/create", methods=["POST"])
def create():
    sku = request.form.get("sku") or request.form.get("pid")
    name = request.form.get("name")
    raw_price = request.form.get("price")
    raw_gst = request.form.get("gst") or request.form.get("gst_rate", "18.00")
    hsn_sac = request.form.get("hsn_sac", "")
    description = request.form.get("description", "")
    stock = request.form.get("stock_quantity", 0)

    if not sku or not name or not raw_price:
        flash("SKU/Product ID, name, and price are required.", "error")
        return redirect(request.referrer or url_for("products.index"))

    sku = sku.strip()
    name = name.strip()

    # Check for duplicate SKU
    if Product.query.filter_by(sku=sku).first():
        flash(f"Product with ID/SKU '{sku}' already exists.", "error")
        return redirect(request.referrer or url_for("products.index"))

    try:
        price = quantize_money(raw_price)
        if price < Decimal("0.00"):
            flash("Price cannot be negative.", "error")
            return redirect(request.referrer or url_for("products.index"))

        gst_rate = to_decimal(raw_gst, default="18.00")
        if gst_rate < Decimal("0.00"):
            flash("GST rate cannot be negative.", "error")
            return redirect(request.referrer or url_for("products.index"))

        stock_quantity = int(stock) if stock else 0
        if stock_quantity < 0:
            stock_quantity = 0
    except (ValueError, ArithmeticError):
        flash("Invalid price, GST rate, or stock quantity.", "error")
        return redirect(request.referrer or url_for("products.index"))

    product = Product(
        sku=sku,
        name=name,
        price=price,
        gst_rate=gst_rate,
        hsn_sac=hsn_sac.strip(),
        description=description.strip(),
        stock_quantity=stock_quantity,
        unit=request.form.get("unit", "pcs").strip() or "pcs",
        active=True
    )
    db.session.add(product)
    db.session.commit()
    flash(f"Product '{product.name}' created successfully.", "success")
    return redirect(request.referrer or url_for("products.index"))


@products_bp.route("/<int:product_id>", methods=["GET"])
def view(product_id):
    product = db.session.get(Product, product_id)
    if not product:
        flash("Product not found.", "error")
        return redirect(url_for("products.index"))
    return render_template("products/view.html", product=product)


@products_bp.route("/<int:product_id>/edit", methods=["POST"])
def edit(product_id):
    product = db.session.get(Product, product_id)
    if not product:
        flash("Product not found.", "error")
        return redirect(url_for("products.index"))

    new_sku = (request.form.get("sku") or product.sku).strip()
    if new_sku != product.sku:
        existing = Product.query.filter_by(sku=new_sku).first()
        if existing:
            flash(f"SKU '{new_sku}' already in use.", "error")
            return redirect(url_for("products.view", product_id=product.id))
        product.sku = new_sku

    product.name = (request.form.get("name") or product.name).strip()
    product.description = (request.form.get("description") or "").strip()
    product.hsn_sac = (request.form.get("hsn_sac") or "").strip()

    try:
        if request.form.get("price"):
            price = quantize_money(request.form.get("price"))
            if price < Decimal("0.00"):
                flash("Price cannot be negative.", "error")
                return redirect(url_for("products.view", product_id=product.id))
            product.price = price

        if request.form.get("gst_rate"):
            gst = to_decimal(request.form.get("gst_rate"))
            if gst < Decimal("0.00"):
                flash("GST rate cannot be negative.", "error")
                return redirect(url_for("products.view", product_id=product.id))
            product.gst_rate = gst

        if request.form.get("stock_quantity") is not None:
            stock = int(request.form.get("stock_quantity"))
            if stock >= 0:
                product.stock_quantity = stock

        if request.form.get("active") is not None:
            product.active = request.form.get("active") in ["1", "true", "True", "on"]
    except (ValueError, ArithmeticError):
        flash("Invalid price or stock quantity provided.", "error")
        return redirect(url_for("products.view", product_id=product.id))

    db.session.commit()
    flash("Product updated successfully.", "success")
    return redirect(url_for("products.view", product_id=product.id))


@products_bp.route("/<int:product_id>/delete", methods=["POST"])
def delete(product_id):
    product = db.session.get(Product, product_id)
    if not product:
        flash("Product not found.", "error")
        return redirect(url_for("products.index"))

    name = product.name
    # Unlink historical invoice items so foreign keys don't block deletion
    for item in product.invoice_items:
        item.product_id = None

    db.session.delete(product)
    db.session.commit()
    flash(f"Product '{name}' deleted successfully.", "success")
    return redirect(url_for("products.index"))


@products_bp.route("/clear-all", methods=["POST"])
def clear_all():
    from app.models.invoice_item import InvoiceItem
    InvoiceItem.query.update({InvoiceItem.product_id: None})
    count = Product.query.delete()
    db.session.commit()
    flash(f"All inventory cleared! ({count} products deleted).", "info")
    return redirect(url_for("products.index"))
