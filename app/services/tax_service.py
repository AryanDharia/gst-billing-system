from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from typing import Union, List, Dict, Any

CENT = Decimal("0.01")


def to_decimal(val: Union[Decimal, int, float, str, None], default: str = "0.00") -> Decimal:
    """Safely convert any numeric value to Decimal."""
    if val is None or val == "":
        return Decimal(default)
    if isinstance(val, Decimal):
        return val
    try:
        return Decimal(str(val))
    except Exception:
        return Decimal(default)


def quantize_money(amount: Union[Decimal, int, float, str]) -> Decimal:
    """Round to 2 decimal places using standard ROUND_HALF_UP."""
    dec = to_decimal(amount)
    return dec.quantize(CENT, rounding=ROUND_HALF_UP)


@dataclass
class TaxCalculationResult:
    taxable_value: Decimal
    cgst: Decimal
    sgst: Decimal
    igst: Decimal
    total_tax: Decimal
    grand_total: Decimal

    def to_dict(self) -> Dict[str, Any]:
        return {
            "taxable_value": self.taxable_value,
            "cgst": self.cgst,
            "sgst": self.sgst,
            "igst": self.igst,
            "total_tax": self.total_tax,
            "grand_total": self.grand_total,
        }


def is_intrastate(seller_state: str, buyer_state: str) -> bool:
    """Determine whether transaction is intrastate (same state) or interstate."""
    if not seller_state or not buyer_state:
        return False
    return seller_state.strip().lower() == buyer_state.strip().lower()


def calculate_invoice_tax(
    taxable_value: Union[Decimal, int, float, str],
    gst_rate: Union[Decimal, int, float, str],
    seller_state: str,
    buyer_state: str,
    discount: Union[Decimal, int, float, str] = Decimal("0")
) -> TaxCalculationResult:
    """
    Central tax engine function.
    Calculates intrastate (CGST + SGST) or interstate (IGST) tax.
    """
    taxable_dec = quantize_money(taxable_value)
    discount_dec = quantize_money(discount)
    rate_dec = to_decimal(gst_rate)

    # Net taxable value after discount (floor at 0.00)
    net_taxable = max(quantize_money(taxable_dec - discount_dec), Decimal("0.00"))

    # Compute tax amount
    total_tax = (net_taxable * rate_dec / Decimal("100")).quantize(CENT, rounding=ROUND_HALF_UP)

    if is_intrastate(seller_state, buyer_state):
        # CGST + SGST
        cgst = (total_tax / Decimal("2")).quantize(CENT, rounding=ROUND_HALF_UP)
        sgst = total_tax - cgst  # Ensures cgst + sgst == total_tax
        igst = Decimal("0.00")
    else:
        # Interstate: IGST
        cgst = Decimal("0.00")
        sgst = Decimal("0.00")
        igst = total_tax

    grand_total = quantize_money(net_taxable + total_tax)

    return TaxCalculationResult(
        taxable_value=net_taxable,
        cgst=cgst,
        sgst=sgst,
        igst=igst,
        total_tax=total_tax,
        grand_total=grand_total
    )


def calculate_item_totals(
    unit_price: Union[Decimal, int, float, str],
    quantity: int,
    gst_rate: Union[Decimal, int, float, str]
) -> Dict[str, Decimal]:
    """Calculate line item taxable value, tax amount and line total."""
    price_dec = quantize_money(unit_price)
    qty = int(quantity)
    if qty < 0:
        raise ValueError("Quantity cannot be negative")

    rate_dec = to_decimal(gst_rate)
    taxable_value = quantize_money(price_dec * qty)
    tax_amount = (taxable_value * rate_dec / Decimal("100")).quantize(CENT, rounding=ROUND_HALF_UP)
    total = quantize_money(taxable_value + tax_amount)

    return {
        "unit_price": price_dec,
        "quantity": Decimal(qty),
        "gst_rate": rate_dec,
        "taxable_value": taxable_value,
        "tax_amount": tax_amount,
        "total": total
    }


def compute_multi_item_tax(
    items_breakdown: List[Dict[str, Any]],
    seller_state: str,
    buyer_state: str,
    discount_type: str = "none",
    discount_value: Union[Decimal, int, float, str] = Decimal("0")
) -> Dict[str, Any]:
    """
    Computes aggregated subtotal, discount, taxes, and grand total across multiple items.
    Maintains exact decimal math and CGST/SGST/IGST splitting.
    """
    raw_subtotal = Decimal("0.00")
    total_item_tax = Decimal("0.00")

    for item in items_breakdown:
        raw_subtotal += quantize_money(item["taxable_value"])
        total_item_tax += quantize_money(item["tax_amount"])

    # Calculate discount
    disc_val = to_decimal(discount_value)
    if discount_type == "percent":
        discount_amount = (raw_subtotal * disc_val / Decimal("100")).quantize(CENT, rounding=ROUND_HALF_UP)
    elif discount_type == "flat":
        discount_amount = quantize_money(disc_val)
    else:
        discount_amount = Decimal("0.00")

    # Discount cannot exceed subtotal
    discount_amount = min(max(discount_amount, Decimal("0.00")), raw_subtotal)
    taxable_subtotal = quantize_money(raw_subtotal - discount_amount)

    # If discount is applied proportionally across items, tax should adjust proportionally
    if raw_subtotal > Decimal("0.00"):
        tax_ratio = taxable_subtotal / raw_subtotal
        adjusted_total_tax = (total_item_tax * tax_ratio).quantize(CENT, rounding=ROUND_HALF_UP)
    else:
        adjusted_total_tax = Decimal("0.00")

    if is_intrastate(seller_state, buyer_state):
        cgst = (adjusted_total_tax / Decimal("2")).quantize(CENT, rounding=ROUND_HALF_UP)
        sgst = adjusted_total_tax - cgst
        igst = Decimal("0.00")
    else:
        cgst = Decimal("0.00")
        sgst = Decimal("0.00")
        igst = adjusted_total_tax

    grand_total = quantize_money(taxable_subtotal + adjusted_total_tax)

    return {
        "raw_subtotal": raw_subtotal,
        "discount_amount": discount_amount,
        "taxable_value": taxable_subtotal,
        "total_tax": adjusted_total_tax,
        "cgst": cgst,
        "sgst": sgst,
        "igst": igst,
        "cess": Decimal("0.00"),
        "grand_total": grand_total
    }
