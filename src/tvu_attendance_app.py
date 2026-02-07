"""
TVU Integrated Attendance Application
Combines TVU API, Face Recognition, and Attendance System
"""

import sys
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QStackedWidget,
    QMessageBox, QPushButton, QHBoxLayout, QLabel, QFrame, QDialog, QFileDialog
)
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont

from src.tvu_login_widget import TVULoginWidget
from src.tvu_schedule_widget import TVUScheduleWidget
from src.attendance_system import AttendanceSystem
from src.gui_interface import AttendanceGUI, StyleSheet, HistoryTab, HistoryTableWidget, ImageViewerDialog
from src.face_rec_cam import FaceRecognitionSystem
from src.attendance_history_db import AttendanceHistoryDB, get_history_db
from src.dataset_management_widget import DatasetManagementWidget
from PySide6.QtWidgets import QTableWidget, QTableWidgetItem, QHeaderView
from PySide6.QtGui import QColor


class StudentStatusTableWidget(QTableWidget):
    """Table widget hiển thị toàn bộ sinh viên với trạng thái điểm danh"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        
        self.setColumnCount(7)
        self.setHorizontalHeaderLabels([
            'No.', 'Student ID', 'Full Name', 'Class', 'Time', 'Confidence (%)', 'Status'
        ])
        
        header = self.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.Interactive)
        
        self.setColumnWidth(0, 40)
        self.setColumnWidth(1, 100)
        self.setColumnWidth(2, 180)
        self.setColumnWidth(3, 100)
        self.setColumnWidth(4, 150)
        self.setColumnWidth(5, 100)
        self.setColumnWidth(6, 120)
        
        self.setSelectionMode(QTableWidget.NoSelection)
        self.setAlternatingRowColors(False)
        self.setMouseTracking(True)
        self.setEditTriggers(QTableWidget.NoEditTriggers)
        
        self.verticalHeader().setSectionResizeMode(QHeaderView.Fixed)
        self.verticalHeader().setDefaultSectionSize(32)
        self.verticalHeader().setVisible(False)
        
        self.setStyleSheet("""
            QTableWidget {
                background-color: #252540;
                border: 1px solid #3a3a5a;
                border-radius: 4px;
                gridline-color: #3a3a5a;
                color: #e0e0e0;
            }
            QTableWidget::item {
                padding: 6px;
                background-color: #252540;
                color: #e0e0e0;
            }
            QTableWidget::item:hover {
                background-color: #3d3d5a;
            }
            QHeaderView::section {
                background-color: #1a1a2e;
                color: #e0e0e0;
                padding: 6px;
                border: none;
                border-bottom: 2px solid #e53935;
                font-weight: bold;
            }
        """)
        
        # Lưu data để export
        self.current_records = []
    
    def populate(self, records):
        """Populate table với danh sách sinh viên và trạng thái
        
        Args:
            records: List[Tuple] - (stt, mssv, name, class, email, subject, time, confidence, status, image_path)
        """
        self.setRowCount(0)
        self.current_records = records
        
        for idx, record in enumerate(records, 1):
            row = self.rowCount()
            self.insertRow(row)
            
            # record: (stt, mssv, name, class, email, subject, time, confidence, status, image_path)
            self.setItem(row, 0, QTableWidgetItem(str(idx)))
            self.setItem(row, 1, QTableWidgetItem(str(record[1])))  # mssv
            self.setItem(row, 2, QTableWidgetItem(str(record[2])))  # name
            self.setItem(row, 3, QTableWidgetItem(str(record[3]) if record[3] else ""))  # class
            self.setItem(row, 4, QTableWidgetItem(str(record[6]) if record[6] else ""))  # time
            self.setItem(row, 5, QTableWidgetItem(str(record[7]) if record[7] else ""))  # confidence
            
            # Status với màu sắc
            status = record[8] if len(record) > 8 else ""
            status_item = QTableWidgetItem(status)
            
            if status == "Đã điểm danh":
                status_item.setBackground(QColor('#2d4a2d'))
                status_item.setForeground(QColor('#81c784'))
            else:
                status_item.setBackground(QColor('#4a2d2d'))
                status_item.setForeground(QColor('#e57373'))
            
            self.setItem(row, 6, status_item)
    
    def get_statistics(self):
        """Lấy thống kê từ dữ liệu hiện tại"""
        total = len(self.current_records)
        attended = sum(1 for r in self.current_records if len(r) > 8 and r[8] == "Đã điểm danh")
        not_attended = total - attended
        percentage = round(attended / total * 100, 1) if total > 0 else 0
        return {
            'total': total,
            'attended': attended,
            'not_attended': not_attended,
            'percentage': percentage
        }


class ExportExcelDialog(QDialog):
    """Dialog để chọn fields xuất Excel"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Export to Excel")
        self.setFixedSize(400, 350)
        self.setStyleSheet("""
            QDialog {
                background-color: #1a1a2e;
            }
            QLabel {
                color: #e0e0e0;
            }
            QCheckBox {
                color: #e0e0e0;
                spacing: 8px;
            }
            QCheckBox::indicator {
                width: 18px;
                height: 18px;
            }
            QCheckBox::indicator:unchecked {
                background-color: #2d2d4a;
                border: 1px solid #4a4a6a;
                border-radius: 3px;
            }
            QCheckBox::indicator:checked {
                background-color: #e53935;
                border: 1px solid #e53935;
                border-radius: 3px;
            }
        """)
        
        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        
        # Title
        title = QLabel("Select fields to export:")
        title.setFont(QFont("Arial", 12, QFont.Bold))
        layout.addWidget(title)
        
        # Checkboxes for fields
        from PySide6.QtWidgets import QCheckBox
        self.checkboxes = {}
        
        fields = [
            ('stt', 'No.', True),
            ('mssv', 'Student ID', True),
            ('name', 'Full Name', True),
            ('class', 'Class', True),
            ('email', 'Email', False),
            ('subject', 'Subject', False),
            ('time', 'Time', True),
            ('confidence', 'Confidence (%)', False),
            ('status', 'Status', True),
        ]
        
        for field_id, field_name, default_checked in fields:
            cb = QCheckBox(field_name)
            cb.setChecked(default_checked)
            self.checkboxes[field_id] = cb
            layout.addWidget(cb)
        
        layout.addStretch()
        
        # Buttons
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        
        export_btn = QPushButton("Export")
        export_btn.setStyleSheet("""
            QPushButton {
                background-color: #43a047;
                color: white;
                border: none;
                padding: 10px 30px;
                border-radius: 4px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #4caf50;
            }
        """)
        export_btn.clicked.connect(self.accept)
        btn_layout.addWidget(export_btn)
        
        cancel_btn = QPushButton("Cancel")
        cancel_btn.setStyleSheet("""
            QPushButton {
                background-color: #2d2d4a;
                color: #e0e0e0;
                border: 1px solid #4a4a6a;
                padding: 10px 30px;
                border-radius: 4px;
            }
            QPushButton:hover {
                background-color: #3d3d5a;
            }
        """)
        cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(cancel_btn)
        
        layout.addLayout(btn_layout)
    
    def get_selected_fields(self):
        """Lấy danh sách fields được chọn"""
        return [field_id for field_id, cb in self.checkboxes.items() if cb.isChecked()]


class TVUHistoryWidget(QWidget):
    """History widget with tab navigation for TVU app"""
    
    schedule_tab_clicked = Signal()  # Emits when schedule tab is clicked
    dataset_tab_clicked = Signal()  # Emits when dataset tab is clicked
    
    def __init__(self, parent=None):
        super().__init__(parent)
        from src.attendance_history_db import get_history_db
        self.history_db = get_history_db()
        self.sessions = []
        self.setup_ui()
    
    def setup_ui(self):
        """Setup the history UI with tab navigation"""
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(10, 5, 10, 10)
        main_layout.setSpacing(5)
        
        # Tab navigation bar at top left with Refresh button
        tab_frame = QFrame()
        tab_frame.setStyleSheet("background-color: transparent;")
        tab_frame.setFixedHeight(45)
        tab_layout = QHBoxLayout(tab_frame)
        tab_layout.setContentsMargins(0, 0, 0, 0)
        tab_layout.setSpacing(5)
        
        # Schedule tab button
        self.schedule_tab_btn = QPushButton("Weekly Schedule")
        self.schedule_tab_btn.setStyleSheet("""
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
        self.schedule_tab_btn.clicked.connect(self.on_schedule_tab_clicked)
        tab_layout.addWidget(self.schedule_tab_btn)
        
        # History tab button (active)
        self.history_tab_btn = QPushButton("Attendance History")
        self.history_tab_btn.setStyleSheet("""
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
        self.history_tab_btn.setEnabled(False)  # Current tab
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
        
        # Refresh button in tab bar
        refresh_btn = QPushButton("Refresh")
        refresh_btn.setStyleSheet("""
            QPushButton {
                background-color: #1e88e5;
                color: white;
                border: none;
                padding: 10px 16px;
                border-radius: 4px;
                font-weight: bold;
                font-size: 12px;
            }
            QPushButton:hover {
                background-color: #42a5f5;
            }
        """)
        refresh_btn.clicked.connect(self.load_sessions)
        tab_layout.addWidget(refresh_btn)
        
        main_layout.addWidget(tab_frame)
        
        # Content with splitter - takes all remaining space
        from PySide6.QtWidgets import QSplitter, QListWidget, QSizePolicy
        splitter = QSplitter(Qt.Horizontal)
        splitter.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        
        # Left: sessions list
        left_frame = QFrame()
        left_layout = QVBoxLayout(left_frame)
        left_layout.setContentsMargins(0, 0, 5, 0)
        left_layout.setSpacing(3)
        
        sessions_label = QLabel("Attendance Sessions:")
        sessions_label.setFont(QFont("Arial", 11, QFont.Bold))
        sessions_label.setStyleSheet("color: #e0e0e0;")
        left_layout.addWidget(sessions_label)
        
        self.sessions_list = QListWidget()
        self.sessions_list.setMinimumWidth(300)
        self.sessions_list.setStyleSheet("""
            QListWidget {
                background-color: #252540;
                border: 1px solid #3a3a5a;
                border-radius: 4px;
                color: #e0e0e0;
            }
            QListWidget::item {
                padding: 8px;
                border-bottom: 1px solid #3a3a5a;
            }
            QListWidget::item:selected {
                background-color: #e53935;
                color: white;
            }
            QListWidget::item:hover:!selected {
                background-color: #3d3d5a;
            }
        """)
        self.sessions_list.currentRowChanged.connect(self.on_session_selected)
        left_layout.addWidget(self.sessions_list)
        splitter.addWidget(left_frame)
        
        # Right: history table with stats and export
        right_frame = QFrame()
        right_layout = QVBoxLayout(right_frame)
        right_layout.setContentsMargins(5, 0, 0, 0)
        right_layout.setSpacing(3)
        
        # Header row with label and export button
        header_row = QHBoxLayout()
        
        records_label = QLabel("Student List:")
        records_label.setFont(QFont("Arial", 11, QFont.Bold))
        records_label.setStyleSheet("color: #e0e0e0;")
        header_row.addWidget(records_label)
        
        header_row.addStretch()
        
        # Export button
        export_btn = QPushButton("Export Excel")
        export_btn.setStyleSheet("""
            QPushButton {
                background-color: #43a047;
                color: white;
                border: none;
                padding: 6px 12px;
                border-radius: 4px;
                font-weight: bold;
                font-size: 11px;
            }
            QPushButton:hover {
                background-color: #4caf50;
            }
        """)
        export_btn.clicked.connect(self.on_export_clicked)
        header_row.addWidget(export_btn)
        
        right_layout.addLayout(header_row)
        
        # Statistics frame
        self.stats_frame = QFrame()
        self.stats_frame.setStyleSheet("""
            QFrame {
                background-color: #2d2d4a;
                border-radius: 4px;
            }
        """)
        self.stats_frame.setMinimumHeight(35)
        self.stats_frame.setMaximumHeight(45)
        stats_layout = QHBoxLayout(self.stats_frame)
        stats_layout.setContentsMargins(15, 8, 15, 8)
        stats_layout.setSpacing(30)
        
        self.total_label = QLabel("Total: 0")
        self.total_label.setStyleSheet("color: #e0e0e0; font-weight: bold; font-size: 12px;")
        stats_layout.addWidget(self.total_label)
        
        self.attended_label = QLabel("Attended: 0")
        self.attended_label.setStyleSheet("color: #81c784; font-weight: bold; font-size: 12px;")
        stats_layout.addWidget(self.attended_label)
        
        self.not_attended_label = QLabel("Not Attended: 0")
        self.not_attended_label.setStyleSheet("color: #e57373; font-weight: bold; font-size: 12px;")
        stats_layout.addWidget(self.not_attended_label)
        
        self.percentage_label = QLabel("Rate: 0%")
        self.percentage_label.setStyleSheet("color: #64b5f6; font-weight: bold; font-size: 12px;")
        stats_layout.addWidget(self.percentage_label)
        
        stats_layout.addStretch()
        right_layout.addWidget(self.stats_frame)
        
        self.history_table = StudentStatusTableWidget()
        right_layout.addWidget(self.history_table)
        splitter.addWidget(right_frame)
        
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 3)
        main_layout.addWidget(splitter)
        
        self.load_sessions()
    
    def load_sessions(self):
        """Load all saved attendance sessions"""
        self.sessions = self.history_db.list_saved_sessions()
        self.sessions_list.clear()
        
        for s in self.sessions:
            ten_mon = s.get('ten_mon') or ''
            ngay = s.get('ngay_hoc') or ''
            ma_mon = s.get('ma_mon') or ''
            ma_nhom = s.get('ma_nhom') or ''
            ma_lop = s.get('ma_lop') or ''
            display = f"{ngay} | {ma_lop} | Nhóm {ma_nhom}\n{ten_mon}"
            self.sessions_list.addItem(display)
        
        if self.sessions:
            self.sessions_list.setCurrentRow(0)
        else:
            self.history_table.populate([])
    
    def on_session_selected(self, row: int):
        """When user selects a session, show all students with status"""
        if row < 0 or row >= len(self.sessions):
            self.history_table.populate([])
            self.update_statistics({'total': 0, 'attended': 0, 'not_attended': 0, 'percentage': 0})
            return
        
        db_path = self.sessions[row].get('db_path')
        # Lấy toàn bộ sinh viên với trạng thái điểm danh
        records = self.history_db.get_all_students_status_from_db(db_path)
        self.history_table.populate(records)
        
        # Cập nhật thống kê
        stats = self.history_table.get_statistics()
        self.update_statistics(stats)
    
    def update_statistics(self, stats):
        """Cập nhật hiển thị thống kê"""
        self.total_label.setText(f"Total: {stats['total']}")
        self.attended_label.setText(f"Attended: {stats['attended']}")
        self.not_attended_label.setText(f"Not Attended: {stats['not_attended']}")
        self.percentage_label.setText(f"Rate: {stats['percentage']}%")
    
    def on_export_clicked(self):
        """Xử lý khi click nút Export"""
        if not self.history_table.current_records:
            QMessageBox.warning(self, "Warning", "No data to export!")
            return
        
        # Hiển thị dialog chọn fields
        dialog = ExportExcelDialog(self)
        if dialog.exec() != QDialog.Accepted:
            return
        
        selected_fields = dialog.get_selected_fields()
        if not selected_fields:
            QMessageBox.warning(self, "Warning", "Please select at least one field!")
            return
        
        # Chọn file để lưu
        row = self.sessions_list.currentRow()
        if row >= 0 and row < len(self.sessions):
            session = self.sessions[row]
            default_name = f"attendance_{session.get('ngay_hoc', '')}_{session.get('ma_lop', '')}.xlsx"
        else:
            default_name = "attendance_export.xlsx"
        
        filepath, _ = QFileDialog.getSaveFileName(
            self,
            "Save Excel File",
            default_name,
            "Excel Files (*.xlsx);;CSV Files (*.csv)"
        )
        
        if not filepath:
            return
        
        try:
            self.export_to_file(filepath, selected_fields)
            QMessageBox.information(self, "Success", f"Exported successfully to:\n{filepath}")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Export failed:\n{str(e)}")
    
    def export_to_file(self, filepath, selected_fields):
        """Xuất dữ liệu ra file Excel hoặc CSV"""
        records = self.history_table.current_records
        
        # Map field id to record index and header name
        field_map = {
            'stt': (0, 'No.'),
            'mssv': (1, 'Student ID'),
            'name': (2, 'Full Name'),
            'class': (3, 'Class'),
            'email': (4, 'Email'),
            'subject': (5, 'Subject'),
            'time': (6, 'Time'),
            'confidence': (7, 'Confidence (%)'),
            'status': (8, 'Status'),
        }
        
        # Prepare headers and data
        headers = [field_map[f][1] for f in selected_fields]
        
        rows_data = []
        for idx, record in enumerate(records, 1):
            row_data = []
            for field in selected_fields:
                if field == 'stt':
                    row_data.append(idx)
                else:
                    field_idx = field_map[field][0]
                    value = record[field_idx] if field_idx < len(record) else ''
                    row_data.append(value if value else '')
            rows_data.append(row_data)
        
        if filepath.endswith('.xlsx'):
            # Export to Excel
            try:
                import openpyxl
                from openpyxl.styles import Font, PatternFill, Alignment
                
                wb = openpyxl.Workbook()
                ws = wb.active
                ws.title = "Attendance"
                
                # Header row
                header_font = Font(bold=True, color="FFFFFF")
                header_fill = PatternFill(start_color="E53935", end_color="E53935", fill_type="solid")
                
                for col, header in enumerate(headers, 1):
                    cell = ws.cell(row=1, column=col, value=header)
                    cell.font = header_font
                    cell.fill = header_fill
                    cell.alignment = Alignment(horizontal='center')
                
                # Data rows
                for row_idx, row_data in enumerate(rows_data, 2):
                    for col_idx, value in enumerate(row_data, 1):
                        cell = ws.cell(row=row_idx, column=col_idx, value=value)
                        
                        # Color status column
                        if headers[col_idx - 1] == 'Status':
                            if value == 'Đã điểm danh':
                                cell.fill = PatternFill(start_color="C8E6C9", end_color="C8E6C9", fill_type="solid")
                            else:
                                cell.fill = PatternFill(start_color="FFCDD2", end_color="FFCDD2", fill_type="solid")
                
                # Auto-adjust column widths
                for col in ws.columns:
                    max_length = 0
                    column = col[0].column_letter
                    for cell in col:
                        try:
                            if len(str(cell.value)) > max_length:
                                max_length = len(str(cell.value))
                        except:
                            pass
                    adjusted_width = min(max_length + 2, 50)
                    ws.column_dimensions[column].width = adjusted_width
                
                wb.save(filepath)
                
            except ImportError:
                # Fallback to CSV if openpyxl not installed
                filepath = filepath.replace('.xlsx', '.csv')
                self._export_to_csv(filepath, headers, rows_data)
        else:
            self._export_to_csv(filepath, headers, rows_data)
    
    def _export_to_csv(self, filepath, headers, rows_data):
        """Export to CSV file"""
        import csv
        with open(filepath, 'w', newline='', encoding='utf-8-sig') as f:
            writer = csv.writer(f)
            writer.writerow(headers)
            writer.writerows(rows_data)
    
    def on_schedule_tab_clicked(self):
        """Handle schedule tab click"""
        self.schedule_tab_clicked.emit()
    
    def on_dataset_tab_clicked(self):
        """Handle dataset tab click"""
        self.dataset_tab_clicked.emit()


class TVUAttendanceMainWindow(QMainWindow):
    """Main window for TVU integrated attendance system"""
    
    def __init__(self):
        super().__init__()
        
        self.teacher_info = None
        self.attendance_system = None
        self.face_system = None
        self.current_class_info = None
        self.history_db = None
        
        self.setup_ui()
    
    def setup_ui(self):
        """Setup the main UI"""
        self.setWindowTitle("TVU Face Recognition Attendance System")
        self.setMinimumSize(1200, 700)
        self.showMaximized()  # Tự động maximize để vừa màn hình
        self.setStyleSheet(StyleSheet.MAIN_STYLE)
        
        # Central widget with stacked layout
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        main_layout = QVBoxLayout(central_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)
        
        # Header
        self.header = self.create_header()
        main_layout.addWidget(self.header)
        
        # Stacked widget for different views
        self.stacked_widget = QStackedWidget()
        
        # 1. Login view
        self.login_widget = TVULoginWidget()
        self.login_widget.login_successful.connect(self.on_login_successful)
        self.stacked_widget.addWidget(self.login_widget)
        
        # 2. Schedule view (will be created after login)
        self.schedule_widget = None
        
        # 3. History view (will be created after login)
        self.history_widget = None
        
        # 4. Dataset management view (will be created after login)
        self.dataset_widget = None
        
        # 5. Attendance view (will be created when attendance button clicked)
        self.attendance_gui = None
        
        main_layout.addWidget(self.stacked_widget)
        
        # Start with login view
        self.stacked_widget.setCurrentWidget(self.login_widget)
    
    def create_header(self):
        """Create header with navigation"""
        header = QWidget()
        header.setFixedHeight(50)
        header.setStyleSheet("background-color: #1a1a2e;")
        
        layout = QHBoxLayout(header)
        layout.setContentsMargins(15, 0, 15, 0)
        
        # Title
        title = QLabel("TVU FACE RECOGNITION ATTENDANCE SYSTEM")
        title.setFont(QFont("Arial", 14, QFont.Bold))
        title.setStyleSheet("color: white;")
        layout.addWidget(title)
        
        layout.addStretch()
        
        # Teacher info label (hidden initially)
        self.teacher_label = QLabel("")
        self.teacher_label.setFont(QFont("Arial", 11))
        self.teacher_label.setStyleSheet("color: #b0b0b0;")
        self.teacher_label.setVisible(False)
        layout.addWidget(self.teacher_label)
        
        # Back to schedule button (hidden initially)
        self.back_to_schedule_btn = QPushButton("Back to schedule")
        self.back_to_schedule_btn.setStyleSheet("""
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
        self.back_to_schedule_btn.clicked.connect(self.show_schedule_view)
        self.back_to_schedule_btn.setVisible(False)
        layout.addWidget(self.back_to_schedule_btn)
        
        # Logout button (hidden initially)
        self.logout_btn = QPushButton("Logout")
        self.logout_btn.setStyleSheet("""
            QPushButton {
                background-color: #e53935;
                color: white;
                border: none;
                padding: 8px 16px;
                border-radius: 4px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #f44336;
            }
        """)
        self.logout_btn.clicked.connect(self.on_logout)
        self.logout_btn.setVisible(False)
        layout.addWidget(self.logout_btn)
        
        return header
    
    def on_login_successful(self, teacher_info):
        """Handle successful login"""
        self.teacher_info = teacher_info
        
        # Update header
        self.teacher_label.setText(f"{teacher_info['name']}")
        self.teacher_label.setVisible(True)
        self.logout_btn.setVisible(True)
        
        # Initialize attendance system
        try:
            self.attendance_system = AttendanceSystem('attendance_system_2in1.db')
            
            # Login teacher to attendance system
            success = self.attendance_system.login_giang_vien(
                teacher_info['username'],
                teacher_info['name']
            )
            
            if not success:
                QMessageBox.warning(self, "Warning", "Cannot initialize attendance system")
            
            # Initialize face recognition system
            self.face_system = FaceRecognitionSystem('attendance_system_2in1.db')
            
            # Create schedule view
            self.schedule_widget = TVUScheduleWidget(teacher_info, self.attendance_system)
            self.schedule_widget.attendance_clicked.connect(self.on_attendance_mode_requested)
            self.schedule_widget.history_tab_clicked.connect(self.show_history_view)
            self.schedule_widget.dataset_tab_clicked.connect(self.show_dataset_view)
            self.stacked_widget.addWidget(self.schedule_widget)
            
            # Create history view
            self.history_widget = TVUHistoryWidget()
            self.history_widget.schedule_tab_clicked.connect(self.show_schedule_view)
            self.history_widget.dataset_tab_clicked.connect(self.show_dataset_view)
            self.stacked_widget.addWidget(self.history_widget)
            
            # Create dataset management view
            self.dataset_widget = DatasetManagementWidget()
            self.dataset_widget.schedule_tab_clicked.connect(self.show_schedule_view)
            self.dataset_widget.history_tab_clicked.connect(self.show_history_view)
            self.stacked_widget.addWidget(self.dataset_widget)
            
            # Show schedule view
            self.show_schedule_view()
            
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Cannot initialize system:\n{str(e)}")
    
    def show_schedule_view(self):
        """Show the schedule view"""
        if self.schedule_widget:
            # Stop camera if active
            if self.face_system and self.face_system.camera_active:
                self.face_system.stop_camera()
            
            self.stacked_widget.setCurrentWidget(self.schedule_widget)
            self.back_to_schedule_btn.setVisible(False)
    
    def show_history_view(self):
        """Show the attendance history view"""
        if self.history_widget:
            # Stop camera if active
            if self.face_system and self.face_system.camera_active:
                self.face_system.stop_camera()
            
            # Refresh history data
            self.history_widget.load_sessions()
            
            self.stacked_widget.setCurrentWidget(self.history_widget)
            self.back_to_schedule_btn.setVisible(True)
    
    def show_dataset_view(self):
        """Show the dataset management view"""
        if self.dataset_widget:
            # Stop camera if active
            if self.face_system and self.face_system.camera_active:
                self.face_system.stop_camera()
            
            # Refresh trained classes
            self.dataset_widget.load_trained_classes()
            
            self.stacked_widget.setCurrentWidget(self.dataset_widget)
            self.back_to_schedule_btn.setVisible(True)
    
    def on_attendance_mode_requested(self, class_info_json):
        """Handle attendance mode request"""
        # Parse JSON string back to dict
        import json
        class_info = json.loads(class_info_json)
        
        self.current_class_info = class_info
        
        # Lấy danh sách sinh viên từ class_info
        students_list = class_info.get('students', [])
        
        # Khởi tạo AttendanceHistoryDB cho lớp và ngày này
        self.history_db = get_history_db()
        self.history_db.init_session(class_info, students_list, self.teacher_info.get('name') if self.teacher_info else None)
        
        # Create or update attendance GUI
        if self.attendance_gui is None:
            self.attendance_gui = AttendanceGUI(
                self.face_system.db_manager,
                self.face_system,
                self.start_camera_for_class,
                self.stop_camera_for_class,
                self.reset_camera_for_class
            )
            self.stacked_widget.addWidget(self.attendance_gui)
            
            # Set GUI reference cho face_system để update camera frame
            self.face_system.gui = self.attendance_gui
        
        # Truyền history_db cho face_system để lưu khi điểm danh
        self.face_system.history_db = self.history_db
        
        # Update face system with class info
        self.face_system.current_subject = class_info.get('ten_mon_hoc', class_info.get('ten_mon'))
        self.face_system.current_subject_code = class_info['id_to_hoc']
        
        # Set danh sách sinh viên từ API cho face_system
        students_list = class_info.get('students', [])
        self.face_system.set_class_students(students_list)
        
        # Load attended students for this class
        self.face_system.load_attended_today()
        
        # Update GUI with class info
        self.update_attendance_gui_for_class(class_info)
        
        # Show attendance view
        self.stacked_widget.setCurrentWidget(self.attendance_gui)
        self.back_to_schedule_btn.setVisible(True)
        
        QMessageBox.information(
            self,
            "Attendance Mode",
            f"Starting attendance for:\n\n"
            f"Subject: {class_info['ten_mon_hoc']}\n"
            f"Group: {class_info['nhom']}\n"
            f"Date: {class_info['ngay_hoc']}\n"
            f"Time: Period {class_info['tiet_bat_dau']}-{class_info['tiet_ket_thuc']}\n"
            f"Room: {class_info['phong_hoc']}\n"
            f"Students: {len(class_info.get('students', []))}\n\n"
            f"Click 'Start camera' to begin attendance."
        )
    
    def update_attendance_gui_for_class(self, class_info):
        """Update attendance GUI with class information"""
        if not self.attendance_gui:
            return
        
        # Update subject combo to show current class
        subject_display = f"{class_info['ten_mon_hoc']} ({class_info['id_to_hoc']})"
        
        # Check if subject exists in combo, if not add it
        combo = self.attendance_gui.checkin_tab.subject_combo
        index = combo.findText(subject_display)
        if index < 0:
            combo.addItem(subject_display)
            index = combo.count() - 1
        
        combo.setCurrentIndex(index)
        
        # Set danh sách sinh viên từ API cho checkin_tab
        students_list = class_info.get('students', [])
        self.attendance_gui.checkin_tab.set_class_students(students_list, class_info)
    
    def start_camera_for_class(self, subject):
        """Start camera for current class"""
        if self.face_system:
            self.face_system.start_camera(subject)
    
    def stop_camera_for_class(self):
        """Stop camera"""
        if self.face_system:
            self.face_system.stop_camera()
    
    def reset_camera_for_class(self):
        """Reset camera"""
        if self.face_system:
            self.face_system.reset_camera()
    
    def on_logout(self):
        """Handle logout"""
        # Confirm logout
        reply = QMessageBox.question(
            self,
            "Confirm logout",
            "Are you sure you want to logout?",
            QMessageBox.Yes | QMessageBox.No
        )
        
        if reply == QMessageBox.No:
            return
        
        # Stop camera if active
        if self.face_system and self.face_system.camera_active:
            self.face_system.stop_camera()
        
        # Reset state
        self.teacher_info = None
        self.current_class_info = None
        
        # Hide header buttons
        self.teacher_label.setVisible(False)
        self.logout_btn.setVisible(False)
        self.back_to_schedule_btn.setVisible(False)
        
        # Remove schedule and attendance widgets
        if self.schedule_widget:
            self.stacked_widget.removeWidget(self.schedule_widget)
            self.schedule_widget.deleteLater()
            self.schedule_widget = None
        
        if self.history_widget:
            self.stacked_widget.removeWidget(self.history_widget)
            self.history_widget.deleteLater()
            self.history_widget = None
        
        if self.dataset_widget:
            self.stacked_widget.removeWidget(self.dataset_widget)
            self.dataset_widget.deleteLater()
            self.dataset_widget = None
        
        if self.attendance_gui:
            self.stacked_widget.removeWidget(self.attendance_gui)
            self.attendance_gui.deleteLater()
            self.attendance_gui = None
        
        # Reset login widget
        self.login_widget.reset()
        
        # Show login view
        self.stacked_widget.setCurrentWidget(self.login_widget)
    
    def closeEvent(self, event):
        """Handle window close"""
        # Stop camera if active
        if self.face_system and self.face_system.camera_active:
            self.face_system.stop_camera()
        
        event.accept()


def main():
    """Main entry point"""
    app = QApplication.instance()
    if app is None:
        app = QApplication(sys.argv)
    
    window = TVUAttendanceMainWindow()
    window.show()
    
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
