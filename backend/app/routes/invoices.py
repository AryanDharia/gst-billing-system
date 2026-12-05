from flask import Blueprint, render_template, request, send_file, flash, redirect, url_for, current_app
from app import db
from app.models.invoice import Invoice
from app.services.pdf_service import generate_invoice_pdf

invoices_bp = Blueprint("invoices", __name__)


@invoices_bp.route("/", methods=["GET"])
def index():
    search = request.args.get("q", "").strip()
    query = Invoice.query
    if search:
        query = query.join(Invoice.customer, isouter=True).filter(
            (Invoice.invoice_number.ilike(f"%{search}%")) |
            (Invoice.customer.has(name=search))
        )
    invoices = query.order_by(Invoice.invoice_date.desc()).all()
    return render_template("invoices/index.html", invoices=invoices, search=search)


from datetime import timedelta
from decimal import Decimal
from app.models.business import Business
from app.services.invoice_service import (
    amount_to_words_inr,
    generate_qr_code_data_uri,
    compute_hsn_breakdown,
)


def get_seller_info_for_invoice(invoice):
    biz = invoice.business if (invoice and invoice.business) else Business.query.first()
    if biz:
        return {
            "name": biz.name,
            "gstin": biz.gstin,
            "state": biz.state,
            "address": biz.address or "",
            "phone": biz.phone or "",
            "email": biz.email or "",
        }
    return {
        "name": current_app.config.get("SELLER_NAME", "A K Dharia & Co."),
        "gstin": current_app.config.get("SELLER_GSTIN", "27AACPD1661L1ZU"),
        "state": current_app.config.get("SELLER_STATE", "Maharashtra"),
        "address": current_app.config.get("SELLER_ADDRESS", ""),
        "phone": current_app.config.get("SELLER_PHONE", ""),
        "email": current_app.config.get("SELLER_EMAIL", ""),
    }


@invoices_bp.route("/<int:invoice_id>", methods=["GET"])
def view(invoice_id):
    invoice = db.session.get(Invoice, invoice_id)
    if not invoice:
        flash("Invoice not found.", "error")
        return redirect(url_for("invoices.index"))

    seller_details = get_seller_info_for_invoice(invoice)
    is_interstate = (invoice.igst or Decimal("0.00")) > Decimal("0.00")
    hsn_breakdown, hsn_totals = compute_hsn_breakdown(invoice.items, is_interstate=is_interstate)
    amount_in_words = amount_to_words_inr(invoice.grand_total)
    total_qty = sum((it.quantity for it in invoice.items), 0)

    # Verification URL pointing directly to this invoice
    verify_url = request.host_url.rstrip("/") + url_for("invoices.view", invoice_id=invoice.id)
    qr_code_b64 = generate_qr_code_data_uri(verify_url)

    inv_date_str = invoice.invoice_date.strftime("%d %b %Y") if invoice.invoice_date else ""
    due_date_str = (invoice.invoice_date + timedelta(days=30)).strftime("%d %b %Y") if invoice.invoice_date else ""

    transport_details = {
        "transporter_name": "Standard Road Dispatch",
        "vehicle_no": "DL-01-AB-1024",
        "dispatch_date": inv_date_str,
        "place_of_supply": invoice.customer.state if (invoice.customer and invoice.customer.state) else seller_details.get("state", ""),
    }

    return render_template(
        "invoices/view.html",
        invoice=invoice,
        seller=seller_details,
        customer=invoice.customer,
        invoice_no=invoice.invoice_number,
        date=inv_date_str,
        due_date=due_date_str,
        items=invoice.items,
        subtotal=invoice.subtotal,
        taxable_value=invoice.taxable_value,
        discount=invoice.discount,
        cgst=invoice.cgst,
        sgst=invoice.sgst,
        igst=invoice.igst,
        round_off=Decimal("0.00"),
        total=invoice.grand_total,
        is_interstate=is_interstate,
        hsn_breakdown=hsn_breakdown,
        hsn_totals=hsn_totals,
        amount_in_words=amount_in_words,
        total_qty=total_qty,
        verify_url=verify_url,
        qr_code_b64=qr_code_b64,
        transport_details=transport_details,
    )


@invoices_bp.route("/<int:invoice_id>/pdf", methods=["GET"])
def download_pdf(invoice_id):
    invoice = db.session.get(Invoice, invoice_id)
    if not invoice:
        flash("Invoice not found.", "error")
        return redirect(url_for("invoices.index"))

    seller_details = get_seller_info_for_invoice(invoice)
    verify_url = request.host_url.rstrip("/") + url_for("invoices.view", invoice_id=invoice.id)
    pdf_stream = generate_invoice_pdf(invoice, seller_details, verify_url=verify_url)
    filename = f"{invoice.invoice_number}.pdf"
    return send_file(
        pdf_stream,
        as_attachment=True,
        download_name=filename,
        mimetype="application/pdf"
    )


@invoices_bp.route("/<int:invoice_id>/delete", methods=["POST"])
def delete(invoice_id):
    invoice = db.session.get(Invoice, invoice_id)
    if not invoice:
        flash("Invoice not found.", "error")
        return redirect(url_for("invoices.index"))

    inv_num = invoice.invoice_number
    db.session.delete(invoice)
    db.session.commit()
    flash(f"Invoice '{inv_num}' deleted successfully.", "success")
    return redirect(url_for("invoices.index"))


@invoices_bp.route("/clear-all", methods=["POST"])
def clear_all():
    from app.models.invoice_item import InvoiceItem
    InvoiceItem.query.delete()
    count = Invoice.query.delete()
    db.session.commit()
    flash(f"All invoice history cleared! ({count} invoices deleted).", "info")
    return redirect(url_for("invoices.index"))
