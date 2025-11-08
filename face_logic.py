# face_logic.py
# Handles all OpenCV and face recognition workflows
# (Fixed for THREAD-SAFETY and COMPLETE DELETE LOGIC)

import cv2
import os
import datetime
import json
import numpy as np
from tkinter import messagebox as mess
from PIL import Image

import database as db

def assure_folders():
    """Ensure all required directories exist."""
    os.makedirs("TrainingImage", exist_ok=True)
    os.makedirs("TrainingImageLabel", exist_ok=True)

def check_haarcascadefile():
    """Check if haarcascade_frontalface_default.xml exists."""
    cascade_path = "haarcascade_frontalface_default.xml"
    if not os.path.isfile(cascade_path):
        # This function is called from the main thread, so mess.showerror is safe
        mess.showerror("Missing File", 
            f"Cannot find {cascade_path}. Please download it from OpenCV's GitHub "
            f"and place it in the same folder as main.py."
        )
        return False
    return True

# --- NEW/FIXED FUNCTION ---
def delete_student_data(student_id):
    """Deletes all training images for a given student_id."""
    path = "TrainingImage"
    if not os.path.isdir(path):
        return
        
    deleted_count = 0
    try:
        for f in os.listdir(path):
            if f.endswith('.jpg'):
                # Filename format: name.student_id.sampleNum.jpg
                parts = f.split('.')
                # Check if the file is correctly formatted and matches the student_id
                if len(parts) >= 3 and parts[1] == student_id:
                    os.remove(os.path.join(path, f))
                    deleted_count += 1
    except Exception as e:
        print(f"Error deleting student images: {e}")
    
    print(f"Deleted {deleted_count} images for student ID {student_id}")

# --- MODIFIED FUNCTION (Thread-safe) ---
def take_images_flow(app, student_id, name, status_label):
    """Full workflow for capturing and saving new student images."""
    if not check_haarcascadefile():
        return
    assure_folders()

    # --- Optional: load trained model for duplicate-face check ---
    # This check prevents registering the same face twice, but slows down registration slightly
    recognizer = None
    label_map = {}
    students = {}
    try:
        if os.path.isfile("TrainingImageLabel/Trainner.yml"):
            recognizer = cv2.face.LBPHFaceRecognizer_create()
            recognizer.read("TrainingImageLabel/Trainner.yml")
            labels_path = os.path.join('TrainingImageLabel', 'labels.json')
            if os.path.isfile(labels_path):
                with open(labels_path, 'r', encoding='utf-8') as jf:
                    label_map = json.load(jf)
            students = {s[0]: s[1] for s in db.fetch_all_students()}
    except Exception as e:
        # Model might be corrupted or empty, continue without checking duplicates
        print(f"Warning: Failed to load trainer for duplicate check: {e}")

    cam = cv2.VideoCapture(0)
    detector = cv2.CascadeClassifier("haarcascade_frontalface_default.xml")
    sampleNum = 0
    duplicate_detected = False
    max_samples = 100

    while True:
        ret, img = cam.read()
        if not ret:
            break
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        faces = detector.detectMultiScale(gray, 1.3, 5)
        
        for (x, y, w, h) in faces:
            face = gray[y:y+h, x:x+w]

            # --- Check for already-registered face ---
            if recognizer:
                try:
                    face_resized = cv2.resize(face, (130, 130))
                    label, conf = recognizer.predict(face_resized)
                    # Confidence threshold: < 70 means a good match
                    if conf < 70: 
                        known_id = label_map.get(str(label))
                        known_name = students.get(known_id, "Unknown")
                        
                        # --- THREAD-SAFE MESSAGEBOX ---
                        app.after(0, lambda: mess.showerror(
                            title='Duplicate Face Detected',
                            message=f'This face already belongs to {known_name} (ID: {known_id}).\nRegistration stopped.'
                        ))
                        duplicate_detected = True
                        break # Break from faces loop
                except Exception:
                    pass

            sampleNum += 1
            # Save file with format: Name.ID.SampleNum.jpg
            cv2.imwrite(f"TrainingImage/{name}.{student_id}.{sampleNum}.jpg", face)
            cv2.rectangle(img, (x, y), (x+w, y+h), (255, 0, 0), 2)
            cv2.putText(img, f"Capturing {sampleNum}/{max_samples}", (10, 30),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)
            cv2.imshow('Taking Images - Press q to stop', img)

        if duplicate_detected:
            break
        
        key = cv2.waitKey(1) & 0xFF
        if key == ord('q'):
            break
        if sampleNum >= max_samples:
            break

    cam.release()
    cv2.destroyAllWindows()

    if duplicate_detected:
        app.after(0, lambda: status_label.config(text="⚠️ Registration stopped: face already registered."))
        # Delete any partially captured images for the failed registration
        delete_student_data(student_id)
        return

    if sampleNum < max_samples:
         app.after(0, lambda: status_label.config(text=f"❌ Registration stopped prematurely. Only {sampleNum} images captured."))
         delete_student_data(student_id)
         return

    # Check if student was successfully registered with 100 images
    if db.insert_student(student_id, name):
        app.after(0, lambda: status_label.config(text=f"✅ Images taken and student saved: {name} (ID: {student_id})"))
        # --- THREAD-SAFE MESSAGEBOX ---
        app.after(0, lambda: mess.showinfo(
            title="Success", 
            message=f"Student {name} registered with {sampleNum} images.\n\nIMPORTANT: Click 'Save Profile (Train)' to update the model!"
        ))
    else:
        # This only happens if student_id check in main.py failed or another thread registered first
        app.after(0, lambda: status_label.config(text="❌ Error: Could not save student (ID may already exist)"))
        delete_student_data(student_id) # Delete images if DB insertion failed

# --- MODIFIED FUNCTION (Thread-safe) ---
def train_images_flow(app, status_label):
    """Full workflow for training the face recognizer."""
    assure_folders()
    
    # Check for images again, in case the folder was cleared between checks
    if not os.path.isdir("TrainingImage") or len(os.listdir("TrainingImage")) == 0:
        app.after(0, lambda: mess.showinfo(title='No Data', message='No training images found. Register someone first.'))
        return
    
    app.after(0, lambda: status_label.config(text="Training model... please wait.", fg="#ffc107"))
    
    recognizer = cv2.face.LBPHFaceRecognizer_create()
    try:
        faces, Ids = db.get_images_and_labels("TrainingImage")
    except Exception as e:
        app.after(0, lambda: mess.showerror(title='Data Error', message=f"Failed to load images/labels:\n{e}"))
        app.after(0, lambda: status_label.config(text="❌ Training Failed.", fg="#ff6b6b"))
        return
    
    if len(faces) == 0:
        app.after(0, lambda: mess.showinfo(title='No Faces', message='No valid training images found.'))
        app.after(0, lambda: status_label.config(text="❌ Training Failed.", fg="#ff6b6b"))
        return
        
    try:
        recognizer.train(faces, np.array(Ids))
    except Exception as e:
        app.after(0, lambda: mess.showerror(title='Train Error', message=f"Model training failed:\n{e}"))
        app.after(0, lambda: status_label.config(text="❌ Training Failed.", fg="#ff6b6b"))
        return
        
    recognizer.save("TrainingImageLabel/Trainner.yml")
    app.after(0, lambda: status_label.config(text="✅ Training complete. Profiles saved.", fg="#a3ffb0"))
    app.after(0, lambda: mess.showinfo("Training Complete", "The face recognition model has been trained successfully."))

# --- MODIFIED FUNCTION (Thread-safe) ---
def track_images_flow(app, status_label, attendance_tv):
    """Full workflow for recognizing a face and marking attendance."""
    if not check_haarcascadefile(): 
        return
    if not os.path.isfile("TrainingImageLabel/Trainner.yml"):
        app.after(0, lambda: mess.showinfo(title='No Model', message='Train the model first by saving profile.'))
        app.after(0, lambda: status_label.config(text="Ready", fg="#a3ffb0"))
        return

    recognizer = cv2.face.LBPHFaceRecognizer_create()
    try:
        recognizer.read("TrainingImageLabel/Trainner.yml")
    except cv2.error:
        app.after(0, lambda: mess.showerror(title='Model Error', message='Training model is corrupted. Please retrain.'))
        app.after(0, lambda: status_label.config(text="Ready", fg="#a3ffb0"))
        return
        
    faceCascade = cv2.CascadeClassifier("haarcascade_frontalface_default.xml")

    labels_path = os.path.join('TrainingImageLabel', 'labels.json')
    label_map = {}
    if os.path.isfile(labels_path):
        try:
            with open(labels_path, 'r', encoding='utf-8') as jf:
                label_map = json.load(jf) # {"0": "101", "1": "102"}
        except Exception:
            label_map = {}

    students = {s[0]: s[1] for s in db.fetch_all_students()}  # { "101": "Deepak", "102": "Sharma" }
    
    if not students:
        app.after(0, lambda: mess.showinfo(title='No Students', message='No registered students found. Register students first.'))
        app.after(0, lambda: status_label.config(text="Ready", fg="#a3ffb0"))
        return

    cam = cv2.VideoCapture(0)
    date = datetime.datetime.now().strftime('%d-%m-%Y')
    recognized_student_id = None
    max_attempts = 150 # Give a little more time to find face
    attempts = 0
    confidence_threshold = 70 # Lower is better/higher confidence

    while attempts < max_attempts:
        ret, im = cam.read()
        if not ret:
            break
        
        gray = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
        faces = faceCascade.detectMultiScale(gray, 1.2, 5)
        
        for (x, y, w, h) in faces:
            try:
                face_img = cv2.resize(gray[y:y+h, x:x+w], (130, 130))
                label, conf = recognizer.predict(face_img)
            except Exception:
                continue
            
            label_str = str(label)
            student_id = label_map.get(label_str) 
            
            color = (0, 255, 0) # Green for present
            name = 'Unknown'
            
            if student_id and conf < confidence_threshold:
                name = students.get(student_id)
                if name:
                    # Recognized and found in DB
                    recognized_student_id = student_id
                    break
                else:
                    # Recognized but student was deleted from DB
                    name = "Deleted" 
                    color = (0, 255, 255) # Yellow for deleted/outdated model
                    
            elif student_id and conf >= confidence_threshold:
                 # Recognized but low confidence
                 name = students.get(student_id, 'Low Conf')
                 color = (0, 165, 255) # Orange
            else:
                # Not recognized
                name = 'Unknown'
                color = (0, 0, 255) # Red

            cv2.rectangle(im, (x, y), (x+w, y+h), color, 2)
            cv2.putText(im, f"{name} ({conf:.1f})", (x, y-10), cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)
                
        cv2.imshow('Taking Attendance - Press q to stop', im)
        key = cv2.waitKey(1) & 0xFF
        if key == ord('q') or recognized_student_id:
            break
        attempts += 1

    cam.release()
    cv2.destroyAllWindows()
    
    # --- THREAD-SAFE UI UPDATE ---
    if recognized_student_id:
        student_name = students.get(recognized_student_id, 'Unknown')
        if not db.check_attendance_exists(recognized_student_id, date):
            timeStamp = datetime.datetime.now().strftime('%H:%M:%S')
            db.insert_attendance(recognized_student_id, student_name, date, timeStamp)
            app.after(0, lambda: status_label.config(text=f"✅ Attendance recorded for {student_name}"))
            app.after(0, lambda: refresh_attendance_table(attendance_tv))
            app.after(0, lambda: app.update_dashboard_cards())
        else:
            app.after(0, lambda: status_label.config(text=f"ℹ️ {student_name} already marked present today"))
            app.after(0, lambda: app.update_dashboard_cards())
    else:
        app.after(0, lambda: status_label.config(text="❌ No face recognized clearly. Please try again."))
    
    app.after(0, lambda: status_label.config(text="Ready", fg="#a3ffb0"))


# --- UI Helper Functions (Used by main.py) ---

def refresh_attendance_table(treeview):
    """Reloads the attendance table with today's records."""
    for i in treeview.get_children():
        treeview.delete(i)
    db.remove_duplicate_attendance()
    date = datetime.datetime.now().strftime('%d-%m-%Y')
    rows = db.fetch_attendance_by_date(date)
    for r in rows:
        att_id, sid, name, d, t = r
        treeview.insert('', 'end', iid=str(att_id), values=(name, d, t))

def refresh_registered_students(reg_tv):
    """Reload all registered users in the registration Treeview."""
    for item in reg_tv.get_children():
        reg_tv.delete(item)
    students = db.fetch_all_students()
    for s in students:
        student_id, name, regdate = s
        reg_tv.insert('', 'end', iid=str(student_id),
                      values=(student_id, name, regdate if regdate else ""))