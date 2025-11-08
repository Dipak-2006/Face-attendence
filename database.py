# database.py
# Handles all SQLite database and password logic

import sqlite3
import datetime
import os
import hashlib
import json
import numpy as np
from PIL import Image

DB_FILE = 'face_attendance.db'

def get_sha256_hash(text):
    """Generate SHA-256 hash for a given text."""
    return hashlib.sha256(text.encode()).hexdigest()

def get_db_connection():
    """Establish a connection to the SQLite database."""
    return sqlite3.connect(DB_FILE)

def init_db():
    """Initialize all database tables and set default admin password."""
    conn = get_db_connection()
    cur = conn.cursor()
    
    # --- Student Table ---
    # ON DELETE CASCADE is NOT needed here as we delete student records explicitly in main.py
    cur.execute("""
        CREATE TABLE IF NOT EXISTS students (
            student_id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            registration_date TEXT
        )
    """)
    try:
        cur.execute("ALTER TABLE students ADD COLUMN registration_date TEXT")
        conn.commit()
    except sqlite3.OperationalError:
        pass  # Column already exists

    # --- Attendance Table ---
    cur.execute("""
        CREATE TABLE IF NOT EXISTS attendance (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id TEXT NOT NULL,
            name TEXT NOT NULL,
            date TEXT NOT NULL,
            time TEXT NOT NULL,
            FOREIGN KEY (student_id) REFERENCES students(student_id) ON DELETE CASCADE
        )
    """)
    
    # --- Config Table (for hashed password) ---
    cur.execute("""
        CREATE TABLE IF NOT EXISTS config (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        )
    """)
    
    # --- Store a hashed password (default: "12345") ---
    try:
        cur.execute("SELECT 1 FROM config WHERE key = 'admin_pass'")
        if cur.fetchone() is None:
            # If not, insert the default hashed password for "12345"
            hashed_default = get_sha256_hash("12345")
            cur.execute("INSERT INTO config (key, value) VALUES (?, ?)", ("admin_pass", hashed_default))
        conn.commit()
    except Exception as e:
        print(f"Error initializing config: {e}")

    conn.close()
    remove_duplicate_attendance()

# --- Password Functions ---

def get_hashed_admin_pass():
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("SELECT value FROM config WHERE key = 'admin_pass'")
    row = cur.fetchone()
    conn.close()
    return row[0] if row else None

def set_hashed_admin_pass(new_hashed_pass):
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("UPDATE config SET value = ? WHERE key = 'admin_pass'", (new_hashed_pass,))
    conn.commit()
    conn.close()

def check_admin_password(provided_password):
    stored_hash = get_hashed_admin_pass()
    if not stored_hash:
        # Fallback for first run if config table is somehow empty
        return provided_password == "12345" 
    provided_hash = get_sha256_hash(provided_password)
    return provided_hash == stored_hash

# --- Student Functions ---

def insert_student(student_id, name):
    conn = get_db_connection()
    cur = conn.cursor()
    registration_date = datetime.datetime.now().strftime('%d-%m-%Y')
    try:
        cur.execute("INSERT INTO students(student_id, name, registration_date) VALUES (?, ?, ?)",
                    (student_id, name, registration_date))
        conn.commit()
        conn.close()
        return True
    except sqlite3.IntegrityError:
        conn.close()
        return False  # Student ID already exists

def fetch_all_students():
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("SELECT student_id, name, registration_date FROM students ORDER BY student_id")
    rows = cur.fetchall()
    conn.close()
    return rows

def delete_student(student_id):
    """Delete student and related attendance records (using CASCADE)."""
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("PRAGMA foreign_keys = ON;") # Ensure foreign keys are enforced
        cur.execute("DELETE FROM students WHERE student_id = ?", (student_id,))
        conn.commit()
        deleted = cur.rowcount > 0
        conn.close()
        return deleted
    except Exception as e:
        print("Delete error:", e)
        return False

def get_total_registrations():
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM students")
    c = cur.fetchone()[0]
    conn.close()
    return c

# --- Attendance Functions ---

def insert_attendance(student_id, name, date, time_str):
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("INSERT INTO attendance(student_id, name, date, time) VALUES (?, ?, ?, ?)",
                (student_id, name, date, time_str))
    conn.commit()
    conn.close()

def check_attendance_exists(student_id, date):
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM attendance WHERE student_id = ? AND date = ?", (student_id, date))
    c = cur.fetchone()[0]
    conn.close()
    return c > 0

def remove_duplicate_attendance():
    """Removes duplicate attendance marks for the same student on the same day, keeping the latest one."""
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("""
        DELETE FROM attendance
        WHERE id NOT IN (
            SELECT MAX(id) FROM attendance GROUP BY student_id, date
        )
    """)
    conn.commit()
    conn.close()

def fetch_attendance_by_date(date):
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT id, student_id, name, date, time
        FROM attendance
        WHERE date = ?
        AND id IN (
            SELECT MAX(id) FROM attendance WHERE date = ? GROUP BY student_id
        )
        ORDER BY id DESC
    """, (date, date))
    rows = cur.fetchall()
    conn.close()
    return rows

def delete_attendance_by_id(att_id):
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("DELETE FROM attendance WHERE id = ?", (att_id,))
        conn.commit()
        deleted = cur.rowcount > 0
        conn.close()
        return deleted
    except Exception as e:
        print("Delete attendance error:", e)
        return False

def fetch_attendance_by_id(att_id):
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("SELECT id, student_id, name, date, time FROM attendance WHERE id = ?", (att_id,))
    row = cur.fetchone()
    conn.close()
    return row

def delete_today_attendance():
    """Deletes all attendance records for the current date."""
    date_today = datetime.datetime.now().strftime('%d-%m-%Y')
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("DELETE FROM attendance WHERE date = ?", (date_today,))
        deleted_count = cur.rowcount
        conn.commit()
        conn.close()
        return deleted_count
    except Exception as e:
        print(f"Error deleting today's attendance: {e}")
        return -1

# --- Label/Training Functions ---

def get_images_and_labels(path):
    """Read images and labels for training the recognizer."""
    image_paths = [os.path.join(path, f) for f in os.listdir(path) if f.endswith('.jpg')]
    face_samples = []
    ids = []
    label_map = {}
    next_label = 0
    
    # 1. Collect all student IDs from the database to validate training images
    students_in_db = {s[0] for s in fetch_all_students()}

    for image_path in image_paths:
        img = Image.open(image_path).convert('L')
        img_np = np.array(img, 'uint8')
        
        # Filename format: name.student_id.sampleNum.jpg
        filename = os.path.basename(image_path)
        try:
            parts = filename.split('.')
            student_id = parts[1]
        except Exception:
            continue
        
        # IMPORTANT: Skip images for students who no longer exist in the DB (Safety check)
        if student_id not in students_in_db:
            print(f"Skipping image for deleted student ID: {student_id}")
            continue

        # Assign numeric label for each unique student_id
        if student_id not in label_map:
            label_map[student_id] = next_label
            next_label += 1
        label = label_map[student_id]
        
        face_samples.append(img_np)
        ids.append(label)
    
    # Save label mapping (numeric_label -> student_id)
    labels_path = os.path.join('TrainingImageLabel', 'labels.json')
    os.makedirs('TrainingImageLabel', exist_ok=True)
    try:
        with open(labels_path, 'w', encoding='utf-8') as jf:
            # Save format: {"0": "101", "1": "102"}
            json.dump({str(v): k for k, v in label_map.items()}, jf)
    except Exception as e:
        print(f"Error saving label map: {e}")
        pass
        
    return face_samples, ids