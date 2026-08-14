# Repair CMake-based C++ Polygon Nesting Audit Pipeline

This task repairs the `polynest_auditor` C++ application to parse fenced Markdown geometry specifications and audit floorplan zone containment rules.

## Core Features
1. **Markdown Code-Block Extraction & JSON Parsing**:
   - Parses fenced ```json code blocks from `/app/docs/floorplan_spec.md`.

2. **Geometric Audit Engine**:
   - Deduplicates consecutive repeated vertices.
   - Computes polygon orientation and area using the shoelace algorithm.
   - Detects point-in-polygon boundary spillover (`outside_boundary`).
   - Identifies edge-segment self-intersections (`self_intersection`).
   - Detects collinear edge overlaps extending outside boundary (`collinear_edge_spill`).

3. **Deterministic Output**:
   - Writes sorted JSON report to `/app/audit_report.json` matching `/app/schemas/audit_report.schema.json`.

## Building and Verification
```bash
mkdir -p build && cd build
cmake .. && make
python3 -m pytest tests/test_outputs.py -v
```
