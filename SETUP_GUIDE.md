# Face Recognition Attendance System - Setup Guide

## Quick Start

### 1. Install Dependencies (Already Done ✓)

All Python dependencies are already installed in your virtual environment:
- TensorFlow
- Keras
- OpenCV
- PySide6 (GUI framework)
- scikit-learn
- And more...

### 2. Check Your Setup

Run the setup checker:
```bash
source .venv/bin/activate
python check_setup.py
```

### 3. Run the Application

**Option A: Using the shell script (recommended)**
```bash
./run_gui.sh
```

**Option B: Direct Python command**
```bash
source .venv/bin/activate
python src/face_rec_cam.py
```

## Current Status

✓ Database: `attendance_system_2in1.db` exists
✓ FaceNet Model: `Models/20180402-114759.pb` exists
✓ All Python dependencies installed
✗ **Trained Classifier: `Models/facemodel.pkl` is MISSING**

## To Get the Classifier Model

### Option 1: Download Pre-trained Model (Quick)

According to your README, there's a Google Drive link with pre-trained models:
https://drive.google.com/drive/folders/15CT-f5Vgy8SMxWuNB0LQ8CI-TktLQMQ3?usp=drive_link

1. Download `facemodel.pkl` from the Drive
2. Place it in the `Models/` directory

### Option 2: Train Your Own Model (Recommended for your students)

#### Step 1: Collect Face Images
```bash
python src/collect_faces.py
```
This will open a camera interface to collect face images for each student.

#### Step 2: Preprocess Images
```bash
python src/align_dataset_mtcnn.py \
    Dataset/FaceData/raw \
    Dataset/FaceData/processed \
    --image_size 160 \
    --margin 32 \
    --random_order \
    --gpu_memory_fraction 0.25
```

#### Step 3: Train the Classifier
```bash
python src/classifier.py TRAIN \
    Dataset/FaceData/processed \
    Models/20180402-114759.pb \
    Models/facemodel.pkl \
    --batch_size 1000
```

## Database Management

The application uses SQLite database: `attendance_system_2in1.db`

### Add Students

You can add students through the GUI or import from CSV/Excel:

**CSV Format:**
```csv
mssv,full_name,class_name,email,gender
SV001,Nguyen Van A,CNTT01,nva@email.com,Male
SV002,Tran Thi B,CNTT01,ttb@email.com,Female
```

### Add Subjects

Add subjects (courses) through the GUI:
- Subject Code: e.g., "CS101"
- Subject Name: e.g., "Introduction to Computer Science"
- Description: Optional

## GUI Features

### Check-in Tab
- Select a subject
- Start camera
- Students face the camera
- System automatically recognizes and marks attendance
- View real-time recognition results

### History Tab
- View all attendance records
- Filter by subject, class, date
- Export to CSV/Excel
- View captured face images

### Management
- Add/Edit/Delete students
- Add/Edit/Delete subjects
- Import students from file
- Clear attendance records

## Troubleshooting

### Camera Not Working
- Check if camera is connected
- Make sure no other application is using the camera
- Try changing camera index in code (default is 0)

### Recognition Not Working
- Ensure `facemodel.pkl` exists in `Models/` directory
- Check if face images were collected and trained properly
- Verify lighting conditions (good lighting improves recognition)

### GUI Not Starting
- Make sure virtual environment is activated
- Check if all dependencies are installed: `python check_setup.py`
- Look for error messages in terminal

### Low Recognition Accuracy
- Collect more face images per person (at least 100-200)
- Ensure good lighting when collecting images
- Train with diverse angles and expressions
- Adjust `RECOGNITION_THRESHOLD` in `face_rec_cam.py` (default: 0.8)

## System Requirements

- Python 3.12+
- Webcam
- 4GB+ RAM
- Linux/Windows/macOS
- (Optional) NVIDIA GPU for faster processing

## File Structure

```
.
├── Models/
│   ├── 20180402-114759.pb          # FaceNet model (✓)
│   └── facemodel.pkl                # Trained classifier (✗ MISSING)
├── Dataset/
│   └── FaceData/
│       ├── raw/                     # Raw collected images
│       └── processed/               # Preprocessed images
├── src/
│   ├── face_rec_cam.py             # Main application
│   ├── gui_interface.py            # GUI components
│   ├── functions.py                # Database manager
│   ├── collect_faces.py            # Face collection tool
│   ├── classifier.py               # Model training
│   └── align_dataset_mtcnn.py      # Image preprocessing
├── attendance_system_2in1.db       # SQLite database (✓)
├── attendance_images/              # Captured attendance images
├── check_setup.py                  # Setup verification script
├── run_gui.sh                      # Quick start script
└── README.md                       # Original README

✓ = Exists
✗ = Missing
```

## Next Steps

1. **Get the classifier model** (download or train)
2. **Add students** to the database
3. **Add subjects** (courses)
4. **Start taking attendance!**

## Support

For issues or questions:
- Check the troubleshooting section above
- Review the original README.md
- Check the Google Drive link for additional resources
