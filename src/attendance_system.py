#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Hệ thống điểm danh khuôn mặt tích hợp TVU API
"""

import sqlite3
import json
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
from src.tvu_schedule_api import TVUScheduleAPI


class AttendanceSystem:
    """Hệ thống quản lý điểm danh"""
    
    def __init__(self, db_path: str = "attendance_system_2in1.db"):
        self.db_path = db_path
        self.tvu_api = TVUScheduleAPI()
        self.ma_giang_vien_hien_tai = None  # Track current logged-in teacher
        self.init_database()
    
    def init_database(self):
        """Khởi tạo database"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Bảng giảng viên
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS giang_vien (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ma_giang_vien TEXT UNIQUE NOT NULL,
                ho_ten TEXT NOT NULL,
                email TEXT,
                dien_thoai TEXT,
                access_token TEXT,
                token_expiry DATETIME,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # Bảng lớp học
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS lop_hoc (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                id_to_hoc TEXT UNIQUE NOT NULL,
                ma_mon TEXT NOT NULL,
                ten_mon TEXT NOT NULL,
                ma_nhom TEXT,
                ma_lop TEXT,
                ten_lop TEXT,
                so_tin_chi TEXT,
                hoc_ky INTEGER,
                ma_giang_vien TEXT,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (ma_giang_vien) REFERENCES giang_vien(ma_giang_vien)
            )
        """)
        
        # Bảng sinh viên
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS sinh_vien (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                id_sinh_vien TEXT UNIQUE NOT NULL,
                ma_sinh_vien TEXT UNIQUE NOT NULL,
                ho_lot TEXT,
                ten TEXT,
                ho_ten TEXT,
                ngay_sinh TEXT,
                ma_lop TEXT,
                ten_lop TEXT,
                dien_thoai TEXT,
                email TEXT,
                face_encoding TEXT,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # Bảng lớp-sinh viên (nhiều-nhiều)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS lop_sinh_vien (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                lop_hoc_id INTEGER NOT NULL,
                sinh_vien_id INTEGER NOT NULL,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(lop_hoc_id, sinh_vien_id),
                FOREIGN KEY (lop_hoc_id) REFERENCES lop_hoc(id),
                FOREIGN KEY (sinh_vien_id) REFERENCES sinh_vien(id)
            )
        """)
        
        # Bảng buổi học
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS buoi_hoc (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                lop_hoc_id INTEGER NOT NULL,
                ngay_hoc DATE NOT NULL,
                thu_kieu_so INTEGER,
                tiet_bat_dau INTEGER,
                so_tiet INTEGER,
                ma_phong TEXT,
                trang_thai TEXT DEFAULT 'chua_diem_danh',
                ghi_chu TEXT,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (lop_hoc_id) REFERENCES lop_hoc(id)
            )
        """)
        
        # Bảng điểm danh
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS diem_danh (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                buoi_hoc_id INTEGER NOT NULL,
                sinh_vien_id INTEGER NOT NULL,
                trang_thai TEXT DEFAULT 'vang',
                thoi_gian_diem_danh DATETIME,
                phuong_thuc TEXT,
                do_tin_cay REAL,
                anh_diem_danh TEXT,
                ghi_chu TEXT,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (buoi_hoc_id) REFERENCES buoi_hoc(id),
                FOREIGN KEY (sinh_vien_id) REFERENCES sinh_vien(id)
            )
        """)
        
        # Index để tăng tốc truy vấn
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_buoi_hoc_ngay ON buoi_hoc(ngay_hoc)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_diem_danh_buoi ON diem_danh(buoi_hoc_id)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_sinh_vien_ma ON sinh_vien(ma_sinh_vien)")
        
        conn.commit()
        conn.close()
    
    def login_giang_vien(self, username: str, password: str) -> Tuple[bool, str, Optional[Dict]]:
        """
        Đăng nhập giảng viên
        
        Returns:
            Tuple[bool, str, Dict]: (Thành công?, Thông báo, Thông tin GV)
        """
        success, message = self.tvu_api.login(username, password)
        
        if not success:
            return False, message, None
        
        user_info = self.tvu_api.user_info
        
        # Lưu thông tin giảng viên vào DB
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        token_expiry = datetime.now() + timedelta(hours=2)  # Token hết hạn sau 2h
        
        cursor.execute("""
            INSERT OR REPLACE INTO giang_vien 
            (ma_giang_vien, ho_ten, email, access_token, token_expiry)
            VALUES (?, ?, ?, ?, ?)
        """, (
            user_info.get('userName'),
            user_info.get('name'),
            user_info.get('principal'),
            self.tvu_api.bearer_token,
            token_expiry
        ))
        
        conn.commit()
        conn.close()
        
        # Set current teacher
        self.ma_giang_vien_hien_tai = user_info.get('userName')
        
        return True, "Đăng nhập thành công", user_info
    
    def get_current_week_schedule(self, ma_giang_vien: str, hoc_ky: int = 20252) -> List[Dict]:
        """
        Lấy thời khóa biểu tuần hiện tại
        
        Args:
            ma_giang_vien: Mã giảng viên
            hoc_ky: Học kỳ
            
        Returns:
            List các buổi học trong tuần
        """
        # Lấy thời khóa biểu
        schedule_data = self.tvu_api.get_schedule(hoc_ky=hoc_ky)
        
        if not schedule_data:
            return []
        
        # Tính tuần hiện tại
        today = datetime.now()
        current_week_classes = []
        
        # Lấy ngày đầu tuần (Thứ 2)
        days_since_monday = today.weekday()  # 0 = Monday
        monday = today - timedelta(days=days_since_monday)
        sunday = monday + timedelta(days=6)
        
        # Parse schedule
        classes = self.tvu_api.parse_schedule(schedule_data)
        
        for cls in classes:
            ngay_hoc = cls.get('ngay_hoc')
            if ngay_hoc:
                try:
                    class_date = datetime.strptime(ngay_hoc, '%Y-%m-%d')
                    
                    # Kiểm tra nếu trong tuần hiện tại
                    if monday.date() <= class_date.date() <= sunday.date():
                        # Lấy thêm id_to_hoc từ schedule_data
                        for tuan in schedule_data.get('ds_tuan_tkb', []):
                            for tkb in tuan.get('ds_thoi_khoa_bieu', []):
                                if (tkb.get('ten_mon') == cls['ten_mon'] and
                                    tkb.get('ma_nhom') == cls['ma_nhom'] and
                                    tkb.get('ngay_hoc', '').split('T')[0] == ngay_hoc):
                                    cls['id_to_hoc'] = tkb.get('id_to_hoc')
                                    cls['id_tkb'] = tkb.get('id_tkb')
                                    break
                        
                        current_week_classes.append(cls)
                except:
                    continue
        
        # Sắp xếp theo ngày và tiết
        current_week_classes.sort(key=lambda x: (x.get('ngay_hoc', ''), x.get('tiet_bat_dau', 0)))
        
        return current_week_classes
    
    def sync_class_and_students(self, class_info: Dict, ma_giang_vien: str, students_list: List[Dict] = None) -> Tuple[bool, str, Optional[int]]:
        """
        Đồng bộ thông tin lớp học và sinh viên từ API
        
        Args:
            class_info: Thông tin lớp học
            ma_giang_vien: Mã giảng viên
            students_list: Danh sách sinh viên (nếu đã lấy trước đó)
        
        Returns:
            Tuple[bool, str, int]: (Thành công?, Thông báo, lop_hoc_id)
        """
        id_to_hoc = class_info.get('id_to_hoc')
        
        if not id_to_hoc:
            return False, "Không có ID tổ học", None
        
        # Sử dụng danh sách sinh viên đã có sẵn, hoặc lấy từ API
        if students_list is not None:
            ds_sinh_vien = students_list
        else:
            # Lấy danh sách sinh viên từ API (fallback)
            student_data = self.tvu_api.get_student_list(id_to_hoc)
            if not student_data:
                return False, "Không lấy được danh sách sinh viên", None
            ds_sinh_vien = student_data.get('ds_sinh_vien', [])
        
        if not ds_sinh_vien:
            return False, "Danh sách sinh viên trống", None
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        try:
            # Lưu thông tin lớp học
            cursor.execute("""
                INSERT OR REPLACE INTO lop_hoc 
                (id_to_hoc, ma_mon, ten_mon, ma_nhom, ma_lop, ten_lop, so_tin_chi, hoc_ky, ma_giang_vien)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                id_to_hoc,
                class_info.get('ma_mon'),
                class_info.get('ten_mon'),
                class_info.get('ma_nhom'),
                class_info.get('ma_lop'),
                class_info.get('ten_lop'),
                class_info.get('so_tin_chi'),
                20252,  # Học kỳ hiện tại
                ma_giang_vien
            ))
            
            # Lấy lop_hoc_id
            cursor.execute("SELECT id FROM lop_hoc WHERE id_to_hoc = ?", (id_to_hoc,))
            lop_hoc_id = cursor.fetchone()[0]
            
            # Lưu sinh viên (ds_sinh_vien đã được lấy ở trên)
            for sv in ds_sinh_vien:
                id_sinh_vien = sv.get('id_sinh_vien')
                ma_sinh_vien = sv.get('ma_sinh_vien')
                ho_lot = sv.get('ho_lot', '')
                ten = sv.get('ten', '')
                ho_ten = f"{ho_lot} {ten}".strip()
                
                # Insert hoặc update sinh viên
                cursor.execute("""
                    INSERT OR REPLACE INTO sinh_vien 
                    (id_sinh_vien, ma_sinh_vien, ho_lot, ten, ho_ten, ngay_sinh, ma_lop, ten_lop, dien_thoai, email, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
                """, (
                    id_sinh_vien,
                    ma_sinh_vien,
                    ho_lot,
                    ten,
                    ho_ten,
                    sv.get('ngay_sinh'),
                    sv.get('ma_lop'),
                    sv.get('ten_lop'),
                    sv.get('dien_thoai'),
                    sv.get('e_mail')
                ))
                
                # Lấy sinh_vien_id
                cursor.execute("SELECT id FROM sinh_vien WHERE ma_sinh_vien = ?", (ma_sinh_vien,))
                sinh_vien_id = cursor.fetchone()[0]
                
                # Liên kết lớp-sinh viên
                cursor.execute("""
                    INSERT OR IGNORE INTO lop_sinh_vien (lop_hoc_id, sinh_vien_id)
                    VALUES (?, ?)
                """, (lop_hoc_id, sinh_vien_id))
            
            conn.commit()
            
            return True, f"Đã đồng bộ {len(ds_sinh_vien)} sinh viên", lop_hoc_id
            
        except Exception as e:
            conn.rollback()
            return False, f"Lỗi: {str(e)}", None
        finally:
            conn.close()
    
    def create_buoi_hoc(self, lop_hoc_id: int, class_info: Dict) -> Optional[int]:
        """
        Tạo buổi học mới
        
        Returns:
            buoi_hoc_id hoặc None
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        try:
            ngay_hoc = class_info.get('ngay_hoc')
            
            # Kiểm tra buổi học đã tồn tại chưa
            cursor.execute("""
                SELECT id FROM buoi_hoc 
                WHERE lop_hoc_id = ? AND ngay_hoc = ?
            """, (lop_hoc_id, ngay_hoc))
            
            existing = cursor.fetchone()
            if existing:
                return existing[0]
            
            # Tạo buổi học mới
            cursor.execute("""
                INSERT INTO buoi_hoc 
                (lop_hoc_id, ngay_hoc, thu_kieu_so, tiet_bat_dau, so_tiet, ma_phong)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                lop_hoc_id,
                ngay_hoc,
                class_info.get('thu_so'),
                class_info.get('tiet_bat_dau'),
                class_info.get('so_tiet'),
                class_info.get('ma_phong')
            ))
            
            buoi_hoc_id = cursor.lastrowid
            conn.commit()
            
            return buoi_hoc_id
            
        except Exception as e:
            conn.rollback()
            print(f"Lỗi tạo buổi học: {e}")
            return None
        finally:
            conn.close()
    
    def get_students_by_class(self, lop_hoc_id: int) -> List[Dict]:
        """Lấy danh sách sinh viên của lớp"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT sv.* FROM sinh_vien sv
            JOIN lop_sinh_vien lsv ON sv.id = lsv.sinh_vien_id
            WHERE lsv.lop_hoc_id = ?
            ORDER BY sv.ho_ten
        """, (lop_hoc_id,))
        
        columns = [desc[0] for desc in cursor.description]
        students = []
        
        for row in cursor.fetchall():
            students.append(dict(zip(columns, row)))
        
        conn.close()
        return students
    
    def mark_attendance(self, buoi_hoc_id: int, sinh_vien_id: int, 
                       trang_thai: str = 'co_mat', phuong_thuc: str = 'face_recognition',
                       do_tin_cay: float = 0.0, anh_diem_danh: str = None) -> bool:
        """
        Điểm danh sinh viên
        
        Args:
            buoi_hoc_id: ID buổi học
            sinh_vien_id: ID sinh viên
            trang_thai: 'co_mat', 'vang', 'co_phep'
            phuong_thuc: 'face_recognition', 'manual'
            do_tin_cay: Độ tin cậy nhận diện (0-1)
            anh_diem_danh: Đường dẫn ảnh điểm danh
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        try:
            cursor.execute("""
                INSERT OR REPLACE INTO diem_danh 
                (buoi_hoc_id, sinh_vien_id, trang_thai, thoi_gian_diem_danh, 
                 phuong_thuc, do_tin_cay, anh_diem_danh)
                VALUES (?, ?, ?, CURRENT_TIMESTAMP, ?, ?, ?)
            """, (buoi_hoc_id, sinh_vien_id, trang_thai, phuong_thuc, do_tin_cay, anh_diem_danh))
            
            conn.commit()
            return True
            
        except Exception as e:
            conn.rollback()
            print(f"Lỗi điểm danh: {e}")
            return False
        finally:
            conn.close()
    
    def get_attendance_stats(self, buoi_hoc_id: int) -> Dict:
        """Lấy thống kê điểm danh của buổi học"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Tổng số sinh viên
        cursor.execute("""
            SELECT COUNT(*) FROM lop_sinh_vien lsv
            JOIN buoi_hoc bh ON lsv.lop_hoc_id = bh.lop_hoc_id
            WHERE bh.id = ?
        """, (buoi_hoc_id,))
        total = cursor.fetchone()[0]
        
        # Số sinh viên có mặt
        cursor.execute("""
            SELECT COUNT(*) FROM diem_danh
            WHERE buoi_hoc_id = ? AND trang_thai = 'co_mat'
        """, (buoi_hoc_id,))
        present = cursor.fetchone()[0]
        
        # Số sinh viên vắng
        cursor.execute("""
            SELECT COUNT(*) FROM diem_danh
            WHERE buoi_hoc_id = ? AND trang_thai = 'vang'
        """, (buoi_hoc_id,))
        absent = cursor.fetchone()[0]
        
        # Chưa điểm danh
        not_marked = total - present - absent
        
        conn.close()
        
        return {
            'total': total,
            'present': present,
            'absent': absent,
            'not_marked': not_marked,
            'attendance_rate': (present / total * 100) if total > 0 else 0
        }
