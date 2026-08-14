def up(cursor):
    cursor.executescript("""
    INSERT INTO css_variables (id, token_name, token_value, is_stale) VALUES 
        (7, '--tertiary-color', '#ff0000', 1);
    """)
