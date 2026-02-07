#!/usr/bin/env python3
"""
Helper script to set up the face recognition model
"""
import os
import sys

def main():
    print("=" * 70)
    print("Face Recognition Model Setup")
    print("=" * 70)
    print()
    
    model_path = "Models/facemodel.pkl"
    
    if os.path.exists(model_path):
        print(f"OK Model already exists: {model_path}")
        print()
        response = input("Do you want to replace it? (y/n): ")
        if response.lower() != 'y':
            print("Keeping existing model.")
            return 0
    
    print("You have two options to get the face recognition model:")
    print()
    print("1. Download pre-trained model from Google Drive")
    print("   URL: https://drive.google.com/drive/folders/15CT-f5Vgy8SMxWuNB0LQ8CI-TktLQMQ3")
    print("   - Download 'facemodel.pkl' from the Drive")
    print("   - Place it in the 'Models/' directory")
    print()
    print("2. Train your own model (recommended for your specific students)")
    print("   Steps:")
    print("   a) Collect face images:")
    print("      python src/collect_faces.py")
    print()
    print("   b) Preprocess the images:")
    print("      python src/align_dataset_mtcnn.py \\")
    print("          Dataset/FaceData/raw \\")
    print("          Dataset/FaceData/processed \\")
    print("          --image_size 160 --margin 32 --random_order \\")
    print("          --gpu_memory_fraction 0.25")
    print()
    print("   c) Train the classifier:")
    print("      python src/classifier.py TRAIN \\")
    print("          Dataset/FaceData/processed \\")
    print("          Models/20180402-114759.pb \\")
    print("          Models/facemodel.pkl \\")
    print("          --batch_size 1000")
    print()
    print("=" * 70)
    print()
    
    choice = input("Which option do you want? (1/2): ")
    
    if choice == "1":
        print()
        print("Please follow these steps:")
        print("1. Open the Google Drive link in your browser")
        print("2. Download 'facemodel.pkl'")
        print("3. Move it to the 'Models/' directory")
        print("4. Run this script again to verify")
        print()
        input("Press Enter when done...")
        
        if os.path.exists(model_path):
            print("OK Model found! You're ready to go.")
            return 0
        else:
            print("FAIL Model not found. Please try again.")
            return 1
    
    elif choice == "2":
        print()
        print("Starting face collection process...")
        print()
        
        # Check if Dataset directories exist
        os.makedirs("Dataset/FaceData/raw", exist_ok=True)
        os.makedirs("Dataset/FaceData/processed", exist_ok=True)
        
        print("Directories created. Now run:")
        print("  python src/collect_faces.py")
        print()
        print("Follow the on-screen instructions to collect face images.")
        print("After collection, run the preprocessing and training commands shown above.")
        return 0
    
    else:
        print("Invalid choice. Exiting.")
        return 1

if __name__ == "__main__":
    sys.exit(main())
