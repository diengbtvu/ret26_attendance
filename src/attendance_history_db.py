#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Quản lý lịch sử điểm danh theo file SQLite riêng biệt
Mỗi ngày/môn/nhóm sẽ có một file SQLite riêng
"""

import sqlite3
import os
import threading
from datetime import datetime
from typing import Dict, List, Optional, Tuple


class AttendanceHistoryDB:
    """
    Quản lý lịch sử điểm danh theo file SQLite riêng biệt
    Tên file: attendance_{session_key}_{ma_lop}_{ma_nhom}_{ngay}.db
    """
    
    HISTORY_DIR = "attendance_history"
    
    def __init__(self):
        # Tạo thư mục lưu trữ nếu chưa có
        os.makedirs(self.HISTORY_DIR, exist_ok=True)
        
        # Cache các connection đang mở
        self._current_db_path = None
        self._current_conn = None

        # Đồng bộ truy cập DB giữa UI thread và recognition thread
        self._lock = threading.RLock()
        
        # Lưu thông tin session hiện tại
        self._current_ma_mon = None
        self._current_ma_lop = None
        self._current_ma_nhom = None
        self._current_ngay = None
    
    def _get_db_filename(self, session_key: str, ma_lop: str, ma_nhom: str, ngay: str) -> str:
        """
        Tạo tên file database
        
        Args:
            session_key: Khóa phiên (ưu tiên id_to_hoc)
            ma_lop: Mã lớp (VD: DA23TMDT)
            ma_nhom: Mã nhóm (VD: 01, 02)
            ngay: Ngày học (format: YYYY-MM-DD hoặc YYYYMMDD)
        
        Returns:
            Tên file: attendance_220094_01_20251225.db
        """
        # Chuẩn hóa ngày
        if '-' in ngay:
            ngay = ngay.replace('-', '')
        
        # Chuẩn hóa mã môn và nhóm (loại bỏ ký tự đặc biệt)
        ma_mon_clean = str(session_key).replace('/', '_').replace('\\', '_').replace(' ', '_')
        ma_lop_clean = str(ma_lop or '').replace('/', '_').replace('\\', '_').replace(' ', '_')
        ma_nhom_clean = str(ma_nhom).replace('/', '_').replace('\\', '_').replace(' ', '_')
        
        filename = f"attendance_{ma_mon_clean}_{ma_lop_clean}_{ma_nhom_clean}_{ngay}.db"
        return os.path.join(self.HISTORY_DIR, filename)

    def _get_db_filename_legacy(self, session_key: str, ma_nhom: str, ngay: str) -> str:
        """Tên file cũ (không có ma_lop) để tương thích ngược."""
        if '-' in ngay:
            ngay = ngay.replace('-', '')
        ma_mon_clean = str(session_key).replace('/', '_').replace('\\', '_').replace(' ', '_')
        ma_nhom_clean = str(ma_nhom).replace('/', '_').replace('\\', '_').replace(' ', '_')
        filename = f"attendance_{ma_mon_clean}_{ma_nhom_clean}_{ngay}.db"
        return os.path.join(self.HISTORY_DIR, filename)
    
    def _get_or_create_db(self, session_key: str, ma_lop: str, ma_nhom: str, ngay: str) -> sqlite3.Connection:
        """
        Lấy hoặc tạo database cho môn/nhóm/ngày
        """
        # Prefer new filename (has ma_lop). If an old file exists, rename it so we don't split one session into 2 files
        # and so filenames consistently include ma_lop (useful for future filtering).
        new_path = self._get_db_filename(session_key, ma_lop, ma_nhom, ngay)
        old_path = self._get_db_filename_legacy(session_key, ma_nhom, ngay)
        if ma_lop and os.path.exists(old_path) and (not os.path.exists(new_path)):
            try:
                os.rename(old_path, new_path)
            except Exception:
                # If rename fails (e.g., permission), fall back to old naming
                pass

        db_path = new_path if os.path.exists(new_path) else (old_path if os.path.exists(old_path) else new_path)

        with self._lock:
            # Nếu đã có connection đến DB này, trả về
            if self._current_db_path == db_path and self._current_conn:
                return self._current_conn

            # Đóng connection cũ nếu có
            if self._current_conn:
                try:
                    self._current_conn.close()
                except Exception:
                    pass

            # Tạo connection mới
            # NOTE: Recognition chạy trong QThread -> cần cho phép dùng connection khác thread.
            conn = sqlite3.connect(db_path, check_same_thread=False)
            self._init_tables(conn, session_key, ma_nhom, ngay)

            self._current_db_path = db_path
            self._current_conn = conn

            return conn
    
    def _init_tables(self, conn: sqlite3.Connection, session_key: str, ma_nhom: str, ngay: str):
        """Khởi tạo các bảng trong database"""
        cursor = conn.cursor()
        
        # Bảng thông tin buổi học
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS session_info (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ma_mon TEXT NOT NULL,
                id_to_hoc TEXT,
                ten_mon TEXT,
                ma_nhom TEXT NOT NULL,
                ma_lop TEXT,
                ten_lop TEXT,
                ngay_hoc DATE NOT NULL,
                tiet_bat_dau INTEGER,
                tiet_ket_thuc INTEGER,
                phong_hoc TEXT,
                giang_vien TEXT,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Backward-compatible migration for older DBs
        try:
            cursor.execute("ALTER TABLE session_info ADD COLUMN id_to_hoc TEXT")
        except Exception:
            pass

        try:
            cursor.execute("ALTER TABLE session_info ADD COLUMN ma_lop TEXT")
        except Exception:
            pass
        
        # Bảng danh sách sinh viên của lớp
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS students (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                id_sinh_vien TEXT,
                ma_sinh_vien TEXT NOT NULL,
                ho_ten TEXT NOT NULL,
                ngay_sinh TEXT,
                ma_lop TEXT,
                ten_lop TEXT,
                dien_thoai TEXT,
                email TEXT,
                UNIQUE(ma_sinh_vien)
            )
        """)
        
        # Bảng điểm danh
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS attendance (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ma_sinh_vien TEXT NOT NULL,
                ho_ten TEXT NOT NULL,
                thoi_gian_diem_danh DATETIME NOT NULL,
                do_chinh_xac REAL,
                hinh_anh TEXT,
                trang_thai TEXT DEFAULT 'Đã điểm danh',
                ghi_chu TEXT,
                UNIQUE(ma_sinh_vien)
            )
        """)
        
        conn.commit()
    
    def init_session(self, class_info: Dict, students_list: List[Dict], giang_vien: str = None) -> str:
        """
        Khởi tạo session điểm danh cho một buổi học
        
        Args:
            class_info: Thông tin lớp học từ API
            students_list: Danh sách sinh viên từ API
            giang_vien: Tên giảng viên
        
        Returns:
            Đường dẫn file database
        """
        with self._lock:
            ma_mon_code = class_info.get('ma_mon') or class_info.get('ma_mon_hoc') or 'unknown'
            id_to_hoc = class_info.get('id_to_hoc') or class_info.get('idToHoc') or ''
            session_key = id_to_hoc or ma_mon_code

            ma_nhom = class_info.get('ma_nhom') or class_info.get('nhom') or '00'
            ma_lop = class_info.get('ma_lop') or ''
            ngay = class_info.get('ngay_hoc') or class_info.get('ngay') or datetime.now().strftime('%Y-%m-%d')

            self._current_ma_mon = session_key
            self._current_ma_lop = ma_lop
            self._current_ma_nhom = ma_nhom
            self._current_ngay = ngay

            conn = self._get_or_create_db(session_key, ma_lop, ma_nhom, ngay)
            cursor = conn.cursor()

            # Lưu thông tin buổi học (1 lần)
            cursor.execute(
                "SELECT id FROM session_info WHERE id_to_hoc=? AND ma_nhom=? AND ngay_hoc=?",
                (id_to_hoc, ma_nhom, ngay),
            )
            if not cursor.fetchone():
                cursor.execute(
                    """
                    INSERT INTO session_info
                        (ma_mon, id_to_hoc, ten_mon, ma_nhom, ma_lop, ten_lop, ngay_hoc, tiet_bat_dau, tiet_ket_thuc, phong_hoc, giang_vien)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        ma_mon_code,
                        id_to_hoc,
                        class_info.get('ten_mon', class_info.get('ten_mon_hoc', '')),
                        ma_nhom,
                        ma_lop,
                        class_info.get('ten_lop', ''),
                        ngay,
                        class_info.get('tiet_bat_dau'),
                        class_info.get('tiet_ket_thuc'),
                        class_info.get('phong_hoc', class_info.get('ma_phong', '')),
                        giang_vien,
                    ),
                )

            # Lưu danh sách sinh viên
            for sv in students_list:
                ma_sv = sv.get('ma_sinh_vien', '')
                ho_ten = f"{sv.get('ho_lot', '')} {sv.get('ten', '')}".strip()
                cursor.execute(
                    """
                    INSERT OR REPLACE INTO students
                    (id_sinh_vien, ma_sinh_vien, ho_ten, ngay_sinh, ma_lop, ten_lop, dien_thoai, email)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        sv.get('id_sinh_vien'),
                        ma_sv,
                        ho_ten,
                        sv.get('ngay_sinh'),
                        sv.get('ma_lop'),
                        sv.get('ten_lop'),
                        sv.get('dien_thoai'),
                        sv.get('e_mail'),
                    ),
                )

            conn.commit()

            db_path = self._current_db_path or self._get_db_filename(session_key, ma_lop, ma_nhom, ngay)
            print(f"OK: Da khoi tao file diem danh: {db_path}")
            print(f"   Môn: {class_info.get('ten_mon', '')} - Nhóm: {ma_nhom} - id_to_hoc: {id_to_hoc} - ma_lop: {ma_lop}")
            print(f"   Ngày: {ngay} - Số SV: {len(students_list)}")

            return db_path
    
    def _get_current_session_params(self):
        """Lấy thông tin session hiện tại"""
        if not self._current_ma_mon:
            raise ValueError("Chưa khởi tạo session. Gọi init_session() trước.")
        return self._current_ma_mon, self._current_ma_lop or '', self._current_ma_nhom, self._current_ngay
    
    def mark_attendance(self, mssv: str, ho_ten: str,
                       confidence: float = None, image_path: str = None,
                       ghi_chu: str = None) -> Tuple[bool, str]:
        """
        Đánh dấu điểm danh cho sinh viên (sử dụng session hiện tại)
        
        Args:
            mssv: Mã số sinh viên
            ho_ten: Họ tên sinh viên
            confidence: Độ chính xác nhận diện
            image_path: Đường dẫn ảnh
            ghi_chu: Ghi chú
        
        Returns:
            Tuple[bool, str]: (Thành công?, Thông báo)
        """
        with self._lock:
            session_key, ma_lop, ma_nhom, ngay = self._get_current_session_params()

            conn = self._get_or_create_db(session_key, ma_lop, ma_nhom, ngay)
            cursor = conn.cursor()

            # Kiểm tra đã điểm danh chưa
            cursor.execute("SELECT id FROM attendance WHERE ma_sinh_vien=?", (mssv,))
            if cursor.fetchone():
                return False, f"Sinh viên {mssv} đã điểm danh rồi"

            thoi_gian = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

            cursor.execute("""
                INSERT INTO attendance 
                (ma_sinh_vien, ho_ten, thoi_gian_diem_danh, do_chinh_xac, hinh_anh, ghi_chu)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (mssv, ho_ten, thoi_gian, confidence, image_path, ghi_chu))

            conn.commit()

            return True, f"Đã điểm danh {ho_ten} ({mssv}) lúc {thoi_gian}"
    
    def get_attendance_status(self) -> List[Dict]:
        """
        Lấy trạng thái điểm danh của tất cả sinh viên (sử dụng session hiện tại)
        
        Returns:
            List[Dict]: Danh sách sinh viên với trạng thái điểm danh
        """
        with self._lock:
            session_key, ma_lop, ma_nhom, ngay = self._get_current_session_params()

            db_path = self._get_db_filename(session_key, ma_lop, ma_nhom, ngay)
            if not os.path.exists(db_path):
                # fallback legacy
                db_path = self._get_db_filename_legacy(session_key, ma_nhom, ngay)

            if not os.path.exists(db_path):
                return []

            conn = self._get_or_create_db(session_key, ma_lop, ma_nhom, ngay)
            cursor = conn.cursor()

            cursor.execute("""
                SELECT 
                    s.ma_sinh_vien,
                    s.ho_ten,
                    s.ma_lop,
                    a.thoi_gian_diem_danh,
                    a.do_chinh_xac,
                    CASE WHEN a.id IS NOT NULL THEN 'Đã điểm danh' ELSE 'Chưa điểm danh' END as trang_thai
                FROM students s
                LEFT JOIN attendance a ON s.ma_sinh_vien = a.ma_sinh_vien
                ORDER BY s.ma_sinh_vien
            """)

            results = []
            for row in cursor.fetchall():
                results.append({
                    'ma_sinh_vien': row[0],
                    'ho_ten': row[1],
                    'ma_lop': row[2],
                    'thoi_gian': row[3],
                    'do_chinh_xac': row[4],
                    'trang_thai': row[5]
                })

            return results
    
    def get_attended_set(self) -> set:
        """
        Lấy set MSSV đã điểm danh (sử dụng session hiện tại)
        """
        with self._lock:
            session_key, ma_lop, ma_nhom, ngay = self._get_current_session_params()

            db_path = self._get_db_filename(session_key, ma_lop, ma_nhom, ngay)
            if not os.path.exists(db_path):
                db_path = self._get_db_filename_legacy(session_key, ma_nhom, ngay)

            if not os.path.exists(db_path):
                return set()

            conn = self._get_or_create_db(session_key, ma_lop, ma_nhom, ngay)
            cursor = conn.cursor()

            cursor.execute("SELECT ma_sinh_vien FROM attendance")

            return {row[0] for row in cursor.fetchall()}
    
    def get_summary(self) -> Dict:
        """
        Lấy tóm tắt điểm danh (sử dụng session hiện tại)
        """
        with self._lock:
            session_key, ma_lop, ma_nhom, ngay = self._get_current_session_params()

            db_path = self._get_db_filename(session_key, ma_lop, ma_nhom, ngay)
            if not os.path.exists(db_path):
                db_path = self._get_db_filename_legacy(session_key, ma_nhom, ngay)

            if not os.path.exists(db_path):
                return {'total': 0, 'attended': 0, 'not_attended': 0, 'percentage': 0}

            conn = self._get_or_create_db(session_key, ma_lop, ma_nhom, ngay)
            cursor = conn.cursor()

            cursor.execute("SELECT COUNT(*) FROM students")
            total = cursor.fetchone()[0]

            cursor.execute("SELECT COUNT(*) FROM attendance")
            attended = cursor.fetchone()[0]

            percentage = round(attended / total * 100, 1) if total > 0 else 0

            return {
                'total': total,
                'attended': attended,
                'not_attended': total - attended,
                'percentage': percentage,
                'db_path': db_path
            }
    
    def export_to_csv(self, output_path: str = None) -> str:
        """
        Xuất lịch sử điểm danh ra file CSV (sử dụng session hiện tại)
        """
        import csv
        
        with self._lock:
            session_key, ma_lop, ma_nhom, ngay = self._get_current_session_params()

            if not output_path:
                output_path = f"export_attendance_{session_key}_{ma_lop}_{ma_nhom}_{ngay.replace('-', '')}.csv"

            status_list = self.get_attendance_status()

            with open(output_path, 'w', newline='', encoding='utf-8-sig') as f:
                writer = csv.writer(f)
                writer.writerow(['STT', 'MSSV', 'Họ tên', 'Lớp', 'Thời gian', 'Độ chính xác', 'Trạng thái'])

                for i, sv in enumerate(status_list, 1):
                    writer.writerow([
                        i,
                        sv['ma_sinh_vien'],
                        sv['ho_ten'],
                        sv['ma_lop'],
                        sv['thoi_gian'] or '',
                        f"{sv['do_chinh_xac']*100:.1f}%" if sv['do_chinh_xac'] else '',
                        sv['trang_thai']
                    ])

            print(f"OK: Da xuat file: {output_path}")
            return output_path

    def list_saved_sessions(self) -> List[Dict]:
        """Liệt kê toàn bộ phiên điểm danh đã lưu trong thư mục HISTORY_DIR.

        Returns:
            List[Dict]: mỗi item gồm {db_path, ma_mon, ma_nhom, ngay_hoc, ten_mon, created_at}
        """
        sessions: List[Dict] = []
        if not os.path.exists(self.HISTORY_DIR):
            return sessions

        for filename in os.listdir(self.HISTORY_DIR):
            if not filename.endswith('.db'):
                continue

            db_path = os.path.join(self.HISTORY_DIR, filename)
            if not os.path.isfile(db_path):
                continue

            try:
                conn = sqlite3.connect(db_path, check_same_thread=False)
                cursor = conn.cursor()
                try:
                    cursor.execute(
                        "SELECT ma_mon, id_to_hoc, ma_nhom, ma_lop, ngay_hoc, ten_mon, created_at FROM session_info ORDER BY created_at DESC LIMIT 1"
                    )
                    row = cursor.fetchone()
                    schema = "v3"
                except Exception:
                    try:
                        cursor.execute(
                            "SELECT ma_mon, id_to_hoc, ma_nhom, ngay_hoc, ten_mon, created_at FROM session_info ORDER BY created_at DESC LIMIT 1"
                        )
                        row = cursor.fetchone()
                        schema = "v2"
                    except Exception:
                        cursor.execute(
                            "SELECT ma_mon, ma_nhom, ngay_hoc, ten_mon, created_at FROM session_info ORDER BY created_at DESC LIMIT 1"
                        )
                        row = cursor.fetchone()
                        schema = "v1"
                conn.close()

                if row:
                    if schema == "v3":
                        sessions.append({
                            'db_path': db_path,
                            'ma_mon': row[0] or '',
                            'id_to_hoc': row[1] or '',
                            'ma_nhom': row[2] or '',
                            'ma_lop': row[3] or '',
                            'ngay_hoc': row[4] or '',
                            'ten_mon': row[5] or '',
                            'created_at': row[6] or ''
                        })
                    elif schema == "v2":
                        sessions.append({
                            'db_path': db_path,
                            'ma_mon': row[0] or '',
                            'id_to_hoc': row[1] or '',
                            'ma_nhom': row[2] or '',
                            'ngay_hoc': row[3] or '',
                            'ten_mon': row[4] or '',
                            'created_at': row[5] or ''
                        })
                    else:
                        sessions.append({
                            'db_path': db_path,
                            'ma_mon': row[0] or '',
                            'ma_nhom': row[1] or '',
                            'ngay_hoc': row[2] or '',
                            'ten_mon': row[3] or '',
                            'created_at': row[4] or ''
                        })
                else:
                    sessions.append({
                        'db_path': db_path,
                        'ma_mon': '',
                        'ma_nhom': '',
                        'ngay_hoc': '',
                        'ten_mon': '',
                        'created_at': ''
                    })
            except Exception:
                # Nếu file db hỏng hoặc thiếu bảng, vẫn liệt kê để user biết
                sessions.append({
                    'db_path': db_path,
                    'ma_mon': '',
                    'ma_nhom': '',
                    'ngay_hoc': '',
                    'ten_mon': '',
                    'created_at': ''
                })

        # Sort mới nhất lên trước (theo mtime)
        sessions.sort(key=lambda s: os.path.getmtime(s['db_path']), reverse=True)
        return sessions

    def get_attended_records_from_db(self, db_path: str) -> List[Tuple]:
        """Lấy danh sách SV đã điểm danh của 1 phiên (theo file db_path).

        Returns:
            List[Tuple]: record format phù hợp HistoryTableWidget:
            (id, mssv, name, class, email, subject, time, confidence_percent, image_path)
        """
        if not db_path or not os.path.exists(db_path):
            return []

        try:
            conn = sqlite3.connect(db_path, check_same_thread=False)
            cursor = conn.cursor()

            cursor.execute("SELECT ten_mon FROM session_info ORDER BY created_at DESC LIMIT 1")
            subject_row = cursor.fetchone()
            subject_name = subject_row[0] if subject_row and subject_row[0] else ''

            cursor.execute(
                """
                SELECT
                    a.ma_sinh_vien,
                    a.ho_ten,
                    s.ma_lop,
                    s.email,
                    a.thoi_gian_diem_danh,
                    a.do_chinh_xac,
                    a.hinh_anh
                FROM attendance a
                LEFT JOIN students s ON s.ma_sinh_vien = a.ma_sinh_vien
                ORDER BY a.thoi_gian_diem_danh ASC
                """
            )

            rows = cursor.fetchall()
            conn.close()

            records: List[Tuple] = []
            for idx, row in enumerate(rows, 1):
                mssv = row[0]
                ho_ten = row[1]
                ma_lop = row[2] or ''
                email = row[3] or ''
                thoi_gian = row[4] or ''
                do_chinh_xac = row[5]
                image_path = row[6] or ''

                confidence_percent = ''
                if do_chinh_xac is not None:
                    try:
                        val = float(do_chinh_xac)
                        confidence_percent = f"{val * 100:.2f}" if val <= 1.0 else f"{val:.2f}"
                    except Exception:
                        confidence_percent = str(do_chinh_xac)

                # HistoryTableWidget expects: (id, mssv, name, class, email, subject, time, confidence(%), image_path)
                records.append((idx, mssv, ho_ten, ma_lop, email, subject_name, thoi_gian, confidence_percent, image_path))

            return records
        except Exception:
            return []

    def get_all_students_status_from_db(self, db_path: str) -> List[Tuple]:
        """Lấy danh sách TOÀN BỘ sinh viên của 1 phiên với trạng thái điểm danh.

        Returns:
            List[Tuple]: record format:
            (stt, mssv, name, class, email, subject, time, confidence_percent, status, image_path)
        """
        if not db_path or not os.path.exists(db_path):
            return []

        try:
            conn = sqlite3.connect(db_path, check_same_thread=False)
            cursor = conn.cursor()

            cursor.execute("SELECT ten_mon FROM session_info ORDER BY created_at DESC LIMIT 1")
            subject_row = cursor.fetchone()
            subject_name = subject_row[0] if subject_row and subject_row[0] else ''

            # LEFT JOIN để lấy tất cả sinh viên, kể cả chưa điểm danh
            cursor.execute(
                """
                SELECT
                    s.ma_sinh_vien,
                    s.ho_ten,
                    s.ma_lop,
                    s.email,
                    a.thoi_gian_diem_danh,
                    a.do_chinh_xac,
                    a.hinh_anh,
                    CASE WHEN a.id IS NOT NULL THEN 'Đã điểm danh' ELSE 'Chưa điểm danh' END as trang_thai
                FROM students s
                LEFT JOIN attendance a ON s.ma_sinh_vien = a.ma_sinh_vien
                ORDER BY trang_thai DESC, s.ma_sinh_vien ASC
                """
            )

            rows = cursor.fetchall()
            conn.close()

            records: List[Tuple] = []
            for idx, row in enumerate(rows, 1):
                mssv = row[0]
                ho_ten = row[1]
                ma_lop = row[2] or ''
                email = row[3] or ''
                thoi_gian = row[4] or ''
                do_chinh_xac = row[5]
                image_path = row[6] or ''
                trang_thai = row[7]

                confidence_percent = ''
                if do_chinh_xac is not None:
                    try:
                        val = float(do_chinh_xac)
                        confidence_percent = f"{val * 100:.2f}" if val <= 1.0 else f"{val:.2f}"
                    except Exception:
                        confidence_percent = str(do_chinh_xac)

                # Format: (stt, mssv, name, class, email, subject, time, confidence, status, image_path)
                records.append((idx, mssv, ho_ten, ma_lop, email, subject_name, thoi_gian, confidence_percent, trang_thai, image_path))

            return records
        except Exception:
            return []
    
    def close(self):
        """Đóng connection"""
        with self._lock:
            if self._current_conn:
                try:
                    self._current_conn.close()
                except Exception:
                    pass
                self._current_conn = None
                self._current_db_path = None


# Singleton instance
_history_db_instance = None

def get_attendance_history_db() -> AttendanceHistoryDB:
    """Lấy singleton instance của AttendanceHistoryDB"""
    global _history_db_instance
    if _history_db_instance is None:
        _history_db_instance = AttendanceHistoryDB()
    return _history_db_instance

# Alias for shorter name
get_history_db = get_attendance_history_db
