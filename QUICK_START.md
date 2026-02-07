# 🚀 Quick Start Guide

## ✅ What's Already Done

All dependencies are installed! Your environment is ready to go.

## 🎯 What You Need to Do

### Step 1: Get the Face Recognition Model

You need `facemodel.pkl` in the `Models/` directory. Run:

```bash
python setup_model.py
```

This will guide you through either:
- **Option 1:** Downloading from Google Drive (fastest)
- **Option 2:** Training your own model (best for your students)

### Step 2: Run the Application

```bash
./run_gui.sh
```

Or manually:
```bash
source .venv/bin/activate
python src/face_rec_cam.py
```

## 📋 First Time Setup Checklist

- [x] Install Python dependencies ✓
- [x] Database exists ✓
- [x] FaceNet model exists ✓
- [ ] Get/train classifier model (`facemodel.pkl`)
- [ ] Add students to database
- [ ] Add subjects/courses
- [ ] Start taking attendance!

## 🎓 Using the Application

### 1. Add Students
- Go to "Check-in & Management" tab
- Click "Add Student" or "Import from File"
- Fill in: Student ID, Name, Class, Email, Gender

### 2. Add Subjects
- Click "View Subjects"
- Click "Add Subject"
- Fill in: Subject Code, Name, Description

### 3. Take Attendance
- Select a subject from dropdown
- Click "Start Camera"
- Students face the camera
- System automatically recognizes and marks attendance
- Green box = Detecting, Yellow = Already checked in

### 4. View History
- Go to "Attendance History" tab
- Filter by subject, class, or date
- Export to Excel/CSV
- View captured images

## 🔧 Useful Commands

```bash
# Check if everything is set up correctly
python check_setup.py

# Run the GUI application
./run_gui.sh

# Collect face images for training
python src/collect_faces.py

# View database
sqlite3 attendance_system_2in1.db "SELECT * FROM students;"
```

## 📁 Important Files

- `attendance_system_2in1.db` - Your database
- `Models/facemodel.pkl` - Trained classifier (NEEDED!)
- `Models/20180402-114759.pb` - FaceNet model (✓)
- `attendance_images/` - Captured attendance photos
- `src/face_rec_cam.py` - Main application

## ⚠️ Troubleshooting

**"Models/facemodel.pkl not found"**
→ Run `python setup_model.py` to get the model

**Camera not working**
→ Check if another app is using the camera
→ Try unplugging and replugging the webcam

**Low recognition accuracy**
→ Ensure good lighting
→ Collect more training images
→ Adjust threshold in settings

**GUI won't start**
→ Make sure virtual environment is activated
→ Run `python check_setup.py` to diagnose

## 📞 Need Help?

1. Check `SETUP_GUIDE.md` for detailed instructions
2. Review `README.md` for training procedures
3. Check the Google Drive link for resources

## 🎉 You're Almost There!

Just get the classifier model and you're ready to go! 🚀
