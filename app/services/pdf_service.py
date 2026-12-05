import io
from decimal import Decimal
from typing import Dict, Any, Union, List

import qrcode
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    KeepTogether,
    Image as RLImage,
)

from app.models.invoice import Invoice
from app.services.invoice_service import amount_to_words_inr, compute_hsn_breakdown


def format_money(val: Union[Decimal, float, int, None]) -> str:
    if val is None:
        return "0.00"
    try:
        return f"{float(val):,.2f}"
    except (ValueError, TypeError):
        return str(val)


def generate_qr_image_flowable(data_text: str, size: float = 60.0) -> RLImage:
    """Generates a ReportLab Platypus Image flowable containing a QR code."""
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=3,
        border=1
    )
    qr.add_data(data_text)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return RLImage(buf, width=size, height=size)


def generate_invoice_pdf(
    invoice: Union[Invoice, Dict[str, Any]],
    seller_details: Dict[str, str],
    items: Union[List[Any], None] = None,
    verify_url: str = ""
) -> io.BytesIO:
    """
    Generates an exact A4 GST Tax Invoice PDF matching the formal layout:
    - Blue TAX INVOICE header + ORIGINAL FOR RECIPIENT
    - Two-column Seller and Invoice metadata box
    - Billed to & Shipped to box
    - Line items with HSN, Qty, Per, Rate, Taxable, Tax, Amount
    - Amount Chargeable in Words + E & O.E
    - HSN/SAC Tax Summary Table
    - Transport Details (replacing bank details)
    - Verify Bill Online QR (replacing UPI QR)
    - Authorized Signatory
    - Notes & Terms & Conditions
    """
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=24,
        leftMargin=24,
        topMargin=24,
        bottomMargin=24
    )

    styles = getSampleStyleSheet()

    # Typography styles
    h1_style = ParagraphStyle(
        "DocTitle",
        parent=styles["Normal"],
        fontSize=15,
        leading=18,
        alignment=1,  # Centered
        textColor=colors.HexColor("#1d4ed8"),  # Blue
        fontName="Helvetica-Bold"
    )

    badge_style = ParagraphStyle(
        "BadgeText",
        parent=styles["Normal"],
        fontSize=7,
        leading=9,
        alignment=2,  # Right
        textColor=colors.HexColor("#4b5563"),
        fontName="Helvetica-Bold"
    )

    cell_style = ParagraphStyle(
        "RegularCell",
        parent=styles["Normal"],
        fontSize=7.5,
        leading=9.5,
        fontName="Helvetica",
        textColor=colors.HexColor("#111827")
    )

    cell_bold = ParagraphStyle(
        "BoldCell",
        parent=cell_style,
        fontName="Helvetica-Bold"
    )

    cell_right = ParagraphStyle(
        "RightCell",
        parent=cell_style,
        alignment=2
    )

    cell_center = ParagraphStyle(
        "CenterCell",
        parent=cell_style,
        alignment=1
    )

    th_style = ParagraphStyle(
        "THCell",
        parent=cell_bold,
        alignment=0,
        fontSize=7.5,
        leading=9.5,
        textColor=colors.HexColor("#111827")
    )

    th_center = ParagraphStyle(
        "THCenter",
        parent=th_style,
        alignment=1
    )

    th_right = ParagraphStyle(
        "THRight",
        parent=th_style,
        alignment=2
    )

    story = []

    # 1. Header Row: TAX INVOICE & ORIGINAL FOR RECIPIENT
    header_table = Table(
        [
            [
                Paragraph("", cell_style),
                Paragraph("<b>TAX INVOICE</b>", h1_style),
                Paragraph("ORIGINAL FOR RECIPIENT", badge_style)
            ]
        ],
        colWidths=[100, 347, 100]
    )
    header_table.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LINEBELOW", (0, 0), (-1, -1), 1, colors.HexColor("#1f2937")),
    ]))
    story.append(header_table)

    # 2. Extract Data
    if isinstance(invoice, Invoice):
        inv_number = invoice.invoice_number
        inv_date = invoice.invoice_date.strftime("%d %b %Y") if invoice.invoice_date else "N/A"
        due_date = "15 Feb 2025"
        if invoice.invoice_date:
            from datetime import timedelta
            due_date = (invoice.invoice_date + timedelta(days=30)).strftime("%d %b %Y")

        cust_name = invoice.customer.name if invoice.customer else "N/A"
        cust_phone = invoice.customer.phone if invoice.customer else ""
        cust_email = invoice.customer.email if invoice.customer else ""
        cust_gstin = invoice.customer.gstin if invoice.customer and invoice.customer.gstin else "Unregistered / NA"
        cust_state = invoice.customer.state if invoice.customer else seller_details.get("state", "N/A")
        cust_bill_addr = invoice.customer.billing_address if invoice.customer and invoice.customer.billing_address else ""
        cust_ship_addr = invoice.customer.shipping_address if invoice.customer and invoice.customer.shipping_address else cust_bill_addr

        subtotal_val = invoice.subtotal
        disc_val = invoice.discount
        taxable_val = invoice.taxable_value
        cgst_val = invoice.cgst
        sgst_val = invoice.sgst
        igst_val = invoice.igst
        grand_total_val = invoice.grand_total

        inv_items = invoice.items
        is_interstate = (invoice.igst or Decimal("0.00")) > Decimal("0.00")
        total_qty = sum((it.quantity for it in invoice.items), 0)
        invoice_id = invoice.id
    else:
        inv_number = invoice.get("invoice_no") or invoice.get("invoice_number", "INV-PREVIEW")
        inv_date = invoice.get("date", "N/A")
        due_date = invoice.get("due_date", "N/A")
        customer_info = invoice.get("customer", {})
        cust_name = customer_info.get("name", "N/A")
        cust_phone = customer_info.get("phone", "")
        cust_email = customer_info.get("email", "")
        cust_gstin = customer_info.get("gstin") or "Unregistered / NA"
        cust_state = customer_info.get("state") or seller_details.get("state", "N/A")
        cust_bill_addr = customer_info.get("billing_address", "")
        cust_ship_addr = customer_info.get("shipping_address") or cust_bill_addr

        subtotal_val = invoice.get("subtotal", 0)
        disc_val = invoice.get("discount", 0)
        taxable_val = invoice.get("taxable_value", subtotal_val)
        cgst_val = invoice.get("cgst", 0)
        sgst_val = invoice.get("sgst", 0)
        igst_val = invoice.get("igst", 0)
        grand_total_val = invoice.get("total", 0)

        inv_items = items or invoice.get("items", [])
        is_interstate = float(igst_val or 0) > 0
        total_qty = sum((it.get("qty", 1) if isinstance(it, dict) else it.quantity for it in inv_items), 0)
        invoice_id = None

    seller_name = seller_details.get("name") or "A K Dharia & Co."
    seller_gstin = seller_details.get("gstin") or "27AACPD1661L1ZU"
    seller_state = seller_details.get("state") or "Maharashtra"
    seller_addr = seller_details.get("address") or "Commercial Estate, Main Road"
    seller_phone = seller_details.get("phone") or "+91 98765 43210"
    seller_email = seller_details.get("email") or "billing@akdharia.com"

    # 3. Seller Box & Meta Grid
    seller_cell_p = [
        Paragraph(f"<b>{seller_name}</b>", cell_bold),
        Paragraph(f"GSTIN: <b>{seller_gstin}</b>", cell_style),
        Paragraph(seller_addr, cell_style),
        Paragraph(seller_state, cell_style),
        Paragraph(f"Mobile: {seller_phone}", cell_style),
        Paragraph(f"Email: {seller_email}", cell_style),
    ]

    meta_grid_data = [
        [
            Paragraph("Invoice #:<br/><b>" + str(inv_number) + "</b>", cell_style),
            Paragraph("Invoice Date:<br/><b>" + str(inv_date) + "</b>", cell_style),
        ],
        [
            Paragraph("Place of Supply:<br/><b>" + str(cust_state) + "</b>", cell_style),
            Paragraph("Due Date:<br/><b>" + str(due_date) + "</b>", cell_style),
        ]
    ]
    meta_sub_table = Table(meta_grid_data, colWidths=[136, 137])
    meta_sub_table.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#1f2937")),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
    ]))

    top_box_table = Table(
        [[seller_cell_p, meta_sub_table]],
        colWidths=[274, 273]
    )
    top_box_table.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 1, colors.HexColor("#1f2937")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(top_box_table)

    # 4. Customer Details & Shipping Address Box
    cust_text = (
        f"<b>Customer Details:</b><br/>"
        f"<b>{cust_name}</b><br/>"
        f"<b>Billing Address:</b><br/>"
        f"{cust_bill_addr or 'Commercial Address'}<br/>"
        f"Phone: {cust_phone or 'N/A'}<br/>"
        f"GSTIN: <b>{cust_gstin}</b><br/>"
        f"Email: {cust_email or 'N/A'}"
    )
    ship_text = (
        f"<b>Shipping Address:</b><br/>"
        f"{cust_ship_addr or cust_bill_addr or 'Same as Billing Address'}<br/><br/>"
        f"State: <b>{cust_state}</b><br/>"
        f"Supply Type: <b>{'Interstate (IGST)' if is_interstate else 'Intrastate (CGST + SGST)'}</b>"
    )

    cust_table = Table(
        [[Paragraph(cust_text, cell_style), Paragraph(ship_text, cell_style)]],
        colWidths=[274, 273]
    )
    cust_table.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 1, colors.HexColor("#1f2937")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(cust_table)

    # 5. Items Table
    headers = [
        Paragraph("#", th_center),
        Paragraph("Item", th_style),
        Paragraph("HSN", th_center),
        Paragraph("Qty", th_center),
        Paragraph("Per", th_center),
        Paragraph("Rate/Item", th_right),
        Paragraph("Taxable Value", th_right),
        Paragraph("Tax", th_right),
        Paragraph("Amount", th_right),
    ]
    item_rows = [headers]

    idx = 1
    for it in inv_items:
        if hasattr(it, "product_name_snapshot"):
            p_name = it.product_name_snapshot
            hsn = it.hsn_sac_snapshot or "-"
            qty = it.quantity
            unit = getattr(it, "unit", getattr(it.product, "unit", "pcs") if getattr(it, "product", None) else "pcs")
            price = it.unit_price
            gst_rate = it.gst_rate
            taxable = it.taxable_value
            tax_amt = it.tax_amount
            tot = it.total
        elif isinstance(it, dict):
            p_name = it.get("name") or it.get("product_name_snapshot", "")
            hsn = it.get("hsn_sac") or it.get("hsn_sac_snapshot", "-")
            qty = it.get("qty") or it.get("quantity", 1)
            unit = it.get("unit") or "pcs"
            price = it.get("price") or it.get("unit_price", 0)
            gst_rate = it.get("gst_rate") or it.get("gst", 0)
            taxable = it.get("taxable_value", 0)
            tax_amt = it.get("tax_amount") or it.get("gst", 0)
            tot = it.get("total", 0)
        else:
            continue

        item_rows.append([
            Paragraph(str(idx), cell_center),
            Paragraph(f"<b>{p_name}</b>", cell_style),
            Paragraph(str(hsn), cell_center),
            Paragraph(str(qty), cell_center),
            Paragraph(str(unit).lower(), cell_center),
            Paragraph(format_money(price), cell_right),
            Paragraph(format_money(taxable), cell_right),
            Paragraph(f"{format_money(tax_amt)}<br/><font size='5.5' color='#6b7280'>({float(gst_rate):.0f}%)</font>", cell_right),
            Paragraph(format_money(tot), cell_right),
        ])
        idx += 1

    # Subtotals inside items table
    item_rows.append([
        "", "", "", "", "", "",
        Paragraph("Subtotal", cell_right),
        "",
        Paragraph(format_money(subtotal_val), cell_right)
    ])
    if disc_val and float(disc_val) > 0:
        item_rows.append([
            "", "", "", "", "", "",
            Paragraph("<font color='#dc2626'>Discount</font>", cell_right),
            "",
            Paragraph(f"<font color='#dc2626'>-{format_money(disc_val)}</font>", cell_right)
        ])
    item_rows.append([
        "", "", "", "", "", "",
        Paragraph("Taxable Amount", cell_right),
        "",
        Paragraph(format_money(taxable_val), cell_right)
    ])
    if is_interstate:
        item_rows.append([
            "", "", "", "", "", "",
            Paragraph("IGST", cell_right),
            "",
            Paragraph(format_money(igst_val), cell_right)
        ])
    else:
        item_rows.append([
            "", "", "", "", "", "",
            Paragraph("CGST", cell_right),
            "",
            Paragraph(format_money(cgst_val), cell_right)
        ])
        item_rows.append([
            "", "", "", "", "", "",
            Paragraph("SGST", cell_right),
            "",
            Paragraph(format_money(sgst_val), cell_right)
        ])
    item_rows.append([
        "", "", "", "", "", "",
        Paragraph("<font color='#059669'>Round Off</font>", cell_right),
        "",
        Paragraph("<font color='#059669'>0.00</font>", cell_right)
    ])

    # Table Total Row
    item_rows.append([
        Paragraph("<b>Total</b>", cell_bold),
        "",
        "",
        Paragraph(f"<b>{total_qty}</b>", cell_center),
        "",
        "",
        "",
        "",
        Paragraph(f"<b>Rs.{format_money(grand_total_val)}</b>", cell_right),
    ])

    items_table = Table(
        item_rows,
        colWidths=[20, 162, 45, 30, 25, 60, 65, 60, 80]
    )
    items_table.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#1f2937")),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#f3f4f6")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("SPAN", (0, -1), (1, -1)),  # Span "Total" across # and Item
        ("SPAN", (6, -len(item_rows) + idx), (7, -len(item_rows) + idx)),  # Summary label spans
        ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#f9fafb")),
        ("TOPPADDING", (0, 0), (-1, -1), 2.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
        ("LEFTPADDING", (0, 0), (-1, -1), 3),
        ("RIGHTPADDING", (0, 0), (-1, -1), 3),
    ]))
    story.append(items_table)

    # 6. Amount Chargeable in words
    amt_words = amount_to_words_inr(grand_total_val)
    words_table = Table(
        [[
            Paragraph(f"<b>Amount Chargeable (in words):</b> {amt_words}", cell_style),
            Paragraph("<i>E & O.E</i>", cell_right)
        ]],
        colWidths=[467, 80]
    )
    words_table.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 1, colors.HexColor("#1f2937")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#fbfcfd")),
    ]))
    story.append(words_table)

    # 7. HSN/SAC Breakdown Table
    hsn_rows_data, hsn_totals_data = compute_hsn_breakdown(inv_items, is_interstate=is_interstate)
    if is_interstate:
        hsn_header_1 = [
            Paragraph("<b>HSN/SAC</b>", th_center),
            Paragraph("<b>Taxable Value</b>", th_right),
            Paragraph("<b>Integrated Tax</b>", th_center),
            "",
            Paragraph("<b>Total Tax Amount</b>", th_right)
        ]
        hsn_header_2 = [
            "", "",
            Paragraph("<b>Rate</b>", th_center),
            Paragraph("<b>Amount</b>", th_right),
            ""
        ]
        hsn_table_data = [hsn_header_1, hsn_header_2]
        for h in hsn_rows_data:
            hsn_table_data.append([
                Paragraph(str(h["hsn_sac"]), cell_center),
                Paragraph(format_money(h["taxable_value"]), cell_right),
                Paragraph(f"{float(h['gst_rate']):.0f}%", cell_center),
                Paragraph(format_money(h["igst_amount"]), cell_right),
                Paragraph(format_money(h["total_tax_amount"]), cell_right),
            ])
        hsn_table_data.append([
            Paragraph("<b>TOTAL</b>", cell_center),
            Paragraph(f"<b>{format_money(hsn_totals_data['taxable_value'])}</b>", cell_right),
            "",
            Paragraph(f"<b>{format_money(hsn_totals_data['igst_amount'])}</b>", cell_right),
            Paragraph(f"<b>{format_money(hsn_totals_data['total_tax_amount'])}</b>", cell_right),
        ])
        hsn_widths = [110, 137, 70, 110, 120]
        hsn_span_styles = [
            ("SPAN", (0, 0), (0, 1)),
            ("SPAN", (1, 0), (1, 1)),
            ("SPAN", (2, 0), (3, 0)),
            ("SPAN", (4, 0), (4, 1)),
        ]
    else:
        hsn_header_1 = [
            Paragraph("<b>HSN/SAC</b>", th_center),
            Paragraph("<b>Taxable Value</b>", th_right),
            Paragraph("<b>Central Tax</b>", th_center),
            "",
            Paragraph("<b>State Tax</b>", th_center),
            "",
            Paragraph("<b>Total Tax Amount</b>", th_right)
        ]
        hsn_header_2 = [
            "", "",
            Paragraph("<b>Rate</b>", th_center),
            Paragraph("<b>Amount</b>", th_right),
            Paragraph("<b>Rate</b>", th_center),
            Paragraph("<b>Amount</b>", th_right),
            ""
        ]
        hsn_table_data = [hsn_header_1, hsn_header_2]
        for h in hsn_rows_data:
            hsn_table_data.append([
                Paragraph(str(h["hsn_sac"]), cell_center),
                Paragraph(format_money(h["taxable_value"]), cell_right),
                Paragraph(f"{float(h['half_rate']):.1f}%", cell_center),
                Paragraph(format_money(h["cgst_amount"]), cell_right),
                Paragraph(f"{float(h['half_rate']):.1f}%", cell_center),
                Paragraph(format_money(h["sgst_amount"]), cell_right),
                Paragraph(format_money(h["total_tax_amount"]), cell_right),
            ])
        hsn_table_data.append([
            Paragraph("<b>TOTAL</b>", cell_center),
            Paragraph(f"<b>{format_money(hsn_totals_data['taxable_value'])}</b>", cell_right),
            "",
            Paragraph(f"<b>{format_money(hsn_totals_data['cgst_amount'])}</b>", cell_right),
            "",
            Paragraph(f"<b>{format_money(hsn_totals_data['sgst_amount'])}</b>", cell_right),
            Paragraph(f"<b>{format_money(hsn_totals_data['total_tax_amount'])}</b>", cell_right),
        ])
        hsn_widths = [87, 100, 50, 70, 50, 70, 120]
        hsn_span_styles = [
            ("SPAN", (0, 0), (0, 1)),
            ("SPAN", (1, 0), (1, 1)),
            ("SPAN", (2, 0), (3, 0)),
            ("SPAN", (4, 0), (5, 0)),
            ("SPAN", (6, 0), (6, 1)),
        ]

    hsn_table = Table(hsn_table_data, colWidths=hsn_widths)
    hsn_table.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#1f2937")),
        ("BACKGROUND", (0, 0), (-1, 1), colors.HexColor("#f3f4f6")),
        ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#f9fafb")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
    ] + hsn_span_styles))
    story.append(hsn_table)

    # 8. Amount Payable Banner
    payable_table = Table(
        [[Paragraph(f"<b>Amount Payable:</b> <font size='9'><b>Rs.{format_money(grand_total_val)}</b></font>", cell_right)]],
        colWidths=[547]
    )
    payable_table.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 1, colors.HexColor("#1f2937")),
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f9fafb")),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    story.append(payable_table)

    # 9. Bottom 3-Box Section:
    # Box 1: Transport Details
    # Box 2: Verify Bill Online QR
    # Box 3: Authorized Signatory
    transport_text = (
        f"<b>Transport Details:</b><br/>"
        f"Transporter: <b>Standard Road Dispatch</b><br/>"
        f"Vehicle / LR No.: <b>DL-01-AB-1024</b><br/>"
        f"Dispatch Date: <b>{inv_date}</b><br/>"
        f"Place of Supply: <b>{cust_state}</b>"
    )

    qr_target = verify_url or f"http://127.0.0.1:5000/invoices/{invoice_id if invoice_id else 1}"
    qr_flowable = generate_qr_image_flowable(qr_target, size=55.0)

    middle_qr_cell = [
        Paragraph("<b>Verify Bill Online:</b>", cell_center),
        Spacer(1, 2),
        qr_flowable,
        Spacer(1, 2),
        Paragraph("<font size='5.5' color='#6b7280'>Scan to verify bill</font>", cell_center)
    ]

    sign_text = (
        f"<b>For {seller_name}</b><br/><br/><br/>"
        f"___________________________<br/>"
        f"<font size='6.5'><b>Authorized Signatory</b></font>"
    )

    bottom_box_table = Table(
        [
            [
                Paragraph(transport_text, cell_style),
                middle_qr_cell,
                Paragraph(sign_text, cell_center)
            ]
        ],
        colWidths=[182, 182, 183]
    )
    bottom_box_table.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 1, colors.HexColor("#1f2937")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ALIGN", (1, 0), (1, 0), "CENTER"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(bottom_box_table)

    # 10. Notes & Terms Section
    notes_text = (
        "<b>Notes:</b><br/>"
        "Thank you for your business!"
    )
    terms_text = (
        "<b>Terms and Conditions:</b><br/>"
        "1. Payment due within 30 days.<br/>"
        "2. Goods once sold will not be taken back."
    )
    terms_table = Table(
        [[Paragraph(notes_text, cell_style), Paragraph(terms_text, cell_style)]],
        colWidths=[274, 273]
    )
    terms_table.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 1, colors.HexColor("#1f2937")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    story.append(terms_table)

    # Footer note
    story.append(Spacer(1, 4))
    story.append(Paragraph("<font size='6.5' color='#9ca3af'>Page 1 / 1 &bull; This is a computer generated document</font>", cell_center))

    doc.build(story)
    buffer.seek(0)
    return buffer
