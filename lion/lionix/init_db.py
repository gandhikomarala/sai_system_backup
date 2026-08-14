"""
Database initialization script for Lionix Portal.
Creates all tables from schema.sql and seeds default data.
"""
import sys
import os
import sqlite3
import bcrypt

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'backend'))

from lionix_app.config import Config
from lionix_app.database import _get_db_path, _create_connection

def init_database():
    path = _get_db_path()
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    schema_path = os.path.join(Config.BASE_DIR, "schema.sql")
    conn = _create_connection()
    try:
        with open(schema_path, "r") as f:
            conn.executescript(f.read())
        conn.commit()
        print("✓ Schema loaded successfully")
    except Exception as e:
        print(f"✗ Schema load error: {e}")
        conn.rollback()
    finally:
        conn.close()

def seed_data():
    conn = _create_connection()
    c = conn.cursor()
    try:
        # Seed designations
        designations = ["HR Manager", "Team Leader", "Software Engineer",
                        "Backend Lead", "Frontend Developer", "QA Engineer",
                        "Product Manager", "DevOps Engineer", "UI/UX Designer"]
        for d in designations:
            c.execute("INSERT OR IGNORE INTO designations (name) VALUES (?)", (d,))

        # Seed default permissions
        role_perms = {
            "admin": ["crm:read","crm:write","crm:delete","recruitment:read","recruitment:write",
                      "recruitment:delete","payroll:read","payroll:write","leaves:read","leaves:approve",
                      "tickets:read","tickets:write","tickets:delete","chat:read","chat:write",
                      "users:read","users:write","users:delete","settings:read","settings:write",
                      "reports:read","audit:read"],
            "employee": ["leaves:read","chat:read","chat:write","tickets:read","tickets:write","recruitment:read"],
            "candidate": ["recruitment:read"],
            "client": ["crm:read","chat:read","chat:write"],
        }
        for role, perms in role_perms.items():
            for p in perms:
                c.execute("INSERT OR IGNORE INTO role_permissions (role, permission) VALUES (?, ?)", (role, p))

        # Seed admin user
        admin_pw = bcrypt.hashpw(b"Admin@123", bcrypt.gensalt(rounds=10)).decode("utf-8")
        c.execute("SELECT id FROM users WHERE email = ?", ("admin@lionix.com",))
        if not c.fetchone():
            c.execute("INSERT INTO users (name, email, password, role, portal, email_verified) VALUES (?, ?, ?, ?, ?, ?)",
                      ("Lionix Admin", "admin@lionix.com", admin_pw, "admin", "lionix", True))
            admin_id = c.lastrowid
            c.execute("INSERT INTO employees (user_id, employee_id, department, designation, status) VALUES (?, ?, ?, ?, ?)",
                      (admin_id, "EMP-001", "Management", "CEO", "Active"))

        # Seed HR user
        hr_pw = bcrypt.hashpw(b"Hr@12345", bcrypt.gensalt(rounds=10)).decode("utf-8")
        c.execute("SELECT id FROM users WHERE email = ?", ("hr@lionix.com",))
        if not c.fetchone():
            c.execute("INSERT INTO users (name, email, password, role, portal, email_verified) VALUES (?, ?, ?, ?, ?, ?)",
                      ("Priya Sharma", "hr@lionix.com", hr_pw, "employee", "lionix", True))
            hr_id = c.lastrowid
            c.execute("INSERT INTO employees (user_id, employee_id, department, designation, status) VALUES (?, ?, ?, ?, ?)",
                      (hr_id, "EMP-002", "Human Resources", "HR Manager", "Active"))

        # Seed team leader
        tl_pw = bcrypt.hashpw(b"Lead@1234", bcrypt.gensalt(rounds=10)).decode("utf-8")
        c.execute("SELECT id FROM users WHERE email = ?", ("teamlead@lionix.com",))
        if not c.fetchone():
            c.execute("INSERT INTO users (name, email, password, role, portal, email_verified) VALUES (?, ?, ?, ?, ?, ?)",
                      ("Arjun Verma", "teamlead@lionix.com", tl_pw, "employee", "lionix", True))
            tl_id = c.lastrowid
            c.execute("INSERT INTO employees (user_id, employee_id, department, designation, status) VALUES (?, ?, ?, ?, ?)",
                      (tl_id, "EMP-003", "Engineering", "Team Leader", "Active"))

        # Seed regular employee
        emp_pw = bcrypt.hashpw(b"Employee@1", bcrypt.gensalt(rounds=10)).decode("utf-8")
        c.execute("SELECT id FROM users WHERE email = ?", ("employee@lionix.com",))
        if not c.fetchone():
            c.execute("INSERT INTO users (name, email, password, role, portal, email_verified) VALUES (?, ?, ?, ?, ?, ?)",
                      ("Meera Jasmine", "employee@lionix.com", emp_pw, "employee", "lionix", True))
            emp_id = c.lastrowid
            c.execute("INSERT INTO employees (user_id, employee_id, department, designation, status) VALUES (?, ?, ?, ?, ?)",
                      (emp_id, "EMP-004", "Engineering", "Software Engineer", "Active"))

        # Seed a sample announcement
        c.execute("SELECT COUNT(*) FROM announcements")
        if c.fetchone()[0] == 0:
            c.execute("INSERT INTO announcements (title, content) VALUES (?, ?)",
                      ("Welcome to Lionix Portal", "Welcome to the Lionix employee portal! All features are now available. Please update your profile and set up your preferences."))

        # Seed sample jobs
        c.execute("SELECT COUNT(*) FROM jobs")
        if c.fetchone()[0] == 0:
            jobs = [
                ("Senior Python Developer", "Engineering", "3-5 years", "Python, Django, PostgreSQL", "Remote", "₹80,000 - ₹1,20,000",
                 "We are looking for an experienced Python developer to join our engineering team. You will build scalable backend services and collaborate with cross-functional teams.", "Open"),
                ("UI/UX Designer", "Design", "2-4 years", "Figma, Adobe XD, Sketch", "Bangalore", "₹60,000 - ₹90,000",
                 "Join our design team to create beautiful, intuitive user experiences for our enterprise products.", "Open"),
                ("DevOps Engineer", "Engineering", "3-6 years", "AWS, Docker, Kubernetes, CI/CD", "Remote", "₹90,000 - ₹1,40,000",
                 "Build and maintain our cloud infrastructure and deployment pipelines.", "Open"),
            ]
            for j in jobs:
                c.execute("INSERT INTO jobs (title, department, experience_required, skills_required, location, salary_range, description, status) VALUES (?, ?, ?, ?, ?, ?, ?, ?)", j)

        # Seed sample clients
        c.execute("SELECT COUNT(*) FROM clients")
        if c.fetchone()[0] == 0:
            clients = [
                ("TechCorp Solutions", "Ramesh Patel", "ramesh@techcorp.com", "+91-9876543210", 500000.00, "Active Client", "Key enterprise client for our SaaS platform."),
                ("Global Innovations", "Sneha Reddy", "sneha@globalinnovations.com", "+91-8765432109", 350000.00, "Proposal", "Interested in our analytics dashboard."),
                ("StartupXYZ", "Amit Kumar", "amit@startupxyz.com", "+91-7654321098", 150000.00, "Lead", "Early-stage startup, potential for growth."),
            ]
            for cl in clients:
                c.execute("INSERT INTO clients (company_name, contact_name, email, phone_number, deal_size, status, notes) VALUES (?, ?, ?, ?, ?, ?, ?)", cl)

        # Seed sample tickets
        c.execute("SELECT COUNT(*) FROM tickets")
        if c.fetchone()[0] == 0:
            c.execute("INSERT INTO tickets (user_id, title, description, category, priority, status) VALUES (?, ?, ?, ?, ?, ?)",
                      (admin_id, "Setup new development environment", "Need to configure the new dev servers for the engineering team.", "Technical", "High", "Open"))

        conn.commit()
        print("✓ Seed data inserted successfully")
    except Exception as e:
        conn.rollback()
        print(f"✗ Seed error: {e}")
    finally:
        c.close()
        conn.close()

if __name__ == "__main__":
    print("Initializing Lionix Portal database...")
    init_database()
    seed_data()
    print("\n✓ Database initialization complete!")
    print("\nDefault credentials:")
    print("  Admin:     admin@lionix.com / Admin@123")
    print("  HR:        hr@lionix.com / Hr@12345")
    print("  Team Lead: teamlead@lionix.com / Lead@1234")
    print("  Employee:  employee@lionix.com / Employee@1")
