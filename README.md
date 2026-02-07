### TIỀN XỬ LÝ DỮ LIỆU:
python src/align_dataset_mtcnn.py Dataset/FaceData/raw Dataset/FaceData/processed --image_size 160 --margin 32 --random_order --gpu_memory_fraction 0.25

### TRAIN ẢNH SAU KHI ĐÃ XỬ LÝ:
python src/classifier.py TRAIN Dataset/FaceData/processed Models/20180402-114759.pb Models/facemodel.pkl --batch_size 1000

### THU THẬP ẢNH:
python collect_faces.py

### MỞ CHƯƠNG TRÌNH:
face_rec_cam.py

### DRIVE ẢNH:
https://drive.google.com/drive/folders/15CT-f5Vgy8SMxWuNB0LQ8CI-TktLQMQ3?usp=drive_link