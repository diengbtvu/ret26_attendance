"""TVU Login Widget for Teacher Authentication."""

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QLineEdit, QMessageBox, QFrame, QGroupBox, QCheckBox
)
from PySide6.QtCore import Qt, Signal, QThread, QSettings
from PySide6.QtGui import QFont
from src.tvu_schedule_api import TVUScheduleAPI
from src.attendance_system import AttendanceSystem


class LoginWorker(QThread):
    """Worker thread for login to avoid blocking UI"""
    
    login_success = Signal(dict)  # teacher_info
    login_failed = Signal(str)  # error message
    
    def __init__(self, username, password):
        super().__init__()
        self.username = username
        self.password = password
    
    def run(self):
        """Perform login in background"""
        try:
            api = TVUScheduleAPI()
            success, message = api.login(self.username, self.password)
            
            if success:
                teacher_info = {
                    'username': self.username,
                    'password': self.password,
                    'name': api.user_info.get('name', 'Unknown'),
                    'bearer_token': api.bearer_token if hasattr(api, 'bearer_token') else None
                }
                self.login_success.emit(teacher_info)
            else:
                self.login_failed.emit(message)
        except Exception as e:
            self.login_failed.emit(f"Login error: {str(e)}")


class TVULoginWidget(QWidget):
    """Login widget for TVU teacher authentication"""
    
    login_successful = Signal(dict)  # Emits teacher_info on successful login
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.login_worker = None
        self.settings = QSettings("TVU", "AttendanceSystem")
        self.setup_ui()
        self._load_saved_credentials()
    
    def setup_ui(self):
        """Setup the login UI"""
        main_layout = QVBoxLayout(self)
        main_layout.setAlignment(Qt.AlignCenter)
        
        # Login card
        login_card = QFrame()
        login_card.setStyleSheet("""
            QFrame {
                background-color: #2d2d4a;
                border: 2px solid #e53935;
                border-radius: 10px;
                padding: 15px;
            }
        """)
        login_card.setFixedWidth(380)
        
        card_layout = QVBoxLayout(login_card)
        card_layout.setSpacing(12)
        
        # Title
        title = QLabel("TVU TEACHER LOGIN")
        title.setFont(QFont("Arial", 14, QFont.Bold))
        title.setStyleSheet("color: #e53935; border: none; padding: 8px;")
        title.setAlignment(Qt.AlignCenter)
        card_layout.addWidget(title)
        
        # Subtitle
        subtitle = QLabel("Login with your TVU account to use the attendance system")
        subtitle.setFont(QFont("Arial", 9))
        subtitle.setStyleSheet("color: #b0b0b0; border: none;")
        subtitle.setAlignment(Qt.AlignCenter)
        subtitle.setWordWrap(True)
        card_layout.addWidget(subtitle)
        
        # Spacer
        card_layout.addSpacing(10)
        
        # Username field
        username_group = QGroupBox("Username (Teacher ID)")
        username_group.setStyleSheet("border: none; padding: 0px;")
        username_layout = QVBoxLayout(username_group)
        username_layout.setContentsMargins(0, 5, 0, 0)
        
        self.username_edit = QLineEdit()
        self.username_edit.setPlaceholderText("Enter teacher ID (e.g., 00253)")
        self.username_edit.setStyleSheet("""
            QLineEdit {
                padding: 12px;
                border: 2px solid #4a4a6a;
                border-radius: 6px;
                background-color: #1a1a2e;
                color: #e0e0e0;
                font-size: 13px;
            }
            QLineEdit:focus {
                border-color: #e53935;
            }
        """)
        username_layout.addWidget(self.username_edit)
        card_layout.addWidget(username_group)
        
        # Password field
        password_group = QGroupBox("Password")
        password_group.setStyleSheet("border: none; padding: 0px;")
        password_layout = QVBoxLayout(password_group)
        password_layout.setContentsMargins(0, 5, 0, 0)
        
        self.password_edit = QLineEdit()
        self.password_edit.setPlaceholderText("Enter password")
        self.password_edit.setEchoMode(QLineEdit.Password)
        self.password_edit.setStyleSheet("""
            QLineEdit {
                padding: 12px;
                border: 2px solid #4a4a6a;
                border-radius: 6px;
                background-color: #1a1a2e;
                color: #e0e0e0;
                font-size: 13px;
            }
            QLineEdit:focus {
                border-color: #e53935;
            }
        """)
        self.password_edit.returnPressed.connect(self.on_login_clicked)
        password_layout.addWidget(self.password_edit)
        card_layout.addWidget(password_group)
        
        # Remember password checkbox
        self.remember_checkbox = QCheckBox("Remember password")
        self.remember_checkbox.setFont(QFont("Arial", 10))
        self.remember_checkbox.setStyleSheet("""
            QCheckBox {
                color: #b0b0b0;
                spacing: 8px;
                border: none;
                padding: 5px 0px;
            }
            QCheckBox::indicator {
                width: 18px;
                height: 18px;
                border: 2px solid #4a4a6a;
                border-radius: 4px;
                background-color: #1a1a2e;
            }
            QCheckBox::indicator:hover {
                border-color: #e53935;
            }
            QCheckBox::indicator:checked {
                background-color: #e53935;
                border-color: #e53935;
            }
            QCheckBox::indicator:checked:hover {
                background-color: #f44336;
                border-color: #f44336;
            }
        """)
        card_layout.addWidget(self.remember_checkbox)
        
        # Spacer
        card_layout.addSpacing(10)
        
        # Login button
        self.login_btn = QPushButton("LOGIN")
        self.login_btn.setFont(QFont("Arial", 12, QFont.Bold))
        self.login_btn.setFixedHeight(45)
        self.login_btn.setStyleSheet("""
            QPushButton {
                background-color: #e53935;
                color: white;
                border: none;
                border-radius: 6px;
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
        """)
        self.login_btn.clicked.connect(self.on_login_clicked)
        card_layout.addWidget(self.login_btn)
        
        # Status label
        self.status_label = QLabel("")
        self.status_label.setFont(QFont("Arial", 9))
        self.status_label.setStyleSheet("color: #ff9800; border: none;")
        self.status_label.setAlignment(Qt.AlignCenter)
        self.status_label.setWordWrap(True)
        card_layout.addWidget(self.status_label)
        
        main_layout.addWidget(login_card)
    
    def on_login_clicked(self):
        """Handle login button click"""
        username = self.username_edit.text().strip()
        password = self.password_edit.text().strip()
        
        if not username or not password:
            QMessageBox.warning(self, "Warning", "Please enter both username and password!")
            return
        
        # Disable UI during login
        self.login_btn.setEnabled(False)
        self.username_edit.setEnabled(False)
        self.password_edit.setEnabled(False)
        self.status_label.setText("Logging in...")
        self.status_label.setStyleSheet("color: #ff9800; border: none;")
        
        # Start login worker
        self.login_worker = LoginWorker(username, password)
        self.login_worker.login_success.connect(self.on_login_success)
        self.login_worker.login_failed.connect(self.on_login_failed)
        self.login_worker.start()
    
    def on_login_success(self, teacher_info):
        """Handle successful login"""
        self.status_label.setText("Login successful!")
        self.status_label.setStyleSheet("color: #4caf50; border: none;")
        
        # Save credentials if remember is checked
        self._save_credentials()
        
        # Emit signal with teacher info
        self.login_successful.emit(teacher_info)
    
    def on_login_failed(self, error_message):
        """Handle failed login"""
        self.status_label.setText(f"Error: {error_message}")
        self.status_label.setStyleSheet("color: #f44336; border: none;")
        
        # Re-enable UI
        self.login_btn.setEnabled(True)
        self.username_edit.setEnabled(True)
        self.password_edit.setEnabled(True)
        
        QMessageBox.critical(self, "Login failed", error_message)
    
    def reset(self):
        """Reset the login form"""
        self.username_edit.clear()
        self.password_edit.clear()
        self.remember_checkbox.setChecked(False)
        self.status_label.clear()
        self.login_btn.setEnabled(True)
        self.username_edit.setEnabled(True)
        self.password_edit.setEnabled(True)
    
    def _load_saved_credentials(self):
        """Load saved credentials from settings"""
        remember = self.settings.value("login/remember", False, type=bool)
        if remember:
            username = self.settings.value("login/username", "", type=str)
            password = self.settings.value("login/password", "", type=str)
            self.username_edit.setText(username)
            self.password_edit.setText(password)
            self.remember_checkbox.setChecked(True)
    
    def _save_credentials(self):
        """Save or clear credentials based on remember checkbox"""
        if self.remember_checkbox.isChecked():
            self.settings.setValue("login/remember", True)
            self.settings.setValue("login/username", self.username_edit.text().strip())
            self.settings.setValue("login/password", self.password_edit.text())
        else:
            self.settings.setValue("login/remember", False)
            self.settings.remove("login/username")
            self.settings.remove("login/password")
