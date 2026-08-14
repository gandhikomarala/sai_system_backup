INSERT INTO products (product_id, product_name, category) VALUES
(1, 'Wireless Mouse', 'Electronics'),
(2, 'USB-C Hub', 'Electronics'),
(3, 'Mechanical Keyboard', 'Electronics'),
(4, 'Notebook A5', 'Stationery'),
(5, 'Gel Pen Set', 'Stationery'),
(6, 'Desk Lamp', 'Home'),
(7, 'Ergonomic Chair', 'Home'),
(8, 'Monitor Stand', 'Electronics');

INSERT INTO customers (customer_id, name, region) VALUES
(1, 'Alice', 'West'),
(2, 'Bob', 'East'),
(3, 'Carol', 'West'),
(4, 'Dave', 'Central'),
(5, 'Eve', 'East');

-- Mix of 2023 / 2024 and various statuses so missing filters become visible
INSERT INTO orders (order_id, customer_id, order_date, status) VALUES
(101, 1, '2024-01-15', 'completed'),
(102, 2, '2024-01-20', 'completed'),
(103, 3, '2024-02-05', 'completed'),
(104, 1, '2024-02-12', 'cancelled'),
(105, 4, '2024-02-18', 'completed'),
(106, 5, '2024-03-01', 'completed'),
(107, 2, '2024-03-10', 'pending'),
(108, 3, '2024-03-22', 'completed'),
(109, 1, '2023-12-28', 'completed'),   -- previous year – must be excluded
(110, 4, '2024-01-08', 'refunded'),
(111, 5, '2024-02-28', 'completed'),
(112, 2, '2024-03-15', 'completed');

INSERT INTO order_items (order_item_id, order_id, product_id, quantity, unit_price) VALUES
-- Jan 2024
(1, 101, 1, 2, 25.00),   -- Wireless Mouse 50
(2, 101, 4, 5, 4.00),    -- Notebook 20
(3, 102, 2, 1, 45.00),   -- USB-C Hub 45
(4, 102, 1, 3, 25.00),   -- Wireless Mouse 75
(5, 110, 3, 1, 120.00),  -- refunded order – must be excluded
-- Feb 2024
(6, 103, 3, 1, 120.00),  -- Mechanical Keyboard 120
(7, 103, 5, 10, 3.50),   -- Gel Pen 35
(8, 105, 6, 2, 35.00),   -- Desk Lamp 70
(9, 105, 1, 1, 25.00),   -- Wireless Mouse 25
(10, 111, 2, 2, 45.00),  -- USB-C Hub 90
(11, 104, 7, 1, 250.00), -- cancelled – must be excluded
-- Mar 2024
(12, 106, 8, 1, 55.00),  -- Monitor Stand 55
(13, 106, 4, 3, 4.00),   -- Notebook 12
(14, 108, 3, 2, 120.00), -- Mechanical Keyboard 240
(15, 108, 5, 4, 3.50),   -- Gel Pen 14
(16, 112, 1, 4, 25.00),  -- Wireless Mouse 100
(17, 112, 6, 1, 35.00),  -- Desk Lamp 35
(18, 107, 2, 1, 45.00),  -- pending – must be excluded
-- 2023 data that must not appear
(19, 109, 1, 10, 25.00);
