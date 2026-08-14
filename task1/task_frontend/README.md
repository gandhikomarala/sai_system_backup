# Frontend Report Checksums

## Overview
This task requires creating a Python database migration (`004_fix_tokens.py`) in SQLite to fix report generation for frontend route navigation and theme token styling.

## Technical Details & Invariants
1. **Responsive Navigation View (`responsive_navigation_view`)**:
   - Uses a recursive CTE (`WITH RECURSIVE path_tree(...)`) to traverse the hierarchical tree of routes starting from root routes (`parent_id IS NULL`).
   - Root routes prepend `/`.
   - Concatenate child route path using `/` as separator, UNLESS the parent route component name is `Sidebar` (where `->` separator is used instead).
   - A/B Gates filtering: If a route is linked via `route_gates` to any `ab_gates` record where `is_active = 0`, that route and all descendants are excluded (`is_excluded = 1`).
   - Results are ordered alphabetically by the resolved path.

2. **Theme Tokens View (`theme_tokens_view`)**:
   - Queries `css_variables` where `is_stale = 0`.
   - Dynamically parses `hsl(H, S%, L%)` strings inside pure SQLite without modifying table data or schema.
   - Calculates RGB channels `(r, g, b)` using pure standard SQL trigonometric/math functions (`ABS`, `%`, `CAST`, `ROUND`).
   - Formats the resulting RGB as a 6-digit uppercase hex string (`#RRGGBB`).
   - Results are ordered alphabetically by `token_name`.

3. **Schema Migrations**:
   - Inserts version `4` into `schema_migrations`.

## Verification
- Running `run_migrations.py` applies the migration to `/app/db.sqlite`.
- Running `export_report.py` outputs `/app/output/responsive_navigation.tsv` and `/app/output/theme_tokens.tsv`.
- Pytest verification in `/tests/test_outputs.py` checks sha256 checksums of the generated TSV artifacts.
