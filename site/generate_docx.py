import docx
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement, parse_xml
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
title_run = title_p.add_run("Time-Dependent Multi-Criteria Contraction Router")
title_run.font.name = 'Arial'
title_run.font.size = Pt(24)
title_run.font.bold = True
title_run.font.color.rgb = RGBColor(27, 54, 93)

sub_p = doc.add_paragraph()
sub_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
sub_p.paragraph_format.space_after = Pt(20)
sub_run = sub_p.add_run("Technical Documentation & System Specification Specification")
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
add_paragraph_styled(doc, "In modern urban navigation, fleet dispatching, and logistics optimization, static shortest-path algorithms (such as traditional Dijkstra or A*) fail to represent real-world conditions. Intelligent transport systems require dynamic routing capabilities that account for five key operational constraints:")

add_bullet_styled(doc, "Time-Varying Traffic & Flow: ", "Road delays fluctuate across peak/off-peak hours and degrade dynamically when roads become congested (load-dependent flow factors).")
add_bullet_styled(doc, "Departure Windows & Timetables: ", "Facilities, freight docks, and intersections operate under restricted time windows [w_min, w_max]. Vehicles arriving early must wait; vehicles arriving late are blocked from entering.")
add_bullet_styled(doc, "Intersection Maneuver Delays: ", "Making physical turns across traffic junctions incurs turn-penalty delays (e.g., left-turn delays).")
add_bullet_styled(doc, "Resource Capacity Limits: ", "Road segments have maximum vehicle capacity limits. Reserving a route increases edge load and congestion for subsequent fleet vehicles.")
add_bullet_styled(doc, "Multi-Criteria Trade-offs: ", "Routing decisions must simultaneously balance travel time, waiting time, and total travel distance.")

add_heading_styled(doc, "Technical Context", level=2)
add_paragraph_styled(doc, "The technical challenge requires engineering a high-performance Python class named TimeDependentContractionRouter located at /app/td_mccr.py. The router must solve multi-criteria shortest path queries over a directed graph with dynamic edge delays, departure windows, turn penalties, contraction hierarchy shortcuts, dynamic capacity reservations, and deterministic lexicographical tie-breaking.")

# 2. Requirements
add_heading_styled(doc, "2. Technical & Functional Requirements", level=1)

add_heading_styled(doc, "A. Class Initialization & Cost Weights", level=2)
add_paragraph_styled(doc, "The router is initialized with node count and three non-negative cost weights:")
add_code_block(doc, "TimeDependentContractionRouter(num_nodes: int, alpha: float = 1.0, beta: float = 1.5, gamma: float = 0.5)")
add_paragraph_styled(doc, "Cost Formula: Total Cost = (alpha * Duration) + (beta * Wait Time) + (gamma * Distance)")
add_paragraph_styled(doc, "Validation: Requires num_nodes >= 1, alpha > 0, beta >= 0, and gamma >= 0. Raises ValueError if invalid.")

add_heading_styled(doc, "B. Graph Construction & Edge Modeling", level=2)
add_paragraph_styled(doc, "Edges are registered via add_edge() with time-dependent interval delay parameters:")
add_code_block(doc, "add_edge(u: int, v: int, edge_id: str, intervals: list[tuple], departure_window: tuple, capacity: int = 100, distance: float = 1.0)")
add_bullet_styled(doc, "Interval Semantics: ", "Interval matching follows half-open ranges: t_start <= t_departure < t_end.")
add_bullet_styled(doc, "Travel Delay Model: ", "Delay = base_delay + (flow_factor * current_edge_load).")
add_bullet_styled(doc, "Validation: ", "Requires 0 <= u, v < num_nodes, capacity > 0, distance >= 0, and w_min <= w_max. Raises ValueError if invalid.")

add_heading_styled(doc, "C. Turn Penalties & Departure Windows", level=2)
add_bullet_styled(doc, "Turn Penalties: ", "Registered via set_turn_penalty(node, in_edge, out_edge, penalty). Adds extra delay when transitioning between edges at an intersection.")
add_bullet_styled(doc, "Window Waiting: ", "Arriving before w_min forces waiting: wait_time = w_min - arrival_time. Vehicle departs at w_min.")
add_bullet_styled(doc, "Window Blocking: ", "If effective departure time exceeds w_max, the edge is pruned and marked unusable.")

add_heading_styled(doc, "D. Pathfinding & Lexicographical Tie-Breaking", level=2)
add_bullet_styled(doc, "Query Interface: ", "find_shortest_path(source, target, departure_time) -> dict | None.")
add_bullet_styled(doc, "Same-Node Query: ", "If source == target, returns instant 0-cost result dict with empty edge list.")
add_bullet_styled(doc, "Unreachable Path: ", "Returns None if target is unreachable or window/capacity constraints block traversal.")
add_bullet_styled(doc, "Tie-Breaking: ", "When multiple candidate paths produce identical total costs, the router deterministically selects the path with the lexicographically smallest node sequence.")

add_heading_styled(doc, "E. Capacity Reservation & Contraction Shortcuts", level=2)
add_bullet_styled(doc, "reserve_path(path_result): ", "Increments load by +1 for non-shortcut edges. Returns False if path is None or any edge is full.")
add_bullet_styled(doc, "cancel_reservation(path_result): ", "Decrements load by -1 (clamped at 0). Returns True.")
add_bullet_styled(doc, "preprocess_shortcuts(): ", "Contracts nodes in order of degree to generate combined shortcut edges, returning shortcut count.")

# 3. Solution Explanation
add_heading_styled(doc, "3. Solution Explanation & Architecture", level=1)

add_heading_styled(doc, "Approach & State-Space Priority Search", level=2)
add_paragraph_styled(doc, "Because turn penalties depend on edge-to-edge transitions, tracking state solely by current node leads to suboptimal routing decisions. The search engine uses a Modified Dijkstra's Algorithm over state tuples (current_node, incoming_edge_id).")
add_paragraph_styled(doc, "The priority queue (heapq min-heap) orders search states using Python tuple comparisons:")
add_code_block(doc, "(cost, path_nodes, arrival_time, wait_time, distance, current_node, in_edge_id, path_edges)")
add_paragraph_styled(doc, "This priority queue structure naturally guarantees deterministic lexicographical tie-breaking: when cost is equal, Python automatically compares path_nodes (list of node IDs).")

add_heading_styled(doc, "Dynamic Flow Factor Architecture", level=2)
add_paragraph_styled(doc, "Edge loads are stored in a centralized load dictionary (self.edge_load). Pathfinding queries evaluate dynamic edge loads live at runtime. Calling reserve_path() or cancel_reservation() mutates edge loads directly, ensuring flow-dependent travel times update instantly across sequential queries without caching bugs.")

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
    ("Programming Language", "Python 3.10+ (Standard Library)"),
    ("Frameworks", "None (Pure algorithmic implementation without external dependencies)"),
    ("Databases / Storage", "In-Memory Data Structures (Dictionaries, Adjacency Lists, Min-Heap)"),
    ("Tools & Libraries", "heapq (Priority Queue search), pytest & numpy (Verification Suite)")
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

add_heading_styled(doc, "Example 1: Basic Path Routing", level=2)
add_code_block(doc, """# Input Code:
router = TimeDependentContractionRouter(num_nodes=3, alpha=1.0, beta=1.0, gamma=1.0)
router.add_edge(0, 1, "e01", [(0, 100, 5.0, 0.0)], (0, 50), capacity=10, distance=2.0)
router.add_edge(1, 2, "e12", [(0, 100, 3.0, 0.0)], (0, 50), capacity=10, distance=4.0)

res = router.find_shortest_path(source=0, target=2, departure_time=5.0)

# Output Dictionary Result:
{
    "path": [0, 1, 2],
    "edges": ["e01", "e12"],
    "departure_time": 5.0,
    "arrival_time": 13.0,
    "total_wait_time": 0.0,
    "total_distance": 6.0,
    "total_cost": 14.0
}""")

add_heading_styled(doc, "Example 2: Departure Window & Forced Waiting", level=2)
add_code_block(doc, """# Input Code:
router = TimeDependentContractionRouter(num_nodes=3, alpha=1.0, beta=2.0, gamma=0.0)
router.add_edge(0, 1, "e01", [(0, 100, 5.0, 0.0)], (0, 100), capacity=10, distance=1.0)
router.add_edge(1, 2, "e12", [(0, 100, 5.0, 0.0)], (15, 50), capacity=10, distance=1.0)

res = router.find_shortest_path(source=0, target=2, departure_time=0.0)

# Output Dictionary Result:
{
    "path": [0, 1, 2],
    "edges": ["e01", "e12"],
    "departure_time": 0.0,
    "arrival_time": 20.0,
    "total_wait_time": 10.0,
    "total_distance": 2.0,
    "total_cost": 40.0
}""")

# 6. Testing Details
add_heading_styled(doc, "6. Testing Details & Validation Scenarios", level=1)

add_heading_styled(doc, "Testing Types Performed", level=2)
add_bullet_styled(doc, "Unit Testing: ", "Validated constructor inputs, node bounds, window inverted rules, capacity bounds, and same-node source==target queries.")
add_bullet_styled(doc, "Integration Testing: ", "Validated multi-hop routing, waiting penalty additions, turn penalty interactions, and detour routing on full capacity.")
add_bullet_styled(doc, "Manual Testing: ", "Verified interactive graph creation, capacity reservation, cancellation, and shortcut generation.")
add_bullet_styled(doc, "Performance Testing: ", "Verified preprocess_shortcuts() speedups and exact cost invariants.")
add_bullet_styled(doc, "Regression Testing: ", "Confirmed dynamic flow factor updates across queries and cancellation load clamping at 0.")

add_heading_styled(doc, "Validation Scenarios Summary", level=2)

add_bullet_styled(doc, "Positive Scenarios: ", "Multi-hop path search computes optimal costs. Early arrival correctly waits until w_min. Path reservation increments load and returns True. Shortcut preprocessing preserves exact path costs.")
add_bullet_styled(doc, "Negative Scenarios: ", "Invalid constructor or edge parameters raise ValueError. Disconnected source/target queries return None. Reserving saturated edges returns False.")
add_bullet_styled(doc, "Boundary Scenarios: ", "Departing at t = w_max is valid; departing at t = w_max + 0.001 returns None. Half-open interval boundary t = t_end rolls into the next interval. Reserving capacity=1 edge excludes it from subsequent queries.")

# 7. Edge Cases Covered
add_heading_styled(doc, "7. Edge Cases Covered", level=1)
add_bullet_styled(doc, "Same-Node Source/Target: ", "Bypasses edge search, returning 0-cost dict immediately.")
add_bullet_styled(doc, "Dynamic Flow Factor Updates: ", "Evaluates live edge loads at query time rather than using cached costs.")
add_bullet_styled(doc, "Turn Penalty Past Window Cutoff: ", "Correctly prunes edges when turn penalty delays push departure past w_max.")
add_bullet_styled(doc, "Lexicographical Tie-Breaking: ", "Deterministically selects smallest node ID sequence when costs are identical.")
add_bullet_styled(doc, "Cancellation Without Reservation: ", "Clamps load at 0 without errors or negative loads.")

# 8. Expected Outcome
add_heading_styled(doc, "8. Expected Outcome", level=1)
add_paragraph_styled(doc, "The final solution achieves:")
add_bullet_styled(doc, "File Location: ", "A single clean Python file created at /app/td_mccr.py containing TimeDependentContractionRouter.")
add_bullet_styled(doc, "Full Verification Compliance: ", "100% pass rate across all 20 pytest test suites.")
add_bullet_styled(doc, "Zero Console Side-Effects: ", "No print statements, clean execution, and ending with a trailing newline.")

# Save documents
path_downloads = "C:\\Users\\balas\\Downloads\\TimeDependentContractionRouter_Documentation.docx"
path_artifact = "C:\\Users\\balas\\.gemini\\antigravity\\brain\\41b2b0d1-0515-4008-8157-d0331d228a21\\TimeDependentContractionRouter_Documentation.docx"

doc.save(path_downloads)
doc.save(path_artifact)
print(f"Successfully generated DOCX at:\n1. {path_downloads}\n2. {path_artifact}")
