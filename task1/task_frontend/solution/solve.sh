#!/bin/bash
set -euo pipefail

APP_DIR="${APP_DIR:-/app}"
if [ ! -d "$APP_DIR" ]; then
    APP_DIR="$(cd "$(dirname "$0")/../environment" && pwd)"
fi

cd "$APP_DIR"
mkdir -p "$APP_DIR/migrations"

cat << 'EOF' > "$APP_DIR/migrations/004_fix_tokens.py"
import json

def up(cursor):
    cursor.executescript("""
    DROP VIEW IF EXISTS responsive_navigation_view;
    CREATE VIEW responsive_navigation_view AS
    WITH RECURSIVE
      path_tree(id, full_path, component_name, is_excluded) AS (
        SELECT r.id, '/' || r.path, c.name,
               (SELECT count(*) FROM route_gates rg JOIN ab_gates ag ON rg.gate_id = ag.id WHERE rg.route_id = r.id AND ag.is_active = 0) > 0
        FROM routes r 
        JOIN components c ON r.component_id = c.id
        WHERE r.parent_id IS NULL
        
        UNION ALL
        
        SELECT r.id, 
               p.full_path || CASE WHEN p.component_name = 'Sidebar' THEN '->' ELSE '/' END || r.path, 
               c.name,
               p.is_excluded OR (SELECT count(*) FROM route_gates rg JOIN ab_gates ag ON rg.gate_id = ag.id WHERE rg.route_id = r.id AND ag.is_active = 0) > 0
        FROM routes r
        JOIN path_tree p ON r.parent_id = p.id
        JOIN components c ON r.component_id = c.id
      )
    SELECT p.full_path AS path, p.component_name
    FROM path_tree p
    WHERE p.is_excluded = 0
    ORDER BY p.full_path;
    
    DROP VIEW IF EXISTS theme_tokens_view;
    CREATE VIEW theme_tokens_view AS
    WITH extracted AS (
      SELECT id,
             token_name,
             REPLACE(REPLACE(REPLACE(token_value, 'hsl(', ''), ')', ''), '%', '') AS hsl_inner
      FROM css_variables
      WHERE is_stale = 0
    ),
    split1 AS (
      SELECT id, token_name,
             CAST(SUBSTR(hsl_inner, 1, INSTR(hsl_inner, ',') - 1) AS REAL) AS h,
             SUBSTR(hsl_inner, INSTR(hsl_inner, ',') + 1) AS rest
      FROM extracted
    ),
    split2 AS (
      SELECT id, token_name, h,
             CAST(SUBSTR(rest, 1, INSTR(rest, ',') - 1) AS REAL) / 100.0 AS s,
             CAST(SUBSTR(rest, INSTR(rest, ',') + 1) AS REAL) / 100.0 AS l
      FROM split1
    ),
    calc1 AS (
      SELECT id, token_name, h, s, l,
             (1.0 - ABS(2.0 * l - 1.0)) * s AS c
      FROM split2
    ),
    calc2 AS (
      SELECT id, token_name, h, s, l, c,
             h / 60.0 AS h_prime
      FROM calc1
    ),
    calc3 AS (
      SELECT id, token_name, h, s, l, c, h_prime,
             c * (1.0 - ABS((h_prime % 2.0) - 1.0)) AS x,
             l - c / 2.0 AS m
      FROM calc2
    ),
    rgb_raw AS (
      SELECT id, token_name, m,
             CASE
               WHEN h_prime >= 0 AND h_prime < 1 THEN c
               WHEN h_prime >= 1 AND h_prime < 2 THEN x
               WHEN h_prime >= 2 AND h_prime < 3 THEN 0.0
               WHEN h_prime >= 3 AND h_prime < 4 THEN 0.0
               WHEN h_prime >= 4 AND h_prime < 5 THEN x
               WHEN h_prime >= 5 AND h_prime < 6 THEN c
               ELSE 0.0 END AS r_raw,
             CASE
               WHEN h_prime >= 0 AND h_prime < 1 THEN x
               WHEN h_prime >= 1 AND h_prime < 2 THEN c
               WHEN h_prime >= 2 AND h_prime < 3 THEN c
               WHEN h_prime >= 3 AND h_prime < 4 THEN x
               WHEN h_prime >= 4 AND h_prime < 5 THEN 0.0
               WHEN h_prime >= 5 AND h_prime < 6 THEN 0.0
               ELSE 0.0 END AS g_raw,
             CASE
               WHEN h_prime >= 0 AND h_prime < 1 THEN 0.0
               WHEN h_prime >= 1 AND h_prime < 2 THEN 0.0
               WHEN h_prime >= 2 AND h_prime < 3 THEN x
               WHEN h_prime >= 3 AND h_prime < 4 THEN c
               WHEN h_prime >= 4 AND h_prime < 5 THEN c
               WHEN h_prime >= 5 AND h_prime < 6 THEN x
               ELSE 0.0 END AS b_raw
      FROM calc3
    )
    SELECT token_name,
           printf('#%02X%02X%02X',
                  CAST(ROUND((r_raw + m) * 255.0) AS INTEGER),
                  CAST(ROUND((g_raw + m) * 255.0) AS INTEGER),
                  CAST(ROUND((b_raw + m) * 255.0) AS INTEGER)
           ) AS token_value
    FROM rgb_raw
    ORDER BY token_name;
    """)
    
    cursor.execute("INSERT OR IGNORE INTO schema_migrations (version) VALUES (4)")
EOF

python3 "$APP_DIR/run_migrations.py"
python3 "$APP_DIR/export_report.py"
