#!/bin/bash
set -euo pipefail

cat > /app/fixed_query.sql << 'EOF'
SELECT
    p.product_id,
    p.product_name,
    p.category,
    strftime('%Y-%m', o.order_date) AS month,
    SUM(oi.quantity * oi.unit_price) AS monthly_revenue,
    DENSE_RANK() OVER (
        PARTITION BY p.category, strftime('%Y-%m', o.order_date)
        ORDER BY SUM(oi.quantity * oi.unit_price) DESC
    ) AS revenue_rank
FROM products p
JOIN order_items oi ON p.product_id = oi.product_id
JOIN orders o ON oi.order_id = o.order_id
WHERE o.status = 'completed'
  AND o.order_date >= '2024-01-01'
  AND o.order_date <  '2025-01-01'
GROUP BY
    p.product_id,
    p.product_name,
    p.category,
    strftime('%Y-%m', o.order_date)
ORDER BY
    p.category,
    month,
    revenue_rank,
    p.product_id;
EOF
