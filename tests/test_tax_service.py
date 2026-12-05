import pytest
from decimal import Decimal

from app.services.tax_service import (
    calculate_invoice_tax,
    calculate_item_totals,
    compute_multi_item_tax,
    to_decimal,
    quantize_money,
)


def test_intrastate_same_state_tax_split():
    """Test same-state transaction splits GST equally into CGST + SGST."""
    result = calculate_invoice_tax(
        taxable_value=Decimal("1000.00"),
        gst_rate=Decimal("18.00"),
        seller_state="Maharashtra",
        buyer_state="Maharashtra",
        discount=Decimal("0.00")
    )

    assert result.taxable_value == Decimal("1000.00")
    assert result.total_tax == Decimal("180.00")
    assert result.cgst == Decimal("90.00")
    assert result.sgst == Decimal("90.00")
    assert result.igst == Decimal("0.00")
    assert result.grand_total == Decimal("1180.00")
    assert result.cgst + result.sgst == result.total_tax


def test_interstate_different_state_tax():
    """Test interstate transaction assigns 100% of GST to IGST."""
    result = calculate_invoice_tax(
        taxable_value=Decimal("1000.00"),
        gst_rate=Decimal("18.00"),
        seller_state="Maharashtra",
        buyer_state="Gujarat",
        discount=Decimal("0.00")
    )

    assert result.taxable_value == Decimal("1000.00")
    assert result.total_tax == Decimal("180.00")
    assert result.cgst == Decimal("0.00")
    assert result.sgst == Decimal("0.00")
    assert result.igst == Decimal("180.00")
    assert result.grand_total == Decimal("1180.00")


def test_zero_discount():
    """Test invoice tax with zero discount."""
    result = calculate_invoice_tax(
        taxable_value=Decimal("500.00"),
        gst_rate=Decimal("12.00"),
        seller_state="Maharashtra",
        buyer_state="Maharashtra",
        discount=Decimal("0.00")
    )

    assert result.taxable_value == Decimal("500.00")
    assert result.total_tax == Decimal("60.00")
    assert result.cgst == Decimal("30.00")
    assert result.sgst == Decimal("30.00")
    assert result.grand_total == Decimal("560.00")


def test_percentage_discount_multi_item():
    """Test percentage discount properly recalculates subtotal and tax."""
    items = [
        {
            "taxable_value": Decimal("1000.00"),
            "tax_amount": Decimal("180.00"),
        }
    ]

    # 10% discount on 1000 = 100 discount, taxable = 900
    calc = compute_multi_item_tax(
        items_breakdown=items,
        seller_state="Maharashtra",
        buyer_state="Maharashtra",
        discount_type="percent",
        discount_value=Decimal("10")
    )

    assert calc["raw_subtotal"] == Decimal("1000.00")
    assert calc["discount_amount"] == Decimal("100.00")
    assert calc["taxable_value"] == Decimal("900.00")
    # Tax on 900 at 18% = 162.00
    assert calc["total_tax"] == Decimal("162.00")
    assert calc["cgst"] == Decimal("81.00")
    assert calc["sgst"] == Decimal("81.00")
    assert calc["grand_total"] == Decimal("1062.00")


def test_flat_discount_multi_item():
    """Test flat discount reduction."""
    items = [
        {
            "taxable_value": Decimal("2000.00"),
            "tax_amount": Decimal("360.00"),
        }
    ]

    calc = compute_multi_item_tax(
        items_breakdown=items,
        seller_state="Maharashtra",
        buyer_state="Karnataka",
        discount_type="flat",
        discount_value=Decimal("500.00")
    )

    assert calc["raw_subtotal"] == Decimal("2000.00")
    assert calc["discount_amount"] == Decimal("500.00")
    assert calc["taxable_value"] == Decimal("1500.00")
    # Tax adjusted: 360 * (1500 / 2000) = 270.00
    assert calc["total_tax"] == Decimal("270.00")
    assert calc["igst"] == Decimal("270.00")
    assert calc["cgst"] == Decimal("0.00")
    assert calc["sgst"] == Decimal("0.00")
    assert calc["grand_total"] == Decimal("1770.00")


def test_decimal_monetary_precision_no_float_drift():
    """Test exact decimal arithmetic with odd cents avoiding floating-point imprecision."""
    # Price 19.99 * 3 = 59.97, GST 18% = 10.7946 -> 10.79
    item_res = calculate_item_totals(
        unit_price=Decimal("19.99"),
        quantity=3,
        gst_rate=Decimal("18.00")
    )

    assert isinstance(item_res["unit_price"], Decimal)
    assert isinstance(item_res["taxable_value"], Decimal)
    assert isinstance(item_res["tax_amount"], Decimal)
    assert isinstance(item_res["total"], Decimal)
    assert item_res["taxable_value"] == Decimal("59.97")
    assert item_res["tax_amount"] == Decimal("10.79")
    assert item_res["total"] == Decimal("70.76")


def test_invalid_negative_quantity():
    """Test that negative quantities are rejected."""
    with pytest.raises(ValueError, match="Quantity cannot be negative"):
        calculate_item_totals(
            unit_price=Decimal("100.00"),
            quantity=-1,
            gst_rate=Decimal("18.00")
        )


def test_tax_paisa_odd_split_preserves_total():
    """Test odd cent tax amount split preserves total: cgst + sgst == total_tax."""
    # E.g. Tax amount = 10.79. CGST = 5.40, SGST = 5.39. Sum = 10.79
    result = calculate_invoice_tax(
        taxable_value=Decimal("59.97"),
        gst_rate=Decimal("18.00"),
        seller_state="Maharashtra",
        buyer_state="Maharashtra"
    )

    assert result.total_tax == Decimal("10.79")
    assert result.cgst + result.sgst == result.total_tax
    assert result.grand_total == Decimal("59.97") + Decimal("10.79")
