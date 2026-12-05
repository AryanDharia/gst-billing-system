from datetime import datetime, timezone
from decimal import Decimal
import re
from typing import Dict, Any, List, Optional
from sqlalchemy import select

from app import db
from app.models.invoice import Invoice
from app.models.invoice_item import InvoiceItem
from app.models.product import Product
from app.models.customer import Customer
from app.services.tax_service import (
    calculate_item_totals,
    compute_multi_item_tax,
    quantize_money,
    to_decimal,
)

import base64
import io
import qrcode


def num_to_words_below_1000(n: int) -> str:
    ones = [
        "", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten",
        "Eleven", "Twelve", "Thirteen", "Fourteen", "Fifteen", "Sixteen", "Seventeen", "Eighteen", "Nineteen"
    ]
    tens = ["", "", "Twenty", "Thirty", "Forty", "Fifty", "Sixty", "Seventy", "Eighty", "Ninety"]
    res = []
    if n >= 100:
        res.append(ones[n // 100] + " Hundred")
        n %= 100
    if n >= 20:
        res.append(tens[n // 10])
        n %= 10
    if n > 0:
        res.append(ones[n])
    return " ".join([x for x in res if x])


def indian_number_to_words(n: int) -> str:
    if n == 0:
        return "Zero"
    parts = []
    crore = n // 10000000
    n %= 10000000
    lakh = n // 100000
    n %= 100000
    thousand = n // 1000
    n %= 1000
    remainder = n

    if crore:
        parts.append(num_to_words_below_1000(crore) + " Crore")
    if lakh:
        parts.append(num_to_words_below_1000(lakh) + " Lakh")
    if thousand:
        parts.append(num_to_words_below_1000(thousand) + " Thousand")
    if remainder:
        parts.append(num_to_words_below_1000(remainder))

    return " ".join([p for p in parts if p])


def amount_to_words_inr(amount: Any) -> str:
    """Converts a Decimal or numeric amount to standard Indian Rupees in words."""
    amt = to_decimal(amount, default="0.00")
    if amt < Decimal("0.00"):
        amt = Decimal("0.00")
    rupees = int(amt)
    paise = int(round((amt - Decimal(rupees)) * 100))
    res = "Indian Rupees " + indian_number_to_words(rupees)
    if paise > 0:
        res += " and " + num_to_words_below_1000(paise) + " Paise"
    return res + " Only"


def generate_qr_code_data_uri(content: str) -> str:
    """Generates a base64 encoded PNG data URI for a QR code."""
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=4,
        border=1,
    )
    qr.add_data(content)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    buffer = io.BytesIO()
    img.save(buffer, format="PNG")
    b64 = base64.b64encode(buffer.getvalue()).decode("utf-8")
    return f"data:image/png;base64,{b64}"


def compute_hsn_breakdown(items: List[Any], is_interstate: bool) -> tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """
    Groups items by HSN/SAC and GST rate, calculating taxable value and tax splits.
    Handles both dict items and InvoiceItem model objects.
    """
    groups: Dict[tuple, Dict[str, Any]] = {}
    for it in items:
        if isinstance(it, dict):
            hsn = it.get("hsn_sac") or "N/A"
            gst_rate = to_decimal(it.get("gst_rate", "0.00"))
            taxable_val = to_decimal(it.get("taxable_value", "0.00"))
            tax_amt = to_decimal(it.get("tax_amount", it.get("gst", "0.00")))
        else:
            hsn = getattr(it, "hsn_sac_snapshot", None) or "N/A"
            gst_rate = to_decimal(getattr(it, "gst_rate", "0.00"))
            taxable_val = to_decimal(getattr(it, "taxable_value", "0.00"))
            tax_amt = to_decimal(getattr(it, "tax_amount", "0.00"))

        key = (str(hsn).strip() or "N/A", gst_rate)
        if key not in groups:
            groups[key] = {
                "hsn_sac": key[0],
                "gst_rate": gst_rate,
                "half_rate": quantize_money(gst_rate / Decimal("2")),
                "taxable_value": Decimal("0.00"),
                "cgst_amount": Decimal("0.00"),
                "sgst_amount": Decimal("0.00"),
                "igst_amount": Decimal("0.00"),
                "total_tax_amount": Decimal("0.00"),
            }

        groups[key]["taxable_value"] += taxable_val
        if is_interstate:
            groups[key]["igst_amount"] += tax_amt
        else:
            half_tax = quantize_money(tax_amt / Decimal("2"))
            groups[key]["cgst_amount"] += half_tax
            groups[key]["sgst_amount"] += (tax_amt - half_tax)
        groups[key]["total_tax_amount"] += tax_amt

    group_list = list(groups.values())
    totals = {
        "taxable_value": sum((g["taxable_value"] for g in group_list), Decimal("0.00")),
        "cgst_amount": sum((g["cgst_amount"] for g in group_list), Decimal("0.00")),
        "sgst_amount": sum((g["sgst_amount"] for g in group_list), Decimal("0.00")),
        "igst_amount": sum((g["igst_amount"] for g in group_list), Decimal("0.00")),
        "total_tax_amount": sum((g["total_tax_amount"] for g in group_list), Decimal("0.00")),
    }
    return group_list, totals


def generate_next_invoice_number(year: Optional[int] = None) -> str:
    """
    Generates a persistent sequential invoice number in the format:
    INV-YYYY-00001
    """
    if year is None:
        year = datetime.now().year

    prefix = f"INV-{year}-"
    # Find the latest invoice starting with this prefix
    latest = (
        db.session.query(Invoice.invoice_number)
        .filter(Invoice.invoice_number.like(f"{prefix}%"))
        .order_by(Invoice.id.desc())
        .first()
    )

    next_seq = 1
    if latest and latest[0]:
        match = re.search(r"INV-\d+-(\d+)", latest[0])
        if match:
            next_seq = int(match.group(1)) + 1

    return f"{prefix}{next_seq:05d}"


class InvoiceService:
    @staticmethod
    def prepare_cart_breakdown(cart_dict: Dict[str, Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Validates cart items against the database and computes line item values.
        cart_dict structure: { str(product_id_or_sku): {"qty": int} }
        """
        if not cart_dict:
            return []

        breakdown = []
        for key, item_data in cart_dict.items():
            qty = int(item_data.get("qty", 0))
            if qty <= 0:
                continue

            # Look up by primary key or by sku
            product = None
            if str(key).isdigit():
                product = db.session.get(Product, int(key))
            if not product:
                product = Product.query.filter_by(sku=str(key)).first()

            if not product or not product.active:
                raise ValueError(f"Product '{key}' is invalid or inactive")

            item_calc = calculate_item_totals(
                unit_price=product.price,
                quantity=qty,
                gst_rate=product.gst_rate
            )

            breakdown.append({
                "product_id": product.id,
                "sku": product.sku,
                "name": product.name,
                "hsn_sac": product.hsn_sac or "",
                "unit": product.unit or "PCS",
                "unit_price": item_calc["unit_price"],
                "quantity": qty,
                "gst_rate": item_calc["gst_rate"],
                "taxable_value": item_calc["taxable_value"],
                "tax_amount": item_calc["tax_amount"],
                "total": item_calc["total"],
                "product": product,
            })

        return breakdown

    @staticmethod
    def calculate_cart_summary(
        cart_dict: Dict[str, Dict[str, Any]],
        seller_state: str,
        buyer_state: str,
        discount_type: str = "none",
        discount_value: Any = 0
    ) -> Dict[str, Any]:
        """Calculates full cart tax and summary without committing to database."""
        items_breakdown = InvoiceService.prepare_cart_breakdown(cart_dict)
        summary = compute_multi_item_tax(
            items_breakdown=items_breakdown,
            seller_state=seller_state,
            buyer_state=buyer_state,
            discount_type=discount_type,
            discount_value=discount_value
        )
        summary["items"] = items_breakdown
        return summary

    @staticmethod
    def create_invoice(
        customer_data: Dict[str, Any],
        cart_dict: Dict[str, Dict[str, Any]],
        seller_state: str,
        discount_type: str = "none",
        discount_value: Any = 0,
        business_id: Optional[int] = None,
        payment_status: str = "PAID",
        payment_method: str = "CASH",
        notes: str = ""
    ) -> Invoice:
        """
        Creates an Invoice and associated InvoiceItem records in the database.
        Updates stock quantities and links/creates customer.
        """
        if not cart_dict:
            raise ValueError("Cannot generate invoice for an empty cart")

        customer_name = (customer_data.get("name") or "").strip()
        customer_state = (customer_data.get("state") or "").strip()
        if not customer_name:
            raise ValueError("Customer name is required")
        if not customer_state:
            raise ValueError("Customer state is required for GST calculation")

        # Find or create/update customer
        customer_id = customer_data.get("id")
        customer = None
        if customer_id:
            customer = db.session.get(Customer, int(customer_id))

        if not customer and customer_data.get("phone"):
            customer = Customer.query.filter_by(phone=customer_data["phone"].strip()).first()

        if not customer:
            customer = Customer(
                business_id=business_id,
                name=customer_name,
                phone=(customer_data.get("phone") or "").strip(),
                email=(customer_data.get("email") or "").strip(),
                gstin=(customer_data.get("gstin") or "").strip().upper(),
                billing_address=(customer_data.get("billing_address") or "").strip(),
                shipping_address=(customer_data.get("shipping_address") or "").strip(),
                state=customer_state
            )
            db.session.add(customer)
            db.session.flush()
        else:
            # Update customer details if provided
            customer.name = customer_name
            customer.state = customer_state
            if customer_data.get("phone"):
                customer.phone = customer_data["phone"].strip()
            if customer_data.get("email"):
                customer.email = customer_data["email"].strip()
            if customer_data.get("gstin"):
                customer.gstin = customer_data["gstin"].strip().upper()

        # Compute items and totals
        items_breakdown = InvoiceService.prepare_cart_breakdown(cart_dict)
        if not items_breakdown:
            raise ValueError("Cart has no valid items")

        calc = compute_multi_item_tax(
            items_breakdown=items_breakdown,
            seller_state=seller_state,
            buyer_state=customer_state,
            discount_type=discount_type,
            discount_value=discount_value
        )

        # Generate unique invoice number with retry safeguard
        max_attempts = 5
        invoice_number = None
        for _ in range(max_attempts):
            candidate = generate_next_invoice_number()
            if not Invoice.query.filter_by(invoice_number=candidate).first():
                invoice_number = candidate
                break

        if not invoice_number:
            raise RuntimeError("Failed to generate unique invoice number")

        # Create Invoice record
        invoice = Invoice(
            business_id=business_id,
            invoice_number=invoice_number,
            customer_id=customer.id,
            invoice_date=datetime.now(timezone.utc),
            subtotal=calc["raw_subtotal"],
            discount=calc["discount_amount"],
            taxable_value=calc["taxable_value"],
            cgst=calc["cgst"],
            sgst=calc["sgst"],
            igst=calc["igst"],
            cess=calc["cess"],
            grand_total=calc["grand_total"],
            payment_status=payment_status,
            payment_method=payment_method,
            notes=notes
        )
        db.session.add(invoice)
        db.session.flush()

        # Create InvoiceItems and deduct inventory
        for item in items_breakdown:
            inv_item = InvoiceItem(
                invoice_id=invoice.id,
                product_id=item["product_id"],
                product_name_snapshot=item["name"],
                hsn_sac_snapshot=item["hsn_sac"],
                quantity=item["quantity"],
                unit_price=item["unit_price"],
                gst_rate=item["gst_rate"],
                taxable_value=item["taxable_value"],
                tax_amount=item["tax_amount"],
                total=item["total"]
            )
            db.session.add(inv_item)

            # Update stock
            product = item["product"]
            if product.stock_quantity >= item["quantity"]:
                product.stock_quantity -= item["quantity"]
            else:
                product.stock_quantity = 0

        db.session.commit()
        return invoice
