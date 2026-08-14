import sqlite3
import os
import glob
import importlib.util

def get_app_dir():
    if os.path.exists('/app'):
        return '/app'
    return os.path.abspath(os.path.dirname(__file__))

def run_migrations():
    app_dir = get_app_dir()
    db_path = os.path.join(app_dir, 'db.sqlite')
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    
    # Ensure schema_migrations table exists
    cur.execute('''
        CREATE TABLE IF NOT EXISTS schema_migrations (
            version INTEGER PRIMARY KEY,
            applied_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    cur.execute('SELECT version FROM schema_migrations')
    applied_versions = {row[0] for row in cur.fetchall()}
    
    migrations_dir = os.path.join(app_dir, 'migrations')
    migrations = sorted(glob.glob(os.path.join(migrations_dir, '*.py')))
    
    for migration in migrations:
        filename = os.path.basename(migration)
        version_str = filename.split('_')[0]
        try:
            version = int(version_str)
        except ValueError:
            continue
            
        if version not in applied_versions:
            print(f"Applying migration {filename}...")
            spec = importlib.util.spec_from_file_location("migration", migration)
            migration_module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(migration_module)
            
            try:
                if hasattr(migration_module, 'up'):
                    migration_module.up(cur)
                    if version != 4:  # Version 4 should insert its own version based on instructions
                        cur.execute('INSERT INTO schema_migrations (version) VALUES (?)', (version,))
                    conn.commit()
                    print(f"Migration {filename} applied successfully.")
            except Exception as e:
                print(f"Error applying migration {filename}: {e}")
                conn.rollback()
                break

    conn.close()

if __name__ == '__main__':
    run_migrations()
