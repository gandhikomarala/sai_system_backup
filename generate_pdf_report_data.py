import os
import sys
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.lib.units import inch
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image, HRFlowable
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT, TA_JUSTIFY
from PIL import Image as PILImage

def build_pdf(pdf_path, img1_path, img2_path):
    doc = SimpleDocTemplate(
        pdf_path,
        pagesize=letter,
        leftMargin=36,
        rightMargin=36,
        topMargin=36,
        bottomMargin=36
    )

    styles = getSampleStyleSheet()

    # Theme palette
    primary_color = colors.HexColor("#0F172A")    # Deep Navy
    teal_color = colors.HexColor("#00A896")       # Vibrant Teal
    green_color = colors.HexColor("#10B981")      # Emerald Green
    amber_color = colors.HexColor("#D97706")      # Amber Warning
    dark_gray = colors.HexColor("#334155")        # Slate Text
    light_bg = colors.HexColor("#F8FAFC")         # Light Background
    border_color = colors.HexColor("#E2E8F0")     # Border Gray

    title_style = ParagraphStyle(
        'DocTitle',
        parent=styles['Heading1'],
        fontName='Helvetica-Bold',
        fontSize=22,
        leading=26,
        textColor=primary_color,
        alignment=TA_LEFT,
        spaceAfter=4
    )

    subtitle_style = ParagraphStyle(
        'DocSubTitle',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=11,
        leading=15,
        textColor=teal_color,
        alignment=TA_LEFT,
        spaceAfter=15
    )

    h1_style = ParagraphStyle(
        'SectionH1',
        parent=styles['Heading2'],
        fontName='Helvetica-Bold',
        fontSize=14,
        leading=18,
        textColor=primary_color,
        spaceBefore=14,
        spaceAfter=6
    )

    body_style = ParagraphStyle(
        'BodyTextCustom',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=10,
        leading=14,
        textColor=dark_gray,
        spaceAfter=8
    )

    body_bold = ParagraphStyle(
        'BodyBoldCustom',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=10,
        leading=14,
        textColor=primary_color,
        spaceAfter=8
    )

    callout_style = ParagraphStyle(
        'CalloutText',
        parent=styles['Normal'],
        fontName='Helvetica-Oblique',
        fontSize=9.5,
        leading=13.5,
        textColor=dark_gray
    )

    caption_style = ParagraphStyle(
        'ImageCaption',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=9,
        leading=12,
        textColor=primary_color,
        alignment=TA_CENTER,
        spaceBefore=4,
        spaceAfter=12
    )

    story = []

    # 1. Header Banner
    header_table_data = [
        [
            Paragraph("<b>TASK QUALITY CONTROL & VERIFICATION REPORT</b>", title_style),
            Paragraph("<font color='#10B981'><b>STATUS: READY TO SUBMIT</b></font>", ParagraphStyle('HeaderStatus', fontName='Helvetica-Bold', fontSize=10, leading=14, alignment=TA_RIGHT))
        ],
        [
            Paragraph("<b>Task Name:</b> task_data (recover-pnpm-ndjson-telemetry-python-linkage) | <b>Path:</b> C:\\Users\\balas\\OneDrive\\Documents\\task1\\task_data", subtitle_style),
            Paragraph("<b>Date:</b> August 9, 2026", ParagraphStyle('HeaderDate', fontName='Helvetica', fontSize=10, leading=14, alignment=TA_RIGHT, textColor=dark_gray))
        ]
    ]
    header_table = Table(header_table_data, colWidths=[420, 120])
    header_table.setStyle(TableStyle([
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('BOTTOMPADDING', (0,0), (-1,-1), 0),
        ('TOPPADDING', (0,0), (-1,-1), 0),
    ]))
    story.append(header_table)
    story.append(HRFlowable(width="100%", thickness=2, color=teal_color, spaceBefore=4, spaceAfter=14))

    # 2. Executive Summary Metrics Grid
    summary_data = [
        [
            Paragraph("<font size=14 color='#10B981'><b>100 / 100</b></font><br/><font size=8 color='#64748B'>COMPLIANCE RATING</font>", ParagraphStyle('Metric1', alignment=TA_CENTER)),
            Paragraph("<font size=14 color='#10B981'><b>130 / 130</b></font><br/><font size=8 color='#64748B'>CHECKS PASSED</font>", ParagraphStyle('Metric2', alignment=TA_CENTER)),
            Paragraph("<font size=14 color='#10B981'><b>1.000 (100%)</b></font><br/><font size=8 color='#64748B'>ORACLE REWARD SCORE</font>", ParagraphStyle('Metric3', alignment=TA_CENTER)),
            Paragraph("<font size=14 color='#D97706'><b>AWAITED</b></font><br/><font size=8 color='#64748B'>AI AGENT EVALUATION</font>", ParagraphStyle('Metric4', alignment=TA_CENTER))
        ]
    ]
    summary_table = Table(summary_data, colWidths=[135, 135, 135, 135])
    summary_table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), light_bg),
        ('BOX', (0,0), (-1,-1), 1, border_color),
        ('INNERGRID', (0,0), (-1,-1), 1, border_color),
        ('ALIGN', (0,0), (-1,-1), 'CENTER'),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('TOPPADDING', (0,0), (-1,-1), 10),
        ('BOTTOMPADDING', (0,0), (-1,-1), 10),
    ]))
    story.append(summary_table)
    story.append(Spacer(1, 14))

    # 3. Overview & Executive Summary Paragraphs
    story.append(Paragraph("1. Executive Summary", h1_style))
    exec_text = (
        "This report details the formal quality control (QC), build validation, compliance auditing, and oracle verification results for "
        "<b><code>task_data</code> (<code>recover-pnpm-ndjson-telemetry-python-linkage</code>)</b> located at "
        "<code>C:\\Users\\balas\\OneDrive\\Documents\\task1\\task_data</code>. "
        "The task involves implementing a streaming Python record linkage module in <code>/app/telemetry_linkage.py</code> to recover and "
        "aggregate pnpm install telemetry events from compressed, rotated NDJSON log shards, handling deduplication, anomaly logging, and schema verification.<br/><br/>"
        "<b>Key Highlights:</b><br/>"
        "• <b>Compliance Audit:</b> Achieved a perfect score of <b>100 / 100</b> with <b>130 out of 130 compliance checks passed</b>, 0 warnings, and 0 high-severity issues.<br/>"
        "• <b>Oracle Solver Execution:</b> Successfully passed 1/1 evaluation trial in <b>24 seconds</b>, achieving a <b>Reward Score of 1.000</b>.<br/>"
        "• <b>AI Agent Benchmarking Status:</b> Multi-model AI agent benchmarking (GPT-5.6 / Claude Opus 5) is currently <b>awaited/blocked</b> due to <b>AI API key quota exhaustion</b>. All task components, Python linkage modules, and Pytest verification suites are 100% compliant and ready for execution."
    )
    story.append(Paragraph(exec_text, body_style))
    story.append(Spacer(1, 10))

    # 4. Task Metadata Table
    story.append(Paragraph("2. Task Specifications & Environment Configuration", h1_style))
    meta_data = [
        [Paragraph("<b>Parameter</b>", body_bold), Paragraph("<b>Specification / Value</b>", body_bold)],
        [Paragraph("Task Identifier", body_style), Paragraph("<code>task_data</code> (<code>security-bench/task_data</code>)", body_style)],
        [Paragraph("Task Display Name", body_style), Paragraph("Recover pnpm NDJSON Telemetry Python Linkage (<code>recover-pnpm-ndjson-telemetry-python-linkage</code>)", body_style)],
        [Paragraph("Category & Subcategory", body_style), Paragraph("Software / Systems", body_style)],
        [Paragraph("Difficulty Tier", body_style), Paragraph("Frontier (Estimated Expert Time: 2 Hours)", body_style)],
        [Paragraph("Primary Languages", body_style), Paragraph("Python, Bash", body_style)],
        [Paragraph("Key Technologies", body_style), Paragraph("Python Telemetry Linkage, Gzip NDJSON Shards, Stream Processing, Record Deduplication", body_style)],
        [Paragraph("Verifier Environment", body_style), Paragraph("Timeout: 600s | Mode: Separate | Network: Public", body_style)],
        [Paragraph("Resource Allocation", body_style), Paragraph("2 CPUs | 4096 MB RAM | 10240 MB Storage", body_style)]
    ]
    meta_table = Table(meta_data, colWidths=[160, 380])
    meta_table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (1,0), colors.HexColor("#F1F5F9")),
        ('GRID', (0,0), (-1,-1), 0.5, border_color),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('TOPPADDING', (0,0), (-1,-1), 5),
        ('BOTTOMPADDING', (0,0), (-1,-1), 5),
    ]))
    story.append(meta_table)
    story.append(Spacer(1, 14))

    # 5. Quality Control & Audit Findings Section with Embedded Screenshot 1
    story.append(Paragraph("3. Quality Control (QC) & Compliance Audit Results", h1_style))
    qc_intro = (
        "The task archive <code>task_data.zip</code> was audited using the <b>Terminus 3 Auditor & Tooling Engine</b> "
        "(backed by a 127-check compliance validation rule engine). All required task structure files, container setups, "
        "and verification scripts passed cleanly."
    )
    story.append(Paragraph(qc_intro, body_style))

    # Screenshot 1 processing
    if os.path.exists(img1_path):
        img1_pil = PILImage.open(img1_path)
        w, h = img1_pil.size
        target_w = 540
        target_h = int(h * (target_w / float(w)))
        story.append(Spacer(1, 4))
        story.append(Image(img1_path, width=target_w, height=target_h))
        story.append(Paragraph("<b>Figure 1:</b> Terminus 3 Compliance Audit Result — 100/100 Rating (130 Checks Passed, 0 Errors, Ready to Submit)", caption_style))

    qc_details = [
        [Paragraph("<b>Audit Component</b>", body_bold), Paragraph("<b>Verification Status</b>", body_bold), Paragraph("<b>Details / File Verified</b>", body_bold)],
        [Paragraph("Task Configuration", body_style), Paragraph("<font color='#10B981'><b>PASSED</b></font>", body_style), Paragraph("<code>task.toml</code> found & Terminus 3 schema compliant", body_style)],
        [Paragraph("Task Instruction", body_style), Paragraph("<font color='#10B981'><b>PASSED</b></font>", body_style), Paragraph("<code>instruction.md</code> valid with detailed streaming linkage specs", body_style)],
        [Paragraph("Environment Dockerfile", body_style), Paragraph("<font color='#10B981'><b>PASSED</b></font>", body_style), Paragraph("<code>environment/Dockerfile</code> clean container build", body_style)],
        [Paragraph("Oracle Solution Script", body_style), Paragraph("<font color='#10B981'><b>PASSED</b></font>", body_style), Paragraph("<code>solution/solve.sh</code> executable & verified", body_style)],
        [Paragraph("Test Container Dockerfile", body_style), Paragraph("<font color='#10B981'><b>PASSED</b></font>", body_style), Paragraph("<code>tests/Dockerfile</code> environment verified", body_style)],
        [Paragraph("Test Suite Harness", body_style), Paragraph("<font color='#10B981'><b>PASSED</b></font>", body_style), Paragraph("<code>tests/test.sh</code> & <code>test_outputs.py</code> verified", body_style)]
    ]
    qc_table = Table(qc_details, colWidths=[150, 100, 290])
    qc_table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#F1F5F9")),
        ('GRID', (0,0), (-1,-1), 0.5, border_color),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('TOPPADDING', (0,0), (-1,-1), 5),
        ('BOTTOMPADDING', (0,0), (-1,-1), 5),
    ]))
    story.append(qc_table)
    story.append(Spacer(1, 14))

    # 6. Oracle Execution Results & Embedded Screenshot 2
    story.append(Paragraph("4. Oracle Solution Execution & Verification Results", h1_style))
    oracle_text = (
        "The reference oracle solver was executed against the task environment using the <code>adhoc • oracle</code> runner. "
        "The oracle solution completed the <code>telemetry_linkage.py</code> module, successfully reading gzip NDJSON log shards, "
        "deduplicating stage records, computing per-session metrics, writing anomaly logs, and passing all pytest assertion benchmarks."
    )
    story.append(Paragraph(oracle_text, body_style))

    if os.path.exists(img2_path):
        img2_pil = PILImage.open(img2_path)
        w, h = img2_pil.size
        target_w = 540
        target_h = int(h * (target_w / float(w)))
        story.append(Spacer(1, 4))
        story.append(Image(img2_path, width=target_w, height=target_h))
        story.append(Paragraph("<b>Figure 2:</b> Oracle Execution Terminal Output — 1/1 Trial Passed, Reward 1.000 (Runtime: 24s)", caption_style))

    oracle_summary_data = [
        [Paragraph("<b>Metric</b>", body_bold), Paragraph("<b>Result</b>", body_bold), Paragraph("<b>Target / Threshold</b>", body_bold)],
        [Paragraph("Completed Trials", body_style), Paragraph("1 / 1", body_style), Paragraph("1 Trial Minimum", body_style)],
        [Paragraph("Exceptions / Failures", body_style), Paragraph("<font color='#10B981'><b>0</b></font>", body_style), Paragraph("0 Exceptions", body_style)],
        [Paragraph("Mean Score", body_style), Paragraph("<font color='#10B981'><b>1.000</b></font>", body_style), Paragraph("1.000 (100% Success)", body_style)],
        [Paragraph("Final Reward", body_style), Paragraph("<font color='#10B981'><b>1.0</b></font>", body_style), Paragraph("1.0 Reward", body_style)],
        [Paragraph("Total Execution Runtime", body_style), Paragraph("24 seconds", body_style), Paragraph("< 600 seconds (Timeout)", body_style)],
        [Paragraph("Result Artifact", body_style), Paragraph("<code>jobs/2026-08-08__17-30-40/result.json</code>", body_style), Paragraph("Verified & Written", body_style)]
    ]
    oracle_table = Table(oracle_summary_data, colWidths=[150, 180, 210])
    oracle_table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#F1F5F9")),
        ('GRID', (0,0), (-1,-1), 0.5, border_color),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('TOPPADDING', (0,0), (-1,-1), 5),
        ('BOTTOMPADDING', (0,0), (-1,-1), 5),
    ]))
    story.append(oracle_table)
    story.append(Spacer(1, 14))

    # 7. AI Agent Evaluation Blocker & Status Section
    story.append(Paragraph("5. AI Agent Benchmark Evaluation Status & Blocker Analysis", h1_style))
    ai_status_text = (
        "<b>Current Status: AWAITED / PENDING</b><br/>"
        "While the task passed all pre-flight compliance audits (100/100) and oracle functional tests (Reward: 1.0), "
        "the automated multi-model AI agent benchmarking run (evaluating model pass@1 performance across frontier LLMs such as "
        "<code>@openai/gpt-5.6</code> and <code>@anthropic/claude-opus-5</code>) could <b>not be completed</b> due to a temporary blocker:"
    )
    story.append(Paragraph(ai_status_text, body_style))

    # Callout Box for AI API Exhaustion
    blocker_box_data = [
        [
            Paragraph(
                "<b>⚠️ BLOCKER CAUSE: AI API KEYS / QUOTA EXHAUSTION</b><br/>"
                "The benchmarking run requested 5 pass@1 evaluation attempts per model (<code>-k 5</code>). "
                "During execution, the underlying API endpoints for OpenAI and Anthropic returned rate-limit / zero-credit "
                "quota errors (API keys depleted). As a result, agent evaluation trials could not spawn agent sessions.<br/><br/>"
                "<b>Impact:</b> No code changes or task fixes are required. The task structure, Python telemetry linkage module, and Pytest verification suites are 100% sound. "
                "As soon as API keys/credits are replenished, the benchmark command can be executed immediately.",
                callout_style
            )
        ]
    ]
    blocker_table = Table(blocker_box_data, colWidths=[540])
    blocker_table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#FEF3C7")),
        ('BOX', (0,0), (-1,-1), 1, colors.HexColor("#F59E0B")),
        ('TOPPADDING', (0,0), (-1,-1), 10),
        ('BOTTOMPADDING', (0,0), (-1,-1), 10),
        ('LEFTPADDING', (0,0), (-1,-1), 12),
        ('RIGHTPADDING', (0,0), (-1,-1), 12),
    ]))
    story.append(blocker_table)
    story.append(Spacer(1, 14))

    # 8. Conclusion & Action Items
    story.append(Paragraph("6. Conclusion & Next Steps", h1_style))
    conclusion_text = (
        "<b>Conclusion:</b><br/>"
        "Task <code>task_data</code> (<code>recover-pnpm-ndjson-telemetry-python-linkage</code>) is fully built, compliant, and verified. "
        "It satisfies all quality requirements, passes 130/130 structural checks, and receives full 1.0 reward from the oracle solver.<br/><br/>"
        "<b>Recommended Action Plan:</b><br/>"
        "1. <b>API Quota Renewal:</b> Update API keys or top up API account credits for OpenAI / Anthropic.<br/>"
        "2. <b>Resume Agent Benchmark:</b> Re-run the benchmark command:<br/>"
        "   <code>stb harbor run -m @openai/gpt-5.6 -p task_data -k 5</code><br/>"
        "   <code>stb harbor run -m @anthropic/claude-opus-5 -p task_data -k 5</code><br/>"
        "3. <b>Final Submission:</b> Upon recording pass@1 scores, submit the task to the production repository."
    )
    story.append(Paragraph(conclusion_text, body_style))
    story.append(Spacer(1, 14))

    # Footer signature line
    story.append(HRFlowable(width="100%", thickness=1, color=border_color, spaceBefore=10, spaceAfter=8))
    footer_text = Paragraph("Report generated automatically by Antigravity AI Auditor • Task: task_data • Location: C:\\Users\\balas\\OneDrive\\Documents\\task1\\task_data", ParagraphStyle('FooterText', fontName='Helvetica', fontSize=8, leading=10, textColor=colors.HexColor("#94A3B8"), alignment=TA_CENTER))
    story.append(footer_text)

    # Build PDF
    doc.build(story)
    print(f"PDF successfully generated at: {pdf_path}")

if __name__ == '__main__':
    pdf_out = r"C:\Users\balas\Downloads\Task_Data_QC_and_Evaluation_Report.pdf"
    img1 = r"C:\Users\balas\.gemini\antigravity\brain\d4c50ef1-c4ea-464a-8ecf-bcf8404f8ae1\.user_uploaded\media_1786215115853.png"
    img2 = r"C:\Users\balas\.gemini\antigravity\brain\d4c50ef1-c4ea-464a-8ecf-bcf8404f8ae1\.user_uploaded\media_1786215151687.png"

    build_pdf(pdf_out, img1, img2)
