#!/bin/bash
# Quick start script for TVU Face Recognition Attendance System

echo "=========================================="
echo "TVU Face Recognition Attendance System"
echo "=========================================="
echo ""

# Activate virtual environment
if [ -d ".venv" ]; then
    echo "Activating virtual environment..."
    source .venv/bin/activate
else
    echo "Error: Virtual environment not found!"
    echo "Please create one with: python3 -m venv .venv"
    exit 1
fi

# Check setup
echo "Checking setup..."
python check_setup.py

if [ $? -ne 0 ]; then
    echo ""
    echo "=========================================="
    echo "IMPORTANT: Classifier model is missing!"
    echo "=========================================="
    echo ""
    echo "The application requires a trained face recognition model."
    echo "You have two options:"
    echo ""
    echo "1. Train your own model (recommended):"
    echo "   - Collect face images for students"
    echo "   - Follow the training steps in README.md"
    echo ""
    echo "2. Download pre-trained model from Google Drive:"
    echo "   - Check the link in README.md"
    echo "   - Place facemodel.pkl in Models/ directory"
    echo ""
    read -p "Do you want to continue anyway to explore the GUI? (y/n): " choice
    if [ "$choice" != "y" ] && [ "$choice" != "Y" ]; then
        echo "Exiting..."
        exit 1
    fi
fi

echo ""
echo "Starting TVU Integrated Application..."
echo "=========================================="
echo ""
echo "Features:"
echo "  - TVU Teacher Login"
echo "  - Weekly Schedule View"
echo "  - Face Recognition Attendance"
echo "  - Automatic Student Sync"
echo ""

echo "Starting application..."
python app.py
