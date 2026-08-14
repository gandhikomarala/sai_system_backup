"""
Leaves and Attendance Tracking blueprint routes for Lionix Portal.
Manages employee leaves lifecycle (applying, listing, approving/rejecting)
and daily attendance logs (clocking in/out, computing hours, status classification).
"""
import logging
from datetime import date, datetime, timezone, timedelta
from flask import Blueprint, request, jsonify
from ..database import get_connection
from ..auth import get_current_user
from ..config import safe_error

logger = logging.getLogger(__name__)
ALLOWED_LEAVE_COLUMNS = {"casual_leave", "sick_leave", "earned_leave", "emergency_leave"}
IST = timezone(timedelta(hours=5, minutes=30))
leaves_bp = Blueprint("leaves", __name__)

@leaves_bp.route("/leaves", methods=["GET"])
def get_leaves():
    user = get_current_user()
    if not user:
        return jsonify({"error": "Unauthorized"}), 401
    if user["role"] not in ("admin", "employee"):
        return jsonify({"error": "Forbidden: Leave data is only accessible to employees and admins"}), 403
    conn = get_connection()
    cursor = conn.cursor()
    try:
        scope = request.args.get("scope")
        is_approver = False
        if user["role"] == "admin":
            is_approver = True
        else:
            cursor.execute("SELECT designation FROM employees WHERE user_id = ?", (user["id"],))
            res = cursor.fetchone()
            if res:
                designation = res["designation"] or ""
                designation = designation.lower()
                if "team leader" in designation or "team lead" in designation or "hr" in designation or "human resource" in designation:
                    is_approver = True
        if (scope == "all" and is_approver) or user["role"] == "admin":
            cursor.execute("""
                SELECT l.*, e.employee_id, u.name, e.department, e.designation,
                       e.casual_leave, e.sick_leave, e.earned_leave, e.emergency_leave
                FROM leaves l
                JOIN employees e ON l.employee_id = e.id
                JOIN users u ON e.user_id = u.id
                ORDER BY l.status DESC, l.created_at DESC
            """)
        elif user["role"] == "employee" and user.get("emp_db_id"):
            cursor.execute("SELECT * FROM leaves WHERE employee_id = ? ORDER BY created_at DESC", (user["emp_db_id"],))
        else:
            return jsonify([]), 200
        records = cursor.fetchall()
        for rec in records:
            if rec.get("start_date"):
                rec["start_date"] = rec["start_date"]
            if rec.get("end_date"):
                rec["end_date"] = rec["end_date"]
            if rec.get("created_at"):
                rec["created_at"] = rec["created_at"]
        return jsonify([dict(r) for r in records]), 200
    except Exception as e:
        logger.error(f"Leaves API error: {e}")
        return jsonify(safe_error()), 500
    finally:
        cursor.close()
        conn.close()

@leaves_bp.route("/leaves", methods=["POST"])
def apply_leave():
    user = get_current_user()
    if not user or user["role"] != "employee":
        return jsonify({"error": "Forbidden"}), 403
    data = request.json
    leave_type = data.get("leave_type")
    start_date_str = data.get("start_date")
    end_date_str = data.get("end_date")
    reason = data.get("reason")
    if not leave_type or not start_date_str or not end_date_str:
        return jsonify({"error": "Required fields are missing"}), 400
    if leave_type not in ["Casual", "Sick", "Earned", "Emergency"]:
        return jsonify({"error": "Invalid leave type. Must be Casual, Sick, Earned, or Emergency."}), 400
    start_date = datetime.strptime(start_date_str, "%Y-%m-%d").date()
    end_date = datetime.strptime(end_date_str, "%Y-%m-%d").date()
    if start_date > end_date:
        return jsonify({"error": "Start date must be before end date"}), 400
    leave_days = (end_date - start_date).days + 1
    if leave_days != 1:
        return jsonify({"error": "Leave duration must be exactly 1 day."}), 400
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT * FROM employees WHERE id = ?", (user["emp_db_id"],))
        emp = cursor.fetchone()
        if not emp:
            return jsonify({"error": "Employee profile not found. Please contact the administrator."}), 404
        start_of_month = date(start_date.year, start_date.month, 1)
        if start_date.month == 12:
            end_of_month = date(start_date.year + 1, 1, 1)
        else:
            end_of_month = date(start_date.year, start_date.month + 1, 1)
        cursor.execute("""
            SELECT COUNT(*) FROM leaves
            WHERE employee_id = ?
              AND status NOT IN ('Rejected', 'TL Rejected', 'HR Rejected')
              AND start_date >= ? AND start_date < ?
        """, (user["emp_db_id"], start_of_month.isoformat(), end_of_month.isoformat()))
        month_leaves_count = cursor.fetchone()[0]
        if month_leaves_count >= 1:
            return jsonify({"error": "You can only take 1 day of leave per calendar month. You already have a pending or approved leave in this calendar month."}), 400
        cursor.execute("INSERT INTO leaves (employee_id, leave_type, start_date, end_date, reason, status) VALUES (?, ?, ?, ?, ?, 'Pending TL Approval')", (user["emp_db_id"], leave_type, start_date.isoformat(), end_date.isoformat(), reason))
        conn.commit()
        return jsonify({"message": "Leave application submitted successfully."}), 201
    except Exception as e:
        conn.rollback()
        logger.error(f"Leaves API error: {e}")
        return jsonify(safe_error()), 500
    finally:
        cursor.close()
        conn.close()

@leaves_bp.route("/leaves/<int:leave_id>", methods=["DELETE"])
def revert_leave(leave_id):
    user = get_current_user()
    if not user:
        return jsonify({"error": "Unauthorized"}), 401
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT * FROM leaves WHERE id = ?", (leave_id,))
        leave = cursor.fetchone()
        if not leave:
            return jsonify({"error": "Leave request not found"}), 404
        if user["role"] != "admin" and leave["employee_id"] != user.get("emp_db_id"):
            return jsonify({"error": "Forbidden - You can only revert your own leave applications."}), 403
        cursor.execute("UPDATE leaves SET status = 'Withdrawn' WHERE id = ?", (leave_id,))
        cursor.execute("DELETE FROM attendance WHERE employee_id = ? AND date >= ? AND date <= ? AND status = 'Leave'", (leave["employee_id"], leave["start_date"], leave["end_date"]))
        conn.commit()
        return jsonify({"message": "Leave application reverted successfully."}), 200
    except Exception as e:
        conn.rollback()
        logger.error(f"Revert leave error: {e}")
        return jsonify(safe_error()), 500
    finally:
        cursor.close()
        conn.close()

@leaves_bp.route("/leaves/<int:leave_id>", methods=["PUT"])
def review_leave(leave_id):
    user = get_current_user()
    if not user:
        return jsonify({"error": "Unauthorized"}), 401
    conn = get_connection()
    cursor = conn.cursor()
    try:
        is_approver = False
        designation = ""
        if user["role"] == "admin":
            is_approver = True
        else:
            cursor.execute("SELECT designation FROM employees WHERE user_id = ?", (user["id"],))
            res = cursor.fetchone()
            if res:
                designation = res["designation"] or ""
                designation = designation.lower()
                if "team leader" in designation or "team lead" in designation or "hr" in designation or "human resource" in designation:
                    is_approver = True
        if not is_approver:
            return jsonify({"error": "Forbidden"}), 403
        data = request.json
        action = data.get("status")
        if action not in ["Approved", "Rejected"]:
            return jsonify({"error": "Status must be Approved or Rejected"}), 400
        cursor.execute("SELECT * FROM leaves WHERE id = ?", (leave_id,))
        leave = cursor.fetchone()
        if not leave:
            return jsonify({"error": "Leave request not found"}), 404
        current_status = leave["status"]
        if current_status == "Pending":
            current_status = "Pending TL Approval"
        is_tl = "team leader" in designation or "team lead" in designation
        is_hr = "hr" in designation or "human resource" in designation
        is_admin = user["role"] == "admin"
        if action == "Approved":
            if is_admin:
                new_status = "Approved by Admin"
            elif is_hr:
                new_status = "Approved by HR"
            elif is_tl:
                new_status = "Pending HR Approval"
            else:
                new_status = "Approved by Admin"
        else:
            if is_admin:
                new_status = "Rejected by Admin"
            elif is_hr:
                new_status = "Rejected by HR"
            elif is_tl:
                new_status = "Rejected by Team Lead"
            else:
                new_status = "Rejected by Admin"
        if "Approved" in new_status and new_status != "Pending HR Approval":
            emp_id = leave["employee_id"]
            leave_days = (datetime.strptime(leave["end_date"], "%Y-%m-%d").date() - datetime.strptime(leave["start_date"], "%Y-%m-%d").date()).days + 1
            leave_type = leave["leave_type"]
            balance_col = f"{leave_type.lower()}_leave"
            if balance_col in ALLOWED_LEAVE_COLUMNS:
                cursor.execute(f"SELECT {balance_col} FROM employees WHERE id = ?", (emp_id,))
                emp_row = cursor.fetchone()
                if emp_row:
                    balance = emp_row[balance_col]
                    if balance >= leave_days:
                        cursor.execute(f"UPDATE employees SET {balance_col} = {balance_col} - ? WHERE id = ?", (leave_days, emp_id))
            curr = datetime.strptime(leave["start_date"], "%Y-%m-%d").date()
            end = datetime.strptime(leave["end_date"], "%Y-%m-%d").date()
            while curr <= end:
                cursor.execute("INSERT OR IGNORE INTO attendance (employee_id, date, status, check_in, check_out, working_hours) VALUES (?, ?, 'Leave', '09:00:00', '17:00:00', 8.0)", (emp_id, curr.isoformat()))
                curr = curr + timedelta(days=1)
        cursor.execute("UPDATE leaves SET status = ? WHERE id = ?", (new_status, leave_id))
        conn.commit()
        return jsonify({"message": f"Leave request status updated to '{new_status}'", "new_status": new_status, "leave_id": leave_id}), 200
    except Exception as e:
        conn.rollback()
        logger.error(f"Leaves API error: {e}")
        return jsonify(safe_error()), 500
    finally:
        cursor.close()
        conn.close()

@leaves_bp.route("/attendance", methods=["GET"])
def get_attendance():
    user = get_current_user()
    if not user:
        return jsonify({"error": "Unauthorized"}), 401
    if user["role"] not in ("admin", "employee"):
        return jsonify({"error": "Forbidden: Attendance data is only accessible to employees and admins"}), 403
    conn = get_connection()
    cursor = conn.cursor()
    try:
        if user["role"] == "admin":
            cursor.execute("""
                SELECT a.*, e.employee_id, u.name, e.department, e.designation
                FROM attendance a
                JOIN employees e ON a.employee_id = e.id
                JOIN users u ON e.user_id = u.id
                ORDER BY a.date DESC, a.check_in DESC
            """)
            records = cursor.fetchall()
        else:
            cursor.execute("""
                SELECT a.* FROM attendance a
                JOIN employees e ON a.employee_id = e.id
                WHERE e.user_id = ?
                ORDER BY a.date DESC
            """, (user["id"],))
            records = cursor.fetchall()
        for rec in records:
            if rec.get("date"):
                rec["date"] = rec["date"]
            if rec.get("check_in"):
                rec["check_in"] = rec["check_in"]
            if rec.get("check_out"):
                rec["check_out"] = rec["check_out"]
            if rec.get("working_hours"):
                rec["working_hours"] = float(rec["working_hours"])
        return jsonify([dict(r) for r in records]), 200
    except Exception as e:
        logger.error(f"Leaves API error: {e}")
        return jsonify(safe_error()), 500
    finally:
        cursor.close()
        conn.close()

@leaves_bp.route("/attendance/checkin", methods=["POST"])
def check_in():
    user = get_current_user()
    if not user:
        return jsonify({"error": "Unauthorized: Please log in first"}), 401
    conn = get_connection()
    cursor = conn.cursor()
    ist_now = datetime.now(IST)
    today_date = ist_now.date()
    current_time = ist_now.strftime("%H:%M:%S")
    try:
        emp_db_id = user.get("emp_db_id")
        if not emp_db_id:
            cursor.execute("SELECT id FROM employees WHERE user_id = ?", (user["id"],))
            emp_row = cursor.fetchone()
            if emp_row:
                emp_db_id = emp_row[0]
            elif user.get("role") in ["employee", "admin", "team_leader"]:
                cursor.execute("INSERT INTO employees (user_id, employee_id, department, designation, status) VALUES (?, ?, 'Engineering', 'Staff Member', 'Active')", (user["id"], f"EMP_{user['id']}"))
                emp_db_id = cursor.lastrowid
                conn.commit()
            else:
                return jsonify({"error": "Forbidden: Only employees can mark attendance"}), 403
        if not emp_db_id:
            return jsonify({"error": "Forbidden: Only employees can mark attendance"}), 403
        cursor.execute("SELECT id FROM attendance WHERE employee_id = ? AND date = ?", (emp_db_id, today_date.isoformat()))
        if cursor.fetchone():
            return jsonify({"error": "Already checked in today"}), 400
        cursor.execute("INSERT INTO attendance (employee_id, date, check_in, status) VALUES (?, ?, ?, 'Present')", (emp_db_id, today_date.isoformat(), current_time))
        conn.commit()
        return jsonify({"message": f"Checked in successfully at {current_time}"}), 201
    except Exception as e:
        conn.rollback()
        logger.error(f"Leaves API error: {e}")
        return jsonify(safe_error()), 500
    finally:
        cursor.close()
        conn.close()

@leaves_bp.route("/attendance/checkout", methods=["POST"])
def check_out():
    user = get_current_user()
    if not user:
        return jsonify({"error": "Unauthorized: Please log in first"}), 401
    conn = get_connection()
    cursor = conn.cursor()
    ist_now = datetime.now(IST)
    today_date = ist_now.date()
    current_time_str = ist_now.strftime("%H:%M:%S")
    current_time = ist_now.time()
    try:
        emp_db_id = user.get("emp_db_id")
        if not emp_db_id:
            cursor.execute("SELECT id FROM employees WHERE user_id = ?", (user["id"],))
            emp_row = cursor.fetchone()
            if emp_row:
                emp_db_id = emp_row["id"]
            elif user.get("role") in ["employee", "admin", "team_leader"]:
                cursor.execute("INSERT INTO employees (user_id, employee_id, department, designation, status) VALUES (?, ?, 'Engineering', 'Staff Member', 'Active')", (user["id"], f"EMP_{user['id']}"))
                emp_db_id = cursor.lastrowid
                conn.commit()
            else:
                return jsonify({"error": "Forbidden: Only employees can mark attendance"}), 403
        if not emp_db_id:
            return jsonify({"error": "Forbidden: Only employees can mark attendance"}), 403
        cursor.execute("SELECT * FROM attendance WHERE employee_id = ? AND date = ?", (emp_db_id, today_date.isoformat()))
        record = cursor.fetchone()
        if not record:
            return jsonify({"error": "You must check in first before checking out"}), 400
        if record.get("check_out"):
            return jsonify({"error": "Already checked out today"}), 400
        check_in_time = datetime.strptime(record["check_in"], "%H:%M:%S").time()
        dt_in = datetime.combine(date.min, check_in_time)
        dt_out = datetime.combine(date.min, current_time)
        delta = dt_out - dt_in
        working_hours = max(0.0, delta.total_seconds() / 3600.0)
        status = 'Present'
        if working_hours >= 8.0:
            status = 'Present'
        elif working_hours >= 4.0:
            status = 'Half Day'
        else:
            status = 'Absent'
        cursor.execute("UPDATE attendance SET check_out = ?, working_hours = ?, status = ? WHERE id = ?", (current_time_str, working_hours, status, record["id"]))
        conn.commit()
        return jsonify({"message": f"Checked out successfully at {current_time_str}. Total hours: {working_hours:.2f} ({status})"}), 200
    except Exception as e:
        conn.rollback()
        logger.error(f"Leaves API error: {e}")
        return jsonify(safe_error()), 500
    finally:
        cursor.close()
        conn.close()
