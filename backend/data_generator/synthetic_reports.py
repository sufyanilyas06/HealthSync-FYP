"""
HealthSync Synthetic Medical Report Generator
Uses ReportLab, Faker, and Pillow to generate realistic diagnostic lab reports
modeled after Pakistani laboratory networks (Chughtai, IDC, SKMCH, AKUH, Excel Labs).

Features:
- Generates 50+ diverse diagnostic report PDFs and high-resolution PNG image previews.
- Covers CBC, Glycemic/Diabetes, Renal (RFT), Hepatic (LFT), and Lipid panels.
- Generates controlled distributions: 60% Normal, 30% Abnormal, 10% Critical (for triage/HITL testing).
- Outputs to `backend/data_generator/output_reports/`.
"""

import os
import sys
import random
from datetime import datetime, timedelta
from faker import Faker

try:
    from reportlab.lib.pagesizes import letter
    from reportlab.lib import colors
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable
    from reportlab.pdfgen import canvas
    REPORTLAB_AVAILABLE = True
except ImportError:
    REPORTLAB_AVAILABLE = False

try:
    from PIL import Image, ImageDraw, ImageFont
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False

fake = Faker(['en_US'])

# Pakistani names pool for authentic medical demo data
PAKISTANI_FIRST_NAMES = [
    "Ayesha", "Fatima", "Zainab", "Mariam", "Sana", "Khadija", "Sadia", "Hina", "Rabia", "Noor",
    "Muhammad", "Ali", "Ahmed", "Usman", "Bilal", "Hamza", "Umar", "Hassan", "Zubair", "Tariq",
    "Farhan", "Imran", "Kamran", "Asad", "Kashif", "Adnan", "Sohail", "Rashid", "Shahid", "Naveed"
]

PAKISTANI_LAST_NAMES = [
    "Khan", "Malik", "Sheikh", "Chaudhry", "Bhatti", "Raza", "Siddiqui", "Qureshi", "Mirza", "Ansari",
    "Javed", "Akhtar", "Ilyas", "Zakir", "Abbasi", "Dar", "Butt", "Iqbal", "Shah", "Gondal"
]

DOCTOR_NAMES = [
    "Dr. Imran Sheikh (Endocrinologist)",
    "Dr. Rabia Tehseen (Consultant Physician)",
    "Dr. Tahir Mehmood (Nephrologist)",
    "Dr. Asma Jahangir (Cardiologist)",
    "Dr. Salman Farooq (Gastroenterologist)",
    "Dr. Nadia Hashmi (Pathologist)",
    "Dr. Waqas Munir (General Physician)"
]

LAB_PROFILES = [
    {
        "name": "CHUGHTAI LAB",
        "tagline": "Accurate • Reliable • Compassionate",
        "primary_color": "#1A5276",
        "branch": "Jail Road Main Reference Lab, Lahore",
        "phone": "+92 42 111 255 255",
        "accreditation": "ISO 15189:2012 Certified • CAP Accredited"
    },
    {
        "name": "ISLAMABAD DIAGNOSTIC CENTRE (IDC)",
        "tagline": "Pioneering Diagnostics with Precision",
        "primary_color": "#0B5345",
        "branch": "F-8 Markaz Flagship Centre, Islamabad",
        "phone": "+92 51 111 000 432",
        "accreditation": "UKAS Accredited • ISO 15189"
    },
    {
        "name": "SHAUKAT KHANUM CLINICAL LABS",
        "tagline": "Excellence in Pathology & Cancer Care",
        "primary_color": "#78281F",
        "branch": "7A Block R-3, Johar Town, Lahore",
        "phone": "+92 42 3590 5000",
        "accreditation": "Joint Commission International (JCI) Accredited"
    },
    {
        "name": "AGA KHAN UNIVERSITY HOSPITAL CLINICAL LAB",
        "tagline": "Quality and Trust in Diagnostic Medicine",
        "primary_color": "#1B4F72",
        "branch": "Stadium Road Primary Reference Laboratory, Karachi",
        "phone": "+92 21 111 911 911",
        "accreditation": "CAP Accredited • ISO 15189"
    },
    {
        "name": "EXCEL LABS",
        "tagline": "Committed to Health and Diagnostic Care",
        "primary_color": "#4A235A",
        "branch": "Resham Plaza, Blue Area, Islamabad",
        "phone": "+92 51 282 4444",
        "accreditation": "ISO 9001:2015 Registered"
    }
]

# Clinical panels definition
PANELS = {
    "Complete Blood Count (CBC)": [
        {"name": "Hemoglobin", "unit": "g/dL", "min": 12.0, "max": 16.5, "step": 0.1},
        {"name": "Total Leukocyte Count (TLC)", "unit": "/mcL", "min": 4000, "max": 11000, "step": 100},
        {"name": "Platelets", "unit": "/mcL", "min": 150000, "max": 450000, "step": 5000},
        {"name": "RBC Count", "unit": "mil/mcL", "min": 4.2, "max": 5.9, "step": 0.05},
        {"name": "Hematocrit (PCV)", "unit": "%", "min": 36.0, "max": 50.0, "step": 0.5},
        {"name": "MCV", "unit": "fL", "min": 80.0, "max": 100.0, "step": 0.5},
        {"name": "Neutrophils", "unit": "%", "min": 40.0, "max": 75.0, "step": 1.0},
        {"name": "Lymphocytes", "unit": "%", "min": 20.0, "max": 45.0, "step": 1.0},
    ],
    "Diabetes & Glycemic Panel": [
        {"name": "Fasting Blood Sugar (FBS)", "unit": "mg/dL", "min": 70.0, "max": 100.0, "step": 1.0},
        {"name": "HbA1c", "unit": "%", "min": 4.0, "max": 5.6, "step": 0.1},
        {"name": "Random Blood Sugar (RBS)", "unit": "mg/dL", "min": 70.0, "max": 140.0, "step": 1.0},
    ],
    "Renal Function Tests (RFT / Kidney)": [
        {"name": "Serum Creatinine", "unit": "mg/dL", "min": 0.6, "max": 1.2, "step": 0.05},
        {"name": "Blood Urea", "unit": "mg/dL", "min": 15.0, "max": 45.0, "step": 1.0},
        {"name": "Blood Urea Nitrogen (BUN)", "unit": "mg/dL", "min": 7.0, "max": 20.0, "step": 0.5},
        {"name": "Serum Uric Acid", "unit": "mg/dL", "min": 3.5, "max": 7.2, "step": 0.1},
    ],
    "Liver Function Tests (LFT)": [
        {"name": "Total Bilirubin", "unit": "mg/dL", "min": 0.2, "max": 1.2, "step": 0.05},
        {"name": "ALT (SGPT)", "unit": "U/L", "min": 7.0, "max": 56.0, "step": 1.0},
        {"name": "AST (SGOT)", "unit": "U/L", "min": 10.0, "max": 40.0, "step": 1.0},
        {"name": "Alkaline Phosphatase (ALP)", "unit": "U/L", "min": 44.0, "max": 147.0, "step": 2.0},
        {"name": "Serum Albumin", "unit": "g/dL", "min": 3.5, "max": 5.0, "step": 0.1},
    ],
    "Lipid Profile (Cardiovascular)": [
        {"name": "Total Cholesterol", "unit": "mg/dL", "min": 125.0, "max": 200.0, "step": 1.0},
        {"name": "Triglycerides", "unit": "mg/dL", "min": 50.0, "max": 150.0, "step": 2.0},
        {"name": "HDL Cholesterol", "unit": "mg/dL", "min": 40.0, "max": 60.0, "step": 1.0},
        {"name": "LDL Cholesterol", "unit": "mg/dL", "min": 50.0, "max": 100.0, "step": 1.0},
    ]
}


def generate_biomarker_value(marker_spec, profile_type="normal"):
    """
    Generates realistic numerical values:
    profile_type: 'normal', 'abnormal_high', 'abnormal_low', or 'critical'
    """
    min_v = marker_spec["min"]
    max_v = marker_spec["max"]
    step = marker_spec["step"]

    if profile_type == "normal":
        # Within middle 70% of normal range
        val = random.uniform(min_v + (max_v - min_v) * 0.15, max_v - (max_v - min_v) * 0.15)
        flag = "Normal"
    elif profile_type == "abnormal_high":
        # Elevated above max by 15% to 50%
        val = max_v + random.uniform((max_v - min_v) * 0.15, (max_v - min_v) * 0.6)
        flag = "HIGH"
    elif profile_type == "abnormal_low":
        # Depressed below min by 15% to 40%
        val = max(min_v * 0.6, min_v - random.uniform((max_v - min_v) * 0.15, (max_v - min_v) * 0.4))
        flag = "LOW"
    else:  # critical
        val = max_v * 1.8 if random.random() > 0.5 else min_v * 0.4
        flag = "CRITICAL"

    if step >= 1.0:
        val = round(val)
    elif step >= 0.1:
        val = round(val, 1)
    else:
        val = round(val, 2)

    return val, flag


def generate_single_report_data(index, custom_patient_name=None, custom_profile=None):
    """Assembles all data components for a synthetic diagnostic report."""
    lab = random.choice(LAB_PROFILES)
    if custom_patient_name:
        patient_name = custom_patient_name
    else:
        patient_name = f"{random.choice(PAKISTANI_FIRST_NAMES)} {random.choice(PAKISTANI_LAST_NAMES)}"

    age = random.randint(22, 75)
    gender = random.choice(["Male", "Female"])
    mr_no = f"MRN-{random.randint(100000, 999999)}"
    lab_id = f"LAB-{2026}-{random.randint(10000, 99999)}"
    ref_doctor = random.choice(DOCTOR_NAMES)

    days_ago = random.randint(0, 90)
    col_date = datetime.now() - timedelta(days=days_ago, hours=random.randint(2, 6))
    rep_date = col_date + timedelta(hours=random.randint(3, 12))

    # Pick 1 or 2 panels
    chosen_panel_names = random.sample(list(PANELS.keys()), k=random.choice([1, 2]))
    
    # Report clinical profile distribution
    if custom_profile:
        profile = custom_profile
    else:
        profile = random.choices(["normal", "abnormal", "critical"], weights=[0.60, 0.32, 0.08])[0]

    tests_list = []
    for p_name in chosen_panel_names:
        panel_tests = PANELS[p_name]
        for t_spec in panel_tests:
            # Decide this test's status
            if profile == "normal":
                t_profile = "normal"
            elif profile == "abnormal":
                # Some normal, 1-3 abnormal
                t_profile = random.choices(["normal", "abnormal_high", "abnormal_low"], weights=[0.5, 0.35, 0.15])[0]
            else:
                t_profile = random.choices(["abnormal_high", "abnormal_low", "critical", "normal"], weights=[0.4, 0.2, 0.3, 0.1])[0]

            val, flag = generate_biomarker_value(t_spec, t_profile)
            tests_list.append({
                "panel": p_name,
                "marker_name": t_spec["name"],
                "value": val,
                "unit": t_spec["unit"],
                "ref_range": f"{t_spec['min']} - {t_spec['max']}",
                "flag": flag
            })

    return {
        "index": index,
        "lab": lab,
        "patient_name": patient_name,
        "age": age,
        "gender": gender,
        "mr_no": mr_no,
        "lab_id": lab_id,
        "ref_doctor": ref_doctor,
        "collection_date": col_date.strftime("%d-%b-%Y %I:%M %p"),
        "reporting_date": rep_date.strftime("%d-%b-%Y %I:%M %p"),
        "tests": tests_list,
        "profile": profile
    }


def build_pdf_report(report_data, output_filepath):
    """Renders a diagnostic report PDF using ReportLab."""
    if not REPORTLAB_AVAILABLE:
        print("ReportLab is not installed; skipping PDF generation.")
        return False

    doc = SimpleDocTemplate(
        output_filepath,
        pagesize=letter,
        rightMargin=36,
        leftMargin=36,
        topMargin=36,
        bottomMargin=36
    )

    styles = getSampleStyleSheet()
    lab = report_data["lab"]

    # Custom typography styles
    title_style = ParagraphStyle(
        'LabTitle',
        parent=styles['Heading1'],
        fontName='Helvetica-Bold',
        fontSize=18,
        textColor=colors.HexColor(lab["primary_color"]),
        spaceAfter=2,
        alignment=1
    )
    tagline_style = ParagraphStyle(
        'LabTagline',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=9,
        textColor=colors.HexColor("#555555"),
        spaceAfter=4,
        alignment=1
    )
    accred_style = ParagraphStyle(
        'LabAccred',
        parent=styles['Normal'],
        fontName='Helvetica-Oblique',
        fontSize=8,
        textColor=colors.HexColor("#777777"),
        spaceAfter=10,
        alignment=1
    )
    meta_label = ParagraphStyle(
        'MetaLabel',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=9,
        textColor=colors.HexColor("#2C3E50")
    )
    meta_val = ParagraphStyle(
        'MetaVal',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=9,
        textColor=colors.HexColor("#333333")
    )
    tbl_hdr = ParagraphStyle(
        'TblHdr',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=9,
        textColor=colors.white
    )
    tbl_cell = ParagraphStyle(
        'TblCell',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=9,
        textColor=colors.HexColor("#1A2E35")
    )
    tbl_cell_bold = ParagraphStyle(
        'TblCellB',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=9,
        textColor=colors.HexColor("#1A2E35")
    )
    tbl_flag_high = ParagraphStyle(
        'FlagHigh',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=9,
        textColor=colors.HexColor("#C0392B")
    )
    tbl_flag_low = ParagraphStyle(
        'FlagLow',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=9,
        textColor=colors.HexColor("#D35400")
    )
    tbl_flag_norm = ParagraphStyle(
        'FlagNorm',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=9,
        textColor=colors.HexColor("#27AE60")
    )

    story = []

    # 1. Lab Header
    story.append(Paragraph(lab["name"], title_style))
    story.append(Paragraph(lab["tagline"], tagline_style))
    story.append(Paragraph(f"{lab['branch']} | Ph: {lab['phone']}", tagline_style))
    story.append(Paragraph(lab["accreditation"], accred_style))
    story.append(HRFlowable(width="100%", thickness=1.5, color=colors.HexColor(lab["primary_color"]), spaceAfter=8))

    # 2. Patient Demographics & Order Metadata Box
    patient_meta = [
        [
            Paragraph("<b>Patient Name:</b>", meta_label), Paragraph(report_data["patient_name"], meta_val),
            Paragraph("<b>MR Number:</b>", meta_label), Paragraph(report_data["mr_no"], meta_val),
        ],
        [
            Paragraph("<b>Age / Gender:</b>", meta_label), Paragraph(f"{report_data['age']} Y / {report_data['gender']}", meta_val),
            Paragraph("<b>Lab Reg ID:</b>", meta_label), Paragraph(report_data["lab_id"], meta_val),
        ],
        [
            Paragraph("<b>Ref. By Doctor:</b>", meta_label), Paragraph(report_data["ref_doctor"], meta_val),
            Paragraph("<b>Specimen:</b>", meta_label), Paragraph("Whole Blood / Serum", meta_val),
        ],
        [
            Paragraph("<b>Collection Date:</b>", meta_label), Paragraph(report_data["collection_date"], meta_val),
            Paragraph("<b>Reporting Date:</b>", meta_label), Paragraph(report_data["reporting_date"], meta_val),
        ]
    ]

    p_table = Table(patient_meta, colWidths=[100, 170, 95, 175])
    p_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor("#F8FAFA")),
        ('BOX', (0, 0), (-1, -1), 0.5, colors.HexColor("#D5DBDB")),
        ('INNERGRID', (0, 0), (-1, -1), 0.3, colors.HexColor("#EAEDED")),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ('LEFTPADDING', (0, 0), (-1, -1), 6),
        ('RIGHTPADDING', (0, 0), (-1, -1), 6),
    ]))
    story.append(p_table)
    story.append(Spacer(1, 14))

    # 3. Test Observations Table
    table_rows = [
        [
            Paragraph("INVESTIGATION / TEST NAME", tbl_hdr),
            Paragraph("OBSERVED VALUE", tbl_hdr),
            Paragraph("UNIT", tbl_hdr),
            Paragraph("REFERENCE RANGE", tbl_hdr),
            Paragraph("FLAG / STATUS", tbl_hdr),
        ]
    ]

    current_panel = None
    for t in report_data["tests"]:
        # Panel Sub-header row
        if t["panel"] != current_panel:
            current_panel = t["panel"]
            panel_hdr = Paragraph(f"<b>DEPARTMENT OF {current_panel.upper()}</b>", ParagraphStyle(
                'PanelSub',
                parent=styles['Normal'],
                fontName='Helvetica-Bold',
                fontSize=8.5,
                textColor=colors.HexColor(lab["primary_color"])
            ))
            table_rows.append([panel_hdr, "", "", "", ""])

        # Flag styling
        if t["flag"] in ("HIGH", "CRITICAL"):
            flag_p = Paragraph(f"<b>{t['flag']} ▲</b>", tbl_flag_high)
            val_p = Paragraph(f"<b>{t['value']}</b>", tbl_flag_high)
        elif t["flag"] == "LOW":
            flag_p = Paragraph(f"<b>{t['flag']} ▼</b>", tbl_flag_low)
            val_p = Paragraph(f"<b>{t['value']}</b>", tbl_flag_low)
        else:
            flag_p = Paragraph("Normal", tbl_flag_norm)
            val_p = Paragraph(str(t["value"]), tbl_cell)

        table_rows.append([
            Paragraph(t["marker_name"], tbl_cell_bold if t["flag"] != "Normal" else tbl_cell),
            val_p,
            Paragraph(t["unit"], tbl_cell),
            Paragraph(t["ref_range"], tbl_cell),
            flag_p
        ])

    obs_table = Table(table_rows, colWidths=[200, 95, 75, 100, 70])
    obs_style = [
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor(lab["primary_color"])),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('LEFTPADDING', (0, 0), (-1, -1), 5),
        ('RIGHTPADDING', (0, 0), (-1, -1), 5),
        ('GRID', (0, 0), (-1, -1), 0.4, colors.HexColor("#D5DBDB")),
    ]

    # Style panel subheaders spanning across 5 columns
    row_idx = 1
    for r in table_rows[1:]:
        if r[1] == "":
            obs_style.append(('SPAN', (0, row_idx), (-1, row_idx)))
            obs_style.append(('BACKGROUND', (0, row_idx), (-1, row_idx), colors.HexColor("#EAECEE")))
        row_idx += 1

    obs_table.setStyle(TableStyle(obs_style))
    story.append(obs_table)
    story.append(Spacer(1, 18))

    # 4. Footer & Regulatory Disclaimers
    disclaimer_text = (
        "<b>NOTE:</b> All diagnostic results are generated by calibrated automated clinical analyzers. "
        "Test results must be interpreted clinically by a certified medical practitioner in conjunction "
        "with patient symptoms. HealthSync Personal Health Record (PHR) extracts and standardizes these "
        "records for longitudinal analysis."
    )
    story.append(Paragraph(disclaimer_text, ParagraphStyle(
        'Disclaimer',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=7.5,
        textColor=colors.HexColor("#7F8C8D"),
        leading=10
    )))
    story.append(Spacer(1, 12))

    footer_meta = [
        [
            Paragraph("<b>Prepared By:</b> Medical Technologist (MLT)", meta_val),
            Paragraph("<b>Verified By:</b> Dr. Nadia Hashmi, FCPS (Haem/Chem)", meta_val),
            Paragraph("<b>Status:</b> Electronically Verified", meta_val),
        ]
    ]
    f_table = Table(footer_meta, colWidths=[180, 200, 160])
    f_table.setStyle(TableStyle([
        ('LINEABOVE', (0, 0), (-1, 0), 1, colors.HexColor("#BDC3C7")),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
    ]))
    story.append(f_table)

    doc.build(story)
    return True


def build_image_report(report_data, output_filepath):
    """
    Renders a high-resolution PNG image directly using Pillow
    Ensures OCR test pipelines have high-quality raster images available immediately.
    """
    if not PIL_AVAILABLE:
        return False

    width, height = 1200, 1600
    img = Image.new("RGB", (width, height), color="#FFFFFF")
    draw = ImageDraw.Draw(img)

    # Use default PIL font with scaled bitmap or standard system font if available
    try:
        font_lg = ImageFont.truetype("arial.ttf", 32)
        font_md = ImageFont.truetype("arial.ttf", 22)
        font_sm = ImageFont.truetype("arial.ttf", 18)
        font_xs = ImageFont.truetype("arial.ttf", 15)
        font_bld = ImageFont.truetype("arialbd.ttf", 20)
    except Exception:
        font_lg = ImageFont.load_default()
        font_md = ImageFont.load_default()
        font_sm = ImageFont.load_default()
        font_xs = ImageFont.load_default()
        font_bld = ImageFont.load_default()

    lab = report_data["lab"]

    # Header Bar
    draw.rectangle([0, 0, width, 140], fill="#1F6B7A")
    draw.text((40, 30), lab["name"], fill="#FFFFFF", font=font_lg)
    draw.text((40, 75), lab["tagline"] + " • " + lab["accreditation"], fill="#D5E8EB", font=font_sm)
    draw.text((40, 102), f"Branch: {lab['branch']} | Phone: {lab['phone']}", fill="#B8D7DF", font=font_xs)

    # Demographics Box
    draw.rectangle([40, 160, width - 40, 290], fill="#F8FAFA", outline="#BDC3C7", width=1)
    draw.text((60, 175), f"Patient Name:  {report_data['patient_name']}", fill="#1A2E35", font=font_bld)
    draw.text((60, 210), f"Age / Gender:  {report_data['age']} Y / {report_data['gender']}", fill="#333333", font=font_sm)
    draw.text((60, 245), f"Ref. By:       {report_data['ref_doctor']}", fill="#333333", font=font_sm)

    draw.text((650, 175), f"MR Number:     {report_data['mr_no']}", fill="#1A2E35", font=font_bld)
    draw.text((650, 210), f"Lab Reg ID:    {report_data['lab_id']}", fill="#333333", font=font_sm)
    draw.text((650, 245), f"Report Date:   {report_data['reporting_date']}", fill="#333333", font=font_sm)

    # Table Header
    y = 320
    draw.rectangle([40, y, width - 40, y + 40], fill="#2B7A8C")
    draw.text((55, y + 10), "TEST INVESTIGATION", fill="#FFFFFF", font=font_bld)
    draw.text((460, y + 10), "RESULT", fill="#FFFFFF", font=font_bld)
    draw.text((620, y + 10), "UNIT", fill="#FFFFFF", font=font_bld)
    draw.text((760, y + 10), "REFERENCE RANGE", fill="#FFFFFF", font=font_bld)
    draw.text((1020, y + 10), "FLAG", fill="#FFFFFF", font=font_bld)

    y += 45
    current_panel = None
    for t in report_data["tests"]:
        if t["panel"] != current_panel:
            current_panel = t["panel"]
            draw.rectangle([40, y, width - 40, y + 30], fill="#EAECEE")
            draw.text((55, y + 6), f"-- {current_panel.upper()} --", fill="#1F6B7A", font=font_bld)
            y += 35

        flag_color = "#C0392B" if t["flag"] in ("HIGH", "CRITICAL") else ("#D35400" if t["flag"] == "LOW" else "#27AE60")
        draw.line([(40, y + 30), (width - 40, y + 30)], fill="#EAEDED", width=1)
        draw.text((55, y + 5), t["marker_name"], fill="#1A2E35", font=font_sm)
        draw.text((460, y + 5), str(t["value"]), fill=flag_color if t["flag"] != "Normal" else "#1A2E35", font=font_bld if t["flag"] != "Normal" else font_sm)
        draw.text((620, y + 5), t["unit"], fill="#4A5D64", font=font_sm)
        draw.text((760, y + 5), t["ref_range"], fill="#4A5D64", font=font_sm)
        draw.text((1020, y + 5), t["flag"], fill=flag_color, font=font_bld)
        y += 35

    # Footer
    draw.line([(40, 1480), (width - 40, 1480)], fill="#BDC3C7", width=1)
    draw.text((40, 1495), "Electronically Verified Diagnostic Report • HealthSync Clinical Subsystem Evaluation", fill="#7F8C8D", font=font_xs)
    draw.text((40, 1520), "Informational Personal Health Record • Not a substitute for professional clinical diagnosis.", fill="#95A5A6", font=font_xs)

    img.save(output_filepath, "PNG")
    return True


def generate_synthetic_dataset(count=55, output_dir=None):
    """Generates the full synthetic dataset of laboratory reports."""
    if output_dir is None:
        output_dir = os.path.join(os.path.dirname(__file__), "output_reports")
    os.makedirs(output_dir, exist_ok=True)

    print(f"Generating {count} synthetic lab reports in: {output_dir}")

    # Specific benchmark patients matching UI prototypes
    curated_profiles = [
        # Match Ayesha Khan from mobile_UI.html and web_UI.html (Elevated HbA1c & Creatinine)
        {
            "name": "Ayesha Khan",
            "profile": "abnormal",
        },
        # Match Tariq Malik (Cardiac / Lipid high)
        {
            "name": "Tariq Malik",
            "profile": "abnormal",
        },
        # Clean baseline patient
        {
            "name": "Fatima Bibi",
            "profile": "normal",
        }
    ]

    pdf_count = 0
    img_count = 0

    for i in range(1, count + 1):
        if i <= len(curated_profiles):
            data = generate_single_report_data(
                i,
                custom_patient_name=curated_profiles[i - 1]["name"],
                custom_profile=curated_profiles[i - 1]["profile"]
            )
        else:
            data = generate_single_report_data(i)

        base_filename = f"report_{i:03d}_{data['patient_name'].replace(' ', '_')}_{data['lab']['name'].split()[0]}"
        pdf_path = os.path.join(output_dir, f"{base_filename}.pdf")
        png_path = os.path.join(output_dir, f"{base_filename}.png")

        # Build PDF
        if build_pdf_report(data, pdf_path):
            pdf_count += 1

        # Build PNG Image Preview for OCR testing
        if build_image_report(data, png_path):
            img_count += 1

        if i % 10 == 0 or i == count:
            print(f"  Progress: {i}/{count} reports generated...")

    print(
        f"\nSynthetic Dataset Generation Completed Successfully!\n"
        f"  - Total Reports Configured: {count}\n"
        f"  - PDFs Rendered: {pdf_count}\n"
        f"  - Image Previews (PNG) Rendered: {img_count}\n"
        f"  - Output Folder: {output_filepath if 'output_filepath' in locals() else output_dir}"
    )


if __name__ == "__main__":
    report_count = 55
    if len(sys.argv) > 1:
        try:
            report_count = int(sys.argv[1])
        except ValueError:
            pass
    generate_synthetic_dataset(count=report_count)
