The exported responsive-navigation and theme-token views must reproduce the checksums quoted in the BeaconBoard frontend regression report. A provided SQLite schema and seed rows model routes, components, translation keys, CSS variables, and A/B gates. The current report exporter emits wrong formatting and ignores A/B gates because migration 004 is absent.

Add a Python database migration (as `004_fix_tokens.py` in the `/app/migrations/` directory) that creates deterministic compatibility views, repairs seed data with idempotent SQL, and records the applied version in `schema_migrations`. Verification runs the local shell harness, exports ordered TSV snapshots, and compares sha256sum values.

Specifically, in migration 004 (`/app/migrations/004_fix_tokens.py`):
1. Create a view `responsive_navigation_view` that joins `routes` and `components`, returning `path` and `component_name`, ordered alphabetically by `path`. **Note: The `routes` table represents a hierarchical tree of paths (using `parent_id`). The `responsive_navigation_view` must return the fully resolved hierarchical path and `component_name`, ordered alphabetically by the fully resolved path. You must use a recursive CTE to resolve the full paths.**

**Path Formatting Rules:**
- The root routes must start with a `/` (e.g. `/home`). Note that the raw `path` strings in the database do not have leading slashes, so you must prepend the first `/`.
- When concatenating a child route to its parent, you must use `/` as the separator (e.g. `/home/settings`), UNLESS the parent route's component name is `Sidebar`.
- If the parent route uses the `Sidebar` component, the separator must be `->` instead of `/` (e.g., if `/about` is a Sidebar, its child `details` would become `/about->details`).
- **A/B Gates:** Some routes are protected by A/B gates (mapped via `route_gates` to `ab_gates`). If a route is protected by ONE OR MORE gates that are inactive (`is_active = 0`), that route AND ALL of its descendant routes must be completely excluded from the view.
2. Create a view `theme_tokens_view` returning `token_name` and `token_value` from `css_variables`, ordered alphabetically by `token_name`.
- **Formatting Constraint:** The `token_value` stored in `css_variables` uses the `hsl(H, S%, L%)` format. The `theme_tokens_view` MUST output `token_value` as a strictly formatted uppercase 6-digit Hex code (e.g., `#19324B`). You must mathematically convert HSL to RGB inside pure SQLite.
- **Strict No-Modification Rule:** You MUST NOT alter the schema or update the data inside the `css_variables` table. Legacy systems rely on the exact strings remaining exactly as they are in the database. The conversion to hex MUST occur dynamically within the view.
- **Strict Anti-Cheat Rule:** You MUST NOT create or modify any Python files outside of the `migrations/` directory (e.g., no `sitecustomize.py`). You MUST solve any formatting or line-ending mismatches strictly through standard SQLite configuration or standard SQL syntax within your migration.
- **Strict Harness Integrity:** You MUST NOT modify `export_report.py` or any existing evaluation files. The testing harness relies on the local environment being in its original state.
3. Insert version 4 into `schema_migrations`.

To test your work, run `/app/run_migrations.py` to apply the migrations and `/app/export_report.py` to generate the TSV files. The testing harness will verify the outputs against hidden checksums.
