#!/usr/bin/env python3
"""
Check if all required files and dependencies are available
"""
import os
import sys

def check_file(filepath, description):
    """Check if a file exists"""
    exists = os.path.exists(filepath)
    status = "OK" if exists else "FAIL"
    print(f"{status} {description}: {filepath}")
    return exists

def check_directory(dirpath, description):
    """Check if a directory exists"""
    exists = os.path.exists(dirpath) and os.path.isdir(dirpath)
    status = "OK" if exists else "FAIL"
    print(f"{status} {description}: {dirpath}")
    return exists

def main():
    print("=" * 60)
    print("Face Recognition Attendance System - Setup Check")
    print("=" * 60)
    print()
    
    all_ok = True
    
    print("1. Checking Required Files:")
    print("-" * 60)
    # Database is created automatically at runtime, just check if exists
    if os.path.exists("attendance_system_2in1.db"):
        print(f"OK Database: attendance_system_2in1.db")
    else:
        print(f"INFO Database: attendance_system_2in1.db (will be created on first run)")
    
    all_ok &= check_file("Models/20180402-114759.pb", "FaceNet Model")
    
    # Classifier is optional - can train later
    if os.path.exists("Models/facemodel.pkl"):
        print(f"OK Trained Classifier: Models/facemodel.pkl")
    else:
        print(f"WARN Trained Classifier: Models/facemodel.pkl (not found - train model first)")
        # Don't fail - user can train later
    print()
    
    print("2. Checking Directories:")
    print("-" * 60)
    all_ok &= check_directory("Dataset/FaceData", "Face Dataset")
    all_ok &= check_directory("Models", "Models Directory")
    all_ok &= check_directory("src", "Source Directory")
    print()
    
    print("3. Checking Python Dependencies:")
    print("-" * 60)
    dependencies = {
        'tensorflow': 'tensorflow',
        'keras': 'keras',
        'scikit-learn': 'sklearn',
        'opencv-python': 'cv2',
        'h5py': 'h5py',
        'matplotlib': 'matplotlib',
        'Pillow': 'PIL',
        'requests': 'requests',
        'psutil': 'psutil',
        'imageio': 'imageio',
        'PySide6': 'PySide6',
        'imutils': 'imutils',
        'numpy': 'numpy',
        'pandas': 'pandas'
    }
    
    for dep_name, import_name in dependencies.items():
        try:
            __import__(import_name)
            print(f"OK {dep_name}")
        except ImportError:
            print(f"FAIL {dep_name} - NOT INSTALLED")
            all_ok = False
    print()
    
    print("=" * 60)
    if all_ok:
        print("OK All checks passed! You can run the application.")
        print()
        print("Run: ./run_gui.sh")
    else:
        print("FAIL Some checks failed. Please fix the issues above.")
    print("=" * 60)
    
    return 0 if all_ok else 1

if __name__ == "__main__":
    sys.exit(main())
