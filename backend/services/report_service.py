import os
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
from reportlab.lib.utils import html_escape
from datetime import datetime


def _escape_pdf_text(text: str) -> str:
    """Escape text for safe rendering in ReportLab PDFs.

    ReportLab's Paragraph interprets some HTML-like markup (e.g., <b>, <i>).
    This function escapes dangerous characters so user/AI content renders as
    literal text without breaking the PDF layout.
    """
    if not isinstance(text, str):
        return str(text) if text is not None else ""
    text = text.replace("&", "&amp;")
    text = text.replace("<", "&lt;")
    text = text.replace(">", "&gt;")
    text = text.replace('"', "&quot;")
    # Convert bare newlines to <br/> only after escaping
    text = text.replace("\n", "<br/>")
    return text


def generate_claim_pdf(claim, customer, out_path):
    doc = SimpleDocTemplate(out_path, pagesize=letter)
    styles = getSampleStyleSheet()
    story = []

    # Title
    title_style = styles['Title']
    story.append(Paragraph("Insurance Claim Report", title_style))
    story.append(Spacer(1, 12))

    # Header info
    story.append(Paragraph(f"<b>Claim Number:</b> {_escape_pdf_text(claim.claim_number)}", styles['Normal']))
    story.append(Paragraph(f"<b>Generated On:</b> {datetime.utcnow().strftime('%Y-%m-%d %H:%M')}", styles['Normal']))
    story.append(Spacer(1, 12))

    # Customer Details
    story.append(Paragraph("<b>Customer Details</b>", styles['Heading2']))
    customer_data = [
        [_escape_pdf_text("Name:"), _escape_pdf_text(customer.name)],
        [_escape_pdf_text("Email:"), _escape_pdf_text(customer.email)],
        [_escape_pdf_text("User ID:"), _escape_pdf_text(str(customer.id))]
    ]
    t_customer = Table(customer_data, colWidths=[100, 300])
    t_customer.setStyle(TableStyle([
        ('TEXTCOLOR', (0, 0), (0, -1), colors.black),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
    ]))
    story.append(t_customer)
    story.append(Spacer(1, 12))

    # Claim Details
    story.append(Paragraph("<b>Claim Information</b>", styles['Heading2']))
    claim_data = [
        [_escape_pdf_text("Type:"), _escape_pdf_text(claim.claim_type)],
        [_escape_pdf_text("Date of Incident:"), _escape_pdf_text(claim.incident_date.strftime('%Y-%m-%d') if claim.incident_date else "N/A")],
        [_escape_pdf_text("Location:"), _escape_pdf_text(claim.location)],
        [_escape_pdf_text("Estimated Amount:"), _escape_pdf_text(f"${claim.estimated_amount:.2f}")],
        [_escape_pdf_text("Status:"), _escape_pdf_text(claim.status.upper())]
    ]
    t_claim = Table(claim_data, colWidths=[100, 300])
    t_claim.setStyle(TableStyle([
        ('TEXTCOLOR', (0, 0), (0, -1), colors.black),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
    ]))
    story.append(t_claim)
    story.append(Spacer(1, 6))

    story.append(Paragraph("<b>Description:</b>", styles['Normal']))
    story.append(Paragraph(_escape_pdf_text(claim.description), styles['Normal']))
    story.append(Spacer(1, 12))

    # AI Analysis
    story.append(Paragraph("<b>AI Analysis</b>", styles['Heading2']))
    ai_data = [
        [_escape_pdf_text("Category:"), _escape_pdf_text(claim.ai_category or "N/A")],
        [_escape_pdf_text("Risk Score:"), _escape_pdf_text(claim.risk_score or "N/A")],
    ]
    t_ai = Table(ai_data, colWidths=[100, 300])
    t_ai.setStyle(TableStyle([
        ('TEXTCOLOR', (0, 0), (0, -1), colors.black),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
    ]))
    story.append(t_ai)
    story.append(Spacer(1, 6))

    story.append(Paragraph("<b>AI Summary:</b>", styles['Normal']))
    story.append(Paragraph(_escape_pdf_text(claim.ai_summary or "N/A"), styles['Normal']))
    story.append(Spacer(1, 6))

    story.append(Paragraph("<b>Missing Information:</b>", styles['Normal']))
    story.append(Paragraph(_escape_pdf_text(claim.missing_information or "N/A"), styles['Normal']))
    story.append(Spacer(1, 6))

    story.append(Paragraph("<b>AI Recommendation:</b>", styles['Normal']))
    story.append(Paragraph(_escape_pdf_text(claim.manager_recommendation or "N/A"), styles['Normal']))

    doc.build(story)
    return out_path