"""
Real-Time Chat blueprint route handlers for Lionix Portal.
Implements instant messaging using Server-Sent Events (SSE).
Supports Direct Messages (DMs) and group chat rooms.
"""
import json
import queue
import logging
from flask import Blueprint, request, jsonify, Response
from ..database import get_connection
from ..auth import get_current_user, serializer, check_is_team_leader, TOKEN_MAX_AGE
from ..config import safe_error

logger = logging.getLogger(__name__)
chat_bp = Blueprint("chat", __name__)
user_queues = {}

def register_queue(user_id, q):
    user_queues.setdefault(user_id, set()).add(q)

def unregister_queue(user_id, q):
    queues = user_queues.get(user_id)
    if queues:
        queues.discard(q)
        if not queues:
            user_queues.pop(user_id, None)

@chat_bp.route("/chat/stream")
def chat_stream():
    token = None
    auth_header = request.headers.get("Authorization")
    if auth_header and auth_header.startswith("Bearer "):
        token = auth_header.split(" ")[1]
    if not token:
        token = request.args.get("token")
    if not token:
        token = request.cookies.get("token")
    if not token:
        return "Unauthorized", 401
    try:
        user = serializer.loads(token, max_age=TOKEN_MAX_AGE)
    except Exception:
        return "Unauthorized", 401
    user_id = user["id"]
    q = queue.Queue(maxsize=100)
    register_queue(user_id, q)

    def event_stream():
        try:
            yield "data: {\"type\": \"connected\"}\n\n"
            ping_counter = 0
            while True:
                try:
                    msg_data = q.get(timeout=1)
                    yield f"data: {msg_data}\n\n"
                except queue.Empty:
                    yield ":keepalive\n\n"
                    ping_counter += 1
                    if ping_counter >= 20:
                        yield "data: {\"type\": \"ping\"}\n\n"
                        ping_counter = 0
        finally:
            unregister_queue(user_id, q)
    return Response(event_stream(), mimetype="text/event-stream")

@chat_bp.route("/chat/user-details", methods=["GET"])
def chat_user_details():
    user = get_current_user()
    if not user:
        return jsonify({"error": "Unauthorized"}), 401
    conn = get_connection()
    cursor = conn.cursor()
    try:
        designation = ""
        if user["role"] != "admin":
            cursor.execute("SELECT designation FROM employees WHERE user_id = ?", (user["id"],))
            res = cursor.fetchone()
            if res:
                designation = (res["designation"] or "").lower()
        is_tl = user.get("role") in ["admin", "team_leader"] or "team leader" in designation or "team lead" in designation
        can_approve = user.get("role") == "admin" or "team leader" in designation or "team lead" in designation or "hr" in designation or "human resource" in designation
        is_hr = user.get("role") == "admin" or "hr" in designation or "human resource" in designation
        return jsonify({"id": user["id"], "name": user["name"], "email": user["email"], "role": user["role"],
                        "employee_id": user.get("employee_id"), "is_team_leader": is_tl,
                        "can_approve_leaves": can_approve, "is_hr": is_hr}), 200
    except Exception as e:
        logger.error(f"Chat API error: {e}")
        return jsonify(safe_error()), 500
    finally:
        cursor.close()
        conn.close()

@chat_bp.route("/chat/heartbeat", methods=["POST"])
def chat_heartbeat():
    user = get_current_user()
    if not user:
        return jsonify({"error": "Unauthorized"}), 401
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("UPDATE users SET last_seen = datetime('now') WHERE id = ?", (user["id"],))
        conn.commit()
        return jsonify({"status": "ok"}), 200
    except Exception as e:
        conn.rollback()
        return jsonify(safe_error()), 500
    finally:
        cursor.close()
        conn.close()

@chat_bp.route("/chat/users", methods=["GET"])
def chat_list_users():
    user = get_current_user()
    if not user:
        return jsonify({"error": "Unauthorized"}), 401
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("UPDATE users SET last_seen = datetime('now') WHERE id = ?", (user["id"],))
        conn.commit()
        if user.get("role") == "client":
            cursor.execute("SELECT id, name, email, role FROM users WHERE role = 'admin' AND id != ? ORDER BY name ASC", (user["id"],))
        else:
            cursor.execute("SELECT id, name, email, role FROM users WHERE role IN ('employee', 'admin', 'team_leader') AND id != ? ORDER BY name ASC", (user["id"],))
        users = cursor.fetchall()
        result = []
        for u in users:
            u_dict = dict(u)
            u_dict["is_online"] = False
            result.append(u_dict)
        return jsonify(result), 200
    except Exception as e:
        logger.error(f"Chat API error: {e}")
        return jsonify(safe_error()), 500
    finally:
        cursor.close()
        conn.close()

@chat_bp.route("/chat/conversations", methods=["POST"])
def chat_create_conversation():
    user = get_current_user()
    if not user:
        return jsonify({"error": "Unauthorized"}), 401
    data = request.json
    conv_type = data.get("type", "dm")
    name = data.get("name")
    members = data.get("members", [])
    if conv_type not in ["dm", "group"]:
        return jsonify({"error": "Invalid conversation type"}), 400
    conn = get_connection()
    cursor = conn.cursor()
    try:
        if conv_type == "group":
            is_tl = check_is_team_leader(user, cursor)
            if not is_tl:
                return jsonify({"error": "Only Admins and Team Leaders can create group chats."}), 403
            if not name:
                return jsonify({"error": "Group name is required."}), 400
        else:
            if len(members) != 1:
                return jsonify({"error": "DM requires exactly 1 counterparty user ID."}), 400
        if user.get("role") == "client":
            if conv_type != "dm":
                return jsonify({"error": "Clients are only allowed to start direct messages."}), 403
            counterparty_id = members[0]
            cursor.execute("SELECT role FROM users WHERE id = ?", (counterparty_id,))
            counterparty = cursor.fetchone()
            if not counterparty or counterparty["role"] != "admin":
                return jsonify({"error": "Clients can only initiate chats with administrators."}), 403
        members = [m_id for m_id in members if m_id != user["id"]]
        all_member_ids = list(set([user["id"]] + members))
        if conv_type == "dm":
            cursor.execute("""
                SELECT c.id FROM conversations c
                JOIN conversation_members cm1 ON c.id = cm1.conversation_id AND cm1.user_id = ?
                JOIN conversation_members cm2 ON c.id = cm2.conversation_id AND cm2.user_id = ?
                WHERE c.type = 'dm'
            """, (all_member_ids[0], all_member_ids[1]))
            existing = cursor.fetchone()
            if existing:
                return jsonify({"id": existing["id"], "message": "DM already exists"}), 200
        cursor.execute("INSERT INTO conversations (type, name, created_by) VALUES (?, ?, ?)", (conv_type, name if conv_type == "group" else None, user["id"]))
        conv_id = cursor.lastrowid
        for m_id in all_member_ids:
            cursor.execute("INSERT OR IGNORE INTO conversation_members (conversation_id, user_id) VALUES (?, ?)", (conv_id, m_id))
        conn.commit()
        try:
            event_payload = json.dumps({"type": "conversation_update", "conversation_id": conv_id, "conversation_type": conv_type})
            for m_id in all_member_ids:
                queues = user_queues.get(m_id)
                if queues:
                    for q in list(queues):
                        try:
                            q.put_nowait(event_payload)
                        except queue.Full:
                            pass
        except Exception as push_err:
            print("SSE conversation update push error:", push_err)
        return jsonify({"id": conv_id, "type": conv_type, "name": name, "message": "Conversation created successfully"}), 201
    except Exception as e:
        conn.rollback()
        logger.error(f"Chat API error: {e}")
        return jsonify(safe_error()), 500
    finally:
        cursor.close()
        conn.close()

@chat_bp.route("/chat/conversations", methods=["GET"])
@chat_bp.route("/chat/groups", methods=["GET"])
def chat_list_conversations():
    user = get_current_user()
    if not user:
        return jsonify({"error": "Unauthorized"}), 401
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("""
            SELECT c.id, c.type, c.name as group_name, c.created_by, c.created_at,
                   (SELECT m.content FROM messages m WHERE m.conversation_id = c.id ORDER BY m.sent_at DESC LIMIT 1) as last_message,
                   (SELECT m.sent_at FROM messages m WHERE m.conversation_id = c.id ORDER BY m.sent_at DESC LIMIT 1) as last_message_time,
                   (SELECT COUNT(m.id) FROM messages m
                    LEFT JOIN message_reads mr ON m.id = mr.message_id AND mr.user_id = ?
                    WHERE m.conversation_id = c.id AND mr.id IS NULL AND m.sender_id != ?) as unread_count
            FROM conversations c
            JOIN conversation_members cm ON c.id = cm.conversation_id AND cm.user_id = ?
            ORDER BY COALESCE(
                (SELECT m.sent_at FROM messages m WHERE m.conversation_id = c.id ORDER BY m.sent_at DESC LIMIT 1),
                c.created_at
            ) DESC
        """, (user["id"], user["id"], user["id"]))
        conversations = cursor.fetchall()
        valid_conversations = []
        for c in conversations:
            c_dict = dict(c)
            if c_dict["type"] == "dm":
                cursor.execute("SELECT u.id, u.name, u.email FROM conversation_members cm JOIN users u ON cm.user_id = u.id WHERE cm.conversation_id = ? AND u.id != ?", (c_dict["id"], user["id"]))
                other = cursor.fetchone()
                if other:
                    c_dict["dm_user"] = dict(other)
                    valid_conversations.append(c_dict)
            else:
                valid_conversations.append(c_dict)
        return jsonify(valid_conversations), 200
    except Exception as e:
        logger.error(f"Chat API error: {e}")
        return jsonify(safe_error()), 500
    finally:
        cursor.close()
        conn.close()

@chat_bp.route("/chat/conversations/<int:conv_id>/messages", methods=["GET"])
def chat_get_messages(conv_id):
    user = get_current_user()
    if not user:
        return jsonify({"error": "Unauthorized"}), 401
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT type, name FROM conversations WHERE id = ?", (conv_id,))
        conv = cursor.fetchone()
        if not conv:
            return jsonify({"error": "Conversation not found"}), 404
        cursor.execute("SELECT id FROM conversation_members WHERE conversation_id = ? AND user_id = ?", (conv_id, user["id"]))
        is_member = cursor.fetchone() is not None
        is_tl = check_is_team_leader(user, cursor)
        is_admin = user.get("role") == "admin"
        allowed = is_member or is_admin or (is_tl and conv["type"] == "group")
        if not allowed:
            return jsonify({"error": "Access denied"}), 403
        if user.get("role") == "client":
            if conv["type"] != "dm":
                return jsonify({"error": "Access denied"}), 403
            cursor.execute("SELECT u.role FROM conversation_members cm JOIN users u ON cm.user_id = u.id WHERE cm.conversation_id = ? AND u.id != ?", (conv_id, user["id"]))
            counterparty = cursor.fetchone()
            if not counterparty or counterparty["role"] != "admin":
                return jsonify({"error": "Access denied"}), 403
        cursor.execute("SELECT m.id, m.conversation_id, m.sender_id, u.name as sender_name, u.email as sender_email, m.content, m.sent_at FROM messages m LEFT JOIN users u ON m.sender_id = u.id WHERE m.conversation_id = ? ORDER BY m.sent_at ASC", (conv_id,))
        messages = cursor.fetchall()
        messages_list = [dict(m) for m in messages]
        members_list = []
        if conv["type"] == "group":
            cursor.execute("SELECT u.id, u.name, u.email, u.role, e.designation FROM conversation_members cm JOIN users u ON cm.user_id = u.id LEFT JOIN employees e ON u.id = e.user_id WHERE cm.conversation_id = ? ORDER BY u.name ASC", (conv_id,))
            members_list = [dict(m) for m in cursor.fetchall()]
            if not members_list:
                cursor.execute("SELECT u.id, u.name, u.email, u.role, e.designation FROM users u LEFT JOIN employees e ON u.id = e.user_id WHERE u.role IN ('employee', 'admin', 'team_leader') ORDER BY u.name ASC")
                members_list = [dict(m) for m in cursor.fetchall()]
        return jsonify({"conversation": {"id": conv_id, "type": conv["type"], "group_name": conv["name"]}, "messages": messages_list, "members": members_list}), 200
    except Exception as e:
        logger.error(f"Chat API error: {e}")
        return jsonify(safe_error()), 500
    finally:
        cursor.close()
        conn.close()

@chat_bp.route("/chat/conversations/<int:conv_id>/messages", methods=["POST"])
def chat_send_message(conv_id):
    user = get_current_user()
    if not user:
        return jsonify({"error": "Unauthorized"}), 401
    data = request.json
    content = data.get("content")
    if not content:
        return jsonify({"error": "Message content is required"}), 400
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT type FROM conversations WHERE id = ?", (conv_id,))
        conv = cursor.fetchone()
        if not conv:
            return jsonify({"error": "Conversation not found"}), 404
        cursor.execute("SELECT id FROM conversation_members WHERE conversation_id = ? AND user_id = ?", (conv_id, user["id"]))
        is_member = cursor.fetchone() is not None
        is_tl = check_is_team_leader(user, cursor)
        is_admin = user.get("role") == "admin"
        if not is_member:
            if conv["type"] == "group" and (is_admin or is_tl):
                cursor.execute("INSERT OR IGNORE INTO conversation_members (conversation_id, user_id) VALUES (?, ?)", (conv_id, user["id"]))
                conn.commit()
            else:
                return jsonify({"error": "You are not a member of this conversation"}), 403
        if user.get("role") == "client":
            cursor.execute("SELECT type FROM conversations WHERE id = ?", (conv_id,))
            conv = cursor.fetchone()
            if not conv or conv["type"] != "dm":
                return jsonify({"error": "Forbidden"}), 403
            cursor.execute("SELECT u.role FROM conversation_members cm JOIN users u ON cm.user_id = u.id WHERE cm.conversation_id = ? AND u.id != ?", (conv_id, user["id"]))
            counterparty = cursor.fetchone()
            if not counterparty or counterparty["role"] != "admin":
                return jsonify({"error": "Forbidden"}), 403
        cursor.execute("INSERT INTO messages (conversation_id, sender_id, content) VALUES (?, ?, ?)", (conv_id, user["id"], content))
        msg_id = cursor.lastrowid
        cursor.execute("INSERT OR IGNORE INTO message_reads (message_id, user_id) VALUES (?, ?)", (msg_id, user["id"]))
        conn.commit()
        try:
            event_payload = json.dumps({"type": "message", "conversation_id": conv_id, "message": {"id": msg_id, "conversation_id": conv_id, "sender_id": user["id"], "sender_name": user["name"], "content": content, "sent_at": "now"}})
            cursor.execute("SELECT user_id FROM conversation_members WHERE conversation_id = ?", (conv_id,))
            members = cursor.fetchall()
            for m in members:
                member_id = m["user_id"] if isinstance(m, dict) else m[0]
                queues = user_queues.get(member_id)
                if queues:
                    for q in list(queues):
                        try:
                            q.put_nowait(event_payload)
                        except queue.Full:
                            pass
        except Exception as push_err:
            print("SSE message push error:", push_err)
        return jsonify({"id": msg_id, "conversation_id": conv_id, "sender_id": user["id"], "sender_name": user["name"], "content": content, "sent_at": "now"}), 201
    except Exception as e:
        conn.rollback()
        logger.error(f"Chat API error: {e}")
        return jsonify(safe_error()), 500
    finally:
        cursor.close()
        conn.close()

@chat_bp.route("/chat/conversations/<int:conv_id>/read", methods=["POST"])
def chat_mark_read(conv_id):
    user = get_current_user()
    if not user:
        return jsonify({"error": "Unauthorized"}), 401
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT id FROM messages WHERE conversation_id = ? AND sender_id != ?", (conv_id, user["id"]))
        messages = cursor.fetchall()
        for msg in messages:
            msg_id = msg[0]
            cursor.execute("INSERT OR IGNORE INTO message_reads (message_id, user_id) VALUES (?, ?)", (msg_id, user["id"]))
        conn.commit()
        return jsonify({"message": "Conversation marked as read"}), 200
    except Exception as e:
        conn.rollback()
        logger.error(f"Chat API error: {e}")
        return jsonify(safe_error()), 500
    finally:
        cursor.close()
        conn.close()

@chat_bp.route("/chat/admin/all", methods=["GET"])
def chat_admin_all():
    user = get_current_user()
    if not user or user.get("role") != "admin":
        return jsonify({"error": "Forbidden"}), 403
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT c.id, c.type, c.name as group_name, c.created_at, (SELECT m.content FROM messages m WHERE m.conversation_id = c.id ORDER BY m.sent_at DESC LIMIT 1) as last_message, (SELECT m.sent_at FROM messages m WHERE m.conversation_id = c.id ORDER BY m.sent_at DESC LIMIT 1) as last_message_time FROM conversations c ORDER BY c.created_at DESC")
        conversations = cursor.fetchall()
        result = []
        for c in conversations:
            c_dict = dict(c)
            if c_dict["type"] == "dm":
                cursor.execute("SELECT u.id, u.name, u.email FROM conversation_members cm JOIN users u ON cm.user_id = u.id WHERE cm.conversation_id = ?", (c_dict["id"],))
                c_dict["dm_members"] = [dict(m) for m in cursor.fetchall()]
            result.append(c_dict)
        return jsonify(result), 200
    except Exception as e:
        logger.error(f"Chat API error: {e}")
        return jsonify(safe_error()), 500
    finally:
        cursor.close()
        conn.close()

@chat_bp.route("/chat/team-leader/groups", methods=["GET"])
def chat_tl_groups():
    user = get_current_user()
    if not user:
        return jsonify({"error": "Unauthorized"}), 401
    conn = get_connection()
    cursor = conn.cursor()
    try:
        is_tl = check_is_team_leader(user, cursor)
        if not is_tl:
            return jsonify({"error": "Forbidden"}), 403
        cursor.execute("SELECT c.id, c.type, c.name as group_name, c.created_at, (SELECT m.content FROM messages m WHERE m.conversation_id = c.id ORDER BY m.sent_at DESC LIMIT 1) as last_message, (SELECT m.sent_at FROM messages m WHERE m.conversation_id = c.id ORDER BY m.sent_at DESC LIMIT 1) as last_message_time FROM conversations c WHERE c.type = 'group' ORDER BY c.created_at DESC")
        conversations = cursor.fetchall()
        return jsonify([dict(c) for c in conversations]), 200
    except Exception as e:
        logger.error(f"Chat API error: {e}")
        return jsonify(safe_error()), 500
    finally:
        cursor.close()
        conn.close()

@chat_bp.route("/chat/groups/<int:conv_id>/members", methods=["POST"])
def chat_group_add_member(conv_id):
    user = get_current_user()
    if not user:
        return jsonify({"error": "Unauthorized"}), 401
    data = request.json
    member_id = data.get("user_id")
    if not member_id:
        return jsonify({"error": "User ID is required"}), 400
    conn = get_connection()
    cursor = conn.cursor()
    try:
        is_tl = check_is_team_leader(user, cursor)
        if not is_tl:
            return jsonify({"error": "Forbidden"}), 403
        cursor.execute("SELECT type FROM conversations WHERE id = ?", (conv_id,))
        conv = cursor.fetchone()
        if not conv or conv["type"] != "group":
            return jsonify({"error": "Group conversation not found"}), 404
        cursor.execute("INSERT OR IGNORE INTO conversation_members (conversation_id, user_id) VALUES (?, ?)", (conv_id, member_id))
        conn.commit()
        return jsonify({"message": "Member added successfully"}), 200
    except Exception as e:
        conn.rollback()
        logger.error(f"Chat API error: {e}")
        return jsonify(safe_error()), 500
    finally:
        cursor.close()
        conn.close()

@chat_bp.route("/chat/conversations/<int:conv_id>", methods=["DELETE"])
def delete_conversation(conv_id):
    user = get_current_user()
    if not user:
        return jsonify({"error": "Unauthorized"}), 401
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT id, type, created_by FROM conversations WHERE id = ?", (conv_id,))
        conv = cursor.fetchone()
        if not conv:
            return jsonify({"error": "Conversation not found"}), 404
        is_admin = user.get("role") == "admin"
        is_creator = conv["created_by"] == user.get("id")
        is_tl = check_is_team_leader(user, cursor)
        if not (is_admin or is_creator or is_tl):
            return jsonify({"error": "Only Admins, Team Leaders, or group creators can delete conversations."}), 403
        cursor.execute("DELETE FROM messages WHERE conversation_id = ?", (conv_id,))
        cursor.execute("DELETE FROM conversation_members WHERE conversation_id = ?", (conv_id,))
        cursor.execute("DELETE FROM conversations WHERE id = ?", (conv_id,))
        conn.commit()
        return jsonify({"message": "Conversation deleted successfully"}), 200
    except Exception as e:
        conn.rollback()
        logger.error(f"Delete conversation error: {e}")
        return jsonify(safe_error()), 500
    finally:
        cursor.close()
        conn.close()
