import sqlite3
import pandas as pd
from datetime import datetime
import os
try:
    from openpyxl import Workbook
    from openpyxl.drawing.image import Image as XLImage
    from openpyxl.comments import Comment
    from openpyxl.utils import get_column_letter
    from openpyxl.styles import Font
    OPENPYXL_AVAILABLE = True
except ImportError:
    OPENPYXL_AVAILABLE = False

class DatabaseManager:
    def __init__(self, db_path='attendance_system_2in1.db'):
        self.db_path = db_path
        self.init_database()
    
    def init_database(self):
        """Initialize database with required tables matching attendance_system_2in1.db schema"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS students (
                mssv TEXT PRIMARY KEY,
                full_name TEXT NOT NULL,
                class_name TEXT NOT NULL,
                email TEXT UNIQUE,
                gender TEXT CHECK(gender IN ('Male', 'Female', 'Other')),
                face_collected INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS subjects (
                subject_code TEXT PRIMARY KEY,
                subject_name TEXT NOT NULL,
                description TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS attendance (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                mssv TEXT NOT NULL,
                student_name TEXT NOT NULL,
                subject_code TEXT NOT NULL,
                attendance_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                status TEXT DEFAULT 'Checked In',
                image_path TEXT,
                confidence REAL DEFAULT 0.0,
                FOREIGN KEY (mssv) REFERENCES students(mssv),
                FOREIGN KEY (subject_code) REFERENCES subjects(subject_code)
            )
        ''')
        
        conn.commit()
        conn.close()
    
    def add_student(self, mssv, full_name, class_name, email='', gender='Other'):
        """Add a new student to the database"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        try:
            cursor.execute('''
                INSERT INTO students (mssv, full_name, class_name, email, gender)
                VALUES (?, ?, ?, ?, ?)
            ''', (mssv, full_name, class_name, email, gender))
            conn.commit()
            return True
        except sqlite3.IntegrityError:
            return False
        finally:
            conn.close()
    
    def update_student(self, mssv, full_name, class_name, email='', gender='Other'):
        """Update student information"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            UPDATE students 
            SET full_name=?, class_name=?, email=?, gender=?
            WHERE mssv=?
        ''', (full_name, class_name, email, gender, mssv))
        
        conn.commit()
        conn.close()
    
    def delete_student(self, mssv):
        """Delete a student from the database"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('DELETE FROM students WHERE mssv=?', (mssv,))
        
        conn.commit()
        conn.close()
    
    def get_all_students(self, class_filter=None, search_query=None):
        """Get all students with optional filtering"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        query = 'SELECT mssv, full_name, class_name, email, gender FROM students WHERE 1=1'
        params = []
        
        if class_filter and class_filter != 'All':
            query += ' AND class_name=?'
            params.append(class_filter)
        
        if search_query:
            query += ' AND (mssv LIKE ? OR full_name LIKE ?)'
            params.extend([f'%{search_query}%', f'%{search_query}%'])
        
        query += ' ORDER BY mssv'
        
        cursor.execute(query, params)
        students = cursor.fetchall()
        conn.close()
        
        return students
    
    def get_all_classes(self):
        """Get list of all unique classes"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('SELECT DISTINCT class_name FROM students ORDER BY class_name')
        classes = [row[0] for row in cursor.fetchall()]
        conn.close()
        
        return classes
    
    def add_subject(self, subject_code, subject_name, description=''):
        """Add a new subject"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        try:
            cursor.execute('''
                INSERT INTO subjects (subject_code, subject_name, description)
                VALUES (?, ?, ?)
            ''', (subject_code, subject_name, description))
            conn.commit()
            return True
        except sqlite3.IntegrityError:
            return False
        finally:
            conn.close()
    
    def get_all_subjects(self):
        """Get all subjects"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('SELECT subject_code, subject_name, description FROM subjects ORDER BY subject_name')
        subjects = cursor.fetchall()
        conn.close()
        
        return subjects
    
    def update_subject(self, subject_code, subject_name, description=''):
        """Update subject information"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            UPDATE subjects 
            SET subject_name=?, description=?
            WHERE subject_code=?
        ''', (subject_name, description, subject_code))
        
        conn.commit()
        conn.close()
    
    def delete_subject(self, subject_code):
        """Delete a subject"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('DELETE FROM subjects WHERE subject_code=?', (subject_code,))
        
        conn.commit()
        conn.close()
    
    def mark_attendance(self, mssv, student_name, subject_code, confidence, image_path=''):
        """Mark attendance for a student with real-time timestamp"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        today = datetime.now().strftime('%Y-%m-%d')
        cursor.execute('''
            SELECT id FROM attendance 
            WHERE mssv=? AND subject_code=? 
            AND DATE(attendance_time)=?
        ''', (mssv, subject_code, today))
        
        if cursor.fetchone():
            conn.close()
            return False  # Already marked today
        
        current_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        
        cursor.execute('''
            INSERT INTO attendance (mssv, student_name, subject_code, attendance_time, confidence, image_path, status)
            VALUES (?, ?, ?, ?, ?, ?, 'Checked In')
        ''', (mssv, student_name, subject_code, current_time, confidence, image_path))
        
        conn.commit()
        conn.close()
        return True
    
    def get_attendance_records(self, subject_filter=None, class_filter=None, date_filter=None):
        """Get attendance records with filtering"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        query = '''
            SELECT a.id, a.mssv, a.student_name, s.class_name, s.email, 
                   sub.subject_name,
                   a.attendance_time as time, 
                   ROUND(a.confidence * 100, 2) as confidence_percent,
                   a.image_path
            FROM attendance a
            LEFT JOIN students s ON a.mssv = s.mssv
            LEFT JOIN subjects sub ON a.subject_code = sub.subject_code
            WHERE 1=1
        '''
        params = []
        
        if subject_filter and subject_filter != 'All':
            query += ' AND a.subject_code=?'
            params.append(subject_filter)
        
        if class_filter and class_filter != 'All':
            query += ' AND s.class_name=?'
            params.append(class_filter)
        
        if date_filter:
            query += ' AND DATE(a.attendance_time)=?'
            params.append(date_filter)
        
        query += ' ORDER BY a.attendance_time DESC'
        
        cursor.execute(query, params)
        records = cursor.fetchall()
        conn.close()
        
        return records
    
    def clear_all_attendance(self):
        """Clear all attendance records"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('DELETE FROM attendance')
        
        conn.commit()
        conn.close()
    
    def export_to_csv(self, records, filename='attendance_export.csv'):
        """Export attendance records to CSV with image links"""
        if not records:
            return False
        
        df = pd.DataFrame(records, columns=[
            'ID', 'MSSV', 'Student Name', 'Class', 'Email', 'Subject', 
            'Time', 'Confidence (%)', 'Status', 'Image Path'
        ])
        
        try:
            df.to_csv(filename, index=False)
            return True
        except Exception as e:
            print(f"Error exporting to CSV: {e}")
            return False
    
    def export_to_excel(self, records, filename='attendance_export.xlsx'):
        """Export attendance records to Excel"""
        if not records:
            return False
        
        df = pd.DataFrame(records, columns=[
            'ID', 'MSSV', 'Student Name', 'Class', 'Email', 'Subject', 
            'Time', 'Confidence (%)', 'Status', 'Image Path'
        ])
        
        try:
            df.to_excel(filename, index=False)
            return True
        except Exception as e:
            print(f"Error exporting to Excel: {e}")
            return False
    
    def get_attended_today(self, subject_code):
        """Get list of MSSVs who attended today for specific subject"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        today = datetime.now().strftime('%Y-%m-%d')
        cursor.execute('''
            SELECT DISTINCT mssv FROM attendance 
            WHERE subject_code=? AND DATE(attendance_time)=?
        ''', (subject_code, today))
        
        attended = [row[0] for row in cursor.fetchall()]
        conn.close()
        
        return set(attended)
    
    def import_students_from_file(self, filepath):
        """Import students from CSV or Excel file"""
        try:
            if filepath.endswith('.csv'):
                df = pd.read_csv(filepath)
            else:
                df = pd.read_excel(filepath)
            
            # Expected columns: mssv, full_name, class_name, email, gender
            required_cols = ['mssv', 'full_name', 'class_name']
            
            # Try different column name variations
            col_mapping = {}
            for col in df.columns:
                col_lower = col.lower().strip()
                if col_lower in ['mssv', 'student_id', 'studentid', 'id', 'ma_sv']:
                    col_mapping['mssv'] = col
                elif col_lower in ['full_name', 'fullname', 'name', 'ho_ten', 'ten']:
                    col_mapping['full_name'] = col
                elif col_lower in ['class_name', 'classname', 'class', 'lop']:
                    col_mapping['class_name'] = col
                elif col_lower in ['email', 'mail']:
                    col_mapping['email'] = col
                elif col_lower in ['gender', 'gioi_tinh', 'sex']:
                    col_mapping['gender'] = col
            
            # Check required columns
            for req in required_cols:
                if req not in col_mapping:
                    return False, f"Thiếu cột bắt buộc: {req}"
            
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            success_count = 0
            error_count = 0
            
            for _, row in df.iterrows():
                try:
                    mssv = str(row[col_mapping['mssv']]).strip()
                    full_name = str(row[col_mapping['full_name']]).strip()
                    class_name = str(row[col_mapping['class_name']]).strip()
                    email = str(row.get(col_mapping.get('email', ''), '')).strip() if 'email' in col_mapping else ''
                    gender = str(row.get(col_mapping.get('gender', ''), 'Other')).strip() if 'gender' in col_mapping else 'Other'
                    
                    if gender not in ['Male', 'Female', 'Other']:
                        gender = 'Other'
                    
                    if email == 'nan':
                        email = ''
                    
                    cursor.execute('''
                        INSERT OR REPLACE INTO students (mssv, full_name, class_name, email, gender)
                        VALUES (?, ?, ?, ?, ?)
                    ''', (mssv, full_name, class_name, email, gender))
                    success_count += 1
                except Exception as e:
                    error_count += 1
                    print(f"Error importing row: {e}")
            
            conn.commit()
            conn.close()
            
            return True, f"Đã nhập {success_count} sinh viên. Lỗi: {error_count}"
        except Exception as e:
            return False, str(e)
    
    def export_to_excel_with_images(self, records, filename='attendance_export.xlsx'):
        """Export attendance records to Excel with HYPERLINK for image paths"""
        if not records:
            return False, "Không có dữ liệu để xuất"
        
        if not OPENPYXL_AVAILABLE:
            return self.export_to_excel(records, filename)
        
        try:
            wb = Workbook()
            ws = wb.active
            ws.title = "Attendance"
            
            headers = ['MSSV', 'Student Name', 'Class', 'Email', 'Subject', 
                      'Time', 'Confidence (%)', 'Status', 'Image Path', 'View Image']
            for col, header in enumerate(headers, 1):
                cell = ws.cell(row=1, column=col, value=header)
                cell.font = Font(bold=True)
            
            base_image_path = r"T:\MiAI_FaceRecog_3\attendance_images"
            
            for row_idx, record in enumerate(records, 2):
                mssv = record[1]
                student_name = record[2]
                class_name = record[3]
                email = record[4]
                subject_name = record[5]
                time_val = record[6]
                confidence = record[7]
                original_image_path = record[8] if len(record) > 8 else ""
                
                ws.cell(row=row_idx, column=1, value=mssv)
                ws.cell(row=row_idx, column=2, value=student_name)
                ws.cell(row=row_idx, column=3, value=class_name)
                ws.cell(row=row_idx, column=4, value=email)
                ws.cell(row=row_idx, column=5, value=subject_name)
                ws.cell(row=row_idx, column=6, value=time_val)
                ws.cell(row=row_idx, column=7, value=confidence)
                ws.cell(row=row_idx, column=8, value="Checked In")
                
                if original_image_path:
                    image_filename = os.path.basename(str(original_image_path))
                    full_image_path = os.path.join(base_image_path, image_filename)
                    ws.cell(row=row_idx, column=9, value=full_image_path)
                    
                    cell = ws.cell(row=row_idx, column=10)
                    cell.value = f'=HYPERLINK(I{row_idx}, "Click to View")'
                    cell.font = Font(color="0000FF", underline="single")
                else:
                    ws.cell(row=row_idx, column=9, value="")
                    ws.cell(row=row_idx, column=10, value="")
            
            column_widths = [12, 25, 12, 30, 20, 20, 15, 12, 55, 15]
            for col, width in enumerate(column_widths, 1):
                ws.column_dimensions[get_column_letter(col)].width = width
            
            wb.save(filename)
            return True, f"Đã xuất ra {filename}"
        except Exception as e:
            return False, str(e)
