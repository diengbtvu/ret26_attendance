"""
Face Recognition Attendance System - PySide6 GUI Interface
Converted from Tkinter to PySide6/PyQt6
"""

import sys
import os
from datetime import datetime
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QComboBox, QLineEdit, QTabWidget, QFrame,
    QTableWidget, QTableWidgetItem, QHeaderView, QFileDialog,
    QMessageBox, QDialog, QFormLayout, QTextEdit, QSplitter,
    QGroupBox, QScrollArea, QSizePolicy, QCalendarWidget, QMenu, QListWidget
)
from PySide6.QtCore import Qt, QTimer, Signal, Slot, QDate, QSize
from PySide6.QtGui import QImage, QPixmap, QFont, QColor, QPalette, QIcon, QAction
import cv2
import numpy as np
from PIL import Image


class StyleSheet:
    """CSS-like stylesheet for the application - Dark Theme"""
    
    MAIN_STYLE = """
        QMainWindow {
            background-color: #1a1a2e;
        }
        
        QWidget {
            background-color: #1a1a2e;
            color: #e0e0e0;
        }
        
        QTabWidget::pane {
            border: 1px solid #3a3a5a;
            background-color: #1a1a2e;
            border-radius: 4px;
        }
        
        QTabBar::tab {
            background-color: #2d2d4a;
            color: #b0b0b0;
            padding: 10px 20px;
            margin-right: 2px;
            border-top-left-radius: 4px;
            border-top-right-radius: 4px;
            font-weight: bold;
        }
        
        QTabBar::tab:selected {
            background-color: #e53935;
            color: white;
        }
        
        QTabBar::tab:hover:!selected {
            background-color: #3d3d5a;
        }
        
        QPushButton {
            background-color: #2d2d4a;
            border: 1px solid #4a4a6a;
            color: #e0e0e0;
            padding: 8px 16px;
            border-radius: 4px;
            font-size: 12px;
        }
        
        QPushButton:hover {
            background-color: #3d3d5a;
            border-color: #5a5a7a;
        }
        
        QPushButton:pressed {
            background-color: #4d4d6a;
        }
        
        QPushButton:disabled {
            background-color: #252540;
            color: #606080;
        }
        
        QComboBox {
            padding: 6px 12px;
            border: 1px solid #4a4a6a;
            border-radius: 4px;
            background-color: #2d2d4a;
            color: #e0e0e0;
            min-width: 150px;
        }
        
        QComboBox:hover {
            border-color: #e53935;
        }
        
        QComboBox::drop-down {
            border: none;
            width: 20px;
        }
        
        QComboBox QAbstractItemView {
            background-color: #2d2d4a;
            color: #e0e0e0;
            border: 1px solid #4a4a6a;
            selection-background-color: #e53935;
        }
        
        QLineEdit {
            padding: 6px 12px;
            border: 1px solid #4a4a6a;
            border-radius: 4px;
            background-color: #2d2d4a;
            color: #e0e0e0;
        }
        
        QLineEdit:focus {
            border-color: #e53935;
        }
        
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
        
        QTableWidget::item:hover {
            background-color: #e53935;
            color: white;
        }
        
        QTableWidget::item:alternate {
            background-color: #2d2d4a;
        }
        
        QHeaderView::section {
            background-color: #1a1a2e;
            color: #e0e0e0;
            padding: 8px;
            border: none;
            border-bottom: 2px solid #e53935;
            font-weight: bold;
        }
        
        QGroupBox {
            font-weight: bold;
            border: 1px solid #3a3a5a;
            border-radius: 6px;
            margin-top: 12px;
            padding-top: 10px;
            background-color: #1a1a2e;
            color: #e0e0e0;
        }
        
        QGroupBox::title {
            subcontrol-origin: margin;
            left: 10px;
            padding: 0 5px;
            color: #e0e0e0;
        }
        
        QScrollArea {
            border: none;
            background-color: #1a1a2e;
        }
        
        QScrollBar:vertical {
            background-color: #1a1a2e;
            width: 12px;
            border-radius: 6px;
        }
        
        QScrollBar::handle:vertical {
            background-color: #4a4a6a;
            border-radius: 6px;
            min-height: 20px;
        }
        
        QScrollBar::handle:vertical:hover {
            background-color: #5a5a7a;
        }
        
        QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
            height: 0px;
        }
        
        QScrollBar:horizontal {
            background-color: #1a1a2e;
            height: 12px;
            border-radius: 6px;
        }
        
        QScrollBar::handle:horizontal {
            background-color: #4a4a6a;
            border-radius: 6px;
            min-width: 20px;
        }
        
        QCalendarWidget {
            background-color: #2d2d4a;
        }
        
        QCalendarWidget QToolButton {
            color: #e0e0e0;
            background-color: #2d2d4a;
            border: none;
            border-radius: 4px;
            padding: 6px;
        }
        
        QCalendarWidget QToolButton:hover {
            background-color: #3d3d5a;
        }
        
        QCalendarWidget QMenu {
            background-color: #2d2d4a;
            color: #e0e0e0;
        }
        
        QCalendarWidget QSpinBox {
            background-color: #2d2d4a;
            color: #e0e0e0;
            border: 1px solid #4a4a6a;
        }
        
        QCalendarWidget QWidget#qt_calendar_navigationbar {
            background-color: #1a1a2e;
        }
        
        QCalendarWidget QTableView {
            background-color: #2d2d4a;
            selection-background-color: #e53935;
            selection-color: white;
        }
        
        QLabel {
            color: #e0e0e0;
        }
        
        QCheckBox {
            color: #e0e0e0;
        }
        
        QCheckBox::indicator {
            width: 18px;
            height: 18px;
            border-radius: 3px;
            border: 1px solid #4a4a6a;
            background-color: #2d2d4a;
        }
        
        QCheckBox::indicator:checked {
            background-color: #e53935;
            border-color: #e53935;
        }
        
        QDialog {
            background-color: #1a1a2e;
        }
        
        QMessageBox {
            background-color: #1a1a2e;
        }
        
        QMessageBox QLabel {
            color: #e0e0e0;
        }
    """
    
    PRIMARY_BUTTON = """
        QPushButton {
            background-color: #e53935;
            color: white;
            border: none;
            font-weight: bold;
        }
        QPushButton:hover {
            background-color: #f44336;
        }
        QPushButton:pressed {
            background-color: #c62828;
        }
        QPushButton:disabled {
            background-color: #5a3030;
            color: #909090;
        }
    """
    
    SECONDARY_BUTTON = """
        QPushButton {
            background-color: #2d2d4a;
            color: #e0e0e0;
            border: 1px solid #4a4a6a;
        }
        QPushButton:hover {
            background-color: #3d3d5a;
            border-color: #5a5a7a;
        }
    """
    
    SUCCESS_BUTTON = """
        QPushButton {
            background-color: #43a047;
            color: white;
            border: none;
            font-weight: bold;
        }
        QPushButton:hover {
            background-color: #4caf50;
        }
        QPushButton:pressed {
            background-color: #388e3c;
        }
    """
    
    DANGER_BUTTON = """
        QPushButton {
            background-color: #e53935;
            color: white;
            border: none;
            font-weight: bold;
        }
        QPushButton:hover {
            background-color: #f44336;
        }
        QPushButton:pressed {
            background-color: #c62828;
        }
    """
    
    WARNING_BUTTON = """
        QPushButton {
            background-color: #ff9800;
            color: white;
            border: none;
            font-weight: bold;
        }
        QPushButton:hover {
            background-color: #ffa726;
        }
        QPushButton:pressed {
            background-color: #f57c00;
        }
    """
    
    INFO_BUTTON = """
        QPushButton {
            background-color: #1e88e5;
            color: white;
            border: none;
            font-weight: bold;
        }
        QPushButton:hover {
            background-color: #42a5f5;
        }
        QPushButton:pressed {
            background-color: #1565c0;
        }
    """


class HeaderWidget(QWidget):
    """Header banner widget"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(70)
        self.setStyleSheet("background-color: #1a1a2e;")
        
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        
        title = QLabel("FACE RECOGNITION ATTENDANCE SYSTEM")
        title.setFont(QFont("Arial", 20, QFont.Bold))
        title.setStyleSheet("color: white; background-color: transparent;")
        title.setAlignment(Qt.AlignCenter)
        
        layout.addWidget(title)


class CameraWidget(QWidget):
    """Widget to display camera feed - improved for smooth full view"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(480, 360)
        self.setStyleSheet("background-color: #0a0a1a; border-radius: 4px;")
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        
        self.image_label = QLabel()
        self.image_label.setAlignment(Qt.AlignCenter)
        self.image_label.setStyleSheet("color: #b0b0b0; font-size: 14px;")
        self.image_label.setText("Camera is off\n\nSelect a subject and click 'Start camera'")
        self.image_label.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        
        layout.addWidget(self.image_label)
        
        self._last_pixmap = None
    
    def update_frame(self, frame):
        """Update the camera frame with smooth rendering"""
        if frame is None:
            return
        
        widget_width = self.width()
        widget_height = self.height()
        
        if widget_width <= 0 or widget_height <= 0:
            widget_width = 960
            widget_height = 540
        
        # Maintain aspect ratio
        frame_h, frame_w = frame.shape[:2]
        aspect_ratio = frame_w / frame_h
        
        if widget_width / widget_height > aspect_ratio:
            new_height = widget_height
            new_width = int(new_height * aspect_ratio)
        else:
            new_width = widget_width
            new_height = int(new_width / aspect_ratio)
        
        # Resize frame smoothly
        frame_resized = cv2.resize(frame, (new_width, new_height), interpolation=cv2.INTER_LINEAR)
        frame_rgb = cv2.cvtColor(frame_resized, cv2.COLOR_BGR2RGB)
        
        h, w, ch = frame_rgb.shape
        bytes_per_line = ch * w
        qt_image = QImage(frame_rgb.data, w, h, bytes_per_line, QImage.Format_RGB888)
        pixmap = QPixmap.fromImage(qt_image)
        
        self._last_pixmap = pixmap
        self.image_label.setPixmap(pixmap)
        self.image_label.setText("")
    
    def show_camera_off(self):
        """Show camera off message"""
        self._last_pixmap = None
        self.image_label.clear()
        self.image_label.setText("Camera is off\n\nSelect a subject and click 'Start camera'")
    
    def resizeEvent(self, event):
        """Handle resize to maintain smooth display"""
        super().resizeEvent(event)
        if self._last_pixmap:
            scaled = self._last_pixmap.scaled(
                self.size(), 
                Qt.KeepAspectRatio, 
                Qt.SmoothTransformation
            )
            self.image_label.setPixmap(scaled)


class RecognitionInfoWidget(QWidget):
    """Widget to display successful attendance records - compact design"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(120)
        self.setStyleSheet("background-color: #1a1a2e;")
        
        self.layout = QHBoxLayout(self)
        self.layout.setContentsMargins(10, 5, 10, 5)
        self.layout.setSpacing(10)
        
        self.successful_attendances = []
        self.current_subject = ""
        
        self.show_no_attendance()
    
    def clear_layout(self):
        """Clear all widgets from layout"""
        while self.layout.count():
            item = self.layout.takeAt(0)
            widget = item.widget()
            if widget:
                widget.deleteLater()
    
    def set_current_subject(self, subject_name):
        """Set current subject name"""
        self.current_subject = subject_name
    
    def show_no_attendance(self):
        """Display no attendance info"""
        self.clear_layout()
        
        placeholder = QLabel("No attendance data yet")
        placeholder.setAlignment(Qt.AlignCenter)
        placeholder.setStyleSheet("color: #808080; font-size: 12px;")
        self.layout.addWidget(placeholder)
    
    def add_successful_attendance(self, name, mssv, confidence, subject):
        """Add a successful attendance record"""
        attendance_info = {
            'name': name,
            'mssv': mssv,
            'confidence': confidence,
            'subject': subject
        }
        
        # Avoid duplicates
        for existing in self.successful_attendances:
            if existing['mssv'] == mssv and existing['subject'] == subject:
                return
        
        self.successful_attendances.append(attendance_info)
        
        # Keep only last 3
        if len(self.successful_attendances) > 3:
            self.successful_attendances = self.successful_attendances[-3:]
        
        self.update_display()
    
    def update_display(self):
        """Update the display with successful attendances"""
        self.clear_layout()
        
        if not self.successful_attendances:
            self.show_no_attendance()
            return
        
        for info in self.successful_attendances[-3:]:
            card = QFrame()
            card.setStyleSheet("""
                QFrame {
                    background-color: #2d4a2d;
                    border: 1px solid #4caf50;
                    border-radius: 6px;
                    padding: 5px;
                }
            """)
            card.setFixedWidth(280)
            # Adjusted height to accommodate longer names
            card.setFixedHeight(95) 
            
            card_layout = QVBoxLayout(card)
            card_layout.setContentsMargins(8, 5, 8, 5)
            card_layout.setSpacing(2)
            
            # Name
            name_label = QLabel(f"{info['name']}")
            name_label.setFont(QFont("Arial", 10, QFont.Bold))
            name_label.setStyleSheet("color: #81c784; border: none;")
            name_label.setWordWrap(True) # Allow name to wrap if too long
            card_layout.addWidget(name_label)
            
            # ID and confidence on same line
            info_line = QLabel(f"ID: {info['mssv']}  |  Confidence: {info['confidence']:.1%}")
            info_line.setFont(QFont("Arial", 9))
            info_line.setStyleSheet("color: #e0e0e0; border: none;")
            card_layout.addWidget(info_line)
            
            # Subject
            subject_label = QLabel(f"{info['subject']}")
            subject_label.setFont(QFont("Arial", 9))
            subject_label.setStyleSheet("color: #b0b0b0; border: none;")
            card_layout.addWidget(subject_label)
            
            self.layout.addWidget(card)
        
        self.layout.addStretch()
    
    def reset(self):
        """Reset all attendance info"""
        self.successful_attendances = []
        self.current_subject = ""
        self.show_no_attendance()
    
    def update_recognition_display(self, faces_info):
        """Legacy method - now only handles successful attendances"""
        # This is called continuously but we only care about successful check-ins
        # Actual attendance marking is handled by add_successful_attendance
        pass


class StudentTableWidget(QTableWidget):
    """Custom table widget for student list with hover highlighting"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        
        self.setColumnCount(4)
        self.setHorizontalHeaderLabels(['Student ID', 'Full Name', 'Class', 'Status'])
        
        header = self.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.Fixed)
        header.setSectionResizeMode(1, QHeaderView.Stretch)
        header.setSectionResizeMode(2, QHeaderView.Fixed)
        header.setSectionResizeMode(3, QHeaderView.Fixed)
        
        self.setColumnWidth(0, 100)
        self.setColumnWidth(2, 80)
        self.setColumnWidth(3, 90)
        
        self.verticalHeader().setSectionResizeMode(QHeaderView.Fixed)
        self.verticalHeader().setDefaultSectionSize(32)
        self.verticalHeader().setVisible(False)
        
        self.setSelectionMode(QTableWidget.NoSelection)
        self.setAlternatingRowColors(False)
        self.setEditTriggers(QTableWidget.NoEditTriggers)
        
        # Enable mouse tracking for hover
        self.setMouseTracking(True)
        
        # Enable sorting
        self.setSortingEnabled(True)
        header.setSectionsClickable(True)
        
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
                background-color: #3d3d6a;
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
    
    def populate(self, students, attended_set):
        """Populate table with student data"""
        self.setSortingEnabled(False)
        self.setRowCount(0)
        
        for student in students:
            mssv, full_name, class_name, email, gender = student
            status = 'Attended' if mssv in attended_set else 'Not attended'
            
            row = self.rowCount()
            self.insertRow(row)
            
            self.setItem(row, 0, QTableWidgetItem(mssv))
            self.setItem(row, 1, QTableWidgetItem(full_name))
            self.setItem(row, 2, QTableWidgetItem(class_name))
            
            status_item = QTableWidgetItem(status)
            if mssv in attended_set:
                status_item.setBackground(QColor('#81c784'))
                status_item.setForeground(QColor('#000000'))
            
            self.setItem(row, 3, status_item)
        
        self.setSortingEnabled(True)


class HistoryTableWidget(QTableWidget):
    """Custom table widget for attendance history with hover and better info display"""
    
    image_hover = Signal(str, int, int)
    image_leave = Signal()
    image_clicked = Signal(str)
    
    def __init__(self, parent=None):
        super().__init__(parent)
        
        self.image_paths = {}
        
        self.setColumnCount(9)
        self.setHorizontalHeaderLabels([
            'No.', 'Student ID', 'Full Name', 'Class', 'Email', 
            'Subject', 'Time', 'Confidence (%)', 'View'
        ])
        
        header = self.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.Interactive)
        
        self.setColumnWidth(0, 40)
        self.setColumnWidth(1, 90)
        self.setColumnWidth(2, 140)
        self.setColumnWidth(3, 80)
        self.setColumnWidth(4, 180)
        self.setColumnWidth(5, 150)
        self.setColumnWidth(6, 140)
        self.setColumnWidth(7, 90)
        self.setColumnWidth(8, 60)
        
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
                background-color: #e53935;
                color: white;
            }
            QHeaderView::section {
                background-color: #1a1a2e;
                color: #e0e0e0;
                padding: 6px;
                border: none;
                border-bottom: 2px solid #e53935;
                font-weight: bold;
            }
            QScrollBar:vertical {
                background-color: #1a1a2e;
                width: 12px;
                margin: 0;
            }
            QScrollBar::handle:vertical {
                background-color: #4a4a6a;
                border-radius: 6px;
                min-height: 20px;
            }
            QScrollBar::handle:vertical:hover {
                background-color: #5a5a7a;
            }
            QScrollBar:horizontal {
                background-color: #1a1a2e;
                height: 12px;
                margin: 0;
            }
            QScrollBar::handle:horizontal {
                background-color: #4a4a6a;
                border-radius: 6px;
                min-width: 20px;
            }
        """)
        
        # Connect double click for view
        self.cellDoubleClicked.connect(self.on_cell_double_clicked)
    
    def populate(self, records):
        """Populate table with attendance records"""
        self.setRowCount(0)
        self.image_paths.clear()
        
        for idx, record in enumerate(records, 1):
            row = self.rowCount()
            self.insertRow(row)
            
            # record: (id, mssv, name, class, email, subject, time, confidence, image_path)
            self.setItem(row, 0, QTableWidgetItem(str(idx)))
            self.setItem(row, 1, QTableWidgetItem(str(record[1])))
            self.setItem(row, 2, QTableWidgetItem(str(record[2])))
            self.setItem(row, 3, QTableWidgetItem(str(record[3]) if record[3] else ""))
            self.setItem(row, 4, QTableWidgetItem(str(record[4]) if record[4] else ""))
            self.setItem(row, 5, QTableWidgetItem(str(record[5]) if record[5] else ""))
            self.setItem(row, 6, QTableWidgetItem(str(record[6])))
            self.setItem(row, 7, QTableWidgetItem(str(record[7]) if record[7] else ""))
            
            image_path = record[8] if len(record) > 8 else ""
            if image_path and os.path.exists(str(image_path)):
                view_item = QTableWidgetItem("View")
                view_item.setForeground(QColor('#81c784'))
                view_item.setTextAlignment(Qt.AlignCenter)
                self.setItem(row, 8, view_item)
                self.image_paths[idx] = image_path
            else:
                self.setItem(row, 8, QTableWidgetItem(""))
    
    def on_cell_double_clicked(self, row, column):
        """Handle double click on cells"""
        if column == 8:  # View column
            idx_item = self.item(row, 0)
            if idx_item:
                idx = int(idx_item.text())
                if idx in self.image_paths:
                    self.image_clicked.emit(self.image_paths[idx])


class CalendarPopup(QDialog):
    """Calendar popup dialog"""
    
    date_selected = Signal(str)
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Select date")
        self.setFixedSize(300, 250)
        self.setWindowFlags(Qt.Popup)
        
        layout = QVBoxLayout(self)
        
        self.calendar = QCalendarWidget()
        self.calendar.setGridVisible(True)
        layout.addWidget(self.calendar)
        
        btn_layout = QHBoxLayout()
        
        select_btn = QPushButton("Select")
        select_btn.clicked.connect(self.on_select)
        btn_layout.addWidget(select_btn)
        
        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(cancel_btn)
        
        layout.addLayout(btn_layout)
    
    def on_select(self):
        """Handle date selection"""
        date = self.calendar.selectedDate()
        self.date_selected.emit(date.toString("yyyy-MM-dd"))
        self.accept()


class AddSubjectDialog(QDialog):
    """Dialog for adding a new subject"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Add Subject")
        self.setFixedSize(400, 200)
        
        layout = QFormLayout(self)
        
        self.code_edit = QLineEdit()
        layout.addRow("Subject code:", self.code_edit)
        
        self.name_edit = QLineEdit()
        layout.addRow("Subject name:", self.name_edit)
        
        self.desc_edit = QLineEdit()
        layout.addRow("Description:", self.desc_edit)
        
        btn_layout = QHBoxLayout()
        
        save_btn = QPushButton("Save")
        save_btn.clicked.connect(self.accept)
        btn_layout.addWidget(save_btn)
        
        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(cancel_btn)
        
        layout.addRow(btn_layout)
    
    def get_data(self):
        """Get the entered data"""
        return {
            'code': self.code_edit.text().strip(),
            'name': self.name_edit.text().strip(),
            'description': self.desc_edit.text().strip()
        }


class EditSubjectDialog(QDialog):
    """Dialog for editing a subject"""
    
    def __init__(self, subject_info, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Edit Subject")
        self.setFixedSize(400, 200)
        
        layout = QFormLayout(self)
        
        code_label = QLabel(subject_info[0])
        code_label.setFont(QFont("Arial", 10, QFont.Bold))
        layout.addRow("Subject code:", code_label)
        
        self.name_edit = QLineEdit(subject_info[1])
        layout.addRow("Subject name:", self.name_edit)
        
        self.desc_edit = QLineEdit(subject_info[2] or '')
        layout.addRow("Description:", self.desc_edit)
        
        btn_layout = QHBoxLayout()
        
        save_btn = QPushButton("Save")
        save_btn.clicked.connect(self.accept)
        btn_layout.addWidget(save_btn)
        
        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(cancel_btn)
        
        layout.addRow(btn_layout)
    
    def get_data(self):
        """Get the entered data"""
        return {
            'name': self.name_edit.text().strip(),
            'description': self.desc_edit.text().strip()
        }


class ViewSubjectsDialog(QDialog):
    """Dialog for viewing all subjects with Edit/Delete functionality"""
    
    subjects_modified = Signal()
    
    def __init__(self, db_manager, parent=None):
        super().__init__(parent)
        self.db_manager = db_manager
        self.setWindowTitle("Subject List")
        self.setMinimumSize(600, 400)
        
        layout = QVBoxLayout(self)
        
        # Search frame
        search_layout = QHBoxLayout()
        search_layout.addWidget(QLabel("Search:"))
        
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Search by code or name...")
        self.search_edit.textChanged.connect(self.update_list)
        search_layout.addWidget(self.search_edit)
        search_layout.addStretch()
        
        layout.addLayout(search_layout)
        
        # Subject table
        self.table = QTableWidget()
        self.table.setColumnCount(3)
        self.table.setHorizontalHeaderLabels(['Subject Code', 'Subject Name', 'Description'])
        
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.Fixed)
        header.setSectionResizeMode(1, QHeaderView.Stretch)
        header.setSectionResizeMode(2, QHeaderView.Stretch)
        self.table.setColumnWidth(0, 120)
        
        self.table.setSortingEnabled(True)
        header.setSectionsClickable(True)
        
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setSelectionMode(QTableWidget.SingleSelection)
        self.table.setAlternatingRowColors(False)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setMouseTracking(True)

        # Hiển thị đủ nội dung (không cắt bằng "...") và cho phép xuống dòng
        self.table.setWordWrap(True)
        self.table.setTextElideMode(Qt.ElideNone)
        
        # Tự tăng chiều cao dòng theo nội dung
        self.table.verticalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        
        self.table.setStyleSheet("""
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
                background-color: #e53935;
                color: white;
            }
            QTableWidget::item:selected {
                background-color: #c62828;
                color: white;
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
        
        layout.addWidget(self.table)
        
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        
        edit_btn = QPushButton("Edit selected")
        edit_btn.setStyleSheet(StyleSheet.WARNING_BUTTON)
        edit_btn.clicked.connect(self.edit_selected_subject)
        btn_layout.addWidget(edit_btn)
        
        delete_btn = QPushButton("Delete selected")
        delete_btn.setStyleSheet(StyleSheet.DANGER_BUTTON)
        delete_btn.clicked.connect(self.delete_selected_subject)
        btn_layout.addWidget(delete_btn)
        
        close_btn = QPushButton("Close")
        close_btn.clicked.connect(self.accept)
        btn_layout.addWidget(close_btn)
        
        btn_layout.addStretch()
        
        layout.addLayout(btn_layout)
        
        self.update_list()
    
    def update_list(self):
        """Update the subject list"""
        self.table.setSortingEnabled(False)
        self.table.setRowCount(0)
        
        search = self.search_edit.text().lower()
        subjects = self.db_manager.get_all_subjects()
        
        for subject in subjects:
            code, name, desc = subject
            if not search or search in code.lower() or search in name.lower():
                row = self.table.rowCount()
                self.table.insertRow(row)
                code_item = QTableWidgetItem(code)
                code_item.setToolTip(code)
                self.table.setItem(row, 0, code_item)

                name_item = QTableWidgetItem(name)
                name_item.setToolTip(name)
                self.table.setItem(row, 1, name_item)

                desc_text = desc or ''
                desc_item = QTableWidgetItem(desc_text)
                desc_item.setToolTip(desc_text)
                self.table.setItem(row, 2, desc_item)

        # Đảm bảo chiều cao dòng vừa nội dung sau khi nạp
        self.table.resizeRowsToContents()
        
        self.table.setSortingEnabled(True)
    
    def edit_selected_subject(self):
        """Edit the selected subject"""
        selected_rows = self.table.selectedItems()
        if not selected_rows:
            QMessageBox.warning(self, "Warning", "Please select a subject to edit!")
            return
        
        row = self.table.currentRow()
        subject_code = self.table.item(row, 0).text()
        subject_name = self.table.item(row, 1).text()
        subject_desc = self.table.item(row, 2).text() if self.table.item(row, 2) else ''
        
        subject_info = (subject_code, subject_name, subject_desc)
        
        dialog = EditSubjectDialog(subject_info, self)
        if dialog.exec() == QDialog.Accepted:
            data = dialog.get_data()
            if not data['name']:
                QMessageBox.warning(self, "Warning", "Please enter subject name!")
                return
            
            self.db_manager.update_subject(subject_code, data['name'], data['description'])
            QMessageBox.information(self, "Success", "Subject updated successfully!")
            self.update_list()
            self.subjects_modified.emit()
    
    def delete_selected_subject(self):
        """Delete the selected subject"""
        selected_rows = self.table.selectedItems()
        if not selected_rows:
            QMessageBox.warning(self, "Warning", "Please select a subject to delete!")
            return
        
        row = self.table.currentRow()
        subject_code = self.table.item(row, 0).text()
        subject_name = self.table.item(row, 1).text()
        
        reply = QMessageBox.question(
            self, "Confirm delete",
            f"Are you sure you want to delete '{subject_name}' ({subject_code})?",
            QMessageBox.Yes | QMessageBox.No
        )
        
        if reply == QMessageBox.Yes:
            self.db_manager.delete_subject(subject_code)
            QMessageBox.information(self, "Success", "Subject deleted successfully!")
            self.update_list()
            self.subjects_modified.emit()


class ImageViewerDialog(QDialog):
    """Dialog for viewing attendance images - improved sizing"""
    
    def __init__(self, image_path, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Attendance photo - {os.path.basename(image_path)}")
        
        layout = QVBoxLayout(self)
        
        # Load and display image
        img = cv2.imread(image_path)
        if img is not None:
            img_rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
            h, w = img_rgb.shape[:2]
            
            max_w, max_h = 1000, 750
            scale = min(max_w / w, max_h / h, 1.0)
            new_w, new_h = int(w * scale), int(h * scale)
            
            img_resized = cv2.resize(img_rgb, (new_w, new_h), interpolation=cv2.INTER_LINEAR)
            
            qt_image = QImage(img_resized.data, new_w, new_h, new_w * 3, QImage.Format_RGB888)
            pixmap = QPixmap.fromImage(qt_image)
            
            image_label = QLabel()
            image_label.setPixmap(pixmap)
            image_label.setAlignment(Qt.AlignCenter)
            layout.addWidget(image_label)
            
            self.resize(new_w + 40, new_h + 80)
        else:
            error_label = QLabel("Cannot load image")
            error_label.setFont(QFont("Arial", 14))
            layout.addWidget(error_label)
        
        close_btn = QPushButton("Close")
        close_btn.clicked.connect(self.accept)
        layout.addWidget(close_btn, alignment=Qt.AlignCenter)


class CheckInTab(QWidget):
    """Check-in and Management Tab"""
    
    def __init__(self, db_manager, face_system, start_callback, stop_callback, reset_callback, parent=None):
        super().__init__(parent)
        self.db_manager = db_manager
        self.face_system = face_system
        self.start_camera_callback = start_callback
        self.stop_camera_callback = stop_callback
        self.reset_camera_callback = reset_callback
        
        self.camera_active = False
        self.last_attended_subject = None
        
        # Danh sách sinh viên từ API của lớp hiện tại
        self.current_class_students = []  # List[Dict] từ API
        self.current_class_info = None  # Thông tin lớp hiện tại
        
        self.setup_ui()
    
    def setup_ui(self):
        """Setup the check-in tab UI"""
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(5, 5, 5, 5)
        
        # Control panel
        control_frame = QFrame()
        control_frame.setStyleSheet("background-color: #2d2d4a; border-radius: 4px; padding: 5px;")
        control_layout = QHBoxLayout(control_frame)
        
        # Subject selection
        control_layout.addWidget(QLabel("Select subject:"))
        
        self.subject_combo = QComboBox()
        self.subject_combo.setMinimumWidth(250)
        self.subject_combo.currentTextChanged.connect(self.on_subject_changed)
        control_layout.addWidget(self.subject_combo)
        
        # Separator
        sep1 = QFrame()
        sep1.setFrameShape(QFrame.VLine)
        sep1.setStyleSheet("color: #606080;")
        control_layout.addWidget(sep1)
        
        # Camera buttons
        self.start_btn = QPushButton("Start camera")
        self.start_btn.clicked.connect(self.toggle_camera)
        control_layout.addWidget(self.start_btn)
        
        self.stop_btn = QPushButton("Stop camera")
        self.stop_btn.setEnabled(False)
        self.stop_btn.clicked.connect(self.stop_camera)
        control_layout.addWidget(self.stop_btn)
        
        sep2 = QFrame()
        sep2.setFrameShape(QFrame.VLine)
        sep2.setStyleSheet("color: #606080;")
        control_layout.addWidget(sep2)
        
        reset_btn = QPushButton("Reset camera")
        reset_btn.clicked.connect(self.reset_camera)
        control_layout.addWidget(reset_btn)
        
        control_layout.addStretch()
        
        main_layout.addWidget(control_frame)
        
        # Main content with splitter
        content_splitter = QSplitter(Qt.Horizontal)
        
        # Left side - Camera and Recognition
        left_widget = QWidget()
        left_layout = QVBoxLayout(left_widget)
        left_layout.setContentsMargins(0, 0, 0, 0)
        
        # Camera group
        camera_group = QGroupBox("Camera View")
        camera_layout = QVBoxLayout(camera_group)
        
        self.camera_widget = CameraWidget()
        camera_layout.addWidget(self.camera_widget)
        
        left_layout.addWidget(camera_group, stretch=1)
        
        info_group = QGroupBox("Attendance Info")
        info_layout = QVBoxLayout(info_group)
        info_layout.setContentsMargins(5, 5, 5, 5)
        
        self.recognition_widget = RecognitionInfoWidget()
        info_layout.addWidget(self.recognition_widget)
        
        left_layout.addWidget(info_group)
        
        content_splitter.addWidget(left_widget)
        
        # Right side - Student List and Subject Management
        right_widget = QWidget()
        right_widget.setMinimumWidth(350)  # Minimum width, có thể mở rộng
        right_layout = QVBoxLayout(right_widget)
        right_layout.setContentsMargins(0, 0, 0, 0)
        
        # Student List group
        student_group = QGroupBox("Student List")
        student_layout = QVBoxLayout(student_group)
        
        # Search and filter toolbar
        search_frame = QFrame()
        search_frame.setStyleSheet("background-color: #2d2d4a; border-radius: 4px; padding: 5px;")
        search_layout = QHBoxLayout(search_frame)
        
        search_layout.addWidget(QLabel("Search:"))
        self.search_edit = QLineEdit()
        self.search_edit.setFixedWidth(100)
        self.search_edit.textChanged.connect(self.refresh_student_list)
        search_layout.addWidget(self.search_edit)
        
        search_layout.addWidget(QLabel("Class:"))
        self.class_filter_combo = QComboBox()
        self.class_filter_combo.setFixedWidth(90)
        self.class_filter_combo.currentTextChanged.connect(self.refresh_student_list)
        search_layout.addWidget(self.class_filter_combo)
        
        import_btn = QPushButton("Import")
        import_btn.clicked.connect(self.import_students)
        search_layout.addWidget(import_btn)
        
        search_layout.addStretch()
        
        student_layout.addWidget(search_frame)
        
        # Student table
        self.student_table = StudentTableWidget()
        student_layout.addWidget(self.student_table)
        
        right_layout.addWidget(student_group)
        
        # Subject Management group
        subject_group = QGroupBox("Subject Management")
        subject_btn_layout = QHBoxLayout(subject_group)
        subject_btn_layout.addStretch()
        
        view_subj_btn = QPushButton("View subjects")
        view_subj_btn.clicked.connect(self.view_subjects)
        subject_btn_layout.addWidget(view_subj_btn)
        
        add_subj_btn = QPushButton("Add subject")
        add_subj_btn.clicked.connect(self.add_subject)
        subject_btn_layout.addWidget(add_subj_btn)
        
        subject_btn_layout.addStretch()
        
        right_layout.addWidget(subject_group)
        
        content_splitter.addWidget(right_widget)
        
        # Set splitter để chia 50-50
        content_splitter.setSizes([500, 500])
        content_splitter.setStretchFactor(0, 1)  # Left side stretch
        content_splitter.setStretchFactor(1, 1)  # Right side stretch
        
        main_layout.addWidget(content_splitter)
        
        # Initialize data
        self.refresh_subjects()
        self.refresh_class_filter()
        self.refresh_student_list()
    
    def on_subject_changed(self, subject):
        """Handle subject selection change"""
        if not subject:
            return
        
        if self.last_attended_subject and self.last_attended_subject != subject:
            if self.camera_active:
                QMessageBox.warning(
                    self, 
                    "Reset required", 
                    "Please reset the camera before changing subject after attendance."
                )
                # Revert to last subject
                index = self.subject_combo.findText(self.last_attended_subject)
                if index >= 0:
                    self.subject_combo.blockSignals(True)
                    self.subject_combo.setCurrentIndex(index)
                    self.subject_combo.blockSignals(False)
                return
            else:
                # Camera not active, allow change but require reset
                self.recognition_widget.reset()
                self.last_attended_subject = None
        
        if '(' in subject:
            subject_code = subject.split('(')[1].replace(')', '').strip()
            subject_name = subject.split('(')[0].strip()
        else:
            subject_code = subject
            subject_name = subject
        
        if hasattr(self.face_system, 'current_subject_code'):
            self.face_system.current_subject_code = subject_code

        # TVU integration mode: attendance status must come from the current history session,
        # not from the legacy subject-based database (which can contain old records and cause false ticks).
        if hasattr(self.face_system, 'history_db') and self.face_system.history_db:
            try:
                self.face_system.load_attended_today()
            except Exception:
                pass
        else:
            attended_set = self.db_manager.get_attended_today(subject_code)
            if hasattr(self.face_system, 'attended_today'):
                self.face_system.attended_today = attended_set
        
        # Update recognition widget subject
        self.recognition_widget.set_current_subject(subject_name)
        
        self.refresh_student_list()
    
    def toggle_camera(self):
        """Toggle camera on/off"""
        if not self.camera_active:
            subject = self.subject_combo.currentText()
            if not subject:
                QMessageBox.warning(self, "Warning", "Please select a subject first!")
                return
            
            self.camera_active = True
            self.start_btn.setEnabled(False)
            self.stop_btn.setEnabled(True)
            self.subject_combo.setEnabled(False)
            
            self.start_camera_callback(subject)
    
    def stop_camera(self):
        """Stop the camera"""
        self.camera_active = False
        self.start_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        if not self.last_attended_subject:
            self.subject_combo.setEnabled(True)
        self.stop_camera_callback()
        
        self.camera_widget.show_camera_off()
    
    def reset_camera(self):
        """Reset camera and clear all recognition info"""
        if self.camera_active:
            self.stop_camera()
        
        self.recognition_widget.reset()
        self.camera_widget.show_camera_off()
        self.last_attended_subject = None
        self.subject_combo.setEnabled(True)
        
        if self.reset_camera_callback:
            self.reset_camera_callback()
    
    def update_camera_frame(self, frame):
        """Update camera display"""
        self.camera_widget.update_frame(frame)
    
    def update_recognition_info(self, faces_info):
        """Update recognition information - now only for display"""
        # Legacy compatibility - actual attendance shown via add_successful_attendance
        pass
    
    def add_successful_attendance(self, name, mssv, confidence, subject_name):
        """Add successful attendance to display"""
        self.recognition_widget.add_successful_attendance(name, mssv, confidence, subject_name)
        self.last_attended_subject = self.subject_combo.currentText()
        self.subject_combo.setEnabled(False)
    
    def refresh_subjects(self):
        """Refresh subject dropdown"""
        subjects = self.db_manager.get_all_subjects()
        self.subject_combo.clear()
        for s in subjects:
            self.subject_combo.addItem(f"{s[1]} ({s[0]})")
    
    def refresh_class_filter(self):
        """Refresh class filter dropdown"""
        classes = self.db_manager.get_all_classes()
        self.class_filter_combo.clear()
        self.class_filter_combo.addItem("All")
        for c in classes:
            self.class_filter_combo.addItem(c)
    
    def refresh_student_list(self):
        """Refresh the student list - ưu tiên dùng danh sách sinh viên từ API"""
        search_query = self.search_edit.text().strip().lower()
        
        # Nếu có danh sách sinh viên từ API, dùng nó
        if self.current_class_students:
            # Convert API format sang format hiển thị: (mssv, full_name, class_name, email, gender)
            students = []
            for sv in self.current_class_students:
                ma_sv = sv.get('ma_sinh_vien', '')
                ho_ten = f"{sv.get('ho_lot', '')} {sv.get('ten', '')}".strip()
                lop = sv.get('ma_lop', '')
                email = sv.get('e_mail', '')
                gender = ''  # API không có gender
                
                # Apply search filter
                if search_query:
                    if search_query not in ma_sv.lower() and search_query not in ho_ten.lower():
                        continue
                
                students.append((ma_sv, ho_ten, lop, email, gender))
        else:
            # Fallback: lấy từ database cũ
            class_filter = self.class_filter_combo.currentText()
            students = self.db_manager.get_all_students(
                class_filter=class_filter if class_filter != 'All' else None,
                search_query=search_query if search_query else None
            )
        
        # Lấy danh sách đã điểm danh
        # - Nếu đang hiển thị danh sách SV từ TVU API (current_class_students), status phải dựa trên history_db phiên hiện tại.
        # - Không dùng fallback legacy subject-based DB vì có thể gây tick sai.
        attended_set = set()
        if self.current_class_students:
            if self.face_system and hasattr(self.face_system, 'attended_today'):
                attended_set = self.face_system.attended_today
            else:
                attended_set = set()
        else:
            if hasattr(self, 'face_system') and self.face_system and hasattr(self.face_system, 'attended_today'):
                attended_set = self.face_system.attended_today
            else:
                # Fallback: từ database cũ
                subject = self.subject_combo.currentText()
                if subject:
                    if '(' in subject:
                        subject_code = subject.split('(')[1].replace(')', '').strip()
                    else:
                        subject_code = subject
                    attended_set = self.db_manager.get_attended_today(subject_code)
        
        self.student_table.populate(students, attended_set)
    
    def import_students(self):
        """Import students from CSV/Excel file"""
        filepath, _ = QFileDialog.getOpenFileName(
            self,
            "Select student list file",
            "",
            "CSV Files (*.csv);;Excel Files (*.xlsx);;All Files (*.*)"
        )
        
        if filepath:
            success, message = self.db_manager.import_students_from_file(filepath)
            if success:
                QMessageBox.information(self, "Success", message)
                self.refresh_student_list()
                self.refresh_class_filter()
            else:
                QMessageBox.critical(self, "Error", f"Import failed: {message}")
    
    def view_subjects(self):
        """View all subjects"""
        dialog = ViewSubjectsDialog(self.db_manager, self)
        dialog.subjects_modified.connect(self.refresh_subjects)
        dialog.exec()
    
    def add_subject(self):
        """Add a new subject"""
        dialog = AddSubjectDialog(self)
        if dialog.exec() == QDialog.Accepted:
            data = dialog.get_data()
            if not data['code'] or not data['name']:
                QMessageBox.warning(self, "Warning", "Please fill in all required fields!")
                return
            
            if self.db_manager.add_subject(data['code'], data['name'], data['description']):
                QMessageBox.information(self, "Success", "Subject added successfully!")
                self.refresh_subjects()
            else:
                QMessageBox.critical(self, "Error", "Subject code already exists!")
    
    def set_class_students(self, students_list, class_info=None):
        """
        Set danh sách sinh viên từ API cho lớp hiện tại
        
        Args:
            students_list: List[Dict] - danh sách sinh viên từ API
            class_info: Dict - thông tin lớp học
        """
        self.current_class_students = students_list or []
        self.current_class_info = class_info
        
        # Refresh để hiển thị danh sách mới
        self.refresh_student_list()
        
        print(f"OK: Da set {len(self.current_class_students)} sinh vien cho lop")


class HistoryTab(QWidget):
    """Attendance History Tab"""
    
    def __init__(self, db_manager, parent=None):
        super().__init__(parent)
        self.db_manager = db_manager
        from src.attendance_history_db import get_history_db
        self.history_db = get_history_db()
        self.sessions = []  # List[Dict] from history_db.list_saved_sessions
        
        self.setup_ui()
    
    def setup_ui(self):
        """Setup the history tab UI"""
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(5, 5, 5, 5)

        top_frame = QFrame()
        top_frame.setStyleSheet("background-color: #2d2d4a; border-radius: 4px; padding: 5px;")
        top_frame.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        top_frame.setMaximumHeight(60)
        top_layout = QHBoxLayout(top_frame)
        top_layout.addWidget(QLabel("Attendance session:"))

        refresh_btn = QPushButton("Refresh")
        refresh_btn.clicked.connect(self.load_sessions)
        top_layout.addWidget(refresh_btn)
        top_layout.addStretch()
        main_layout.addWidget(top_frame, 0)

        splitter = QSplitter(Qt.Horizontal)
        splitter.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

        # Left: sessions list
        left_frame = QFrame()
        left_layout = QVBoxLayout(left_frame)
        left_layout.setContentsMargins(0, 0, 0, 0)

        self.sessions_list = QListWidget()
        self.sessions_list.setMinimumWidth(320)
        self.sessions_list.currentRowChanged.connect(self.on_session_selected)
        left_layout.addWidget(self.sessions_list)
        splitter.addWidget(left_frame)

        # Right: history table (attended students)
        self.history_table = HistoryTableWidget()
        self.history_table.image_clicked.connect(self.open_image_viewer)
        splitter.addWidget(self.history_table)

        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 3)
        main_layout.addWidget(splitter, 1)

        self.load_sessions()
    
    def load_sessions(self):
        """Load all saved attendance sessions from attendance_history/*.db"""
        self.sessions = self.history_db.list_saved_sessions()
        self.sessions_list.clear()

        for s in self.sessions:
            ten_mon = s.get('ten_mon') or ''
            ngay = s.get('ngay_hoc') or ''
            ma_mon = s.get('ma_mon') or ''
            ma_nhom = s.get('ma_nhom') or ''
            ma_lop = s.get('ma_lop') or ''
            display = f"{ngay} | {ma_lop} | {ma_mon}-{ma_nhom} | {ten_mon}".strip()
            self.sessions_list.addItem(display)

        if self.sessions:
            self.sessions_list.setCurrentRow(0)
        else:
            self.history_table.populate([])

    def update_filters(self):
        """Legacy compatibility: previously updated filter dropdowns.

        The new History UI is session-based, so this refreshes the sessions list.
        """
        self.load_sessions()

    def refresh_history(self):
        """Legacy compatibility: previously refreshed filtered history table.

        The new History UI shows records for the selected session.
        """
        row = self.sessions_list.currentRow()
        if row < 0:
            self.load_sessions()
            return
        self.on_session_selected(row)

    def on_session_selected(self, row: int):
        """When user selects a session, show attended students for that session."""
        if row < 0 or row >= len(self.sessions):
            self.history_table.populate([])
            return

        db_path = self.sessions[row].get('db_path')
        records = self.history_db.get_attended_records_from_db(db_path)
        self.history_table.populate(records)
    
    def open_image_viewer(self, image_path):
        """Open image in viewer dialog"""
        dialog = ImageViewerDialog(image_path, self)
        dialog.exec()


class AttendanceGUI(QMainWindow):
    """Main Application Window"""
    
    def __init__(self, db_manager, face_system, start_camera_callback,
                 stop_camera_callback, reset_camera_callback):
        super().__init__()
        
        self.db_manager = db_manager
        self.face_system = face_system
        self.start_camera_callback = start_camera_callback
        self.stop_camera_callback = stop_camera_callback
        self.reset_camera_callback = reset_camera_callback
        
        self.setup_ui()
    
    def setup_ui(self):
        """Setup the main UI"""
        self.setWindowTitle("Face Recognition Attendance System")
        self.setMinimumSize(1100, 650)
        self.setStyleSheet(StyleSheet.MAIN_STYLE)
        
        # Central widget
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        main_layout = QVBoxLayout(central_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)
        
        # Header
        header = HeaderWidget()
        main_layout.addWidget(header)
        
        # Tab widget
        self.tab_widget = QTabWidget()
        self.tab_widget.setContentsMargins(10, 10, 10, 10)
        
        # Check-in tab
        self.checkin_tab = CheckInTab(
            self.db_manager,
            self.face_system,
            self.start_camera_callback,
            self.stop_camera_callback,
            self.reset_camera_callback
        )
        self.tab_widget.addTab(self.checkin_tab, "  Attendance & Management  ")
        
        # History tab
        self.history_tab = HistoryTab(self.db_manager)
        self.tab_widget.addTab(self.history_tab, "  Attendance History  ")
        
        # Tab change handler
        self.tab_widget.currentChanged.connect(self.on_tab_changed)
        
        main_layout.addWidget(self.tab_widget)
    
    def on_tab_changed(self, index):
        """Handle tab change"""
        if index == 0:  # Check-in tab
            self.checkin_tab.refresh_student_list()
        elif index == 1:  # History tab
            self.history_tab.update_filters()
            self.history_tab.refresh_history()
    
    def update_camera_frame(self, frame):
        """Update camera frame from external source"""
        self.checkin_tab.update_camera_frame(frame)
    
    def update_recognition_info(self, faces_info):
        """Update recognition info from external source"""
        self.checkin_tab.update_recognition_info(faces_info)
    
    def add_successful_attendance(self, name, mssv, confidence, subject_name):
        """Add successful attendance record to display"""
        self.checkin_tab.add_successful_attendance(name, mssv, confidence, subject_name)
    
    def refresh_student_list(self):
        """Refresh student list"""
        self.checkin_tab.refresh_student_list()
    
    def refresh_history(self):
        """Refresh history"""
        self.history_tab.refresh_history()
    
    def refresh_subjects(self):
        """Refresh subjects in all tabs"""
        self.checkin_tab.refresh_subjects()
        self.history_tab.update_filters()
    
    def update_history_filters(self):
        """Update history filters"""
        self.history_tab.update_filters()


def create_app(db_manager, face_system, start_callback, stop_callback, reset_callback):
    """Factory function to create the application"""
    app = QApplication.instance()
    if app is None:
        app = QApplication(sys.argv)
    
    window = AttendanceGUI(
        db_manager,
        face_system,
        start_callback,
        stop_callback,
        reset_callback
    )
    
    return app, window
