def up(cursor):
    cursor.execute("""
    CREATE TABLE routes (
        id INTEGER PRIMARY KEY,
        path TEXT,
        component_id INTEGER,
        parent_id INTEGER
    );
    """)
    cursor.execute("""
    CREATE TABLE components (
        id INTEGER PRIMARY KEY,
        name TEXT
    );
    """)
    cursor.execute("""
    CREATE TABLE css_variables (
        id INTEGER PRIMARY KEY,
        token_name TEXT,
        token_value TEXT,
        is_stale BOOLEAN
    );
    """)
    cursor.execute("""
    CREATE TABLE ab_gates (
        id INTEGER PRIMARY KEY,
        gate_name TEXT,
        is_active BOOLEAN
    );
    """)
    cursor.execute("""
    CREATE TABLE route_gates (
        route_id INTEGER,
        gate_id INTEGER,
        PRIMARY KEY(route_id, gate_id)
    );
    """)
