import docx
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls

def set_cell_background(cell, fill_hex):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>')
    tcPr.append(shd)

def set_cell_margins(cell, top=100, bottom=100, left=150, right=150):
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = parse_xml(f'''
        <w:tcMar {nsdecls("w")}>
            <w:top w:w="{top}" w:type="dxa"/>
            <w:bottom w:w="{bottom}" w:type="dxa"/>
            <w:left w:w="{left}" w:type="dxa"/>
            <w:right w:w="{right}" w:type="dxa"/>
        </w:tcMar>
    ''')
    tcPr.append(tcMar)

def add_heading_styled(doc, text, level):
    p = doc.add_heading(level=level)
    run = p.add_run(text)
    if level == 1:
        run.font.name = 'Arial'
        run.font.size = Pt(18)
        run.font.bold = True
        run.font.color.rgb = RGBColor(27, 54, 93)  # Dark Blue
        p.paragraph_format.space_before = Pt(16)
        p.paragraph_format.space_after = Pt(6)
    elif level == 2:
        run.font.name = 'Arial'
        run.font.size = Pt(14)
        run.font.bold = True
        run.font.color.rgb = RGBColor(0, 102, 153)  # Medium Blue
        p.paragraph_format.space_before = Pt(12)
        p.paragraph_format.space_after = Pt(4)
    elif level == 3:
        run.font.name = 'Arial'
        run.font.size = Pt(12)
        run.font.bold = True
        run.font.color.rgb = RGBColor(51, 51, 51)  # Dark Gray
        p.paragraph_format.space_before = Pt(8)
        p.paragraph_format.space_after = Pt(2)
    return p

def add_paragraph_styled(doc, text="", space_after=6, bold=False):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.line_spacing = 1.15
    if text:
        run = p.add_run(text)
        run.font.name = 'Calibri'
        run.font.size = Pt(11)
        run.font.color.rgb = RGBColor(34, 34, 34)
        if bold:
            run.font.bold = True
    return p

def add_bullet_styled(doc, bold_prefix, text):
    p = doc.add_paragraph(style='List Bullet')
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.line_spacing = 1.15
    
    r_bold = p.add_run(bold_prefix)
    r_bold.font.name = 'Calibri'
    r_bold.font.size = Pt(11)
    r_bold.font.bold = True
    r_bold.font.color.rgb = RGBColor(27, 54, 93)

    r_text = p.add_run(text)
    r_text.font.name = 'Calibri'
    r_text.font.size = Pt(11)
    r_text.font.color.rgb = RGBColor(34, 34, 34)
    return p

def add_code_block(doc, code_text):
    table = doc.add_table(rows=1, cols=1)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    cell = table.cell(0, 0)
    set_cell_background(cell, "F4F6F9")
    set_cell_margins(cell, top=140, bottom=140, left=200, right=200)
    
    p = cell.paragraphs[0]
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(4)
    run = p.add_run(code_text)
    run.font.name = 'Consolas'
    run.font.size = Pt(9.5)
    run.font.color.rgb = RGBColor(30, 30, 30)

doc = docx.Document()

# Page Margins
sections = doc.sections
for section in sections:
    section.top_margin = Inches(1.0)
    section.bottom_margin = Inches(1.0)
    section.left_margin = Inches(1.0)
    section.right_margin = Inches(1.0)

# Document Title
title_p = doc.add_paragraph()
title_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
title_p.paragraph_format.space_after = Pt(2)
title_run = title_p.add_run("ML Frontier Energy Forecasting System")
title_run.font.name = 'Arial'
title_run.font.size = Pt(24)
title_run.font.bold = True
title_run.font.color.rgb = RGBColor(27, 54, 93)

sub_p = doc.add_paragraph()
sub_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
sub_p.paragraph_format.space_after = Pt(20)
sub_run = sub_p.add_run("Technical Documentation & Preprocessing / Forecasting Pipeline Specification")
sub_run.font.name = 'Arial'
sub_run.font.size = Pt(14)
sub_run.font.color.rgb = RGBColor(100, 100, 100)

# Divider line
p_div = doc.add_paragraph()
p_div.paragraph_format.space_after = Pt(18)
r_div = p_div.add_run("_________________________________________________________________________________")
r_div.font.color.rgb = RGBColor(0, 102, 153)

# 1. Problem Statement
add_heading_styled(doc, "1. Problem Statement", level=1)

add_heading_styled(doc, "Business Context", level=2)
add_paragraph_styled(doc, "Smart grid management, facility operations, and energy utility providers rely on accurate hourly building energy consumption forecasting. Raw energy datasets exported from legacy IoT sensors, smart meters, and facility tools contain significant formatting inconsistencies, unit variations, corrupted numbers, missing values, and duplicate readings:")

add_bullet_styled(doc, "Multi-Format Timestamps: ", "Readings come in 5 distinct string formats (epoch seconds, ISO-8601 Z, YYYY-MM-DD HH:MM:SS, DD/MM/YYYY HH:MM, Mon DD, YYYY HH:MM) that must all normalize to UTC epoch integer seconds.")
add_bullet_styled(doc, "Unit Variations & Suffixes: ", "Temperature measurements mix Celsius and Fahrenheit (F suffix). Humidity values mix 0-1 decimals and 0-100 percentages (% or pct suffix). Occupancy counts contain text suffixes ('people'). Energy consumption contains unit suffixes ('kWh').")
add_bullet_styled(doc, "Number Formatting Ambiguities: ", "Values mix US comma-separated thousands with European dot-separated thousands, apostrophes, scientific notation, and comma decimal separators.")
add_bullet_styled(doc, "Missing Data Handling: ", "Missing sentinel strings (N/A, NA, null, -, missing, NaN, unknown, empty) require strict handling: target NaNs must be dropped, while feature NaNs (temperature, humidity) must be imputed using per-building medians.")

add_heading_styled(doc, "Technical Context", level=2)
add_paragraph_styled(doc, "The objective is to clean the raw energy dataset located at /app/data/energy.csv, construct 11 exact time-series and environmental features, perform a 80/20 chronological train/test split, train a RandomForestRegressor model, and generate two exact artifacts under /app/output:")
add_bullet_styled(doc, "/app/output/metrics.json: ", "JSON file containing exact metrics (rmse, mae, r2 rounded to 4 decimal places) and row counters (total_train, total_test, total_rows, duplicates_removed, dropped_target, imputed_temp, imputed_humidity).")
add_bullet_styled(doc, "/app/output/predictions.csv: ", "CSV file containing header epoch,building_id,predicted_consumption with predictions formatted to 2 decimal places, sorted by epoch then building_id ascending.")

# 2. Requirements
add_heading_styled(doc, "2. Requirement Details", level=1)

add_heading_styled(doc, "A. Data Cleaning & Parsing Rules", level=2)
add_bullet_styled(doc, "Timestamp Normalization: ", "Parses 5 formats into integer UTC epoch seconds. Unparseable rows are dropped.")
add_bullet_styled(doc, "Temperature Normalization: ", "Converts Fahrenheit (F suffix) using (F - 32) * 5/9 to Celsius. Comma decimal separators converted to dots. Default is Celsius.")
add_bullet_styled(doc, "Humidity Normalization: ", "Converts percentages (% or pct suffix, or raw value > 1.0) by dividing by 100 into 0..1 range.")
add_bullet_styled(doc, "Occupancy Cleaning: ", "Strips 'people' suffix. Missing values converted to 0.")
add_bullet_styled(doc, "Target Consumption Parsing: ", "Strips 'kWh', handles scientific notation, thousands separators, and European decimals (right-most dot/comma is decimal). Rows with unparseable target are DROPPED (never imputed).")
add_bullet_styled(doc, "Deduplication: ", "Identifies duplicate (building_id, timestamp) pairs and keeps only the FIRST occurrence.")
add_bullet_styled(doc, "Per-Building Imputation: ", "Fills missing temperature_c and humidity with non-missing median calculated PER BUILDING prior to imputation.")

add_heading_styled(doc, "B. Feature Engineering (Exact Order)", level=2)
add_paragraph_styled(doc, "11 features are created in this exact sequence:")
add_bullet_styled(doc, "1-2. Hour Cyclical: ", "sin(2 * pi * hour / 24), cos(2 * pi * hour / 24)")
add_bullet_styled(doc, "3-4. Weekday Cyclical: ", "sin(2 * pi * weekday / 7), cos(2 * pi * weekday / 7) [Monday = 0]")
add_bullet_styled(doc, "5. Weekend Flag: ", "1 for Saturday/Sunday, 0 otherwise")
add_bullet_styled(doc, "6-7. Month Cyclical: ", "sin(2 * pi * month / 12), cos(2 * pi * month / 12) [January = 1]")
add_bullet_styled(doc, "8-10. Environmental & Activity: ", "temperature_c, humidity, occupancy")
add_bullet_styled(doc, "11. Building Code Encoding: ", "Numeric encoding B001=0, B002=1, B003=2, B004=3, B005=4")

add_heading_styled(doc, "C. Modeling & Train/Test Split", level=2)
add_bullet_styled(doc, "Chronological Split: ", "Sort rows by timestamp ascending. First 80% forms training set; remaining 20% forms test set.")
add_bullet_styled(doc, "Model Specifications: ", "RandomForestRegressor(n_estimators=250, max_depth=10, min_samples_leaf=2, random_state=42, n_jobs=1).")

# 3. Solution Explanation
add_heading_styled(doc, "3. Solution Explanation & Architecture", level=1)
add_paragraph_styled(doc, "The preprocessing pipeline executes a multi-stage deterministic ETL flow:")
add_code_block(doc, """Raw CSV (/app/data/energy.csv)
   │
   ├──> 1. Missing String Normalization (N/A, NA, null, -, missing, NaN -> NaN)
   ├──> 2. Target Parsing (Strip kWh, format numbers, drop missing target rows)
   ├──> 3. Timestamp Normalization (5 format handlers -> UTC Epoch seconds, drop invalid)
   ├──> 4. Deduplication (Keep first per [building_id, timestamp])
   ├──> 5. Feature Cleaning (F->C temperature, % -> decimal humidity, occupancy -> 0)
   ├──> 6. Per-Building Median Imputation (Calculate medians first, then impute NaNs)
   ├──> 7. Cyclical Time Feature Engineering (Hour, Weekday, Weekend, Month, Building ID)
   ├──> 8. Chronological Sort & 80/20 Train/Test Split
   ├──> 9. RandomForestRegressor Fit & Prediction
   └──> 10. Output Artifact Generation (/app/output/metrics.json & predictions.csv)""")

# 4. Tech Stack
add_heading_styled(doc, "4. Tech Stack Used", level=1)

table_tech = doc.add_table(rows=5, cols=2)
table_tech.alignment = WD_TABLE_ALIGNMENT.CENTER
headers = ["Category", "Technology / Specification"]
for i, h in enumerate(headers):
    cell = table_tech.cell(0, i)
    set_cell_background(cell, "1B365D")
    p = cell.paragraphs[0]
    r = p.add_run(h)
    r.font.name = 'Arial'
    r.font.size = Pt(10.5)
    r.font.bold = True
    r.font.color.rgb = RGBColor(255, 255, 255)

tech_data = [
    ("Programming Language", "Python 3.10+"),
    ("Data Manipulation", "pandas, numpy"),
    ("Machine Learning", "scikit-learn (RandomForestRegressor)"),
    ("Output File Formats", "JSON (metrics.json), CSV (predictions.csv) with trailing newlines")
]

for row_idx, (cat, val) in enumerate(tech_data, start=1):
    cell_cat = table_tech.cell(row_idx, 0)
    cell_val = table_tech.cell(row_idx, 1)
    if row_idx % 2 == 1:
        set_cell_background(cell_cat, "F4F6F9")
        set_cell_background(cell_val, "F4F6F9")
    set_cell_margins(cell_cat, top=80, bottom=80, left=120, right=120)
    set_cell_margins(cell_val, top=80, bottom=80, left=120, right=120)
    
    p0 = cell_cat.paragraphs[0]
    r0 = p0.add_run(cat)
    r0.font.name = 'Calibri'
    r0.font.size = Pt(10)
    r0.font.bold = True
    
    p1 = cell_val.paragraphs[0]
    r1 = p1.add_run(val)
    r1.font.name = 'Calibri'
    r1.font.size = Pt(10)

# 5. Input / Output Examples
add_heading_styled(doc, "5. Input / Output Examples", level=1)

add_heading_styled(doc, "Example Output 1: /app/output/metrics.json", level=2)
add_code_block(doc, """{
  "rmse": 19.8554,
  "mae": 13.8297,
  "r2": 0.8962,
  "total_train": 233,
  "total_test": 59,
  "total_rows": 292,
  "duplicates_removed": 19,
  "dropped_target": 9,
  "imputed_temp": 21,
  "imputed_humidity": 15
}""")

add_heading_styled(doc, "Example Output 2: /app/output/predictions.csv", level=2)
add_code_block(doc, """epoch,building_id,predicted_consumption
1704067200,B001,142.35
1704067200,B002,98.50
1704070800,B001,145.10
1704070800,B003,210.75""")

# 6. Testing Details
add_heading_styled(doc, "6. Testing Details & Validation Scenarios", level=1)

add_heading_styled(doc, "Validation Scenarios", level=2)
add_bullet_styled(doc, "Positive Scenarios: ", "All 5 timestamp formats parsed cleanly into UTC epoch seconds. Fahrenheit temperatures converted to Celsius. Percentage humidities converted to fractions. Deduplication keeps first occurrence. Model metrics match expected values (RMSE=19.8554, MAE=13.8297, R2=0.8962).")
add_bullet_styled(doc, "Negative Scenarios: ", "Unparseable timestamp rows are dropped. Unparseable consumption rows are dropped (never imputed). Missing occupancy defaults to 0. Invalid text strings (N/A, missing, NaN) parsed as NaNs.")
add_bullet_styled(doc, "Boundary Scenarios: ", "Humidity values > 1.0 treated as percentages regardless of suffix. European numbers with right-most comma/dot decimals parsed correctly. Predictions formatted to exactly 2 decimal places. Both output files end with trailing newlines.")

# 7. Edge Cases Covered
add_heading_styled(doc, "7. Edge Cases Covered", level=1)
add_bullet_styled(doc, "Implicit Percentage Humidity: ", "Values above 1.0 without % suffix (e.g. 75.0) treated as percentage and divided by 100.")
add_bullet_styled(doc, "European Number Decimals: ", "Numbers like '1.234,56' or '1234,56' correctly resolved using right-most separator logic.")
add_bullet_styled(doc, "Target vs Feature NaNs: ", "Target NaNs are dropped; feature NaNs are imputed using pre-calculated building medians.")
add_bullet_styled(doc, "Exact Trailing Newlines: ", "Both metrics.json and predictions.csv end with byte 0x0A (\\n).")

# 8. Expected Outcome
add_heading_styled(doc, "8. Expected Outcome", level=1)
add_bullet_styled(doc, "Output Artifacts: ", "Generates /app/output/metrics.json and /app/output/predictions.csv with exact metric values.")
add_bullet_styled(doc, "Verifier Compliance: ", "100% pass rate across all test suites asserting row counts, metric precision to 4 decimal places, prediction precision to 2 decimal places, and file formatting.")

path_downloads = "C:\\Users\\balas\\Downloads\\Energy_Forecast_Documentation.docx"
doc.save(path_downloads)
print(f"Successfully generated DOCX at:\n1. {path_downloads}")
