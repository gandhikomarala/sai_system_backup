import sqlite3
import csv
import hashlib
import os

def get_app_dir():
    if os.path.exists('/app'):
        return '/app'
    return os.path.abspath(os.path.dirname(__file__))

def export_view(cursor, view_name, out_path):
    cursor.execute(f"SELECT * FROM {view_name}")
    rows = cursor.fetchall()
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, 'w', newline='') as f:
        writer = csv.writer(f, delimiter='\t')
        writer.writerow([desc[0] for desc in cursor.description])
        writer.writerows(rows)
    
    with open(out_path, 'rb') as f:
        digest = hashlib.sha256(f.read()).hexdigest()
        print(f"{view_name}.tsv sha256: {digest}")

def main():
    app_dir = get_app_dir()
    output_dir = os.path.join(app_dir, 'output')
    os.makedirs(output_dir, exist_ok=True)
    
    db_path = os.path.join(app_dir, 'db.sqlite')
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    try:
        export_view(cur, 'responsive_navigation_view', os.path.join(output_dir, 'responsive_navigation.tsv'))
        export_view(cur, 'theme_tokens_view', os.path.join(output_dir, 'theme_tokens.tsv'))
        print("Reports exported successfully.")
    except sqlite3.OperationalError as e:
        print(f"Error: {e}")
        raise e
    finally:
        conn.close()

if __name__ == "__main__":
    main()
