#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TVU Schedule API Client
Tự động đăng nhập và lấy thời khóa biểu từ hệ thống ttsv.tvu.edu.vn
"""

import requests
import json
import base64
from datetime import datetime
from typing import Dict, List, Optional, Tuple


class TVUScheduleAPI:
    """Client để tương tác với API thời khóa biểu TVU"""
    
    BASE_URL = "https://ttsv.tvu.edu.vn"
    
    def __init__(self, timeout=60):
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36',
            'Accept': 'application/json, text/plain, */*',
            'Accept-Language': 'en-US,en;q=0.9',
            'Accept-Encoding': 'gzip, deflate, br',
            'Sec-Ch-Ua': '"Chromium";v="143", "Not A(Brand";v="24"',
            'Sec-Ch-Ua-Mobile': '?0',
            'Sec-Ch-Ua-Platform': '"Windows"',
            'Sec-Fetch-Site': 'same-origin',
            'Sec-Fetch-Mode': 'cors',
            'Sec-Fetch-Dest': 'empty',
        })
        self.timeout = timeout  # Default 60 seconds timeout
        self.bearer_token = None
        self.user_info = None
    
    def check_auth_config(self) -> Dict:
        """Kiểm tra cấu hình xác thực"""
        url = f"{self.BASE_URL}/api/auth/authconfig"
        try:
            response = self.session.get(url, timeout=self.timeout)
            response.raise_for_status()
            return response.json()
        except Exception as e:
            print(f"ERROR: Loi khi kiem tra auth config: {e}")
            return {}
    
    def login(self, username: str, password: str) -> Tuple[bool, str]:
        """
        Đăng nhập vào hệ thống
        
        Args:
            username: Mã sinh viên
            password: Mật khẩu
            
        Returns:
            Tuple[bool, str]: (Thành công?, Thông báo)
        """
        # Tạo credentials JSON
        credentials = {
            "username": username,
            "password": password,
            "uri": f"{self.BASE_URL}/#/"
        }
        
        # Encode base64
        credentials_json = json.dumps(credentials, ensure_ascii=False, separators=(',', ':'))
        encoded_credentials = base64.b64encode(credentials_json.encode('utf-8')).decode('utf-8')
        
        # Gọi API đăng nhập
        url = f"{self.BASE_URL}/api/pn-signin"
        params = {
            'code': encoded_credentials,
            'gopage': '',
            'mgr': '0'
        }
        
        try:
            response = self.session.get(url, params=params, allow_redirects=False, timeout=self.timeout)
            
            # Kiểm tra redirect (302)
            if response.status_code == 302:
                location = response.headers.get('Location', '')
                
                # Check for error in redirect URL
                if 'error=' in location.lower() or 'login' in location.lower():
                    return False, "Sai tên đăng nhập hoặc mật khẩu"
                
                # Parse CurrUser từ URL redirect
                if 'CurrUser=' in location:
                    try:
                        curr_user_encoded = location.split('CurrUser=')[1].split('&')[0]
                        
                        # Check if CurrUser is empty
                        if not curr_user_encoded or curr_user_encoded.strip() == '':
                            return False, "Sai tên đăng nhập hoặc mật khẩu"
                        
                        # URL decode trước (may need multiple passes)
                        from urllib.parse import unquote, unquote_plus
                        
                        # Try different URL decoding methods
                        curr_user_decoded = unquote(curr_user_encoded)
                        # Sometimes + is used for spaces
                        if '+' in curr_user_decoded:
                            curr_user_decoded = unquote_plus(curr_user_encoded)
                        
                        # Replace URL-safe base64 characters
                        curr_user_decoded = curr_user_decoded.replace('-', '+').replace('_', '/')
                        
                        # Thêm padding nếu cần
                        missing_padding = len(curr_user_decoded) % 4
                        if missing_padding:
                            curr_user_decoded += '=' * (4 - missing_padding)
                        
                        # Decode base64 (try both standard and URL-safe variants)
                        decoded_bytes = None
                        try:
                            decoded_bytes = base64.b64decode(curr_user_decoded)
                        except Exception:
                            # Try URL-safe base64 with original encoded value
                            try:
                                # Re-add padding to original
                                orig_padded = curr_user_encoded
                                missing = len(orig_padded) % 4
                                if missing:
                                    orig_padded += '=' * (4 - missing)
                                decoded_bytes = base64.urlsafe_b64decode(orig_padded)
                            except Exception as b64_error:
                                return False, "Sai tên đăng nhập hoặc mật khẩu"
                        
                        if decoded_bytes is None or len(decoded_bytes) == 0:
                            return False, "Sai tên đăng nhập hoặc mật khẩu"
                        
                        # Try to decode as UTF-8, handle potential encoding issues
                        try:
                            curr_user_json = decoded_bytes.decode('utf-8')
                        except UnicodeDecodeError:
                            # Try latin-1 as fallback (handles all byte values)
                            try:
                                curr_user_json = decoded_bytes.decode('latin-1')
                            except UnicodeDecodeError:
                                # Try to decompress if it's gzip compressed
                                import gzip
                                import io
                                try:
                                    with gzip.GzipFile(fileobj=io.BytesIO(decoded_bytes)) as f:
                                        curr_user_json = f.read().decode('utf-8')
                                except Exception:
                                    # Last resort: decode with errors='replace'
                                    curr_user_json = decoded_bytes.decode('utf-8', errors='replace')
                        
                        # Check if decoded string is empty or not valid JSON
                        if not curr_user_json or curr_user_json.strip() == '':
                            return False, "Sai tên đăng nhập hoặc mật khẩu"
                        
                        # Check if it looks like JSON (starts with { or [)
                        stripped = curr_user_json.strip()
                        if not (stripped.startswith('{') or stripped.startswith('[')):
                            return False, "Sai tên đăng nhập hoặc mật khẩu"
                        
                        # Try to parse JSON
                        try:
                            self.user_info = json.loads(curr_user_json)
                        except json.JSONDecodeError:
                            return False, "Sai tên đăng nhập hoặc mật khẩu"
                        
                        # Lấy bearer token
                        self.bearer_token = self.user_info.get('access_token')
                        
                        if self.bearer_token:
                            print("OK: Dang nhap thanh cong!")
                            print(f"   Tên: {self.user_info.get('name', 'N/A')}")
                            print(f"   Username: {self.user_info.get('userName', 'N/A')}")
                            print(f"   Vai trò: {self.user_info.get('roles', 'N/A')}")
                            return True, "Đăng nhập thành công"
                        else:
                            return False, "Sai tên đăng nhập hoặc mật khẩu"
                    except json.JSONDecodeError:
                        return False, "Sai tên đăng nhập hoặc mật khẩu"
                    except Exception as parse_error:
                        return False, "Sai tên đăng nhập hoặc mật khẩu"
                else:
                    return False, "Sai tên đăng nhập hoặc mật khẩu"
            elif response.status_code == 200:
                # Sometimes server returns 200 with error message
                try:
                    data = response.json()
                    if data.get('error') or not data.get('success', True):
                        return False, "Sai tên đăng nhập hoặc mật khẩu"
                except:
                    pass
                return False, "Sai tên đăng nhập hoặc mật khẩu"
            else:
                return False, "Sai tên đăng nhập hoặc mật khẩu"
                
        except Exception as e:
            return False, f"Lỗi kết nối: {str(e)}"
    
    def get_schedule(self, hoc_ky: int = 20252, limit: int = 100) -> Optional[Dict]:
        """
        Lấy thời khóa biểu
        
        Args:
            hoc_ky: Mã học kỳ (VD: 20252 = HK2 năm 2025)
            limit: Số lượng bản ghi tối đa
            
        Returns:
            Dict chứa thông tin thời khóa biểu hoặc None nếu lỗi
        """
        if not self.bearer_token:
            print("ERROR: Chua dang nhap! Vui long goi login() truoc.")
            return None
        
        url = f"{self.BASE_URL}/public/api/sch/w-locdstkbtuanusertheohocky"
        
        headers = {
            'Authorization': f'Bearer {self.bearer_token}',
            'Content-Type': 'application/json',
            'Idpc': '0',
            'Ua': 'KDY8w7d9w5rDnMKKw75nTjAxw7V4w5rDmMKJwpQdPixTw6sGwqPCqcO7wpQKPUFQwpMLwqLCv8OswoIM',
        }
        
        payload = {
            "filter": {
                "hoc_ky": hoc_ky,
                "ten_hoc_ky": ""
            },
            "additional": {
                "paging": {
                    "limit": limit,
                    "page": 1
                },
                "ordering": [
                    {
                        "name": None,
                        "order_type": None
                    }
                ]
            }
        }
        
        try:
            response = self.session.post(url, headers=headers, json=payload, timeout=self.timeout)
            response.raise_for_status()
            data = response.json()
            
            if data.get('result') and data.get('code') == 200:
                print("OK: Lay thoi khoa bieu thanh cong!")
                return data.get('data')
            else:
                print(f"ERROR: Loi: {data.get('code')} - {data.get('result')}")
                return None
                
        except Exception as e:
            print(f"ERROR: Loi khi lay thoi khoa bieu: {e}")
            return None
    
    def parse_schedule(self, schedule_data: Dict) -> List[Dict]:
        """
        Parse và format thời khóa biểu thành danh sách các lớp học
        
        Args:
            schedule_data: Dữ liệu thời khóa biểu từ API
            
        Returns:
            List các lớp học đã được format
        """
        if not schedule_data:
            return []
        
        classes = []
        ds_tuan_tkb = schedule_data.get('ds_tuan_tkb', [])
        
        for tuan in ds_tuan_tkb:
            tuan_hoc_ky = tuan.get('tuan_hoc_ky')
            thong_tin_tuan = tuan.get('thong_tin_tuan')
            ds_thoi_khoa_bieu = tuan.get('ds_thoi_khoa_bieu', [])
            
            for tkb in ds_thoi_khoa_bieu:
                tiet_ket_thuc = tkb.get('tiet_bat_dau', 0) + tkb.get('so_tiet', 0) - 1
                
                class_info = {
                    'tuan': tuan_hoc_ky,
                    'thong_tin_tuan': thong_tin_tuan,
                    'thu': self._get_day_name(tkb.get('thu_kieu_so')),
                    'thu_so': tkb.get('thu_kieu_so'),
                    'ngay_hoc': tkb.get('ngay_hoc', '').split('T')[0],  # 2025-09-08
                    'tiet_bat_dau': tkb.get('tiet_bat_dau'),
                    'tiet_ket_thuc': tiet_ket_thuc,
                    'so_tiet': tkb.get('so_tiet'),
                    'ma_mon': tkb.get('ma_mon'),
                    'ten_mon': tkb.get('ten_mon'),
                    'ten_mon_eg': tkb.get('ten_mon_eg'),
                    'so_tin_chi': tkb.get('so_tin_chi'),
                    'id_to_hoc': tkb.get('id_to_hoc'),
                    'ma_nhom': tkb.get('ma_nhom'),
                    'ma_lop': tkb.get('ma_lop'),
                    'ten_lop': tkb.get('ten_lop'),
                    'ma_phong': tkb.get('ma_phong'),
                    'is_day_bu': tkb.get('is_day_bu', False),
                    # Thêm các field để tương thích với code cũ
                    'ten_mon_hoc': tkb.get('ten_mon'),
                    'nhom': tkb.get('ma_nhom'),
                    'phong_hoc': tkb.get('ma_phong'),
                }
                classes.append(class_info)
        
        return classes
    
    def get_student_list(self, id_to_hoc: str, id_sinh_hoat: str = "0") -> Optional[Dict]:
        """
        Lấy danh sách sinh viên của một buổi học
        
        Args:
            id_to_hoc: ID tổ học (lấy từ thời khóa biểu)
            id_sinh_hoat: ID sinh hoạt (mặc định "0")
            
        Returns:
            Dict chứa danh sách sinh viên hoặc None nếu lỗi
        """
        if not self.bearer_token:
            print("ERROR: Chua dang nhap! Vui long goi login() truoc.")
            return None
        
        url = f"{self.BASE_URL}/public/api/sch/w-locdssinhvientheotohoc"
        
        headers = {
            'Authorization': f'Bearer {self.bearer_token}',
            'Content-Type': 'application/json',
            'Idpc': '0',
            'Ua': 'KDQ9w7d9w5rDnMKJw7VrTzU8w7B4w5jDnMKNwpQdPixTw6sGwqPCqcO7wpQNP01MwpADwqnCpMOrwo8b',
        }
        
        payload = {
            "filter": {
                "id_to_hoc": id_to_hoc,
                "id_sinh_hoat": id_sinh_hoat
            },
            "additional": {
                "paging": {
                    "limit": 9999,
                    "page": 1
                },
                "ordering": [
                    {
                        "name": None,
                        "order_type": 0
                    }
                ]
            }
        }
        
        try:
            response = self.session.post(url, headers=headers, json=payload, timeout=self.timeout)
            response.raise_for_status()
            data = response.json()
            
            if data.get('result') and data.get('code') == 200:
                student_data = data.get('data', {})
                total = student_data.get('total_items', 0)
                print(f"OK: Lay danh sach {total} sinh vien thanh cong!")
                return student_data
            else:
                print(f"ERROR: Loi: {data.get('code')} - {data.get('result')}")
                return None
                
        except Exception as e:
            print(f"ERROR: Loi khi lay danh sach sinh vien: {e}")
            return None
    
    def print_student_list(self, student_data: Dict, class_info: Dict = None):
        """
        In danh sách sinh viên
        
        Args:
            student_data: Dữ liệu sinh viên từ API
            class_info: Thông tin lớp học (optional)
        """
        if not student_data:
            print("ERROR: Khong co du lieu sinh vien")
            return
        
        ds_sinh_vien = student_data.get('ds_sinh_vien', [])
        total = student_data.get('total_items', 0)
        
        print("\nDANH SACH SINH VIEN")
        print(f"{'='*100}")
        
        if class_info:
            print(f"Môn học: {class_info.get('ten_mon', 'N/A')}")
            print(f"Lớp: {class_info.get('ten_lop', 'N/A')}")
            print(f"Nhóm: {class_info.get('ma_nhom', 'N/A')}")
            print(f"Phòng: {class_info.get('ma_phong', 'N/A')}")
            print(f"{'-'*100}")
        
        print(f"Tổng số: {total} sinh viên\n")
        
        if not ds_sinh_vien:
            print("   Không có sinh viên nào")
            return
        
        # Header
        print(f"{'STT':<5} {'MSSV':<15} {'Họ và tên':<30} {'Ngày sinh':<15} {'Lớp':<15} {'SĐT':<15}")
        print(f"{'-'*100}")
        
        # Danh sách sinh viên
        for idx, sv in enumerate(ds_sinh_vien, 1):
            ma_sv = sv.get('ma_sinh_vien', '')
            ho_lot = sv.get('ho_lot', '')
            ten = sv.get('ten', '')
            ho_ten = f"{ho_lot} {ten}".strip()
            ngay_sinh = sv.get('ngay_sinh', '')
            ma_lop = sv.get('ma_lop', '')
            dien_thoai = sv.get('dien_thoai', '')
            
            print(f"{idx:<5} {ma_sv:<15} {ho_ten:<30} {ngay_sinh:<15} {ma_lop:<15} {dien_thoai:<15}")
    
    def export_student_list_csv(self, student_data: Dict, filename: str = None):
        """
        Xuất danh sách sinh viên ra file CSV
        
        Args:
            student_data: Dữ liệu sinh viên
            filename: Tên file (tự động tạo nếu None)
        """
        if not student_data:
            print("ERROR: Khong co du lieu sinh vien")
            return
        
        ds_sinh_vien = student_data.get('ds_sinh_vien', [])
        
        if not ds_sinh_vien:
            print("ERROR: Danh sach sinh vien rong")
            return
        
        if not filename:
            filename = f"students_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        
        try:
            import csv
            
            with open(filename, 'w', encoding='utf-8-sig', newline='') as f:
                writer = csv.writer(f)
                
                # Header
                writer.writerow(['STT', 'MSSV', 'Họ lót', 'Tên', 'Họ và tên', 'Ngày sinh', 
                               'Lớp', 'Tên lớp', 'Điện thoại', 'Email'])
                
                # Data
                for idx, sv in enumerate(ds_sinh_vien, 1):
                    ho_lot = sv.get('ho_lot', '')
                    ten = sv.get('ten', '')
                    ho_ten = f"{ho_lot} {ten}".strip()
                    
                    writer.writerow([
                        idx,
                        sv.get('ma_sinh_vien', ''),
                        ho_lot,
                        ten,
                        ho_ten,
                        sv.get('ngay_sinh', ''),
                        sv.get('ma_lop', ''),
                        sv.get('ten_lop', ''),
                        sv.get('dien_thoai', ''),
                        sv.get('e_mail', '')
                    ])
            
            print(f"OK: Da xuat danh sach ra file: {filename}")
            
        except Exception as e:
            print(f"ERROR: Loi khi xuat file CSV: {e}")
    
    def _get_day_name(self, day_num: int) -> str:
        """Chuyển số thứ sang tên thứ"""
        days = {
            2: "Thứ 2",
            3: "Thứ 3",
            4: "Thứ 4",
            5: "Thứ 5",
            6: "Thứ 6",
            7: "Thứ 7",
            8: "Chủ nhật"
        }
        return days.get(day_num, f"Thứ {day_num}")
    
    def print_schedule_summary(self, schedule_data: Dict):
        """In tóm tắt thời khóa biểu"""
        if not schedule_data:
            print("ERROR: Khong co du lieu thoi khoa bieu")
            return
        
        total_items = schedule_data.get('total_items', 0)
        print("\nTONG QUAN THOI KHOA BIEU")
        print(f"{'='*60}")
        print(f"Tổng số lớp: {total_items}")
        
        # Đếm số lớp theo tuần
        ds_tuan_tkb = schedule_data.get('ds_tuan_tkb', [])
        print("\nLICH HOC THEO TUAN:")
        print(f"{'-'*60}")
        
        for tuan in ds_tuan_tkb:
            ds_tkb = tuan.get('ds_thoi_khoa_bieu', [])
            if ds_tkb:  # Chỉ hiển thị tuần có lịch học
                print(f"\n{tuan.get('thong_tin_tuan')}")
                print(f"  - So lop: {len(ds_tkb)}")
                
                # Nhóm theo môn học
                mon_hoc = {}
                for tkb in ds_tkb:
                    ten_mon = tkb.get('ten_mon')
                    if ten_mon not in mon_hoc:
                        mon_hoc[ten_mon] = 0
                    mon_hoc[ten_mon] += 1
                
                for mon, so_buoi in mon_hoc.items():
                    print(f"     - {mon}: {so_buoi} buoi")
    
    def print_weekly_schedule(self, schedule_data: Dict, week_num: int):
        """
        In chi tiết thời khóa biểu của một tuần cụ thể
        
        Args:
            schedule_data: Dữ liệu thời khóa biểu
            week_num: Số tuần cần xem
        """
        if not schedule_data:
            print("ERROR: Khong co du lieu thoi khoa bieu")
            return
        
        ds_tuan_tkb = schedule_data.get('ds_tuan_tkb', [])
        
        # Tìm tuần cần xem
        tuan_data = None
        for tuan in ds_tuan_tkb:
            if tuan.get('tuan_hoc_ky') == week_num:
                tuan_data = tuan
                break
        
        if not tuan_data:
            print(f"ERROR: Khong tim thay du lieu cho tuan {week_num}")
            return
        
        print(f"\n{tuan_data.get('thong_tin_tuan')}")
        print(f"{'='*80}")
        
        ds_tkb = tuan_data.get('ds_thoi_khoa_bieu', [])
        
        if not ds_tkb:
            print("   Không có lịch học trong tuần này")
            return
        
        # Sắp xếp theo thứ và tiết
        ds_tkb_sorted = sorted(ds_tkb, key=lambda x: (x.get('thu_kieu_so', 0), x.get('tiet_bat_dau', 0)))
        
        current_day = None
        for tkb in ds_tkb_sorted:
            day_name = self._get_day_name(tkb.get('thu_kieu_so'))
            
            if day_name != current_day:
                current_day = day_name
                ngay_hoc = tkb.get('ngay_hoc', '').split('T')[0]
                print(f"\n{day_name} ({ngay_hoc}):")
                print(f"{'-'*80}")
            
            tiet_start = tkb.get('tiet_bat_dau')
            so_tiet = tkb.get('so_tiet')
            tiet_end = tiet_start + so_tiet - 1
            
            day_bu = " [DẠY BÙ]" if tkb.get('is_day_bu') else ""
            
            print(f"  Tiết {tiet_start}-{tiet_end} | {tkb.get('ten_mon')}{day_bu}")
            print(f"           Phòng: {tkb.get('ma_phong')} | Lớp: {tkb.get('ten_lop')}")
            print(f"           Nhóm: {tkb.get('ma_nhom')} | Tín chỉ: {tkb.get('so_tin_chi')}")
            print()


def main():
    """Hàm main để test"""
    print("TVU SCHEDULE API CLIENT")
    print("="*60)
    
    # Khởi tạo client
    client = TVUScheduleAPI()
    
    # Nhập thông tin đăng nhập
    print("\nDANG NHAP")
    username = input("Nhập mã sinh viên/giảng viên: ").strip()
    password = input("Nhập mật khẩu: ").strip()
    
    # Đăng nhập
    success, message = client.login(username, password)
    
    if not success:
        print(f"ERROR: {message}")
        return
    
    # Lấy thời khóa biểu
    print("\nDANG LAY THOI KHOA BIEU...")
    schedule_data = client.get_schedule(hoc_ky=20252)
    
    if schedule_data:
        # In tóm tắt
        client.print_schedule_summary(schedule_data)
        
        # Hỏi xem chi tiết tuần nào
        print("\n" + "="*60)
        week_input = input("\nNhập số tuần muốn xem chi tiết (Enter để bỏ qua): ").strip()
        
        if week_input.isdigit():
            client.print_weekly_schedule(schedule_data, int(week_input))
        
        # Hỏi xem danh sách sinh viên
        print("\n" + "="*60)
        view_students = input("\nXem danh sách sinh viên của một lớp? (y/n): ").strip().lower()
        
        if view_students == 'y':
            # Parse schedule để lấy danh sách các lớp
            classes = client.parse_schedule(schedule_data)
            
            if classes:
                print("\nDANH SACH CAC LOP HOC:")
                print(f"{'-'*80}")
                
                # Hiển thị 10 lớp đầu tiên
                for idx, cls in enumerate(classes[:10], 1):
                    print(f"{idx}. {cls['ten_mon']} - Nhóm {cls['ma_nhom']} - {cls['thu']} ({cls['ngay_hoc']})")
                
                if len(classes) > 10:
                    print(f"... và {len(classes) - 10} lớp khác")
                
                # Chọn lớp
                class_idx = input("\nNhập số thứ tự lớp muốn xem (1-10): ").strip()
                
                if class_idx.isdigit() and 1 <= int(class_idx) <= min(10, len(classes)):
                    selected_class = classes[int(class_idx) - 1]
                    
                    # Lấy id_to_hoc từ schedule_data
                    id_to_hoc = None
                    for tuan in schedule_data.get('ds_tuan_tkb', []):
                        for tkb in tuan.get('ds_thoi_khoa_bieu', []):
                            if (tkb.get('ten_mon') == selected_class['ten_mon'] and
                                tkb.get('ma_nhom') == selected_class['ma_nhom'] and
                                tkb.get('ngay_hoc', '').split('T')[0] == selected_class['ngay_hoc']):
                                id_to_hoc = tkb.get('id_to_hoc')
                                break
                        if id_to_hoc:
                            break
                    
                    if id_to_hoc:
                        print("\nDang lay danh sach sinh vien...")
                        student_data = client.get_student_list(id_to_hoc)
                        
                        if student_data:
                            client.print_student_list(student_data, selected_class)
                            
                            # Hỏi xuất CSV
                            export = input("\nXuất danh sách ra file CSV? (y/n): ").strip().lower()
                            if export == 'y':
                                filename = f"students_{selected_class['ma_mon']}_{selected_class['ma_nhom']}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
                                client.export_student_list_csv(student_data, filename)
                    else:
                        print("ERROR: Khong tim thay ID to hoc")
        
        # Lưu thời khóa biểu vào file
        save = input("\nLưu thời khóa biểu vào file JSON? (y/n): ").strip().lower()
        if save == 'y':
            filename = f"schedule_{username}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
            with open(filename, 'w', encoding='utf-8') as f:
                json.dump(schedule_data, f, ensure_ascii=False, indent=2)
            print(f"OK: Da luu vao file: {filename}")


if __name__ == "__main__":
    main()
