"""
TVU Schedule Widget - Display current week's schedule with attendance buttons
"""

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTableWidget, QTableWidgetItem, QHeaderView, QFrame,
    QMessageBox, QGroupBox, QScrollArea, QAbstractItemView, QTabBar
)
from PySide6.QtCore import Qt, Signal, QThread, QDate
from PySide6.QtGui import QFont, QColor
from datetime import datetime, timedelta
from src.tvu_schedule_api import TVUScheduleAPI
from src.attendance_system import AttendanceSystem


class ScheduleLoadWorker(QThread):
    """Worker thread for loading schedule"""
    
    schedule_loaded = Signal(list)  # List of classes for current week
    load_failed = Signal(str)  # Error message
    
    def __init__(self, api, semester_id):
        super().__init__()
        self.api = api
        self.semester_id = semester_id
    
    def run(self):
        """Load schedule in background"""
        try:
            schedule_data = self.api.get_schedule(self.semester_id)
            if not schedule_data:
                self.load_failed.emit("Schedule data not found")
                return
            
            # Find current week based on today's date
            today = datetime.now().date()
            current_week_classes = []
            
            for week in schedule_data.get('ds_tuan_tkb', []):
                try:
                    # Parse week start and end dates (format: dd/mm/yyyy)
                    start_str = week.get('ngay_bat_dau', '')
                    end_str = week.get('ngay_ket_thuc', '')
                    
                    if not start_str or not end_str:
                        continue
                    
                    start_date = datetime.strptime(start_str, '%d/%m/%Y').date()
                    end_date = datetime.strptime(end_str, '%d/%m/%Y').date()
                    
                    # Check if today is in this week
                    if start_date <= today <= end_date:
                        # Parse classes in this week
                        for tkb in week.get('ds_thoi_khoa_bieu', []):
                            tiet_ket_thuc = tkb.get('tiet_bat_dau', 0) + tkb.get('so_tiet', 0) - 1
                            
                            class_info = {
                                'tuan': week.get('tuan_hoc_ky'),
                                'thong_tin_tuan': week.get('thong_tin_tuan'),
                                'thu': self._get_day_name(tkb.get('thu_kieu_so')),
                                'thu_so': tkb.get('thu_kieu_so'),
                                'ngay_hoc': tkb.get('ngay_hoc', '').split('T')[0],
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
                                # Compatibility fields
                                'ten_mon_hoc': tkb.get('ten_mon'),
                                'nhom': tkb.get('ma_nhom'),
                                'phong_hoc': tkb.get('ma_phong'),
                            }
                            current_week_classes.append(class_info)
                        break  # Found current week, stop searching
                except Exception as e:
                    continue
            
            # Sort by date and time
            current_week_classes.sort(key=lambda x: (x['ngay_hoc'], x['tiet_bat_dau']))
            
            self.schedule_loaded.emit(current_week_classes)
            
        except Exception as e:
            self.load_failed.emit(f"Error loading schedule: {str(e)}")
    
    def _get_day_name(self, thu_kieu_so):
        """Convert day number to English day name"""
        days = {
            1: 'Sunday',
            2: 'Monday',
            3: 'Tuesday',
            4: 'Wednesday',
            5: 'Thursday',
            6: 'Friday',
            7: 'Saturday'
        }
        return days.get(thu_kieu_so, f'Day {thu_kieu_so}')


class StudentListLoadWorker(QThread):
    """Worker thread for loading student list"""
    
    students_loaded = Signal(str, str)  # id_to_hoc, students_json
    load_failed = Signal(str)  # Error message
    
    def __init__(self, api, id_to_hoc, class_name):
        super().__init__()
        self.api = api
        self.id_to_hoc = id_to_hoc
        self.class_name = class_name
    
    def run(self):
        """Load student list in background"""
        try:
            students = self.api.get_student_list(self.id_to_hoc)
            if students is None:
                self.load_failed.emit("Cannot load student list")
                return
            
            # Convert to JSON string to avoid C++ conversion issues
            import json
            students_json = json.dumps(students)
            self.students_loaded.emit(self.id_to_hoc, students_json)
            
        except Exception as e:
            self.load_failed.emit(f"Error loading student list: {str(e)}")


class TVUScheduleWidget(QWidget):
    """Widget to display current week's schedule with attendance buttons"""
    
    attendance_clicked = Signal(str)  # Emits class_info_json when attendance button clicked
    history_tab_clicked = Signal()  # Emits when history tab is clicked
    dataset_tab_clicked = Signal()  # Emits when dataset tab is clicked
    
    def __init__(self, teacher_info, attendance_system, parent=None):
        super().__init__(parent)
        self.teacher_info = teacher_info
        self.attendance_system = attendance_system
        self.current_week_classes = []
        self.schedule_worker = None
        self.student_worker = None
        self.pending_class_info = None  # Store class info to avoid signal issues
        
        # Khởi tạo API instance dùng chung
        self.api = TVUScheduleAPI()
        # Login ngay khi khởi tạo
        success, message = self.api.login(
            teacher_info['username'],
            teacher_info['password']
        )
        if not success:
            QMessageBox.warning(
                self,
                "Login warning",
                f"Login may not have succeeded: {message}\nWill retry when loading data."
            )
        
        self.setup_ui()
        self.load_schedule()
    
    def setup_ui(self):
        """Setup the schedule UI"""
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(10, 10, 10, 10)
        
        # Tab navigation bar at top left
        tab_frame = QFrame()
        tab_frame.setStyleSheet("background-color: transparent;")
        tab_layout = QHBoxLayout(tab_frame)
        tab_layout.setContentsMargins(0, 0, 0, 5)
        tab_layout.setSpacing(5)
        
        # Schedule tab button (active)
        self.schedule_tab_btn = QPushButton("Weekly Schedule")
        self.schedule_tab_btn.setStyleSheet("""
            QPushButton {
                background-color: #e53935;
                color: white;
                border: none;
                padding: 10px 20px;
                border-radius: 4px;
                font-weight: bold;
                font-size: 12px;
            }
        """)
        self.schedule_tab_btn.setEnabled(False)  # Current tab
        tab_layout.addWidget(self.schedule_tab_btn)
        
        # History tab button
        self.history_tab_btn = QPushButton("Attendance History")
        self.history_tab_btn.setStyleSheet("""
            QPushButton {
                background-color: #2d2d4a;
                color: #b0b0b0;
                border: 1px solid #4a4a6a;
                padding: 10px 20px;
                border-radius: 4px;
                font-weight: bold;
                font-size: 12px;
            }
            QPushButton:hover {
                background-color: #3d3d5a;
                color: white;
                border-color: #e53935;
            }
        """)
        self.history_tab_btn.clicked.connect(self.on_history_tab_clicked)
        tab_layout.addWidget(self.history_tab_btn)
        
        # Dataset tab button
        self.dataset_tab_btn = QPushButton("Dataset Management")
        self.dataset_tab_btn.setStyleSheet("""
            QPushButton {
                background-color: #2d2d4a;
                color: #b0b0b0;
                border: 1px solid #4a4a6a;
                padding: 10px 20px;
                border-radius: 4px;
                font-weight: bold;
                font-size: 12px;
            }
            QPushButton:hover {
                background-color: #3d3d5a;
                color: white;
                border-color: #e53935;
            }
        """)
        self.dataset_tab_btn.clicked.connect(self.on_dataset_tab_clicked)
        tab_layout.addWidget(self.dataset_tab_btn)
        
        tab_layout.addStretch()
        main_layout.addWidget(tab_frame)
        
        # Header
        header_frame = QFrame()
        header_frame.setStyleSheet("background-color: #2d2d4a; border-radius: 6px; padding: 10px;")
        header_layout = QVBoxLayout(header_frame)
        
        # Title with teacher name
        title_layout = QHBoxLayout()
        title = QLabel(f"WEEKLY SCHEDULE - {self.teacher_info.get('name', 'Teacher')}")
        title.setFont(QFont("Arial", 14, QFont.Bold))
        title.setStyleSheet("color: #e53935; border: none;")
        title_layout.addWidget(title)
        title_layout.addStretch()
        
        # Refresh button
        refresh_btn = QPushButton("Refresh")
        refresh_btn.setStyleSheet("""
            QPushButton {
                background-color: #1e88e5;
                color: white;
                border: none;
                padding: 8px 16px;
                border-radius: 4px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #42a5f5;
            }
        """)
        refresh_btn.clicked.connect(self.load_schedule)
        title_layout.addWidget(refresh_btn)
        
        header_layout.addLayout(title_layout)
        
        # Week info
        today = datetime.now().date()
        start_of_week = today - timedelta(days=today.weekday())
        end_of_week = start_of_week + timedelta(days=6)
        
        week_info = QLabel(f"Week: {start_of_week.strftime('%d/%m/%Y')} - {end_of_week.strftime('%d/%m/%Y')}")
        week_info.setFont(QFont("Arial", 10))
        week_info.setStyleSheet("color: #b0b0b0; border: none;")
        header_layout.addWidget(week_info)
        
        main_layout.addWidget(header_frame)
        
        # Status label
        self.status_label = QLabel("Loading schedule...")
        self.status_label.setFont(QFont("Arial", 10))
        self.status_label.setStyleSheet("color: #ff9800;")
        self.status_label.setAlignment(Qt.AlignCenter)
        main_layout.addWidget(self.status_label)
        
        # Schedule table
        self.schedule_table = QTableWidget()
        self.schedule_table.setColumnCount(8)
        self.schedule_table.setHorizontalHeaderLabels([
            'Date', 'Day', 'Subject', 'Group', 'Class', 'Period', 'Room', 'Attendance'
        ])
        
        header = self.schedule_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.Fixed)  # Date
        header.setSectionResizeMode(1, QHeaderView.Fixed)  # Day
        header.setSectionResizeMode(2, QHeaderView.Stretch)  # Subject
        header.setSectionResizeMode(3, QHeaderView.Fixed)  # Group
        header.setSectionResizeMode(4, QHeaderView.Fixed)  # Class
        header.setSectionResizeMode(5, QHeaderView.Fixed)  # Period
        header.setSectionResizeMode(6, QHeaderView.Fixed)  # Room
        header.setSectionResizeMode(7, QHeaderView.Fixed)  # Attendance
        
        self.schedule_table.setColumnWidth(0, 85)   # Date
        self.schedule_table.setColumnWidth(1, 60)   # Day
        self.schedule_table.setColumnWidth(3, 50)   # Group
        self.schedule_table.setColumnWidth(4, 100)  # Class
        self.schedule_table.setColumnWidth(5, 65)   # Period
        self.schedule_table.setColumnWidth(6, 120)  # Room
        self.schedule_table.setColumnWidth(7, 100)  # Attendance
        
        self.schedule_table.verticalHeader().setVisible(False)
        self.schedule_table.setSelectionMode(QTableWidget.NoSelection)
        self.schedule_table.setEditTriggers(QTableWidget.NoEditTriggers)
        # Hiển thị đủ nội dung (không cắt bằng "...") và cho phép xuống dòng
        self.schedule_table.setWordWrap(True)
        self.schedule_table.setTextElideMode(Qt.ElideNone)
        self.schedule_table.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        
        self.schedule_table.setStyleSheet("""
            QTableWidget {
                background-color: #252540;
                border: 1px solid #3a3a5a;
                border-radius: 4px;
                gridline-color: #3a3a5a;
                color: #e0e0e0;
            }
            QTableWidget::item {
                padding: 8px;
                background-color: #252540;
                color: #e0e0e0;
            }
            QHeaderView::section {
                background-color: #1a1a2e;
                color: #e0e0e0;
                padding: 8px;
                border: none;
                border-bottom: 2px solid #e53935;
                font-weight: bold;
            }
        """)
        
        main_layout.addWidget(self.schedule_table)
    
    def load_schedule(self):
        """Load current week's schedule"""
        self.status_label.setText("Loading schedule...")
        self.status_label.setStyleSheet("color: #ff9800;")
        self.schedule_table.setRowCount(0)
        
        # Use current semester (you may want to make this configurable)
        semester_id = "20252"  # Current semester
        
        self.schedule_worker = ScheduleLoadWorker(
            self.api,
            semester_id
        )
        self.schedule_worker.schedule_loaded.connect(self.on_schedule_loaded)
        self.schedule_worker.load_failed.connect(self.on_schedule_load_failed)
        self.schedule_worker.start()
    
    def on_schedule_loaded(self, classes):
        """Handle schedule loaded"""
        self.current_week_classes = classes
        
        if not classes:
            self.status_label.setText("No classes this week")
            self.status_label.setStyleSheet("color: #b0b0b0;")
            return
        
        self.status_label.setText(f"Loaded {len(classes)} classes this week")
        self.status_label.setStyleSheet("color: #4caf50;")
        
        self.populate_schedule_table(classes)
    
    def on_schedule_load_failed(self, error_message):
        """Handle schedule load failure"""
        self.status_label.setText(f"Error: {error_message}")
        self.status_label.setStyleSheet("color: #f44336;")
        QMessageBox.critical(self, "Error", f"Cannot load schedule:\n{error_message}")
    
    def populate_schedule_table(self, classes):
        """Populate the schedule table"""
        self.schedule_table.setRowCount(0)
        
        # Get today's date for highlighting
        today = datetime.now().date()
        
        for cls in classes:
            row = self.schedule_table.rowCount()
            self.schedule_table.insertRow(row)
            
            # Parse date (format: yyyy-mm-dd)
            try:
                class_date = datetime.strptime(cls['ngay_hoc'], '%Y-%m-%d').date()
                is_today = (class_date == today)
                date_display = class_date.strftime('%d/%m/%Y')
            except:
                is_today = False
                date_display = cls['ngay_hoc']
            
            # Date
            date_item = QTableWidgetItem(date_display)
            if is_today:
                date_item.setBackground(QColor('#e53935'))
                date_item.setForeground(QColor('#ffffff'))
            self.schedule_table.setItem(row, 0, date_item)
            
            # Day
            day_item = QTableWidgetItem(cls['thu'])
            if is_today:
                day_item.setBackground(QColor('#e53935'))
                day_item.setForeground(QColor('#ffffff'))
            self.schedule_table.setItem(row, 1, day_item)
            
            # Subject - hiển thị đầy đủ
            ten_mon_full = cls.get('ten_mon_hoc', cls.get('ten_mon', ''))
            subject_item = QTableWidgetItem(ten_mon_full)
            subject_item.setToolTip(ten_mon_full)  # Full name on hover
            self.schedule_table.setItem(row, 2, subject_item)
            
            # Group
            nhom_item = QTableWidgetItem(cls.get('nhom', cls.get('ma_nhom', '')))
            self.schedule_table.setItem(row, 3, nhom_item)
            
            # Class name - display full
            ten_lop_full = cls.get('ten_lop', cls.get('ma_lop', ''))
            lop_item = QTableWidgetItem(ten_lop_full)
            lop_item.setToolTip(ten_lop_full)  # Full name on hover
            self.schedule_table.setItem(row, 4, lop_item)
            
            # Time
            time_str = f"{cls['tiet_bat_dau']}-{cls['tiet_ket_thuc']}"
            time_item = QTableWidgetItem(time_str)
            self.schedule_table.setItem(row, 5, time_item)
            
            # Room - hiển thị đầy đủ
            phong_full = cls.get('phong_hoc', cls.get('ma_phong', ''))
            room_item = QTableWidgetItem(phong_full)
            room_item.setToolTip(phong_full)  # Full name on hover
            self.schedule_table.setItem(row, 6, room_item)
            
            # Action button
            attendance_btn = QPushButton("Attendance")
            attendance_btn.setStyleSheet("""
                QPushButton {
                    background-color: #43a047;
                    color: white;
                    border: none;
                    padding: 4px 8px;
                    border-radius: 4px;
                    font-size: 11px;
                }
                QPushButton:hover {
                    background-color: #4caf50;
                }
                QPushButton:pressed {
                    background-color: #388e3c;
                }
            """)
            
            # Store class info in button
            attendance_btn.setProperty("class_info", cls)
            attendance_btn.clicked.connect(lambda checked, c=cls: self.on_attendance_clicked(c))
            
            self.schedule_table.setCellWidget(row, 7, attendance_btn)

        # Tự tăng chiều cao dòng để hiển thị đủ nội dung khi xuống dòng
        self.schedule_table.resizeRowsToContents()
    
    def on_attendance_clicked(self, class_info):
        """Handle attendance button click"""
        # Load student list first
        self.status_label.setText(f"Loading student list for {class_info['ten_mon_hoc']}...")
        self.status_label.setStyleSheet("color: #ff9800;")
        
        self.student_worker = StudentListLoadWorker(
            self.api,
            class_info['id_to_hoc'],
            class_info['ten_mon_hoc']
        )
        self.student_worker.students_loaded.connect(
            lambda id_to_hoc, students_json: self.on_students_loaded(class_info, students_json)
        )
        self.student_worker.load_failed.connect(self.on_students_load_failed)
        self.student_worker.start()
    
    def on_students_loaded(self, class_info, students_json):
        """Handle students loaded"""
        # Parse JSON string back to dict
        import json
        students = json.loads(students_json)
        
        # Get actual student list from response
        if isinstance(students, dict):
            students_list = students.get('ds_sinh_vien', [])
            total = len(students_list)
        else:
            students_list = students
            total = len(students_list)
        
        self.status_label.setText(f"Loaded {total} students")
        self.status_label.setStyleSheet("color: #4caf50;")
        
        # Sync class and students to database
        try:
            # Get teacher username from attendance system
            ma_giang_vien = self.attendance_system.ma_giang_vien_hien_tai
            
            # Truyền danh sách sinh viên đã lấy sẵn
            success, message, lop_hoc_id = self.attendance_system.sync_class_and_students(
                class_info,
                ma_giang_vien,
                students_list  # Truyền danh sách sinh viên đã có
            )
            
            if not success:
                raise Exception(message)
            
            # Create buoi_hoc (class session) - truyền lop_hoc_id và class_info
            buoi_hoc_id = self.attendance_system.create_buoi_hoc(
                lop_hoc_id,
                class_info
            )
            
            # Add buoi_hoc_id to class_info
            class_info['buoi_hoc_id'] = buoi_hoc_id
            class_info['students'] = students_list
            
            # Store class info and emit signal with JSON string
            self.pending_class_info = class_info
            import json
            class_info_json = json.dumps(class_info, default=str)
            self.attendance_clicked.emit(class_info_json)
            
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Cannot sync data:\n{str(e)}")
            self.status_label.setText(f"Error: Sync failed: {str(e)}")
            self.status_label.setStyleSheet("color: #f44336;")
    
    def on_students_load_failed(self, error_message):
        """Handle students load failure"""
        self.status_label.setText(f"Error: {error_message}")
        self.status_label.setStyleSheet("color: #f44336;")
        QMessageBox.critical(self, "Error", f"Cannot load student list:\n{error_message}")
    
    def on_history_tab_clicked(self):
        """Handle history tab click"""
        self.history_tab_clicked.emit()
    
    def on_dataset_tab_clicked(self):
        """Handle dataset tab click"""
        self.dataset_tab_clicked.emit()
