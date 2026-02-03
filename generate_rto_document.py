from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph
from datetime import datetime
import math

def create_rto_document(data, output_path):
    """Generate professional Indian RTO certificate PDF with centered DEMO watermark"""
    
    c = canvas.Canvas(output_path, pagesize=A4)
    width, height = A4
    
    # Indian flag colors
    saffron = colors.Color(1, 0.6, 0.2)
    white = colors.white
    green = colors.Color(0.075, 0.533, 0.075)
    navy = colors.Color(0, 0, 0.5)
    yellow = colors.Color(1, 0.757, 0)
    
    # ============================================================
    # TRICOLOR HEADER
    # ============================================================
    y = height - 20*mm
    
    # Saffron stripe
    c.setFillColor(saffron)
    c.rect(0, y, width, 15*mm, fill=True, stroke=False)
    
    # White stripe
    c.setFillColor(white)
    c.rect(0, y - 15*mm, width, 15*mm, fill=True, stroke=False)
    
    # Green stripe
    c.setFillColor(green)
    c.rect(0, y - 30*mm, width, 15*mm, fill=True, stroke=False)
    
    # Ashoka Chakra (center of white stripe)
    chakra_center_y = y - 7.5*mm
    c.setStrokeColor(navy)
    c.setLineWidth(1.5)
    c.circle(width/2, chakra_center_y, 6*mm, fill=False)
    
    # 24 spokes
    for i in range(24):
        angle = i * 15
        x1 = width/2 + 6*mm * math.cos(math.radians(angle))
        y1 = chakra_center_y + 6*mm * math.sin(math.radians(angle))
        c.line(width/2, chakra_center_y, x1, y1)
    
    # ============================================================
    # GOVERNMENT HEADER - CENTERED
    # ============================================================
    y -= 45*mm
    
    c.setFillColor(navy)
    c.setFont("Helvetica-Bold", 11)
    text = "Satyameva Jayate"
    text_width = c.stringWidth(text, "Helvetica-Bold", 11)
    c.drawString((width - text_width) / 2, y, text)
    
    y -= 8*mm
    c.setFillColor(colors.black)
    c.setFont("Helvetica-Bold", 16)
    text = "GOVERNMENT OF INDIA"
    text_width = c.stringWidth(text, "Helvetica-Bold", 16)
    c.drawString((width - text_width) / 2, y, text)
    
    y -= 7*mm
    c.setFillColor(navy)
    c.setFont("Helvetica-Bold", 12)
    text = "MINISTRY OF ROAD TRANSPORT"
    text_width = c.stringWidth(text, "Helvetica-Bold", 12)
    c.drawString((width - text_width) / 2, y, text)
    
    y -= 5.5*mm
    text = "AND HIGHWAYS"
    text_width = c.stringWidth(text, "Helvetica-Bold", 12)
    c.drawString((width - text_width) / 2, y, text)
    
    y -= 5.5*mm
    c.setFillColor(colors.gray)
    c.setFont("Helvetica", 10)
    text = "(Motor Vehicles Act, 1988)"
    text_width = c.stringWidth(text, "Helvetica", 10)
    c.drawString((width - text_width) / 2, y, text)
    
    # Separator line
    y -= 4*mm
    c.setStrokeColor(navy)
    c.setLineWidth(2)
    c.line(30*mm, y, width - 30*mm, y)
    
    # ============================================================
    # CERTIFICATE TITLE - CENTERED
    # ============================================================
    y -= 10*mm
    c.setFillColor(colors.black)
    c.setFont("Helvetica-Bold", 16)
    text = "CERTIFICATE OF REGISTRATION"
    text_width = c.stringWidth(text, "Helvetica-Bold", 16)
    c.drawString((width - text_width) / 2, y, text)
    
    y -= 6*mm
    c.setFillColor(colors.gray)
    c.setFont("Helvetica", 9)
    text = "Form 23 (See Rule 47)"
    text_width = c.stringWidth(text, "Helvetica", 9)
    c.drawString((width - text_width) / 2, y, text)
    
    # ============================================================
    # INDIAN NUMBER PLATE - CENTERED
    # ============================================================
    y -= 15*mm
    
    # Yellow plate background (centered)
    plate_width = 120*mm
    plate_x = (width - plate_width) / 2
    c.setFillColor(yellow)
    c.setStrokeColor(colors.black)
    c.setLineWidth(2)
    c.rect(plate_x, y - 8*mm, plate_width, 18*mm, fill=True, stroke=True)
    
    # IND code
    c.setFillColor(colors.black)
    c.setFont("Helvetica-Bold", 14)
    c.drawString(plate_x + 5*mm, y + 2*mm, "IND")
    
    # Separator line
    c.line(plate_x + 22*mm, y - 6*mm, plate_x + 22*mm, y + 16*mm)
    
    # Registration number - CENTERED in remaining space
    plate = data['plate_number']
    c.setFont("Helvetica-Bold", 28)
    text_width = c.stringWidth(plate, "Helvetica-Bold", 28)
    remaining_space = plate_width - 22*mm
    plate_text_x = plate_x + 22*mm + (remaining_space - text_width) / 2
    c.drawString(plate_text_x, y + 1*mm, plate)
    
    # Hologram text
    c.setFont("Helvetica", 7)
    c.setFillColor(colors.gray)
    c.drawString(plate_x + plate_width - 20*mm, y - 6*mm, "HOLOGRAM")
    
    # ============================================================
    # DETAILS TABLE
    # ============================================================
    y -= 20*mm
    
    table_x = 20*mm
    table_width = width - 40*mm
    
    # Table border
    c.setStrokeColor(colors.black)
    c.setLineWidth(2)
    c.rect(table_x, y - 110*mm, table_width, 110*mm)
    
    # Header
    c.setFillColor(colors.Color(0.89, 0.95, 0.89))
    c.rect(table_x, y - 10*mm, table_width, 10*mm, fill=True, stroke=True)
    
    c.setFillColor(navy)
    c.setFont("Helvetica-Bold", 11)
    c.drawString(table_x + 3*mm, y - 7*mm, "OWNER AND VEHICLE PARTICULARS")
    
    # Details rows
    current_y = y - 10*mm
    row_height = 10*mm
    
    details = [
        ("Registration No.", data['plate_number']),
        ("Owner Name", data['owner_name']),
        ("Address", f"{data['rto_office']}, {data['state']}"),
        ("Registering Authority", data['rto_office']),
        ("Maker/Model", data['model']),
        ("Type of Body", data['vehicle_type']),
        ("Fuel Used", data['fuel_type']),
        ("Engine No.", data['engine_number']),
        ("Chassis No.", data['chassis_number']),
        ("Date of Registration", f"01-01-{data['registration_year']}"),
    ]
    
    c.setFont("Helvetica", 9)
    c.setFillColor(colors.darkgray)
    label_x = table_x + 3*mm
    value_x = table_x + 55*mm
    
    for i, (label, value) in enumerate(details):
        current_y -= row_height
        
        # Row separator
        if i > 0:
            c.setStrokeColor(colors.lightgrey)
            c.setLineWidth(0.5)
            c.line(table_x, current_y + row_height, table_x + table_width, current_y + row_height)
        
        # Label
        c.setFillColor(colors.darkgray)
        c.drawString(label_x, current_y + 4*mm, label)
        
        # Value
        c.setFillColor(colors.black)
        c.setFont("Helvetica-Bold", 9)
        c.drawString(value_x, current_y + 4*mm, str(value))
        c.setFont("Helvetica", 9)
    
    # ============================================================
    # TAX & FITNESS SECTION
    # ============================================================
    current_y -= 15*mm
    
    c.setFont("Helvetica-Bold", 10)
    c.setFillColor(navy)
    c.drawString(table_x + 3*mm, current_y, "TAX VALIDITY")
    
    c.setFont("Helvetica", 9)
    c.setFillColor(colors.black)
    c.drawString(table_x + 3*mm, current_y - 5*mm, f"Valid From: 01-01-{data['registration_year']}")
    c.drawString(table_x + 3*mm, current_y - 9*mm, "Valid Upto: Lifetime")
    
    c.setFont("Helvetica-Bold", 10)
    c.setFillColor(navy)
    c.drawString(table_x + 85*mm, current_y, "FITNESS VALIDITY")
    
    c.setFont("Helvetica", 9)
    c.setFillColor(colors.black)
    c.drawString(table_x + 85*mm, current_y - 5*mm, "N/A (Private Vehicle)")
    
    # ============================================================
    # SIGNATURE & SEAL
    # ============================================================
    current_y -= 20*mm
    
    # Date
    c.setFont("Helvetica", 9)
    c.drawString(table_x + 3*mm, current_y, "Date of Issue:")
    c.setFont("Helvetica-Bold", 9)
    c.drawString(table_x + 3*mm, current_y - 5*mm, datetime.now().strftime("%d-%m-%Y"))
    
    # Signature
    c.setFont("Helvetica", 9)
    c.drawString(table_x + 85*mm, current_y, "Signature:")
    c.line(table_x + 85*mm, current_y - 8*mm, table_x + 130*mm, current_y - 8*mm)
    c.setFont("Helvetica", 8)
    c.setFillColor(colors.gray)
    c.drawString(table_x + 90*mm, current_y - 12*mm, "Registering Authority")
    
    # Official seal
    c.setStrokeColor(colors.blue)
    c.setLineWidth(1.5)
    c.circle(table_x + 107.5*mm, current_y - 3*mm, 8*mm, fill=False)
    c.setFillColor(colors.blue)
    c.setFont("Helvetica-Bold", 8)
    text = "OFFICIAL"
    text_width = c.stringWidth(text, "Helvetica-Bold", 8)
    c.drawString(table_x + 107.5*mm - text_width/2, current_y - 1*mm, text)
    text = "SEAL"
    text_width = c.stringWidth(text, "Helvetica-Bold", 8)
    c.drawString(table_x + 107.5*mm - text_width/2, current_y - 6*mm, text)
    
    # ============================================================
    # CENTERED DIAGONAL DEMO WATERMARK
    # ============================================================
    c.saveState()
    
    # Calculate center of page
    center_x = width / 2
    center_y = height / 2
    
    # Rotate and position at center
    c.translate(center_x, center_y)
    c.rotate(45)  # 45-degree diagonal
    
    # Semi-transparent red
    c.setFillColor(colors.Color(1, 0, 0, alpha=0.15))
    c.setFont("Helvetica-Bold", 72)
    
    text = "DEMO"
    text_width = c.stringWidth(text, "Helvetica-Bold", 72)
    
    # Draw centered at origin (which is now at center of page)
    c.drawString(-text_width/2, -15, text)
    
    c.restoreState()
    
    # ============================================================
    # FOOTER - CENTERED DISCLAIMER
    # ============================================================
    c.setStrokeColor(colors.blue)
    c.setLineWidth(1)
    c.rect(20*mm, 15*mm, width - 40*mm, 8*mm)
    
    c.setFillColor(colors.blue)
    c.setFont("Helvetica-Bold", 9)
    text = "DEMONSTRATION DOCUMENT - NOT VALID FOR LEGAL USE"
    text_width = c.stringWidth(text, "Helvetica-Bold", 9)
    c.drawString((width - text_width) / 2, 18*mm, text)
    
    # Save PDF
    c.save()
    print(f"📄 PDF saved: {output_path}")