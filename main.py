# main.py
# Premium Tkinter UI with full logic and manual Student ID entry
# This file imports database as db, face_logic as fl, and ui_helpers as uh

import tkinter as tk
from tkinter import ttk
from tkinter import messagebox as mess
import tkinter.simpledialog as tsd
import tkinter.filedialog as tfd
import csv
import datetime, time, threading
import os

# Import our separated modules
import database as db
import face_logic as fl
import ui_helpers as uh

# -------------------------
# --- Main Application UI
# -------------------------
class PremiumApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Face Recognition Attendance")
        self.geometry("1280x720")
        self.configure(bg="#0b132b")
        self.resizable(True, True)
        self.style = ttk.Style(self)
        self.set_style()
        
        # Initialize database and folders
        db.init_db()
        fl.assure_folders()
        fl.check_haarcascadefile() # Check for the haarcascade file on startup

        self.create_layout()
        fl.refresh_attendance_table(self.attendance_tv)
        self.update_dashboard_cards()
        self.protocol("WM_DELETE_WINDOW", self.on_quit)

    def set_style(self):
        self.style.theme_use('clam')
        self.style.configure("Treeview",
                             background="#0f1724",
                             fieldbackground="#0f1724",
                             foreground="#e6edf3",
                             rowheight=26,
                             font=('Segoe UI', 10))
        self.style.configure("Treeview.Heading",
                             background="#071024",
                             foreground="#00d4ff",
                             font=('Segoe UI', 11, 'bold'))
        self.style.map("Treeview.Heading", background=[('active', '#071a2b')])

    def create_layout(self):
        # Top navbar
        nav = tk.Frame(self, bg="#071029", height=64)
        nav.pack(side='top', fill='x')
        nav.pack_propagate(False)
        logo = tk.Label(nav, text="🛰️ Live Attendance", bg="#071029", fg="#00e6ff", font=('Segoe UI', 18, 'bold'))
        logo.pack(side='left', padx=18)
        self.clock_lbl = tk.Label(nav, text="", bg="#071029", fg="#ffd6ff", font=('Segoe UI', 12, 'bold'))
        self.clock_lbl.pack(side='right', padx=18)
        self.update_clock()

        # Left sidebar
        sidebar = tk.Frame(self, bg="#07142b", width=220)
        sidebar.pack(side='left', fill='y')
        sidebar.pack_propagate(False)
        self.make_sidebar(sidebar)

        # Main content area
        main = tk.Frame(self, bg="#0b132b")
        main.pack(side='right', fill='both', expand=True)

        # Top cards (dashboard row)
        cards_row = tk.Frame(main, bg="#0b132b", height=120)
        cards_row.pack(fill='x', pady=(18,6), padx=12)
        cards_row.pack_propagate(False)
        self.make_dashboard_cards(cards_row)

        # Split area: left attendance list, right registration card
        split = tk.Frame(main, bg="#0b132b")
        split.pack(fill='both', expand=True, padx=12, pady=12)
        left_panel = tk.Frame(split, bg="#0f1b2b")
        left_panel.pack(side='left', fill='both', expand=True, padx=(0,6))
        right_panel = tk.Frame(split, bg="#0f1b2b", width=420)
        right_panel.pack(side='right', fill='y')
        right_panel.pack_propagate(False)

        self.make_attendance_panel(left_panel)
        self.make_registration_panel(right_panel)

    def update_clock(self):
        self.clock_lbl.config(text=time.strftime("%A, %d %B %Y  |  %H:%M:%S"))
        self.after(500, self.update_clock)

    def make_sidebar(self, parent):
        btns = [
            ("Dashboard", lambda: mess.showinfo(title='Info', message='Already on Dashboard')),
            ("Take Attendance", self.start_track_thread),
            ("View Registrations", self.open_reg_window),
            ("Change Password", self.change_pass),
            ("Contact Us", lambda: mess.showinfo(title='Contact', message="Contact: devildeepak576@gmail.com")),
            ("Exit", self.on_quit)
        ]
        hdr = tk.Label(parent, text="MENU", bg="#07142b", fg="#9be7ff", font=('Segoe UI', 12, 'bold'))
        hdr.pack(pady=(18,6))
        for (t, cmd) in btns:
            b = tk.Button(parent, text=t, command=cmd, bd=0, fg="#e6edf3", bg="#07142b",
                          activebackground="#0a2540", activeforeground="#00ffd5",
                          font=('Segoe UI', 11), relief='flat', anchor='w')
            b.pack(fill='x', padx=12, pady=6)
            uh.add_hover_effect(b)

    def make_dashboard_cards(self, parent):
        left = tk.Frame(parent, bg="#081426")
        left.pack(side='left', fill='both', expand=True, padx=6)
        mid = tk.Frame(parent, bg="#081426")
        mid.pack(side='left', fill='both', expand=True, padx=6)
        right = tk.Frame(parent, bg="#081426")
        right.pack(side='left', fill='both', expand=True, padx=6)

        lbl1 = tk.Label(left, text="Total Registrations", bg="#081426", fg="#bfefff", font=('Segoe UI', 11))
        lbl1.pack(anchor='w', padx=12, pady=(8,0))
        self.total_lbl = tk.Label(left, text="0", bg="#081426", fg="#00ffd5", font=('Segoe UI', 22, 'bold'))
        self.total_lbl.pack(anchor='w', padx=12, pady=(0,8))

        lbl2 = tk.Label(mid, text="Today's Attendance", bg="#081426", fg="#bfefff", font=('Segoe UI', 11))
        lbl2.pack(anchor='w', padx=12, pady=(8,0))
        self.today_lbl = tk.Label(mid, text="0", bg="#081426", fg="#ffd166", font=('Segoe UI', 22, 'bold'))
        self.today_lbl.pack(anchor='w', padx=12, pady=(0,8))

        lbl3 = tk.Label(right, text="System Status", bg="#081426", fg="#bfefff", font=('Segoe UI', 11))
        lbl3.pack(anchor='w', padx=12, pady=(8,0))
        self.status_lbl = tk.Label(right, text="Ready", bg="#081426", fg="#a3ffb0", font=('Segoe UI', 16, 'bold'))
        self.status_lbl.pack(anchor='w', padx=12, pady=(0,8))
    
    def update_dashboard_cards(self):
        """Refreshes the counts on the dashboard cards."""
        try:
            total = db.get_total_registrations()
            self.total_lbl.config(text=str(total))
            
            today_count = len(db.fetch_attendance_by_date(datetime.datetime.now().strftime('%d-%m-%Y')))
            self.today_lbl.config(text=str(today_count))
        except Exception as e:
            print(f"Error updating dashboard: {e}")

    def make_attendance_panel(self, parent):
        header = tk.Label(parent, text="Attendance Today", bg="#0f1b2b", fg="#a8f0ff", font=('Segoe UI', 16, 'bold'))
        header.pack(anchor='nw', padx=12, pady=(12,6))

        columns = ('name', 'date', 'time')
        self.attendance_tv = ttk.Treeview(parent, columns=columns, show='headings', height=18)
        for col in columns:
            self.attendance_tv.heading(col, text=col.upper())
            self.attendance_tv.column(col, anchor='center')
        self.attendance_tv.pack(fill='both', expand=True, padx=12, pady=8)
        sb = ttk.Scrollbar(parent, orient='vertical', command=self.attendance_tv.yview)
        sb.pack(side='right', fill='y', in_=self.attendance_tv, pady=(0, 20), padx=(0, 20)) # Place relative to treeview
        self.attendance_tv.configure(yscrollcommand=sb.set)

        btn_frame = tk.Frame(parent, bg="#0f1b2b")
        btn_frame.pack(fill='x', padx=12, pady=(6,12))
        
        take_btn = tk.Button(btn_frame, text="Take Attendance", command=self.start_track_thread,
                             bg="#00d4ff", fg="#071029", font=('Segoe UI', 11, 'bold'), bd=0)
        take_btn.pack(side='left', padx=(0,6))
        
        refresh_btn = tk.Button(btn_frame, text="Refresh", command=lambda: (fl.refresh_attendance_table(self.attendance_tv), self.update_dashboard_cards()),
                                bg="#7bd389", fg="#071029", font=('Segoe UI', 11, 'bold'), bd=0)
        refresh_btn.pack(side='left', padx=(6,6))
        
        export_btn = tk.Button(btn_frame, text="Export CSV", command=self.export_attendance_csv,
                                bg="#ffc107", fg="#071029", font=('Segoe UI', 11, 'bold'), bd=0)
        export_btn.pack(side='left', padx=(6,6))

        del_btn = tk.Button(btn_frame, text="🗑️ Delete Selected", command=self.delete_selected_attendance,
                             bg="#ff6b6b", fg="#071029", font=('Segoe UI', 11, 'bold'), bd=0)
        del_btn.pack(side='right', padx=(6,0))
        
        delete_today_btn = tk.Button(btn_frame,
                             text="🗑️ Delete Today's Attendance",
                             bg="#ff4040", fg="white",
                             font=('Segoe UI', 11, 'bold'),
                             bd=0,
                             command=self.delete_all_today_attendance)
        delete_today_btn.pack(side='right', padx=(6,6))

        uh.add_hover_effect(take_btn); uh.add_hover_effect(del_btn)
        uh.add_hover_effect(refresh_btn); uh.add_hover_effect(delete_today_btn)
        uh.add_hover_effect(export_btn)


    def make_registration_panel(self, parent):
        header = tk.Label(parent, text="Register New User", bg="#0f1b2b", fg="#a8f0ff", font=('Segoe UI', 16, 'bold'))
        header.pack(anchor='nw', padx=12, pady=(12,8))

        frm = tk.Frame(parent, bg="#0f1b2b")
        frm.pack(fill='both', padx=12, pady=6)
        
        # --- Student ID Field (Manual Entry, as requested) ---
        tk.Label(frm, text="Student ID", bg="#0f1b2b", fg="#e6edf3", font=('Segoe UI', 11)).grid(row=0, column=0, sticky='w')
        self.id_entry = tk.Entry(frm, font=('Segoe UI', 12), width=28) # state is now 'normal' (default)
        self.id_entry.grid(row=1, column=0, pady=(4,12), columnspan=2)

        tk.Label(frm, text="Full Name", bg="#0f1b2b", fg="#e6edf3", font=('Segoe UI', 11)).grid(row=2, column=0, sticky='w')
        self.name_entry = tk.Entry(frm, font=('Segoe UI', 12), width=28)
        self.name_entry.grid(row=3, column=0, pady=(4,12), columnspan=2)

        self.reg_status_lbl = tk.Label(parent, text="Ready", bg="#0f1b2b", fg="#bfefff", font=('Segoe UI', 11))
        self.reg_status_lbl.pack(padx=12, pady=(4,4))
        
        take_img_btn = tk.Button(parent, text="Take Images", command=self.start_take_images_thread,
                                 bg="#6d00fc", fg="white", font=('Segoe UI', 11, 'bold'), bd=0, width=28)
        take_img_btn.pack(padx=12, pady=(8,6))
        
        save_profile_btn = tk.Button(parent, text="Save Profile (Train)", command=self.start_train_thread,
                                     bg="#00b894", fg="white", font=('Segoe UI', 11, 'bold'), bd=0, width=28)
        save_profile_btn.pack(padx=12, pady=(6,6))
        
        view_reg_btn = tk.Button(parent, text="Manage Registered Users", command=self.open_reg_window,
                                 bg="#00d4ff", fg="#071029", font=('Segoe UI', 11, 'bold'), bd=0, width=28)
        view_reg_btn.pack(padx=12, pady=(6,12))
        
        uh.add_hover_effect(take_img_btn); uh.add_hover_effect(save_profile_btn); uh.add_hover_effect(view_reg_btn)

    # --- Button/Flow Functions ---

    def start_take_images_thread(self):
        """Validates input in the main thread before starting the camera."""
        student_id = self.id_entry.get().strip()
        name = self.name_entry.get().strip()
        
        if name == "" or student_id == "":
            mess.showwarning(title='Validation', message='ID and Name required!')
            return
        
        # ID validation (must be numeric and positive integer)
        if not student_id.isdigit() or int(student_id) <= 0:
            mess.showwarning(title='Validation', message='Student ID must be a positive number.')
            return

        # Name validation (must only contain letters and spaces)
        if not (name.replace(' ', '').isalpha()):
            mess.showwarning(title='Validation', message='Name should only contain letters and spaces!')
            return
        
        # Check for duplicate ID
        conn = db.get_db_connection()
        cur = conn.cursor()
        cur.execute("SELECT 1 FROM students WHERE student_id = ?", (student_id,))
        if cur.fetchone():
            conn.close()
            mess.showerror(title='Error', message=f'This student ID ({student_id}) already exists! Choose a different one.')
            return
        conn.close()
        
        # All checks passed, start the thread
        self.reg_status_lbl.config(text=f"Starting camera for {name}...", fg="#ffc107")
        threading.Thread(target=fl.take_images_flow, 
                         args=(self, student_id, name, self.reg_status_lbl), 
                         daemon=True).start()
        
        # Clear fields after starting
        self.id_entry.delete(0, 'end')
        self.name_entry.delete(0, 'end')

    def start_train_thread(self):
        """Checks for admin pass and images before starting training thread."""
        pw = tsd.askstring('Admin Authentication', 'Enter Admin Password to Train Model', show='*')
        if pw is None: return
        if not db.check_admin_password(pw):
            mess.showerror(title='Access Denied', message='Wrong password! Admin permission required.')
            return
            
        if not os.path.isdir("TrainingImage") or len(os.listdir("TrainingImage")) == 0:
            mess.showinfo(title='No Data', message='No training images found. Register someone first.')
            return
        
        # --- MODIFIED: Passes `self` for thread-safety ---
        threading.Thread(target=fl.train_images_flow, args=(self, self.reg_status_lbl,), daemon=True).start()

    def start_track_thread(self):
        """Checks for students before starting tracking thread."""
        if not fl.check_haarcascadefile(): return
        students = db.fetch_all_students()
        if not students:
            mess.showinfo(title='No Students', message='No registered students found. Please register students before taking attendance.')
            return
            
        self.status_lbl.config(text="Running camera...", fg="#00d4ff")
        # --- MODIFIED: Passes `self` for thread-safety ---
        t = threading.Thread(target=lambda: fl.track_images_flow(self, self.status_lbl, self.attendance_tv), daemon=True)
        t.start()

    def delete_selected_attendance(self):
        selected = self.attendance_tv.selection()
        if not selected:
            mess.showwarning("No Selection", "Please select an attendance record to delete!")
            return

        iid = selected[0]
        try:
            att_id = int(iid)
        except Exception:
            mess.showerror("Error", "Unable to determine attendance id. Please refresh.")
            return

        row = db.fetch_attendance_by_id(att_id)
        if not row:
            mess.showerror("Error", "Selected record not in database.")
            fl.refresh_attendance_table(self.attendance_tv)
            return

        _, student_id, student_name, date_str, time_str = row

        pw = tsd.askstring('Admin Authentication', 'Enter Admin Password to Delete Attendance', show='*')
        if pw is None: return
        if not db.check_admin_password(pw):
            mess.showerror("Access Denied", "Wrong password! Admin permission required.")
            return

        if not mess.askyesno('Confirm Delete', f'Delete attendance for {student_name} (ID: {student_id}) on {date_str}?'):
            return

        if db.delete_attendance_by_id(att_id):
            mess.showinfo("Deleted", "Attendance record deleted.")
            fl.refresh_attendance_table(self.attendance_tv)
            self.update_dashboard_cards()
        else:
            mess.showerror("Error", "Failed to delete attendance record.")

    def delete_all_today_attendance(self):
        pw = tsd.askstring('Admin Authentication', 'Enter Admin Password to delete today’s attendance', show='*')
        if pw is None: return
        if not db.check_admin_password(pw):
            mess.showerror('Access Denied', 'Wrong password! Admin permission required.')
            return

        if not mess.askyesno('Confirm Delete', 'Are you sure you want to delete all attendance records for today?'):
            return

        deleted_count = db.delete_today_attendance()
        if deleted_count >= 0:
            mess.showinfo('Deleted', f'{deleted_count} attendance records deleted for today.')
            self.status_lbl.config(text=f'🗑️ Deleted {deleted_count} records for today.', fg="#ff4040")
            fl.refresh_attendance_table(self.attendance_tv)
            self.update_dashboard_cards()
        else:
            mess.showerror('Error', 'Failed to delete today’s attendance.')
            self.status_lbl.config(text="Ready", fg="#a3ffb0")

    def export_attendance_csv(self):
        """Export today's attendance records to a CSV file."""
        date_str = datetime.datetime.now().strftime('%d-%m-%Y')
        rows = db.fetch_attendance_by_date(date_str)

        if not rows:
            mess.showinfo("No Data", "No attendance records for today to export.")
            return

        try:
            filename = tfd.asksaveasfilename(
                initialdir=".",
                title="Save CSV As",
                defaultextension=".csv",
                initialfile=f"attendance_{date_str}.csv",
                filetypes=[("CSV files", "*.csv"), ("All files", "*.*")]
            )
            if not filename:
                return  # User cancelled

            with open(filename, 'w', newline='', encoding='utf-8') as f:
                writer = csv.writer(f)
                writer.writerow(['Student ID', 'Name', 'Date', 'Time'])
                # Row indices: [0]id, [1]student_id, [2]name, [3]date, [4]time
                for row in rows:
                    writer.writerow([row[1], row[2], row[3], row[4]]) 
            mess.showinfo("Export Success", f"Attendance successfully exported to\n{filename}")
        except Exception as e:
            mess.showerror("Export Error", f"An error occurred during export:\n{e}")

    def open_reg_window(self):
        pw = tsd.askstring('Admin Authentication', 'Enter Admin Password', show='*')
        if pw is None: return
        if not db.check_admin_password(pw):
            mess.showerror(title='Access Denied', message='Wrong password! Admin permission required.')
            return
        RegWindow(self)

    def change_pass(self):
        mw = tk.Toplevel(self)
        mw.title("Change Admin Password")
        mw.configure(bg="#0f1724")
        mw.transient(self)
        mw.grab_set()
        mw.resizable(False, False)
        w, h = 460, 360
        mw.geometry(f"{w}x{h}")
        
        frm = tk.Frame(mw, bg="#0f1724")
        frm.pack(fill='both', expand=True, padx=16, pady=12)

        tk.Label(frm, text="Change Admin Password", bg="#0f1724", fg="#e6edf3", font=('Segoe UI', 12, 'bold')).grid(row=0, column=0, columnspan=3, pady=(0,8))

        tk.Label(frm, text="Old Password", bg="#0f1724", fg="#bfefff").grid(row=1, column=0, sticky='w')
        old = tk.Entry(frm, show='*', width=34)
        old.grid(row=2, column=0, columnspan=2, sticky='w', pady=(4,8))

        tk.Label(frm, text="New Password", bg="#0f1724", fg="#bfefff").grid(row=3, column=0, sticky='w')
        new = tk.Entry(frm, show='*', width=34)
        new.grid(row=4, column=0, columnspan=2, sticky='w', pady=(4,6))

        tk.Label(frm, text="Confirm Password", bg="#0f1724", fg="#bfefff").grid(row=6, column=0, sticky='w', pady=(8,0))
        confirm = tk.Entry(frm, show='*', width=34)
        confirm.grid(row=7, column=0, columnspan=2, sticky='w', pady=(4,6))

        def savep():
            if not db.check_admin_password(old.get()):
                mess.showerror(title='Error', message='Wrong old password.', parent=mw)
                return
            
            new_pass = new.get().strip()
            if len(new_pass) < 5:
                mess.showerror(title='Error', message='New password must be at least 5 characters long.', parent=mw)
                return
            if new_pass != confirm.get():
                mess.showerror(title='Error', message='New password and confirmation do not match.', parent=mw)
                return
            
            new_hash = db.get_sha256_hash(new_pass)
            db.set_hashed_admin_pass(new_hash)
            mess.showinfo(title='Success', message='Password changed successfully.', parent=mw)
            mw.destroy()

        btn_row = tk.Frame(frm, bg="#0f1F24")
        btn_row.grid(row=9, column=0, columnspan=3, pady=(8,0), sticky='e')
        tk.Button(btn_row, text="Cancel", command=mw.destroy, bg="#95a5a6", fg="white", bd=0, width=12).pack(side='right', padx=(6,0))
        tk.Button(btn_row, text="Save", command=savep, bg="#00d4ff", fg="#071029", bd=0, width=12).pack(side='right')

    def on_quit(self):
        if mess.askyesno("Quit", "Are you sure you want to quit?"):
            self.destroy()

# -------------------------
# --- Registration Manager Window
# -------------------------
class RegWindow(tk.Toplevel):
    def __init__(self, parent):
        super().__init__(parent)
        self.title("Registered Users Manager")
        self.geometry("820x540")
        self.configure(bg="#071029")
        self.parent = parent 
        self.create_ui()
        self.refresh()
        self.transient(parent)
        self.grab_set()

    def create_ui(self):
        lbl = tk.Label(self, text="Registered Users", bg="#071029", fg="#00e6ff", font=('Segoe UI', 16, 'bold'))
        lbl.pack(pady=(10,6))
        
        cols = ('student_id', 'name', 'registration_date')
        self.tree = ttk.Treeview(self, columns=cols, show='headings', height=18)
        self.tree.heading('student_id', text='Student ID')
        self.tree.heading('name', text='Name')
        self.tree.heading('registration_date', text='Registration Date')
        self.tree.column('student_id', anchor='center', width=120)
        self.tree.column('name', anchor='w', width=300)
        self.tree.column('registration_date', anchor='center', width=180)
        
        self.tree.pack(fill='both', expand=True, padx=12, pady=6)
        
        sb = ttk.Scrollbar(self, orient='vertical', command=self.tree.yview)
        sb.pack(side='right', fill='y', in_=self.tree, pady=(0, 20), padx=(0, 20))
        self.tree.configure(yscrollcommand=sb.set)
        
        btnfrm = tk.Frame(self, bg="#071029")
        btnfrm.pack(fill='x', pady=(8,14))
        
        self.delete_btn = tk.Button(btnfrm, text="🗑️ Delete Selected", bg="#d9534f", fg="white", bd=0,
                                    activebackground="#c9302c", activeforeground="white",
                                    font=('Segoe UI', 10, 'bold'), command=self.delete_selected_student)
        self.delete_btn.pack(side='left', padx=12)
        
        self.refresh_btn = tk.Button(btnfrm, text="🔄 Refresh", bg="#00d4ff", fg="#071029", bd=0, command=self.refresh)
        self.refresh_btn.pack(side='left', padx=6)
        
        self.close_btn = tk.Button(btnfrm, text="Close", bg="#95a5a6", fg="white", bd=0, command=self.destroy)
        self.close_btn.pack(side='right', padx=12)
        
        uh.add_hover_effect(self.delete_btn)
        uh.add_hover_effect(self.refresh_btn)
        uh.add_hover_effect(self.close_btn)
        
    def delete_selected_student(self):
        """Deletes student from DB and also deletes their training images."""
        sel = self.tree.selection()
        if not sel:
            mess.showinfo(title='No Selection', message='Please select a student to delete.', parent=self)
            return
        
        item_id = sel[0]
        values = self.tree.item(item_id, 'values') or ()
        
        student_id = values[0] if len(values) > 0 else item_id
        student_name = values[1] if len(values) > 1 else "Unknown"
        
        pw = tsd.askstring('Admin Authentication', 'Enter Admin Password to Confirm Deletion', show='*')
        if pw is None: return
        if not db.check_admin_password(pw):
            mess.showerror(title='Access Denied', message='Wrong password!', parent=self)
            return
            
        confirm = mess.askyesno('Confirm Delete', 
            f'Delete {student_name} (ID: {student_id})?\n\n'
            f'⚠️ This will also delete all their attendance records AND training images. Model retraining is required.',
            parent=self)
        if not confirm:
            return
        
        try:
            # 1. Delete from database (CASCADE handles attendance)
            if db.delete_student(student_id):
                
                # 2. Delete training images from disk (MUST BE DONE BEFORE RETRAINING)
                fl.delete_student_data(student_id)
                
                mess.showinfo('Deleted', 
                              f'Student {student_name} has been deleted.\n\n'
                              f'IMPORTANT: You MUST click "Save Profile (Train)" on the main window to update the face model.',
                              parent=self)
                
                # 3. Update parent UI
                self.parent.status_lbl.config(text="⚠️ Model outdated. Please retrain.", fg="#ff6b6b")
                self.refresh()
                fl.refresh_attendance_table(self.parent.attendance_tv)
            else:
                mess.showerror('Error', 'Failed to delete the student from the database.', parent=self)
        except Exception as e:
            mess.showerror('Error', f'An error occurred during deletion:\n{e}', parent=self)

    def refresh(self):
        """Refreshes the student list and updates parent dashboard."""
        fl.refresh_registered_students(self.tree)
        try:
            self.parent.update_dashboard_cards()
        except Exception:
            pass # Ignore dashboard update errors if main window is closed

# -------------------------
# --- Entry point
# -------------------------
if __name__ == "__main__":
    app = PremiumApp()
    app.mainloop()