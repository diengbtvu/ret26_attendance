"""
Face Recognition System with PySide6 integration
Modified from original Tkinter version to work with PySide6
"""

from __future__ import absolute_import
from __future__ import division
from __future__ import print_function

import tensorflow.compat.v1 as tf
tf.disable_v2_behavior()
from imutils.video import VideoStream

from PySide6.QtWidgets import QApplication, QMessageBox
from PySide6.QtCore import QTimer, QThread, Signal, QObject

import sys
import os

# Add src directory to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

import src.facenet as facenet
import imutils
import pickle 
import src.align.detect_face as detect_face
import numpy as np
import cv2
import collections
import threading
import time
from datetime import datetime

from src.functions import DatabaseManager
from src.gui_interface import AttendanceGUI


class RecognitionWorker(QObject):
    """Worker thread for face recognition to avoid blocking UI"""
    
    frame_ready = Signal(np.ndarray)
    faces_detected = Signal(list)
    attendance_marked = Signal(str, str, str, float, str)  # name, mssv, image_path, confidence, subject
    
    def __init__(self, face_system):
        super().__init__()
        self.face_system = face_system
        self.running = False
    
    def run(self):
        """Main recognition loop"""
        while self.running and self.face_system.cap is not None:
            try:
                frame = self.face_system.cap.read()
                if frame is None:
                    continue
                
                frame = imutils.resize(frame, width=800)
                frame = cv2.flip(frame, 1)
                
                bounding_boxes, _ = detect_face.detect_face(
                    frame, self.face_system.MINSIZE,
                    self.face_system.pnet, self.face_system.rnet, self.face_system.onet,
                    self.face_system.THRESHOLD, self.face_system.FACTOR
                )
                
                faces_found = bounding_boxes.shape[0]
                faces_info = []
                
                if faces_found > 0:
                    det = bounding_boxes[:, 0:4]
                    bb = np.zeros((faces_found, 4), dtype=np.int32)
                    
                    for i in range(faces_found):
                        bb[i][0] = det[i][0]
                        bb[i][1] = det[i][1]
                        bb[i][2] = det[i][2]
                        bb[i][3] = det[i][3]
                        
                        face_height = bb[i][3] - bb[i][1]
                        frame_height = frame.shape[0]
                        
                        if (face_height / frame_height) > 0.15:
                            cropped = frame[max(0, bb[i][1]):bb[i][3], max(0, bb[i][0]):bb[i][2], :]
                            if cropped.size == 0:
                                cv2.rectangle(frame, (bb[i][0], bb[i][1]),
                                            (bb[i][2], bb[i][3]), (0, 0, 255), 2)
                                label = "Unknown: 0.00%"
                                self._draw_label_above_box(frame, label, bb[i], (0, 0, 255))
                                faces_info.append(("Unknown", "N/A", 0.0, None, False))
                                continue
                            
                            scaled = cv2.resize(
                                cropped,
                                (self.face_system.INPUT_IMAGE_SIZE, self.face_system.INPUT_IMAGE_SIZE),
                                interpolation=cv2.INTER_CUBIC
                            )
                            scaled = facenet.prewhiten(scaled)
                            scaled_reshape = scaled.reshape(
                                -1, self.face_system.INPUT_IMAGE_SIZE, self.face_system.INPUT_IMAGE_SIZE, 3
                            )
                            
                            feed_dict = {
                                self.face_system.images_placeholder: scaled_reshape,
                                self.face_system.phase_train_placeholder: False
                            }
                            emb_array = self.face_system.sess.run(
                                self.face_system.embeddings, feed_dict=feed_dict
                            )
                            
                            # Apply scaler if available (for models trained with augmentation)
                            if self.face_system.scaler_mean is not None and self.face_system.scaler_scale is not None:
                                emb_array = (emb_array - self.face_system.scaler_mean) / self.face_system.scaler_scale
                            
                            predictions = self.face_system.model.predict_proba(emb_array)
                            best_class_indices = np.argmax(predictions, axis=1)
                            best_class_probabilities = predictions[
                                np.arange(len(best_class_indices)), best_class_indices
                            ]
                            
                            best_name = self.face_system.class_names[best_class_indices[0]]
                            probability = best_class_probabilities[0]
                            
                            if probability > self.face_system.RECOGNITION_THRESHOLD:
                                # Kiểm tra sinh viên có trong lớp đang điểm danh không
                                in_class, student_mssv, student_name = self.face_system.is_student_in_current_class(best_name)
                                
                                if not in_class:
                                    # Sinh viên không thuộc lớp đang điểm danh
                                    cv2.rectangle(frame, (bb[i][0], bb[i][1]),
                                                (bb[i][2], bb[i][3]), (0, 0, 255), 2)
                                    # Use format_display_label for consistent formatting
                                    label = self.face_system.format_display_label(student_mssv, student_name or best_name, probability)
                                    self._draw_label_above_box(frame, label, bb[i], (0, 0, 255))
                                    cv2.putText(frame, "Not in this class", 
                                               (bb[i][0] + 5, bb[i][1] + 20),
                                               cv2.FONT_HERSHEY_SIMPLEX,
                                               0.5, (0, 0, 255), 1, cv2.LINE_AA)
                                    faces_info.append((student_name or best_name, student_mssv or "N/A", probability, None, False))
                                    continue
                                
                                if not student_mssv:
                                    cv2.rectangle(frame, (bb[i][0], bb[i][1]),
                                                (bb[i][2], bb[i][3]), (0, 0, 255), 2)
                                    label = "Unknown: 0.00%"
                                    self._draw_label_above_box(frame, label, bb[i], (0, 0, 255))
                                    faces_info.append(("Unknown", "N/A", probability, None, False))
                                    continue
                                
                                attended = student_mssv in self.face_system.attended_today
                                current_time = time.time()
                                
                                # Use format_display_label for consistent MSSV_Name format
                                label = self.face_system.format_display_label(student_mssv, student_name, probability)
                                
                                if attended:
                                    # Already checked in - yellow color (BGR: 0, 255, 255)
                                    cv2.rectangle(frame, (bb[i][0], bb[i][1]),
                                                (bb[i][2], bb[i][3]), (0, 255, 255), 2)
                                    self._draw_label_above_box(frame, label, bb[i], (0, 255, 255))
                                    # Draw "Already Checked In" inside box with yellow
                                    cv2.putText(frame, "Already Checked In", 
                                               (bb[i][0] + 5, bb[i][1] + 20),
                                               cv2.FONT_HERSHEY_SIMPLEX,
                                               0.5, (0, 255, 255), 1, cv2.LINE_AA)
                                    
                                    faces_info.append((best_name, student_mssv, probability, None, True))
                                else:
                                    if best_name not in self.face_system.detection_start_time:
                                        self.face_system.detection_start_time[best_name] = current_time
                                        cv2.rectangle(frame, (bb[i][0], bb[i][1]),
                                                    (bb[i][2], bb[i][3]), (0, 255, 0), 2)
                                        remaining = self.face_system.DETECTION_DELAY
                                        self._draw_label_above_box(frame, label, bb[i], (0, 255, 0))
                                        cv2.putText(frame, f"Wait: {remaining:.1f}s",
                                                   (bb[i][0] + 5, bb[i][1] + 20),
                                                   cv2.FONT_HERSHEY_SIMPLEX,
                                                   0.5, (0, 255, 0), 1, cv2.LINE_AA)
                                    else:
                                        elapsed = current_time - self.face_system.detection_start_time[best_name]
                                        
                                        if elapsed >= self.face_system.DETECTION_DELAY:
                                            cv2.rectangle(frame, (bb[i][0], bb[i][1]),
                                                        (bb[i][2], bb[i][3]), (0, 255, 255), 2)
                                            
                                            self.face_system.captured_faces[best_name] = cropped.copy()
                                            self.face_system.person_detected[best_name] += 1
                                            
                                            if self.face_system.person_detected[best_name] >= 3:
                                                success, image_path = self.face_system.mark_attendance(
                                                    best_name, probability, frame, bb[i]
                                                )
                                                if success:
                                                    attended = True
                                                    self.attendance_marked.emit(
                                                        best_name, 
                                                        student_mssv,
                                                        image_path,
                                                        probability,
                                                        self.face_system.current_subject
                                                    )
                                                self.face_system.person_detected[best_name] = 0
                                                self.face_system.detection_start_time.pop(best_name, None)
                                            
                                            self._draw_label_above_box(frame, label, bb[i], (0, 255, 255))
                                            cv2.putText(frame, "Marking...",
                                                       (bb[i][0] + 5, bb[i][1] + 20),
                                                       cv2.FONT_HERSHEY_SIMPLEX,
                                                       0.5, (0, 255, 255), 1, cv2.LINE_AA)
                                        else:
                                            remaining = self.face_system.DETECTION_DELAY - elapsed
                                            cv2.rectangle(frame, (bb[i][0], bb[i][1]),
                                                        (bb[i][2], bb[i][3]), (0, 255, 0), 2)
                                            self._draw_label_above_box(frame, label, bb[i], (0, 255, 0))
                                            cv2.putText(frame, f"Wait: {remaining:.1f}s",
                                                       (bb[i][0] + 5, bb[i][1] + 20),
                                                       cv2.FONT_HERSHEY_SIMPLEX,
                                                       0.5, (0, 255, 0), 1, cv2.LINE_AA)
                                    
                                    faces_info.append((best_name, student_mssv, probability, None, attended))
                            else:
                                cv2.rectangle(frame, (bb[i][0], bb[i][1]),
                                            (bb[i][2], bb[i][3]), (0, 0, 255), 2)
                                label = f"Unknown: {probability*100:.2f}%"
                                self._draw_label_above_box(frame, label, bb[i], (0, 0, 255))
                                faces_info.append(("Unknown", "N/A", probability, None, False))
                        else:
                            cv2.rectangle(frame, (bb[i][0], bb[i][1]),
                                        (bb[i][2], bb[i][3]), (0, 0, 255), 2)
                            label = "Unknown: 0.00%"
                            self._draw_label_above_box(frame, label, bb[i], (0, 0, 255))
                            faces_info.append(("Unknown", "N/A", 0.0, None, False))
                
                self.frame_ready.emit(frame)
                self.faces_detected.emit(faces_info)
                
            except Exception as e:
                print(f"Error in recognition loop: {e}")
                continue
    
    def _draw_label_above_box(self, frame, label, bb, color):
        """Draw label with background above bounding box - similar to reference image"""
        font = cv2.FONT_HERSHEY_SIMPLEX
        font_scale = 0.6
        thickness = 2
        
        (text_width, text_height), baseline = cv2.getTextSize(label, font, font_scale, thickness)
        
        # Position above the box
        label_x = bb[0]
        label_y = bb[1] - 10
        
        # Ensure label stays within frame
        if label_y - text_height < 0:
            label_y = bb[1] + text_height + 10
        
        # Draw background rectangle
        cv2.rectangle(frame, 
                     (label_x, label_y - text_height - 5),
                     (label_x + text_width + 10, label_y + 5),
                     color, -1)
        
        # Draw text
        cv2.putText(frame, label, (label_x + 5, label_y),
                   font, font_scale, (255, 255, 255), thickness, cv2.LINE_AA)
    
    def stop(self):
        """Stop the recognition loop"""
        self.running = False


class FaceRecognitionSystem:
    """Face Recognition System using MTCNN and FaceNet"""
    
    def __init__(self, db_path=None):
        self.MINSIZE = 20
        self.THRESHOLD = [0.6, 0.7, 0.7]
        self.FACTOR = 0.709
        self.IMAGE_SIZE = 182
        self.INPUT_IMAGE_SIZE = 160
        self.CLASSIFIER_PATH = 'Models/facemodel.pkl'
        self.FACENET_MODEL_PATH = 'Models/20180402-114759.pb'
        
        self.model = None
        self.class_names = []
        self.sess = None
        self.pnet = None
        self.rnet = None
        self.onet = None
        self.images_placeholder = None
        self.embeddings = None
        self.phase_train_placeholder = None
        
        self.cap = None
        self.camera_active = False
        self.current_subject = None
        self.current_subject_code = None
        self.people_detected = set()
        self.person_detected = collections.Counter()
        
        self.detection_start_time = {}
        self.DETECTION_DELAY = 2.0
        
        self.RECOGNITION_THRESHOLD = 0.8
        
        self.captured_faces = {}
        
        self.db_manager = DatabaseManager('attendance_system_2in1.db')
        print(f"Using database: attendance_system_2in1.db")
        
        self.gui = None
        self.app = None
        
        self.attended_today = set()
        
        # Danh sách sinh viên từ API của lớp hiện tại
        self.current_class_students = []  # List[Dict] từ API
        
        # History database cho lưu lịch sử theo ngày/lớp
        self.history_db = None
        
        self.images_dir = 'attendance_images'
        os.makedirs(self.images_dir, exist_ok=True)
        
        self.recognition_worker = None
        self.recognition_thread = None
        
        # Scaler for normalized embeddings (if trained with augmentation)
        self.scaler_mean = None
        self.scaler_scale = None
        
        self.initialize_models()
    
    def initialize_models(self):
        """Initialize MTCNN and FaceNet models"""
        try:
            with open(self.CLASSIFIER_PATH, 'rb') as file:
                data = pickle.load(file)
            
            # Handle both old format (model, class_names) and new format (model, class_names, embeddings, version)
            if len(data) == 4:
                self.model, self.class_names, embeddings_dict, _ = data
                # Check for scaler in embeddings_dict
                if '_scaler_' in embeddings_dict:
                    scaler_info = embeddings_dict['_scaler_']
                    self.scaler_mean = scaler_info['mean']
                    self.scaler_scale = scaler_info['scale']
                    print("Scaler loaded for normalized embeddings")
            elif len(data) == 2:
                self.model, self.class_names = data
            else:
                raise ValueError("Invalid classifier format")
            
            print("Custom Classifier successfully loaded")
            print(f"Classes: {len(self.class_names)}, Scaler: {'Yes' if self.scaler_mean is not None else 'No'}")
            
            gpu_options = tf.GPUOptions(per_process_gpu_memory_fraction=0.6)
            self.sess = tf.Session(config=tf.ConfigProto(
                gpu_options=gpu_options,
                log_device_placement=False
            ))
            
            with self.sess.as_default():
                print('Loading feature extraction model')
                facenet.load_model(self.FACENET_MODEL_PATH)
                
                self.images_placeholder = tf.get_default_graph().get_tensor_by_name("input:0")
                self.embeddings = tf.get_default_graph().get_tensor_by_name("embeddings:0")
                self.phase_train_placeholder = tf.get_default_graph().get_tensor_by_name("phase_train:0")
                
                self.pnet, self.rnet, self.onet = detect_face.create_mtcnn(
                    self.sess, "src/align"
                )
            
            print("Models initialized successfully")
        except Exception as e:
            print(f"Error initializing models: {e}")
            QMessageBox.critical(None, "Lỗi", f"Không thể khởi tạo mô hình: {e}")
    
    def start_camera(self, subject):
        """Start camera for face recognition"""
        subject_full = subject.strip()
        if '(' in subject_full:
            self.current_subject = subject_full.split('(')[0].strip()
            self.current_subject_code = subject_full.split('(')[1].replace(')', '').strip()
        else:
            self.current_subject = subject_full
            self.current_subject_code = subject_full
        
        self.camera_active = True
        self.detection_start_time.clear()
        self.load_attended_today()
        
        if self.cap is None:
            self.cap = VideoStream(src=0).start()
            time.sleep(2.0)
        
        self.recognition_worker = RecognitionWorker(self)
        self.recognition_worker.running = True
        
        self.recognition_worker.frame_ready.connect(self.on_frame_ready)
        self.recognition_worker.faces_detected.connect(self.on_faces_detected)
        self.recognition_worker.attendance_marked.connect(self.on_attendance_marked)
        
        self.recognition_thread = threading.Thread(target=self.recognition_worker.run, daemon=True)
        self.recognition_thread.start()
    
    def on_frame_ready(self, frame):
        """Handle frame ready signal"""
        if self.gui:
            self.gui.update_camera_frame(frame)
    
    def on_faces_detected(self, faces_info):
        """Handle faces detected signal"""
        if self.gui:
            self.gui.update_recognition_info(faces_info)
    
    def on_attendance_marked(self, name, mssv, image_path, confidence, subject):
        """Handle attendance marked signal"""
        print(f"OK: Attendance marked signal received: {mssv} - {name}")
        print(f"   Current attended_today: {self.attended_today}")
        
        if self.gui:
            # Dùng QTimer để đảm bảo UI update trên main thread
            QTimer.singleShot(0, lambda: self._update_gui_after_attendance(name, mssv, confidence, subject))
    
    def _update_gui_after_attendance(self, name, mssv, confidence, subject):
        """Update GUI sau khi điểm danh (chạy trên main thread)"""
        if self.gui:
            self.gui.add_successful_attendance(name, mssv, confidence, subject)
            self.gui.refresh_student_list()
            self.gui.refresh_history()
            print(f"OK: GUI updated for {mssv}")
    
    def load_attended_today(self):
        """Load students who already attended today for current subject"""
        self.attended_today.clear()
        
        # LUÔN load từ history database của phiên hiện tại
        if self.history_db:
            try:
                self.attended_today = self.history_db.get_attended_set()
                print(f"OK: Loaded from history DB: {len(self.attended_today)} students attended")
                print(f"   MSSV list: {self.attended_today}")
            except Exception as e:
                print(f"WARN: Error loading from history DB: {e}")
                self.attended_today = set()
        else:
            # Không có history_db -> bắt đầu với set rỗng
            print("WARN: No history_db, starting with empty attended set")
            self.attended_today = set()
        
        if self.gui:
            QTimer.singleShot(0, self.gui.refresh_student_list)
    
    def set_class_students(self, students_list):
        """
        Set danh sách sinh viên từ API cho lớp hiện tại
        
        Args:
            students_list: List[Dict] - danh sách sinh viên từ API
        """
        self.current_class_students = students_list or []
        print(f"OK: Face system: Da set {len(self.current_class_students)} sinh vien tu API")
    
    def stop_camera(self):
        """Stop the camera stream"""
        self.camera_active = False
        
        if self.recognition_worker:
            self.recognition_worker.stop()
            self.recognition_worker = None
        
        self.person_detected.clear()
        self.detection_start_time.clear()
        
        if self.cap is not None:
            self.cap.stop()
            self.cap = None
        
        print("Camera stopped")
    
    def parse_label(self, label: str) -> tuple:
        """
        Parse label từ model để tách MSSV và tên.
        
        Args:
            label: Label từ SVM classifier (e.g., "110122246 TranThanhThuong" hoặc "Tran Thanh Thuong")
        
        Returns:
            Tuple (mssv, display_name):
            - mssv: MSSV nếu label có format mới, None nếu format cũ
            - display_name: Tên hiển thị
        
        Examples:
            parse_label("110122246 TranThanhThuong") -> ("110122246", "TranThanhThuong")
            parse_label("Tran Thanh Thuong") -> (None, "Tran Thanh Thuong")
        """
        if not label:
            return (None, "")
        
        parts = label.split(' ', 1)  # Split chỉ lần đầu
        
        if len(parts) >= 2 and parts[0].isdigit():
            # New format: MSSV Name
            return (parts[0], parts[1])
        elif len(parts) == 1 and parts[0].isdigit():
            # Only MSSV, no name
            return (parts[0], "")
        else:
            # Old format: Name only
            return (None, label)
    
    def format_display_label(self, mssv: str, name: str, probability: float) -> str:
        """
        Format label để hiển thị trên camera frame.
        
        Args:
            mssv: MSSV (có thể None nếu format cũ)
            name: Tên hiển thị
            probability: Độ tin cậy (0-1)
        
        Returns:
            Label string để hiển thị
        
        Examples:
            format_display_label("110122246", "TranThanhThuong", 0.95) 
                -> "110122246_TranThanhThuong: 95.00%"
            format_display_label(None, "Tran Thanh Thuong", 0.95) 
                -> "Tran Thanh Thuong: 95.00%"
        """
        if mssv:
            # Remove spaces from name for compact display
            name_no_space = name.replace(' ', '')
            return f"{mssv}_{name_no_space}: {probability*100:.2f}%"
        else:
            return f"{name}: {probability*100:.2f}%"
    
    def get_student_mssv(self, student_name):
        """Get student MSSV from name"""
        students = self.db_manager.get_all_students()
        for student in students:
            if student[1] == student_name:
                return student[0]
        return None
    
    def _normalize_name(self, name: str) -> str:
        """
        Chuẩn hóa tên: bỏ dấu tiếng Việt, lowercase, bỏ khoảng trắng thừa
        """
        import unicodedata
        if not name:
            return ""
        # Normalize unicode và bỏ dấu
        normalized = unicodedata.normalize('NFD', name)
        # Loại bỏ các ký tự combining (dấu)
        no_accent = ''.join(c for c in normalized if unicodedata.category(c) != 'Mn')
        # Lowercase và bỏ khoảng trắng thừa
        return no_accent.lower().strip()
    
    def is_student_in_current_class(self, label: str) -> tuple:
        """
        Kiểm tra sinh viên có trong danh sách lớp đang điểm danh không
        
        Args:
            label: Label từ AI model (format mới: "MSSV Name" hoặc format cũ: "Ho Va Ten")
        
        Returns:
            Tuple[bool, str, str]: (có_trong_lớp, mssv, họ_tên)
        """
        # Parse label để tách MSSV và tên
        mssv_from_label, name_from_label = self.parse_label(label)
        
        if not self.current_class_students:
            # Không có danh sách lớp -> cho phép tất cả (fallback)
            if mssv_from_label:
                return True, mssv_from_label, name_from_label
            return True, label, label
        
        # Nếu có MSSV từ label (format mới) -> match trực tiếp
        if mssv_from_label:
            for sv in self.current_class_students:
                ma_sv = sv.get('ma_sinh_vien', '')
                if mssv_from_label == ma_sv:
                    ho_ten = f"{sv.get('ho_lot', '')} {sv.get('ten', '')}".strip()
                    return True, ma_sv, ho_ten
            # MSSV không có trong lớp
            return False, mssv_from_label, name_from_label
        
        # Fallback: Old format - lookup by name từ database
        mssv_from_db = self.get_student_mssv(name_from_label)
        
        for sv in self.current_class_students:
            ma_sv = sv.get('ma_sinh_vien', '')
            ho_ten = f"{sv.get('ho_lot', '')} {sv.get('ten', '')}".strip()
            
            # So sánh theo MSSV từ database
            if mssv_from_db and mssv_from_db == ma_sv:
                return True, ma_sv, ho_ten
        
        return False, None, None
    
    def mark_attendance(self, student_name, probability, frame, bounding_box):
        """Mark attendance with real-time timestamp
        
        student_name: Label từ AI (có thể là MSSV hoặc tên)
        """
        try:
            student_info = None
            
            # Dùng is_student_in_current_class để tìm sinh viên (đã xử lý MSSV)
            in_class, mssv_found, ho_ten_found = self.is_student_in_current_class(student_name)
            
            if in_class and mssv_found:
                # Tìm thêm thông tin từ current_class_students
                for sv in self.current_class_students:
                    if sv.get('ma_sinh_vien', '') == mssv_found:
                        student_info = (
                            mssv_found,
                            ho_ten_found,
                            sv.get('ma_lop', ''),
                            sv.get('e_mail', ''),
                            ''
                        )
                        break
                
                # Nếu không tìm thấy chi tiết, dùng thông tin cơ bản
                if not student_info:
                    student_info = (mssv_found, ho_ten_found, '', '', '')
            
            # Fallback: tìm trong database cũ
            if not student_info:
                students = self.db_manager.get_all_students()
                for student in students:
                    if student[1] == student_name or student[0] == student_name:
                        student_info = student
                        break
            
            if student_info:
                mssv, full_name, class_name, email, gender = student_info
                print(f"Found student: {mssv} - {full_name}")
                
                if mssv in self.attended_today:
                    print(f"WARN: {full_name} already attended today for {self.current_subject}")
                    return False, None
                
                timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                image_filename = f"{full_name}_{timestamp}.jpg"
                image_path = os.path.join(self.images_dir, image_filename)
                
                bb = bounding_box
                frame_copy = frame.copy()
                
                # Use format_display_label for consistent formatting
                label = self.format_display_label(mssv, full_name, probability)
                cv2.rectangle(frame_copy, (bb[0], bb[1]), (bb[2], bb[3]), (0, 255, 0), 2)
                
                font = cv2.FONT_HERSHEY_SIMPLEX
                font_scale = 0.6
                thickness = 2
                (text_width, text_height), _ = cv2.getTextSize(label, font, font_scale, thickness)
                
                label_y = bb[1] - 10
                if label_y - text_height < 0:
                    label_y = bb[1] + text_height + 10
                
                cv2.rectangle(frame_copy, 
                             (bb[0], label_y - text_height - 5),
                             (bb[0] + text_width + 10, label_y + 5),
                             (0, 255, 0), -1)
                cv2.putText(frame_copy, label, (bb[0] + 5, label_y),
                           font, font_scale, (255, 255, 255), thickness, cv2.LINE_AA)
                
                cv2.imwrite(image_path, frame_copy)
                
                # Lưu vào history database (phiên điểm danh hiện tại)
                if self.history_db:
                    success, msg = self.history_db.mark_attendance(
                        mssv=mssv,
                        ho_ten=full_name,
                        confidence=probability,
                        image_path=image_path
                    )
                    
                    if success:
                        print(f"OK: Attendance marked: {full_name} - {image_path}")
                        self.attended_today.add(mssv)
                        
                        # Cũng lưu vào database chính để backup
                        self.db_manager.mark_attendance(
                            mssv, full_name, self.current_subject_code, probability, image_path
                        )
                        
                        return True, image_path
                    else:
                        print(f"WARN: Already attended: {msg}")
                        if os.path.exists(image_path):
                            os.remove(image_path)
                        return False, None
                else:
                    # Fallback: chỉ dùng database cũ
                    success = self.db_manager.mark_attendance(
                        mssv, full_name, self.current_subject_code, probability, image_path
                    )
                    
                    if success:
                        print(f"Attendance marked for {full_name} with image saved to {image_path}")
                        self.attended_today.add(mssv)
                        return True, image_path
                    else:
                        if os.path.exists(image_path):
                            os.remove(image_path)
                        return False, None
            
            print(f"ERROR: Student not found for: {student_name}")
            return False, None
        except Exception as e:
            print(f"ERROR: Error marking attendance: {e}")
            import traceback
            traceback.print_exc()
            return False, None
    
    def run(self):
        """Run the application"""
        self.app = QApplication.instance()
        if self.app is None:
            self.app = QApplication(sys.argv)
        
        self.gui = AttendanceGUI(
            self.db_manager,
            self,
            self.start_camera,
            self.stop_camera,
            self.reset_camera
        )
        
        self.gui.show()
        sys.exit(self.app.exec())
    
    def reset_camera(self):
        """Reset camera state"""
        self.person_detected.clear()
        self.detection_start_time.clear()
        self.captured_faces.clear()


if __name__ == "__main__":
    face_system = FaceRecognitionSystem()
    face_system.run()
