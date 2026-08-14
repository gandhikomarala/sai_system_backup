import sqlite3
import os
import sys
import bcrypt
import jwt
from datetime import datetime, timedelta
from typing import List, Dict, Any, Tuple

# Add root folder to sys.path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from configs.config import DatabaseConfig

db_url = DatabaseConfig.database_url
if db_url.startswith("sqlite:///"):
    DB_PATH = db_url[len("sqlite:///"):]
else:
    DB_PATH = "mini_llm.db"
JWT_SECRET = DatabaseConfig.jwt_secret

def get_db_connection():
    """
    Creates a thread-safe connection to the SQLite database.
    """
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row  # Returns rows as dictionary-like objects
    return conn

def init_db():
    """
    Initializes database tables.
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # 1. Users table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        role TEXT DEFAULT 'user',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)
    
    # 2. Conversations table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS conversations (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        title TEXT NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
    )
    """)
    
    # 3. Messages table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS messages (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        conversation_id INTEGER NOT NULL,
        role TEXT NOT NULL, -- 'user' or 'assistant'
        content TEXT NOT NULL,
        timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (conversation_id) REFERENCES conversations (id) ON DELETE CASCADE
    )
    """)
    
    # 4. Training Jobs table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS training_jobs (
        id TEXT PRIMARY KEY, -- string UUID or custom Job ID
        status TEXT NOT NULL, -- 'pending', 'running', 'completed', 'failed'
        mode TEXT NOT NULL, -- 'scratch', 'lora'
        epochs INTEGER,
        lr REAL,
        batch_size INTEGER,
        progress INTEGER DEFAULT 0, -- percent completion
        logs TEXT DEFAULT '',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)
    
    # 5. Uploaded Files table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS uploaded_files (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        filename TEXT NOT NULL,
        filepath TEXT NOT NULL,
        size_bytes INTEGER NOT NULL,
        uploaded_by INTEGER NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (uploaded_by) REFERENCES users (id) ON DELETE CASCADE
    )
    """)
    
    conn.commit()
    conn.close()
    print("Database tables initialized successfully.")

# --- Security and Authentication Utilities ---

def hash_password(password: str) -> str:
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(password.encode('utf-8'), salt).decode('utf-8')

def verify_password(password: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode('utf-8'), hashed.encode('utf-8'))
    except Exception:
        return False

def create_access_token(data: dict, expires_delta: timedelta = None) -> str:
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=DatabaseConfig.jwt_expiration_minutes)
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, JWT_SECRET, algorithm="HS256")

def decode_access_token(token: str) -> dict:
    try:
        return jwt.decode(token, JWT_SECRET, algorithms=["HS256"])
    except jwt.PyJWTError:
        return None

# --- User operations ---

def create_user(username: str, password_raw: str, role: str = 'user') -> bool:
    conn = get_db_connection()
    cursor = conn.cursor()
    pwd_hash = hash_password(password_raw)
    try:
        cursor.execute(
            "INSERT INTO users (username, password_hash, role) VALUES (?, ?, ?)",
            (username, pwd_hash, role)
        )
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False  # Username already exists
    finally:
        conn.close()

def get_user_by_username(username: str) -> Dict[str, Any]:
    conn = get_db_connection()
    row = conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
    conn.close()
    return dict(row) if row else None

# --- Conversations and Messages operations ---

def create_conversation(user_id: int, title: str) -> int:
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO conversations (user_id, title) VALUES (?, ?)",
        (user_id, title)
    )
    conn.commit()
    conv_id = cursor.lastrowid
    conn.close()
    return conv_id

def get_conversations(user_id: int) -> List[Dict[str, Any]]:
    conn = get_db_connection()
    rows = conn.execute(
        "SELECT * FROM conversations WHERE user_id = ? ORDER BY created_at DESC",
        (user_id,)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]

def delete_conversation(conv_id: int, user_id: int) -> bool:
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM conversations WHERE id = ? AND user_id = ?", (conv_id, user_id))
    rows_affected = cursor.rowcount
    conn.commit()
    conn.close()
    return rows_affected > 0

def add_message(conv_id: int, role: str, content: str):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO messages (conversation_id, role, content) VALUES (?, ?, ?)",
        (conv_id, role, content)
    )
    conn.commit()
    conn.close()

def get_messages(conv_id: int) -> List[Dict[str, Any]]:
    conn = get_db_connection()
    rows = conn.execute(
        "SELECT * FROM messages WHERE conversation_id = ? ORDER BY timestamp ASC",
        (conv_id,)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]

# --- Training Jobs operations ---

def create_training_job(job_id: str, mode: str, epochs: int, lr: float, batch_size: int):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO training_jobs (id, status, mode, epochs, lr, batch_size) VALUES (?, ?, ?, ?, ?, ?)",
        (job_id, 'pending', mode, epochs, lr, batch_size)
    )
    conn.commit()
    conn.close()

def update_job_status(job_id: str, status: str, progress: int = None, logs_append: str = None):
    conn = get_db_connection()
    cursor = conn.cursor()
    
    if progress is not None and logs_append is not None:
        cursor.execute(
            "UPDATE training_jobs SET status = ?, progress = ?, logs = logs || ? WHERE id = ?",
            (status, progress, logs_append + "\n", job_id)
        )
    elif progress is not None:
        cursor.execute(
            "UPDATE training_jobs SET status = ?, progress = ? WHERE id = ?",
            (status, progress, job_id)
        )
    elif logs_append is not None:
        cursor.execute(
            "UPDATE training_jobs SET status = ?, logs = logs || ? WHERE id = ?",
            (status, logs_append + "\n", job_id)
        )
    else:
        cursor.execute(
            "UPDATE training_jobs SET status = ? WHERE id = ?",
            (status, job_id)
        )
    conn.commit()
    conn.close()

def get_training_jobs() -> List[Dict[str, Any]]:
    conn = get_db_connection()
    rows = conn.execute("SELECT * FROM training_jobs ORDER BY created_at DESC").fetchall()
    conn.close()
    return [dict(r) for r in rows]

def get_job_by_id(job_id: str) -> Dict[str, Any]:
    conn = get_db_connection()
    row = conn.execute("SELECT * FROM training_jobs WHERE id = ?", (job_id,)).fetchone()
    conn.close()
    return dict(row) if row else None

# --- Uploaded Files operations ---

def log_uploaded_file(filename: str, filepath: str, size: int, user_id: int):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO uploaded_files (filename, filepath, size_bytes, uploaded_by) VALUES (?, ?, ?, ?)",
        (filename, filepath, size, user_id)
    )
    conn.commit()
    conn.close()

def get_uploaded_files() -> List[Dict[str, Any]]:
    conn = get_db_connection()
    rows = conn.execute("SELECT * FROM uploaded_files ORDER BY created_at DESC").fetchall()
    conn.close()
    return [dict(r) for r in rows]

# Initialize on run
if __name__ == "__main__":
    init_db()
