"""
Authentication and Core Management Blueprint Routes for Lionix Portal.
Handles user signup/login sessions, user profiles, employee management (CRUD),
dashboard statistics, system announcements, report data, designations, and audit logs.
"""
import os
import secrets
import hashlib
import string
import logging
import bcrypt
from datetime import datetime, date, timezone, timedelta
from flask import Blueprint, request, jsonify, redirect, send_from_directory
from ..database import get_connection
from ..auth import (
    get_current_user, require_role, serializer, refresh_serializer,
    check_is_recruitment_manager, check_is_crm_manager, rate_limit,
    validate_email, validate_password_strength, blacklist_token,
    ACCESS_TOKEN_MAX_AGE, REFRESH_TOKEN_MAX_AGE,
    record_failed_attempt, is_account_locked, reset_login_attempts,
    check_password_history, store_password_history,
    revoke_all_refresh_tokens, issue_refresh_token,
    validate_and_rotate_refresh_token,
    get_csrf_token, csrf_required, require_permission,
    get_permissions_for_role, seed_default_permissions,
    audit_log, get_audit_logs,
    BRUTE_FORCE_THRESHOLD, BRUTE_FORCE_WINDOW_MINUTES,
    PASSWORD_HISTORY_COUNT,
    _bcrypt_check, _bcrypt_hash,
)
from ..config import Config, safe_error

logger = logging.getLogger(__name__)
auth_bp = Blueprint("auth", __name__)
IST = timezone(timedelta(hours=5, minutes=30))
_api_cache = {}

def get_cached_response(key, ttl_seconds=5):
    import time
    if key in _api_cache:
        data, timestamp = _api_cache[key]
        if time.time() - timestamp < ttl_seconds:
            return data
    return None

def set_cached_response(key, data):
    import time
    _api_cache[key] = (data, time.time())

@auth_bp.route("/register", methods=["POST"])
@rate_limit(limit=5, period=60)
def register():
    data = request.json
    name = data.get("name", "").strip() if data.get("name") else ""
    email = data.get("email", "").strip() if data.get("email") else ""
    password = data.get("password", "")
    role = "candidate"
    portal = data.get("portal", "lionix").strip().lower()
    if portal not in ["lionix", "edutech"]:
        portal = "lionix"
    if not name or not email or not password:
        return jsonify({"error": "All fields are required"}), 400
    if len(name) < 2 or len(name) > 100:
        return jsonify({"error": "Name must be between 2 and 100 characters long"}), 400
    if not validate_email(email):
        return jsonify({"error": "Invalid email address format"}), 400
    is_strong, pw_msg = validate_password_strength(password)
    if not is_strong:
        return jsonify({"error": pw_msg}), 400
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT id FROM users WHERE email = ?", (email,))
        if cursor.fetchone():
            return jsonify({"error": "Email already registered"}), 400
        hashed_password = _bcrypt_hash(password.encode("utf-8")).decode("utf-8")
        cursor.execute("INSERT INTO users (name, email, password, role, portal) VALUES (?, ?, ?, ?, ?)", (name, email, hashed_password, role, portal))
        user_id = cursor.lastrowid
        cursor.execute("""CREATE TABLE IF NOT EXISTS email_verifications (
            id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INT NOT NULL,
            token VARCHAR(128) NOT NULL UNIQUE, expires_at TIMESTAMP NOT NULL,
            verified BOOLEAN DEFAULT FALSE, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)""")
        verify_token = secrets.token_urlsafe(64)
        verify_hash = hashlib.sha256(verify_token.encode()).hexdigest()
        cursor.execute("INSERT INTO email_verifications (user_id, token, expires_at) VALUES (?, ?, datetime('now', '+24 hours'))", (user_id, verify_hash))
        conn.commit()
        return jsonify({"message": "Registration successful", "verify_token": verify_token}), 201
    except Exception as e:
        conn.rollback()
        logger.error(f"Registration error: {e}")
        return jsonify(safe_error()), 500
    finally:
        cursor.close()
        conn.close()

@auth_bp.route("/api/auth/verify-email", methods=["POST"])
@rate_limit(limit=5, period=60)
def verify_email():
    data = request.json
    token = data.get("token") if data else None
    if not token:
        return jsonify({"error": "Verification token required"}), 400
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("""CREATE TABLE IF NOT EXISTS email_verifications (
            id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INT NOT NULL,
            token VARCHAR(128) NOT NULL UNIQUE, expires_at TIMESTAMP NOT NULL,
            verified BOOLEAN DEFAULT FALSE, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)""")
        cursor.execute("SELECT user_id FROM email_verifications WHERE token = ? AND verified = 0 AND expires_at > datetime('now')", (token_hash,))
        row = cursor.fetchone()
        if not row:
            return jsonify({"error": "Invalid or expired verification token"}), 400
        user_id = row[0]
        cursor.execute("UPDATE email_verifications SET verified = 1 WHERE token = ?", (token_hash,))
        cursor.execute("UPDATE users SET email_verified = 1 WHERE id = ?", (user_id,))
        conn.commit()
        return jsonify({"message": "Email verified successfully"}), 200
    except Exception as e:
        conn.rollback()
        logger.error(f"Email verification error: {e}")
        return jsonify(safe_error()), 500
    finally:
        cursor.close()
        conn.close()

@auth_bp.route("/forgot-password", methods=["POST"])
@rate_limit(limit=5, period=60)
def forgot_password():
    data = request.json or {}
    email = (data.get("email") or "").strip()
    portal = (data.get("portal") or "lionix").strip().lower()
    if not email:
        return jsonify({"error": "Email is required"}), 400
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT id, name, email FROM users WHERE email = ? LIMIT 1", (email,))
        user = cursor.fetchone()
        if not user:
            return jsonify({"message": "If the email is registered, you will receive a reset link shortly."}), 200
        reset_token = secrets.token_urlsafe(32)
        token_hash = hashlib.sha256(reset_token.encode()).hexdigest()
        cursor.execute("INSERT INTO password_resets (user_id, token, expires_at) VALUES (?, ?, datetime('now', '+1 hour'))", (user["id"], token_hash))
        conn.commit()
        from ..utils.mailer import send_password_reset_email
        send_password_reset_email(user["name"], user["email"], reset_token, portal)
        return jsonify({"message": "If the email is registered, you will receive a reset link shortly."}), 200
    except Exception as e:
        conn.rollback()
        logger.error(f"Forgot password error: {e}")
        return jsonify(safe_error()), 500
    finally:
        cursor.close()
        conn.close()

@auth_bp.route("/reset-password", methods=["POST"])
@rate_limit(limit=10, period=60)
def reset_password():
    data = request.json or {}
    token = data.get("token")
    new_password = data.get("password")
    if not token or not new_password:
        return jsonify({"error": "Token and new password are required"}), 400
    is_strong, pw_msg = validate_password_strength(new_password)
    if not is_strong:
        return jsonify({"error": pw_msg}), 400
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT pr.id as reset_id, pr.user_id FROM password_resets pr WHERE pr.token = ? AND pr.used = 0 AND pr.expires_at > datetime('now') LIMIT 1", (token_hash,))
        reset_record = cursor.fetchone()
        if not reset_record:
            return jsonify({"error": "Invalid or expired reset token."}), 400
        user_id = reset_record["user_id"]
        try:
            if check_password_history(user_id, new_password):
                return jsonify({"error": "Password cannot be one of your recent passwords."}), 400
        except Exception:
            pass
        hashed_password = _bcrypt_hash(new_password.encode("utf-8")).decode("utf-8")
        cursor.execute("UPDATE users SET password = ? WHERE id = ?", (hashed_password, user_id))
        cursor.execute("UPDATE password_resets SET used = 1 WHERE id = ?", (reset_record["reset_id"],))
        try:
            store_password_history(user_id, hashed_password)
        except Exception:
            pass
        conn.commit()
        return jsonify({"message": "Password reset successful. You can now log in."}), 200
    except Exception as e:
        conn.rollback()
        logger.error(f"Reset password error: {e}")
        return jsonify(safe_error()), 500
    finally:
        cursor.close()
        conn.close()

@auth_bp.route("/login", methods=["POST"])
@rate_limit(limit=60, period=60)
def login():
    data = request.json
    login_id = data.get("email")
    password = data.get("password")
    if not login_id or not password:
        return jsonify({"error": "Email/Employee ID/Client ID and password are required"}), 400
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("""
            SELECT u.*, e.id as emp_db_id, e.employee_id,
                   c.id as client_db_id, c.client_id, c.company_name
            FROM users u
            LEFT JOIN employees e ON u.id = e.user_id
            LEFT JOIN clients c ON u.id = c.user_id
            WHERE LOWER(u.email) = LOWER(?) OR UPPER(e.employee_id) = UPPER(?) OR UPPER(c.client_id) = UPPER(?)
            LIMIT 1
        """, (login_id, login_id, login_id))
        user_record = cursor.fetchone()
        if not user_record:
            return jsonify({"error": "Invalid email or password"}), 401
        user_id = user_record["id"]
        locked, locked_until = is_account_locked(user_id)
        if locked:
            remaining = int((datetime.strptime(locked_until, "%Y-%m-%d %H:%M:%S") - datetime.now()).total_seconds()) if locked_until else BRUTE_FORCE_WINDOW_MINUTES * 60
            return jsonify({"error": f"Account locked due to too many failed login attempts. Try again in {max(60, remaining)} seconds."}), 429
        is_valid = _bcrypt_check(password.encode("utf-8"), user_record["password"].encode("utf-8"))
        if is_valid:
            requested_portal = data.get("portal", "lionix")
            user_portal = user_record.get("portal") or "lionix"
            if user_portal != "both" and user_portal != requested_portal:
                return jsonify({"error": "Unauthorized portal access"}), 403
            payload = {
                "id": user_id, "name": user_record["name"], "email": user_record["email"],
                "role": user_record["role"], "employee_id": user_record.get("employee_id"),
                "emp_db_id": user_record.get("emp_db_id"), "client_db_id": user_record.get("client_db_id"),
            }
            token = serializer.dumps(payload)
            refresh_token = secrets.token_urlsafe(64)
            refresh_hash = hashlib.sha256(refresh_token.encode()).hexdigest()
            csrf_token = secrets.token_hex(32)
            try:
                cursor.execute("DELETE FROM login_attempts WHERE user_id = ?;", (user_id,))
                cursor.execute("UPDATE refresh_tokens SET revoked = 1 WHERE user_id = ? AND revoked = 0;", (user_id,))
                cursor.execute("INSERT INTO refresh_tokens (user_id, token_hash, expires_at) VALUES (?, ?, datetime('now', '+7 days'));", (user_id, refresh_hash))
                cursor.execute("INSERT INTO csrf_tokens (user_id, token) VALUES (?, ?);", (user_id, csrf_token))
                try:
                    cursor.execute("UPDATE users SET last_seen = datetime('now') WHERE id = ?;", (user_id,))
                except Exception:
                    pass
                conn.commit()
            except Exception as ex:
                conn.rollback()
                logger.error(f"Session setup error: {ex}")
            response = jsonify({"message": "Login successful", "token": token, "refresh_token": refresh_token, "csrf_token": csrf_token, "user": payload})
            is_secure = os.getenv("FLASK_ENV") == "production" or request.is_secure
            response.set_cookie("token", token, httponly=True, secure=is_secure, samesite="Strict", max_age=ACCESS_TOKEN_MAX_AGE)
            response.set_cookie("refresh_token", refresh_token, httponly=True, secure=is_secure, samesite="Strict", path="/api/auth/refresh", max_age=REFRESH_TOKEN_MAX_AGE)
            return response, 200
        else:
            ip = request.headers.get("X-Forwarded-For", request.remote_addr) or "unknown"
            record_failed_attempt(user_id, ip)
            return jsonify({"error": "Invalid email or password"}), 401
    except Exception as e:
        conn.rollback()
        logger.error(f"Login error: {e}")
        return jsonify(safe_error()), 500
    finally:
        cursor.close()
        conn.close()

@auth_bp.route("/api/auth/refresh", methods=["POST"])
@rate_limit(limit=5, period=60)
def refresh_token():
    refresh_token_str = None
    auth_header = request.headers.get("X-Refresh-Token")
    if auth_header:
        refresh_token_str = auth_header
    if not refresh_token_str:
        refresh_token_str = request.cookies.get("refresh_token")
    if not refresh_token_str:
        return jsonify({"error": "Refresh token required"}), 401
    user_id, new_refresh = validate_and_rotate_refresh_token(refresh_token_str)
    if not user_id:
        return jsonify({"error": "Invalid or expired refresh token"}), 401
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("""
            SELECT u.*, e.id as emp_db_id, e.employee_id,
                   c.id as client_db_id, c.client_id, c.company_name
            FROM users u
            LEFT JOIN employees e ON u.id = e.user_id
            LEFT JOIN clients c ON u.id = c.user_id
            WHERE u.id = ?
        """, (user_id,))
        user_record = cursor.fetchone()
        if not user_record:
            return jsonify({"error": "User not found"}), 404
        payload = {"id": user_record["id"], "name": user_record["name"], "email": user_record["email"],
                   "role": user_record["role"], "employee_id": user_record.get("employee_id"),
                   "emp_db_id": user_record.get("emp_db_id"), "client_db_id": user_record.get("client_db_id")}
        new_access = serializer.dumps(payload)
        csrf_token = get_csrf_token(user_id)
        response = jsonify({"message": "Token refreshed", "token": new_access, "refresh_token": new_refresh, "csrf_token": csrf_token, "user": payload})
        is_secure = os.getenv("FLASK_ENV") == "production" or request.is_secure
        response.set_cookie("token", new_access, httponly=True, secure=is_secure, samesite="Strict", max_age=ACCESS_TOKEN_MAX_AGE)
        response.set_cookie("refresh_token", new_refresh, httponly=True, secure=is_secure, samesite="Strict", path="/api/auth/refresh", max_age=REFRESH_TOKEN_MAX_AGE)
        return response, 200
    except Exception as e:
        logger.error(f"Token refresh error: {e}")
        return jsonify(safe_error()), 500
    finally:
        cursor.close()
        conn.close()

@auth_bp.route("/api/auth/csrf-token", methods=["GET"])
def get_csrf():
    user = get_current_user()
    if not user:
        return jsonify({"error": "Unauthorized"}), 401
    token = get_csrf_token(user["id"])
    if not token:
        return jsonify(safe_error()), 500
    return jsonify({"csrf_token": token}), 200

@auth_bp.route("/api/auth/permissions", methods=["GET"])
def get_my_permissions():
    user = get_current_user()
    if not user:
        return jsonify({"error": "Unauthorized"}), 401
    perms = get_permissions_for_role(user.get("role", ""))
    return jsonify({"permissions": list(perms)}), 200

@auth_bp.route("/api/notifications/summary", methods=["GET"])
def notifications_summary():
    user = get_current_user()
    if not user:
        return jsonify({"error": "Unauthorized"}), 401
    user_id = user["id"]
    role = user["role"]
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT COUNT(*) AS count FROM announcements")
        ann_res = cursor.fetchone()
        announcement_count = ann_res["count"] if ann_res else 0
        cursor.execute("""
            SELECT COUNT(*) AS count FROM messages m
            JOIN conversation_members cm ON m.conversation_id = cm.conversation_id
            LEFT JOIN message_reads mr ON mr.message_id = m.id AND mr.user_id = ?
            WHERE cm.user_id = ? AND (m.sender_id IS NULL OR m.sender_id != ?) AND mr.id IS NULL
        """, (user_id, user_id, user_id))
        unread_res = cursor.fetchone()
        unread_chat_count = unread_res["count"] if unread_res else 0
        if role in ["admin", "hr_manager", "team_leader"]:
            cursor.execute("SELECT COUNT(*) AS count FROM leaves WHERE status = 'Pending'")
        else:
            cursor.execute("""
                SELECT COUNT(*) AS count FROM leaves l
                JOIN employees e ON l.employee_id = e.id
                WHERE e.user_id = ? AND l.status = 'Pending'
            """, (user_id,))
        leave_res = cursor.fetchone()
        pending_leaves_count = leave_res["count"] if leave_res else 0
        if role in ["admin", "hr_manager"]:
            cursor.execute("SELECT COUNT(*) AS count FROM tickets WHERE status IN ('Open', 'In Progress')")
        else:
            cursor.execute("SELECT COUNT(*) AS count FROM tickets WHERE user_id = ? AND status IN ('Open', 'In Progress')", (user_id,))
        ticket_res = cursor.fetchone()
        open_tickets_count = ticket_res["count"] if ticket_res else 0
        return jsonify({"announcement_count": announcement_count, "unread_chat_count": unread_chat_count,
                        "pending_leaves_count": pending_leaves_count, "open_tickets_count": open_tickets_count}), 200
    except Exception as e:
        logger.error(f"Error fetching notification summary: {e}")
        return jsonify({"error": "Failed to fetch notification summary"}), 500
    finally:
        cursor.close()
        conn.close()

@auth_bp.route("/api/audit-logs", methods=["GET"])
@require_role(["admin"])
def audit_logs():
    limit = request.args.get("limit", 100, type=int)
    offset = request.args.get("offset", 0, type=int)
    logs = get_audit_logs(limit=limit, offset=offset)
    return jsonify(logs), 200

@auth_bp.route("/logout", methods=["POST"])
def logout():
    token = None
    auth_header = request.headers.get("Authorization")
    if auth_header and auth_header.startswith("Bearer "):
        token = auth_header.split(" ")[1]
    if not token:
        token = request.cookies.get("token")
    if token:
        blacklist_token(token)
    user = get_current_user()
    if user:
        revoke_all_refresh_tokens(user["id"])
    response = jsonify({"message": "Logout successful"})
    response.delete_cookie("token")
    response.delete_cookie("refresh_token", path="/api/auth/refresh")
    return response, 200

@auth_bp.route("/profile", methods=["GET", "PUT"])
def profile():
    user = get_current_user()
    if not user:
        return jsonify({"error": "Unauthorized"}), 401
    conn = get_connection()
    cursor = conn.cursor()
    try:
        if request.method == "GET":
            if user["role"] == "employee":
                cursor.execute("SELECT u.name, u.email, e.* FROM users u JOIN employees e ON e.user_id = u.id WHERE u.id = ?", (user["id"],))
                profile_data = cursor.fetchone()
                if profile_data:
                    if profile_data.get("date_of_joining"):
                        profile_data["date_of_joining"] = profile_data["date_of_joining"]
                    if profile_data.get("salary") is not None:
                        profile_data["salary"] = float(profile_data["salary"])
                    else:
                        profile_data["salary"] = 35000.00
            elif user["role"] == "client":
                cursor.execute("SELECT u.name, u.email, c.* FROM users u JOIN clients c ON c.user_id = u.id WHERE u.id = ?", (user["id"],))
                profile_data = cursor.fetchone()
            else:
                cursor.execute("SELECT id, name, email, role FROM users WHERE id = ?", (user["id"],))
                profile_data = cursor.fetchone()
            return jsonify(dict(profile_data) if profile_data else {}), 200
        elif request.method == "PUT":
            data = request.json
            name = data.get("name")
            email = data.get("email")
            phone = data.get("phone_number")
            password = data.get("password")
            current_password = data.get("current_password")
            if name or email:
                cursor.execute("UPDATE users SET name = COALESCE(?, name), email = COALESCE(?, email) WHERE id = ?", (name, email, user["id"]))
            if password:
                if not current_password:
                    return jsonify({"error": "Current password is required to set a new password"}), 400
                cursor.execute("SELECT password FROM users WHERE id = ?", (user["id"],))
                stored = cursor.fetchone()
                if not stored or not _bcrypt_check(current_password.encode("utf-8"), stored["password"].encode("utf-8")):
                    return jsonify({"error": "Current password is incorrect"}), 403
                is_strong, pw_msg = validate_password_strength(password)
                if not is_strong:
                    return jsonify({"error": pw_msg}), 400
                hashed = _bcrypt_hash(password.encode("utf-8")).decode("utf-8")
                if not check_password_history(user["id"], hashed):
                    return jsonify({"error": "Password has been used recently. Choose a different password."}), 400
                store_password_history(user["id"], hashed)
                cursor.execute("UPDATE users SET password = ? WHERE id = ?", (hashed, user["id"]))
                revoke_all_refresh_tokens(user["id"])
            if user["role"] == "employee" and phone:
                cursor.execute("UPDATE employees SET phone_number = ? WHERE user_id = ?", (phone, user["id"]))
            if user["role"] == "client" and phone:
                cursor.execute("UPDATE clients SET phone_number = ? WHERE user_id = ?", (phone, user["id"]))
            conn.commit()
            return jsonify({"message": "Profile updated successfully"}), 200
    except Exception as e:
        conn.rollback()
        logger.error(f"Profile update error: {e}")
        return jsonify(safe_error()), 500
    finally:
        cursor.close()
        conn.close()

@auth_bp.route("/employees", methods=["GET"])
@require_role(["admin"])
def list_employees():
    portal = request.args.get("portal")
    conn = get_connection()
    cursor = conn.cursor()
    try:
        if portal:
            cursor.execute("SELECT u.name, u.email, e.* FROM employees e JOIN users u ON e.user_id = u.id WHERE u.portal = ? ORDER BY e.employee_id", (portal,))
        else:
            cursor.execute("SELECT u.name, u.email, e.* FROM employees e JOIN users u ON e.user_id = u.id ORDER BY e.employee_id")
        employees = cursor.fetchall()
        for emp in employees:
            if emp.get("salary") is not None:
                emp["salary"] = float(emp["salary"])
            else:
                emp["salary"] = 35000.00
        return jsonify([dict(e) for e in employees]), 200
    except Exception as e:
        logger.error(f"API error: {e}")
        return jsonify(safe_error()), 500
    finally:
        cursor.close()
        conn.close()

@auth_bp.route("/employees", methods=["POST"])
@require_role(["admin"])
def add_employee():
    data = request.json
    name = data.get("name", "").strip() if data.get("name") else ""
    email = data.get("email", "").strip() if data.get("email") else ""
    password = data.get("password")
    employee_id = data.get("employee_id")
    if employee_id:
        employee_id = employee_id.strip().upper()
    phone = data.get("phone_number")
    department = data.get("department")
    designation = data.get("designation")
    date_of_joining = data.get("date_of_joining") or date.today().isoformat()
    status = data.get("status", "Active")
    if not name or not email or not employee_id or not department or not designation:
        return jsonify({"error": "Required fields are missing"}), 400
    if len(name) < 2 or len(name) > 100:
        return jsonify({"error": "Name must be between 2 and 100 characters long"}), 400
    if not validate_email(email):
        return jsonify({"error": "Invalid email address format"}), 400
    if not password:
        alphabet = string.ascii_letters + string.digits + "!@#$%&*"
        password = ''.join(secrets.choice(alphabet) for _ in range(16))
        password += secrets.choice("!@#$%&*")
    else:
        is_strong, pw_msg = validate_password_strength(password)
        if not is_strong:
            return jsonify({"error": pw_msg}), 400
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT id FROM users WHERE email = ?", (email,))
        if cursor.fetchone():
            return jsonify({"error": "Email already exists in users"}), 400
        cursor.execute("SELECT id FROM employees WHERE UPPER(employee_id) = UPPER(?)", (employee_id,))
        if cursor.fetchone():
            return jsonify({"error": "Employee ID already exists"}), 400
        hashed_password = _bcrypt_hash(password.encode("utf-8")).decode("utf-8")
        salary = data.get("salary", 35000.00)
        if salary is not None:
            try:
                salary = float(salary)
            except ValueError:
                return jsonify({"error": "Invalid salary amount format"}), 400
        portal = data.get("portal", "lionix")
        cursor.execute("INSERT INTO users (name, email, password, role, portal) VALUES (?, ?, ?, 'employee', ?)", (name, email, hashed_password, portal))
        user_id = cursor.lastrowid
        cursor.execute("INSERT INTO employees (user_id, employee_id, phone_number, department, designation, date_of_joining, status, salary) VALUES (?, ?, ?, ?, ?, ?, ?, ?)", (user_id, employee_id, phone, department, designation, date_of_joining, status, salary))
        conn.commit()
        return jsonify({"message": f"Employee added successfully. Temporary password is '{password}'"}), 201
    except Exception as e:
        conn.rollback()
        logger.error(f"API error: {e}")
        return jsonify(safe_error()), 500
    finally:
        cursor.close()
        conn.close()

@auth_bp.route("/employees/<int:emp_id>", methods=["PUT"])
@require_role(["admin"])
def update_employee(emp_id):
    data = request.json
    name = data.get("name")
    email = data.get("email")
    phone = data.get("phone_number")
    department = data.get("department")
    designation = data.get("designation")
    date_of_joining = data.get("date_of_joining")
    status = data.get("status")
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT user_id FROM employees WHERE id = ?", (emp_id,))
        record = cursor.fetchone()
        if not record:
            return jsonify({"error": "Employee not found"}), 404
        user_id = record["user_id"]
        if email:
            cursor.execute("SELECT id FROM users WHERE email = ? AND id != ?", (email, user_id))
            if cursor.fetchone():
                return jsonify({"error": "Email is already taken by another user"}), 400
        if name or email:
            cursor.execute("UPDATE users SET name = COALESCE(?, name), email = COALESCE(?, email) WHERE id = ?", (name, email, user_id))
        salary = data.get("salary")
        if salary is not None:
            try:
                salary = float(salary)
            except ValueError:
                return jsonify({"error": "Invalid salary amount format"}), 400
        cursor.execute("UPDATE employees SET phone_number = ?, department = ?, designation = ?, date_of_joining = ?, status = ?, salary = COALESCE(?, salary) WHERE id = ?", (phone, department, designation, date_of_joining, status, salary, emp_id))
        conn.commit()
        return jsonify({"message": "Employee updated successfully"}), 200
    except Exception as e:
        conn.rollback()
        logger.error(f"API error: {e}")
        return jsonify(safe_error()), 500
    finally:
        cursor.close()
        conn.close()

@auth_bp.route("/employees/<int:emp_id>", methods=["DELETE"])
@require_role(["admin"])
def delete_employee(emp_id):
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT user_id FROM employees WHERE id = ?", (emp_id,))
        record = cursor.fetchone()
        if not record:
            return jsonify({"error": "Employee not found"}), 404
        user_id = record["user_id"]
        cursor.execute("DELETE FROM employees WHERE id = ?", (emp_id,))
        cursor.execute("DELETE FROM users WHERE id = ?", (user_id,))
        conn.commit()
        return jsonify({"message": "Employee deleted successfully"}), 200
    except Exception as e:
        conn.rollback()
        logger.error(f"API error: {e}")
        return jsonify(safe_error()), 500
    finally:
        cursor.close()
        conn.close()

@auth_bp.route("/announcements", methods=["GET"])
def get_announcements():
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT * FROM announcements ORDER BY created_at DESC")
        announcements = cursor.fetchall()
        for a in announcements:
            if a.get("created_at"):
                a["created_at"] = a["created_at"]
        return jsonify([dict(a) for a in announcements]), 200
    except Exception as e:
        logger.error(f"API error: {e}")
        return jsonify(safe_error()), 500
    finally:
        cursor.close()
        conn.close()

@auth_bp.route("/announcements", methods=["POST"])
@require_role(["admin"])
def create_announcement():
    data = request.json
    title = data.get("title")
    content = data.get("content")
    if not title or not content:
        return jsonify({"error": "Title and content are required"}), 400
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("INSERT INTO announcements (title, content) VALUES (?, ?)", (title, content))
        conn.commit()
        return jsonify({"message": "Announcement created successfully"}), 201
    except Exception as e:
        conn.rollback()
        logger.error(f"API error: {e}")
        return jsonify(safe_error()), 500
    finally:
        cursor.close()
        conn.close()

@auth_bp.route("/dashboard/stats", methods=["GET"])
def dashboard_stats():
    user = get_current_user()
    if not user:
        return jsonify({"error": "Unauthorized"}), 401
    conn = get_connection()
    cursor = conn.cursor()
    try:
        stats = {}
        if user["role"] == "admin":
            cursor.execute("SELECT COUNT(*) as count FROM users")
            stats["total_users"] = cursor.fetchone()["count"]
            cursor.execute("SELECT COUNT(*) as count FROM employees")
            stats["total_employees"] = cursor.fetchone()["count"]
            cursor.execute("SELECT COUNT(*) as count FROM jobs WHERE status = 'Open'")
            stats["open_jobs"] = cursor.fetchone()["count"]
            cursor.execute("SELECT COUNT(*) as count FROM tickets WHERE status IN ('Open', 'In Progress')")
            stats["open_tickets"] = cursor.fetchone()["count"]
            cursor.execute("SELECT COUNT(*) as count FROM clients")
            stats["total_clients"] = cursor.fetchone()["count"]
            cursor.execute("SELECT COUNT(*) as count FROM applications")
            stats["total_applications"] = cursor.fetchone()["count"]
        elif user["role"] == "employee":
            cursor.execute("SELECT COUNT(*) as count FROM tickets WHERE user_id = ? AND status IN ('Open', 'In Progress')", (user["id"],))
            stats["my_open_tickets"] = cursor.fetchone()["count"]
            cursor.execute("SELECT COUNT(*) as count FROM leaves WHERE employee_id = (SELECT id FROM employees WHERE user_id = ?) AND status LIKE '%Pending%'", (user["id"],))
            stats["my_pending_leaves"] = cursor.fetchone()["count"]
        stats["role"] = user["role"]
        stats["name"] = user["name"]
        return jsonify(stats), 200
    except Exception as e:
        logger.error(f"Dashboard stats error: {e}")
        return jsonify(safe_error()), 500
    finally:
        cursor.close()
        conn.close()

@auth_bp.route("/reports", methods=["GET"])
@require_role(["admin"])
def get_reports():
    report_type = request.args.get("type", "overview")
    conn = get_connection()
    cursor = conn.cursor()
    try:
        if report_type == "leaves":
            cursor.execute("""
                SELECT l.leave_type, l.status, COUNT(*) as count
                FROM leaves l GROUP BY l.leave_type, l.status ORDER BY l.leave_type
            """)
            return jsonify([dict(r) for r in cursor.fetchall()]), 200
        elif report_type == "tickets":
            cursor.execute("""
                SELECT t.category, t.status, COUNT(*) as count
                FROM tickets t GROUP BY t.category, t.status ORDER BY t.category
            """)
            return jsonify([dict(r) for r in cursor.fetchall()]), 200
        elif report_type == "attendance":
            cursor.execute("""
                SELECT a.status, COUNT(*) as count
                FROM attendance a GROUP BY a.status ORDER BY a.status
            """)
            return jsonify([dict(r) for r in cursor.fetchall()]), 200
        else:
            cursor.execute("SELECT COUNT(*) as count FROM users")
            total_users = cursor.fetchone()["count"]
            cursor.execute("SELECT COUNT(*) as count FROM employees")
            total_employees = cursor.fetchone()["count"]
            cursor.execute("SELECT COUNT(*) as count FROM jobs WHERE status = 'Open'")
            open_jobs = cursor.fetchone()["count"]
            cursor.execute("SELECT COUNT(*) as count FROM tickets WHERE status IN ('Open', 'In Progress')")
            open_tickets = cursor.fetchone()["count"]
            cursor.execute("SELECT COUNT(*) as count FROM clients")
            total_clients = cursor.fetchone()["count"]
            cursor.execute("SELECT COUNT(*) as count FROM applications")
            total_applications = cursor.fetchone()["count"]
            return jsonify({"total_users": total_users, "total_employees": total_employees,
                            "open_jobs": open_jobs, "open_tickets": open_tickets,
                            "total_clients": total_clients, "total_applications": total_applications}), 200
    except Exception as e:
        logger.error(f"Reports error: {e}")
        return jsonify(safe_error()), 500
    finally:
        cursor.close()
        conn.close()

@auth_bp.route("/designations", methods=["GET"])
def get_designations():
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT * FROM designations ORDER BY name")
        return jsonify([dict(r) for r in cursor.fetchall()]), 200
    except Exception as e:
        logger.error(f"Designations error: {e}")
        return jsonify(safe_error()), 500
    finally:
        cursor.close()
        conn.close()

@auth_bp.route("/designations", methods=["POST"])
@require_role(["admin"])
def create_designation():
    data = request.json
    name = data.get("name", "").strip()
    if not name:
        return jsonify({"error": "Designation name is required"}), 400
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("INSERT INTO designations (name) VALUES (?)", (name,))
        conn.commit()
        return jsonify({"message": "Designation created successfully"}), 201
    except Exception:
        conn.rollback()
        return jsonify({"error": "Designation already exists"}), 400
    finally:
        cursor.close()
        conn.close()
