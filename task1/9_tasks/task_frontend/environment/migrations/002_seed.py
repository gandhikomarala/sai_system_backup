def up(cursor):
    cursor.executescript("""
    INSERT INTO components (id, name) VALUES (1, 'Navbar'), (2, 'Sidebar'), (3, 'Footer'), (4, 'ProfilePanel');
    INSERT INTO routes (id, path, component_id, parent_id) VALUES 
        (1, 'home', 1, NULL), 
        (2, 'about', 2, NULL), 
        (3, 'settings', 3, 1),
        (4, 'profile', 4, 3),
        (5, 'details', 1, 2);
    INSERT INTO css_variables (id, token_name, token_value, is_stale) VALUES 
        (1, '--primary-color', 'hsl(210, 100%, 50%)', 0),
        (2, '--secondary-color', 'hsl(242, 60%, 50%)', 0),
        (3, '--background-light', 'hsl(240, 20%, 96%)', 0),
        (4, '--text-dark', 'hsl(240, 4%, 9%)', 0),
        (5, '--alert-red', 'hsl(3, 100%, 60%)', 0),
        (6, '--old-primary', 'hsl(210, 100%, 40%)', 1);
    INSERT INTO ab_gates (id, gate_name, is_active) VALUES 
        (1, 'beta_features', 1),
        (2, 'admin_only', 0),
        (3, 'new_ui', 1);
    INSERT INTO route_gates (route_id, gate_id) VALUES 
        (1, 1), (1, 3), 
        (4, 2);
    """)
