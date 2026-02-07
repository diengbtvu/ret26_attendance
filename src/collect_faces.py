"""Ứng dụng thu thập ảnh khuôn mặt.

Tương thích với attendance_system_2in1.db.
"""
import os
import sys
import time
from PIL import Image, ImageTk
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from threading import Thread
import cv2

# Import DatabaseManager from functions.py
from functions import DatabaseManager

# Face detector
detector = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')

# Default database path
DB_PATH = 'attendance_system_2in1.db'


class FaceCollectionApp:
    """Ứng dụng thu thập ảnh khuôn mặt"""
    
    def __init__(self, root):
        self.root = root
        self.root.title("Thu thập ảnh khuôn mặt")
        self.root.geometry("1400x750")
        self.root.configure(bg='#f5f5f5')
        
        # Initialize database manager
        self.db = DatabaseManager(DB_PATH)
        
        self.students_data = []
        self.filtered_students = []
        self.class_filter_combo = None
        self.current_collection_name = None
        
        self.create_widgets()
        self.load_students()
    
    def create_widgets(self):
        """Create UI widgets"""
        header = tk.Frame(self.root, bg='#0066cc', height=50)
        header.pack(fill=tk.X)
        header.pack_propagate(False)
        
        header_label = tk.Label(header, text="THU THẬP ẢNH KHUÔN MẶT",
                               font=('Segoe UI', 16, 'bold'), bg='#0066cc', fg='white')
        header_label.pack(expand=True)
        
        # Instructions
        desc = tk.Label(
                   self.root,
                   text="Chọn sinh viên và nhấn 'Bắt đầu thu' để chụp ảnh khuôn mặt.\nẢnh sẽ được lưu vào thư mục luu/0 (Nữ) hoặc luu/1 (Nam).",
                       font=('Segoe UI', 10), bg='#f5f5f5', fg='#333333')
        desc.pack(pady=5)
        
        toolbar_frame = tk.Frame(self.root, bg='#e0e0e0', relief=tk.FLAT, bd=1)
        toolbar_frame.pack(fill=tk.X, padx=10, pady=5)
        
        # Filter controls in toolbar
        tk.Label(toolbar_frame, text="Lọc theo lớp:", 
                font=('Segoe UI', 9), bg='#e0e0e0').pack(side=tk.LEFT, padx=(10, 5), pady=5)
        
        self.class_filter = tk.StringVar(value="Tất cả")
        self.class_filter_combo = ttk.Combobox(toolbar_frame, 
                                               textvariable=self.class_filter,
                                               state='readonly', width=15)
        self.class_filter_combo['values'] = ['Tất cả']
        self.class_filter_combo.pack(side=tk.LEFT, padx=5, pady=5)
        self.class_filter_combo.bind('<<ComboboxSelected>>', self.apply_filters)
        
        tk.Label(toolbar_frame, text="Tìm kiếm:", 
                font=('Segoe UI', 9), bg='#e0e0e0').pack(side=tk.LEFT, padx=(20, 5), pady=5)
        
        self.search_var = tk.StringVar()
        self.search_var.trace('w', self.apply_filters)
        search_entry = tk.Entry(toolbar_frame, textvariable=self.search_var,
                               font=('Segoe UI', 10), width=25)
        search_entry.pack(side=tk.LEFT, padx=5, pady=5)
        
        # Separator
        ttk.Separator(toolbar_frame, orient=tk.VERTICAL).pack(side=tk.LEFT, fill=tk.Y, padx=10, pady=3)
        
        self.create_toolbar_button(toolbar_frame, "Thêm SV", self.add_student_dialog)
        self.create_toolbar_button(toolbar_frame, "Sửa SV", self.edit_student_dialog)
        self.create_toolbar_button(toolbar_frame, "Xóa SV", self.delete_student_action)
        self.create_toolbar_button(toolbar_frame, "Nhập Excel", self.import_students_excel)
        
        ttk.Separator(toolbar_frame, orient=tk.VERTICAL).pack(side=tk.LEFT, fill=tk.Y, padx=10, pady=3)
        
        self.create_toolbar_button(toolbar_frame, "Làm mới", self.refresh_list)
        
        # Student list frame
        list_frame = tk.LabelFrame(self.root, text="Danh sách sinh viên",
                                   font=('Segoe UI', 10, 'bold'),
                                   bg='white', fg='#333333')
        list_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)
        
        tree_frame = tk.Frame(list_frame, bg='white')
        tree_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        columns = ('MSSV', 'Name', 'Class', 'Email', 'Gender', 'Face Collected')
        self.student_tree = ttk.Treeview(tree_frame, columns=columns,
                                         show='headings', height=18)
        
        self.student_tree.heading('MSSV', text='MSSV')
        self.student_tree.heading('Name', text='Họ tên')
        self.student_tree.heading('Class', text='Lớp')
        self.student_tree.heading('Email', text='Email')
        self.student_tree.heading('Gender', text='Giới tính')
        self.student_tree.heading('Face Collected', text='Trạng thái')
        
        self.student_tree.column('MSSV', width=100)
        self.student_tree.column('Name', width=200)
        self.student_tree.column('Class', width=100)
        self.student_tree.column('Email', width=200)
        self.student_tree.column('Gender', width=80)
        self.student_tree.column('Face Collected', width=120)
        
        self.student_tree.tag_configure('collected', background='#d4edda', foreground='#155724')
        self.student_tree.tag_configure('not_collected', background='white')
        
        scrollbar = ttk.Scrollbar(tree_frame, orient=tk.VERTICAL,
                                  command=self.student_tree.yview)
        self.student_tree.configure(yscrollcommand=scrollbar.set)
        
        self.student_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        # Bottom control frame
        bottom_frame = tk.Frame(self.root, bg='#f5f5f5')
        bottom_frame.pack(fill=tk.X, padx=10, pady=10)
        
        # Progress section
        progress_frame = tk.LabelFrame(bottom_frame, text="Tiến độ thu thập",
                                      font=('Segoe UI', 10, 'bold'),
                                      bg='white', fg='#333333')
        progress_frame.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 10))
        
        progress_inner = tk.Frame(progress_frame, bg='white')
        progress_inner.pack(fill=tk.X, padx=10, pady=10)
        
        self.progress_label = tk.Label(progress_inner, text="Sẵn sàng",
                                       font=('Segoe UI', 10),
                                       bg='white', fg='#333333')
        self.progress_label.pack(side=tk.LEFT, padx=(0, 20))
        
        self.progress_bar = ttk.Progressbar(progress_inner, length=400, mode='determinate')
        self.progress_bar.pack(side=tk.LEFT, fill=tk.X, expand=True)
        
        btn_frame = tk.Frame(bottom_frame, bg='#f5f5f5')
        btn_frame.pack(side=tk.RIGHT)
        
        self.start_btn = self.create_action_button(btn_frame, "Bắt đầu thu", self.start_collection)
        self.start_btn.pack(side=tk.LEFT, padx=5)
        
        close_btn = self.create_action_button(btn_frame, "Đóng", self.root.destroy)
        close_btn.pack(side=tk.LEFT, padx=5)
    
    def create_toolbar_button(self, parent, text, command):
        """Create a simple toolbar button without colors"""
        btn = tk.Button(parent, text=text,
                       font=('Segoe UI', 9),
                       bg='#f0f0f0', fg='#333333',
                       relief=tk.FLAT, cursor='hand2',
                       padx=10, pady=3,
                       activebackground='#d0d0d0',
                       command=command)
        btn.pack(side=tk.LEFT, padx=2, pady=5)
        
        # Hover effects
        btn.bind('<Enter>', lambda e: btn.config(bg='#d0d0d0'))
        btn.bind('<Leave>', lambda e: btn.config(bg='#f0f0f0'))
        
        return btn
    
    def create_action_button(self, parent, text, command):
        """Create a simple action button"""
        btn = tk.Button(parent, text=text,
                       font=('Segoe UI', 10),
                       bg='#e0e0e0', fg='#333333',
                       relief=tk.GROOVE, cursor='hand2',
                       padx=15, pady=5,
                       activebackground='#c0c0c0',
                       command=command)
        
        # Hover effects
        btn.bind('<Enter>', lambda e: btn.config(bg='#c0c0c0'))
        btn.bind('<Leave>', lambda e: btn.config(bg='#e0e0e0'))
        
        return btn
    
    def refresh_list(self):
        """Refresh list and reset status"""
        self.current_collection_name = None
        self.progress_label.config(text="Sẵn sàng")
        self.progress_bar['value'] = 0
        self.class_filter.set("Tất cả")
        self.search_var.set("")
        self.load_students()
    
    def load_classes(self):
        """Load available classes into filter dropdown"""
        classes = self.db.get_all_classes()
        class_list = ['Tất cả'] + classes
        if self.class_filter_combo:
            self.class_filter_combo['values'] = class_list

    def load_students(self):
        """Load all students from database"""
        # Get students: (mssv, full_name, class_name, email, gender)
        self.students_data = self.db.get_all_students()
        self.load_classes()
        self.apply_filters()

    def apply_filters(self, *args):
        """Apply filters to student list"""
        class_filter = self.class_filter.get()
        search_term = self.search_var.get()
        
        # Use database filtering
        self.filtered_students = self.db.get_all_students(
            class_filter=class_filter if class_filter != "Tất cả" else None,
            search_query=search_term if search_term else None
        )
        self.display_students()
    
    def display_students(self):
        """Display filtered students in treeview"""
        for item in self.student_tree.get_children():
            self.student_tree.delete(item)
        
        for student in self.filtered_students:
            # student: (mssv, full_name, class_name, email, gender)
            mssv, name, class_name, email, gender = student

            gender_display = "Nữ" if gender == "Female" else ("Nam" if gender == "Male" else str(gender))
            
            gender_folder = "luu/0" if gender == "Female" else "luu/1"
            # Remove spaces from name for folder path
            name_no_space = name.replace(" ", "")
            student_folder_luu = os.path.join(gender_folder, name)
            student_folder_dataset = os.path.join("Dataset", "raw", name)
            
            collected_luu = os.path.exists(student_folder_luu) and len(os.listdir(student_folder_luu)) > 0 if os.path.exists(student_folder_luu) else False
            collected_dataset = os.path.exists(student_folder_dataset) and len(os.listdir(student_folder_dataset)) > 0 if os.path.exists(student_folder_dataset) else False
            collected = collected_luu or collected_dataset
            
            status = "Đã thu" if collected else "Chưa thu"
            tags = ('collected',) if collected else ('not_collected',)
            
            self.student_tree.insert('', tk.END,
                                    values=(mssv, name, class_name, email, gender_display, status),
                                    tags=tags)
    
    def start_collection(self):
        """Start face collection for selected student"""
        selection = self.student_tree.selection()
        if not selection:
            messagebox.showwarning("Cảnh báo", "Vui lòng chọn sinh viên trước!")
            return
        
        item = self.student_tree.item(selection[0])
        mssv = item['values'][0]
        name = item['values'][1]
        gender = item['values'][4]
        
        self.current_collection_name = name
        self.collect_faces(mssv, name, gender)
    
    def collect_faces(self, mssv, name, gender):
        """Collect face images for a student - saves to both luu/ and Dataset/FaceData/raw/"""
        # 1. luu/0 (Female) or luu/1 (Male) with structure: luu/X/[name]/[name]. (1).jpg
        gender_folder = "luu/0" if gender == "Female" else "luu/1"
        name_no_space = name.replace(" ", "")
        
        # Folder 1: luu/0/[name] or luu/1/[name]
        student_folder_luu = os.path.join(gender_folder, name)
        os.makedirs(student_folder_luu, exist_ok=True)
        
        # Folder 2: Dataset/FaceDataraw/[name]
        student_folder_dataset = os.path.join("Dataset", "FaceData", "raw", name)
        os.makedirs(student_folder_dataset, exist_ok=True)
        
        cap = cv2.VideoCapture(0)
        
        if not cap.isOpened():
            messagebox.showerror("Lỗi", "Không thể mở camera!")
            return
        
        count = 0
        max_images = 200
        
        self.progress_bar['maximum'] = max_images
        self.progress_bar['value'] = 0
        
        face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
        profile_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_profileface.xml')
        
        while count < max_images:
            ret, frame = cap.read()
            if not ret:
                break
            
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            
            faces = face_cascade.detectMultiScale(gray, 1.1, 5, minSize=(30, 30))
            
            if len(faces) == 0:
                faces = profile_cascade.detectMultiScale(gray, 1.1, 5, minSize=(30, 30))
            
            for (x, y, w, h) in faces:
                cv2.rectangle(frame, (x, y), (x+w, y+h), (0, 255, 0), 2)
                cv2.putText(frame, name, (x, y-10), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
            
            cv2.putText(frame, f"Dang thu: {count}/{max_images}", (10, 30),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2)
            cv2.putText(frame, f"Sinh vien: {name}", (10, 60),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 0), 2)
            cv2.putText(frame, "Nhan ESC de dung", (10, 90),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, (200, 200, 200), 1)
            
            cv2.imshow("Thu thap khuon mat - Nhan ESC de dung", frame)
            
            if len(faces) > 0:
                x, y, w, h = faces[0]
                face_roi = gray[y:y+h, x:x+w]
                
                img_num = count + 1
                # Format: "PhanNguyenCanhThinh. (1).jpg"
                filename_format = f"{name_no_space}. ({img_num}).jpg"
                
                # Save to luu/0 or luu/1
                filepath_luu = os.path.join(student_folder_luu, filename_format)
                cv2.imwrite(filepath_luu, face_roi)
                
                # Save to Dataset/FaceData/raw/
                filepath_dataset = os.path.join(student_folder_dataset, filename_format)
                cv2.imwrite(filepath_dataset, face_roi)
                
                count += 1
                
                self.progress_bar['value'] = count
                self.progress_label.config(text=f"Đang thu: {count}/{max_images}")
                self.root.update()
            
            time.sleep(0.15)
            
            if cv2.waitKey(1) & 0xFF == 27:
                break
        
        cap.release()
        cv2.destroyAllWindows()
        
        self.progress_label.config(text=f"Hoàn thành: {count} ảnh cho {name}")
        messagebox.showinfo("Thành công", f"Đã thu {count} ảnh cho {name}\n\nLưu tại:\n- {student_folder_luu}\n- {student_folder_dataset}")
        self.load_students()
    
    def add_student_dialog(self):
        """Show add student dialog"""
        dialog = tk.Toplevel(self.root)
        dialog.title("Thêm sinh viên")
        dialog.geometry("420x320")
        dialog.resizable(False, False)
        dialog.transient(self.root)
        dialog.grab_set()
        dialog.configure(bg='#f5f5f5')
        
        # Center dialog
        dialog.update_idletasks()
        x = (dialog.winfo_screenwidth() - 420) // 2
        y = (dialog.winfo_screenheight() - 320) // 2
        dialog.geometry(f"+{x}+{y}")
        
        fields = {}
        labels_data = [("MSSV:", "mssv"), ("Họ tên:", "name"), 
                  ("Email:", "email"), ("Lớp:", "class")]
        
        form_frame = tk.Frame(dialog, bg='#f5f5f5')
        form_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=15)
        
        for i, (label, key) in enumerate(labels_data):
            tk.Label(form_frame, text=label, font=('Segoe UI', 10), 
                    bg='#f5f5f5', anchor='e').grid(row=i, column=0, padx=10, pady=8, sticky='e')
            entry = tk.Entry(form_frame, font=('Segoe UI', 10), width=28)
            entry.grid(row=i, column=1, padx=10, pady=8, sticky='w')
            fields[key] = entry

        tk.Label(form_frame, text="Giới tính:", font=('Segoe UI', 10), 
                bg='#f5f5f5', anchor='e').grid(row=4, column=0, padx=10, pady=8, sticky='e')
        gender_var = tk.StringVar(value="Male")
        gender_frame = tk.Frame(form_frame, bg='#f5f5f5')
        gender_frame.grid(row=4, column=1, padx=10, pady=8, sticky='w')
        tk.Radiobutton(gender_frame, text="Nam", variable=gender_var, value="Male", 
                      bg='#f5f5f5').pack(side=tk.LEFT, padx=(0, 15))
        tk.Radiobutton(gender_frame, text="Nữ", variable=gender_var, value="Female", 
                      bg='#f5f5f5').pack(side=tk.LEFT)

        def save():
            mssv = fields['mssv'].get().strip()
            name = fields['name'].get().strip()
            email = fields['email'].get().strip()
            class_name = fields['class'].get().strip()
            gender = gender_var.get()
            
            if not all([mssv, name, class_name]):
                messagebox.showerror("Lỗi", "MSSV, Họ tên và Lớp là bắt buộc!")
                return
            
            success = self.db.add_student(mssv, name, class_name, email, gender)
            if success:
                messagebox.showinfo("Thành công", f"Đã thêm sinh viên {name}")
                dialog.destroy()
                self.load_students()
            else:
                messagebox.showerror("Lỗi", f"Sinh viên có MSSV {mssv} đã tồn tại!")

        btn_frame = tk.Frame(dialog, bg='#f5f5f5')
        btn_frame.pack(pady=10)
        
        save_btn = self.create_action_button(btn_frame, "Lưu", save)
        save_btn.pack(side=tk.LEFT, padx=5)
        
        cancel_btn = self.create_action_button(btn_frame, "Hủy", dialog.destroy)
        cancel_btn.pack(side=tk.LEFT, padx=5)
    
    def edit_student_dialog(self):
        """Show edit student dialog"""
        selection = self.student_tree.selection()
        if not selection:
            messagebox.showwarning("Cảnh báo", "Vui lòng chọn sinh viên cần sửa!")
            return
        
        item = self.student_tree.item(selection[0])
        mssv = str(item['values'][0])
        
        # Find student data
        student_data = None
        for s in self.students_data:
            if str(s[0]) == mssv:
                student_data = s
                break
        
        if not student_data:
            # Try filtered students
            for s in self.filtered_students:
                if str(s[0]) == mssv:
                    student_data = s
                    break
        
        if not student_data:
            messagebox.showerror("Lỗi", "Không tìm thấy sinh viên!")
            return
        
        dialog = tk.Toplevel(self.root)
        dialog.title("Sửa sinh viên")
        dialog.geometry("420x320")
        dialog.resizable(False, False)
        dialog.transient(self.root)
        dialog.grab_set()
        dialog.configure(bg='#f5f5f5')
        
        # Center dialog
        dialog.update_idletasks()
        x = (dialog.winfo_screenwidth() - 420) // 2
        y = (dialog.winfo_screenheight() - 320) // 2
        dialog.geometry(f"+{x}+{y}")

        fields = {}
        labels_data = [("MSSV:", "mssv"), ("Họ tên:", "name"), 
                  ("Email:", "email"), ("Lớp:", "class")]
        values = [student_data[0], student_data[1], student_data[3], student_data[2]]
        
        form_frame = tk.Frame(dialog, bg='#f5f5f5')
        form_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=15)
        
        for i, ((label, key), value) in enumerate(zip(labels_data, values)):
            tk.Label(form_frame, text=label, font=('Segoe UI', 10), 
                    bg='#f5f5f5', anchor='e').grid(row=i, column=0, padx=10, pady=8, sticky='e')
            entry = tk.Entry(form_frame, font=('Segoe UI', 10), width=28)
            entry.insert(0, str(value) if value else "")
            if key == "mssv":
                entry.config(state='readonly')
            entry.grid(row=i, column=1, padx=10, pady=8, sticky='w')
            fields[key] = entry

        tk.Label(form_frame, text="Giới tính:", font=('Segoe UI', 10), 
                bg='#f5f5f5', anchor='e').grid(row=4, column=0, padx=10, pady=8, sticky='e')
        gender_var = tk.StringVar(value=student_data[4] if student_data[4] else "Other")
        gender_frame = tk.Frame(form_frame, bg='#f5f5f5')
        gender_frame.grid(row=4, column=1, padx=10, pady=8, sticky='w')
        tk.Radiobutton(gender_frame, text="Nam", variable=gender_var, value="Male", 
                      bg='#f5f5f5').pack(side=tk.LEFT, padx=(0, 10))
        tk.Radiobutton(gender_frame, text="Nữ", variable=gender_var, value="Female", 
                      bg='#f5f5f5').pack(side=tk.LEFT)

        def save():
            name = fields['name'].get().strip()
            email = fields['email'].get().strip()
            class_name = fields['class'].get().strip()
            gender = gender_var.get()
            
            if not all([name, class_name]):
                messagebox.showerror("Lỗi", "Họ tên và Lớp là bắt buộc!")
                return
            
            self.db.update_student(mssv, name, class_name, email, gender)
            messagebox.showinfo("Thành công", f"Đã cập nhật sinh viên {name}")
            dialog.destroy()
            self.load_students()

        btn_frame = tk.Frame(dialog, bg='#f5f5f5')
        btn_frame.pack(pady=10)
        
        save_btn = self.create_action_button(btn_frame, "Lưu thay đổi", save)
        save_btn.pack(side=tk.LEFT, padx=5)
        
        cancel_btn = self.create_action_button(btn_frame, "Hủy", dialog.destroy)
        cancel_btn.pack(side=tk.LEFT, padx=5)
    
    def delete_student_action(self):
        """Delete selected student"""
        selection = self.student_tree.selection()
        if not selection:
            messagebox.showwarning("Cảnh báo", "Vui lòng chọn sinh viên cần xóa!")
            return
        
        item = self.student_tree.item(selection[0])
        mssv = item['values'][0]
        name = item['values'][1]
        
        if messagebox.askyesno("Xác nhận xóa", f"Bạn chắc chắn muốn xóa sinh viên:\n{name} ({mssv})?"):
            self.db.delete_student(mssv)
            messagebox.showinfo("Thành công", f"Đã xóa sinh viên {name}")
            self.load_students()
    
    def import_students_excel(self):
        """Import students from Excel/CSV file"""
        file_path = filedialog.askopenfilename(
            title="Chọn file Excel hoặc CSV",
            filetypes=[("Excel files", "*.xlsx *.xls"), ("CSV files", "*.csv"), ("All files", "*.*")]
        )
        
        if not file_path:
            return
        
        success, msg = self.db.import_students_from_file(file_path)
        if success:
            messagebox.showinfo("Thành công", msg)
            self.load_students()
        else:
            messagebox.showerror("Lỗi", msg)


def main():
    root = tk.Tk()
    app = FaceCollectionApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
