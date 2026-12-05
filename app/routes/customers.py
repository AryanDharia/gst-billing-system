from flask import Blueprint, render_template, request, redirect, url_for, flash
from app import db
from app.models.customer import Customer
from app.models.invoice import Invoice

customers_bp = Blueprint("customers", __name__)


@customers_bp.route("/", methods=["GET"])
def index():
    search = request.args.get("q", "").strip()
    query = Customer.query
    if search:
        query = query.filter(
            (Customer.name.ilike(f"%{search}%")) |
            (Customer.phone.ilike(f"%{search}%")) |
            (Customer.email.ilike(f"%{search}%")) |
            (Customer.gstin.ilike(f"%{search}%")) |
            (Customer.state.ilike(f"%{search}%"))
        )
    customers = query.order_by(Customer.id.desc()).all()
    return render_template("customers/index.html", customers=customers, search=search)


@customers_bp.route("/create", methods=["POST"])
def create():
    name = (request.form.get("name") or "").strip()
    state = (request.form.get("state") or "").strip()

    if not name or not state:
        flash("Customer name and state are required.", "error")
        return redirect(url_for("customers.index"))

    customer = Customer(
        name=name,
        phone=(request.form.get("phone") or "").strip(),
        email=(request.form.get("email") or "").strip(),
        gstin=(request.form.get("gstin") or "").strip().upper(),
        state=state,
        billing_address=(request.form.get("billing_address") or "").strip(),
        shipping_address=(request.form.get("shipping_address") or "").strip()
    )
    db.session.add(customer)
    db.session.commit()
    flash(f"Customer '{customer.name}' added successfully.", "success")
    return redirect(url_for("customers.index"))


@customers_bp.route("/<int:customer_id>", methods=["GET"])
def view(customer_id):
    customer = db.session.get(Customer, customer_id)
    if not customer:
        flash("Customer not found.", "error")
        return redirect(url_for("customers.index"))

    invoices = Invoice.query.filter_by(customer_id=customer.id).order_by(Invoice.invoice_date.desc()).all()
    return render_template("customers/view.html", customer=customer, invoices=invoices)


@customers_bp.route("/<int:customer_id>/edit", methods=["POST"])
def edit(customer_id):
    customer = db.session.get(Customer, customer_id)
    if not customer:
        flash("Customer not found.", "error")
        return redirect(url_for("customers.index"))

    name = (request.form.get("name") or "").strip()
    state = (request.form.get("state") or "").strip()

    if not name or not state:
        flash("Customer name and state cannot be empty.", "error")
        return redirect(url_for("customers.view", customer_id=customer.id))

    customer.name = name
    customer.state = state
    customer.phone = (request.form.get("phone") or "").strip()
    customer.email = (request.form.get("email") or "").strip()
    customer.gstin = (request.form.get("gstin") or "").strip().upper()
    customer.billing_address = (request.form.get("billing_address") or "").strip()
    customer.shipping_address = (request.form.get("shipping_address") or "").strip()

    db.session.commit()
    flash("Customer details updated successfully.", "success")
    return redirect(url_for("customers.view", customer_id=customer.id))


@customers_bp.route("/<int:customer_id>/delete", methods=["POST"])
def delete(customer_id):
    customer = db.session.get(Customer, customer_id)
    if not customer:
        flash("Customer not found.", "error")
        return redirect(url_for("customers.index"))

    name = customer.name
    # Unlink customer from historical invoices so records don't fail foreign key checks
    Invoice.query.filter_by(customer_id=customer.id).update({Invoice.customer_id: None})
    db.session.delete(customer)
    db.session.commit()
    flash(f"Customer '{name}' deleted successfully.", "success")
    return redirect(url_for("customers.index"))


@customers_bp.route("/clear-all", methods=["POST"])
def clear_all():
    Invoice.query.update({Invoice.customer_id: None})
    count = Customer.query.delete()
    db.session.commit()
    flash(f"All customer directory records cleared! ({count} customers deleted).", "info")
    return redirect(url_for("customers.index"))
