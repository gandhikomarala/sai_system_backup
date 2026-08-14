-- INTENT (from original ticket):
-- Monthly product revenue ranking for completed orders in 2024.
-- Rank products by monthly revenue descending within each category+month.
-- Dense ranking required.

SELECT
    p.product_id,
    p.product_name,
    p.category,
    strftime('%Y-%m', o.order_date) AS month,
    SUM(oi.quantity * oi.unit_price) AS monthly_revenue,
    RANK() OVER (
        PARTITION BY p.category
        ORDER BY SUM(oi.quantity * oi.unit_price) DESC
    ) AS revenue_rank
FROM products p
JOIN order_items oi ON p.product_id = oi.product_id
JOIN orders o ON oi.order_id = o.order_id
GROUP BY p.product_id, p.product_name, p.category, strftime('%Y-%m', o.order_date)
ORDER BY p.category, month, revenue_rank;
