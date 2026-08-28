import os
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
from datetime import datetime

def generate_claim_pdf(claim, customer, out_path):
    doc = SimpleDocTemplate(out_path, pagesize=letter)
    styles = getSampleStyleSheet()
    story = []

    # Title
    title_style = styles['Title']
    story.append(Paragraph(f"Insurance Claim Report", title_style))
    story.append(Spacer(1, 12))

    # Header info
    story.append(Paragraph(f"<b>Claim Number:</b> {claim.claim_number}", styles['Normal']))
    story.append(Paragraph(f"<b>Generated On:</b> {datetime.utcnow().strftime('%Y-%m-%d %H:%M')}", styles['Normal']))
    story.append(Spacer(1, 12))

    # Customer Details
    story.append(Paragraph("<b>Customer Details</b>", styles['Heading2']))
    customer_data = [
        ["Name:", customer.name],
        ["Email:", customer.email],
        ["User ID:", str(customer.id)]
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
        ["Type:", claim.claim_type],
        ["Date of Incident:", claim.incident_date.strftime('%Y-%m-%d') if claim.incident_date else "N/A"],
        ["Location:", claim.location],
        ["Estimated Amount:", f"${claim.estimated_amount:.2f}"],
        ["Status:", claim.status.upper()]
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
    story.append(Paragraph(claim.description, styles['Normal']))
    story.append(Spacer(1, 12))

    # AI Analysis
    story.append(Paragraph("<b>AI Analysis</b>", styles['Heading2']))
    ai_data = [
        ["Category:", claim.ai_category or "N/A"],
        ["Risk Score:", claim.risk_score or "N/A"],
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
    story.append(Paragraph(claim.ai_summary or "N/A", styles['Normal']))
    story.append(Spacer(1, 6))

    story.append(Paragraph("<b>Missing Information:</b>", styles['Normal']))
    story.append(Paragraph(claim.missing_information or "N/A", styles['Normal']))
    story.append(Spacer(1, 6))
    
    story.append(Paragraph("<b>AI Recommendation:</b>", styles['Normal']))
    story.append(Paragraph(claim.manager_recommendation or "N/A", styles['Normal']))
    
    doc.build(story)
    return out_path
