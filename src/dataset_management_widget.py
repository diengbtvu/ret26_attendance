"""
Dataset Management Widget - Manage face data collection and training
"""

import os
import sys
import cv2
import pickle
import shutil
import numpy as np
from datetime import datetime
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTableWidget, QTableWidgetItem, QHeaderView, QFrame,
    QMessageBox, QGroupBox, QLineEdit, QComboBox, QProgressBar,
    QDialog, QFormLayout, QSplitter, QListWidget, QListWidgetItem,
    QFileDialog, QSizePolicy, QRadioButton, QButtonGroup, QApplication
)
from PySide6.QtCore import Qt, Signal, QThread, QTimer
from PySide6.QtGui import QFont, QColor, QImage, QPixmap


class FaceCollectionWorker(QThread):
    """Worker thread for collecting face images"""
    
    progress_updated = Signal(int, int)  # current, total
    frame_captured = Signal(object)  # frame for display
    collection_finished = Signal(int)  # total images collected
    collection_error = Signal(str)
    
    def __init__(self, person_name, save_dir, max_images=200):
        super().__init__()
        self.person_name = person_name
        self.save_dir = save_dir
        self.max_images = max_images
        self.is_running = True
    
    def stop(self):
        self.is_running = False
    
    def run(self):
        """Collect face images from camera"""
        try:
            cap = cv2.VideoCapture(0)
            if not cap.isOpened():
                self.collection_error.emit("Cannot open camera!")
                return

            face_cascade = cv2.CascadeClassifier(
                cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'
            )
            
            os.makedirs(self.save_dir, exist_ok=True)
            
            count = 0
            name_no_space = self.person_name.replace(" ", "")
            
            while self.is_running and count < self.max_images:
                ret, frame = cap.read()
                if not ret:
                    break
                
                gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                faces = face_cascade.detectMultiScale(gray, 1.1, 5, minSize=(30, 30))
                
                # Draw rectangles on faces
                display_frame = frame.copy()
                for (x, y, w, h) in faces:
                    cv2.rectangle(display_frame, (x, y), (x+w, y+h), (0, 255, 0), 2)
                
                # Add info text
                cv2.putText(display_frame, f"Collecting: {count}/{self.max_images}", 
                           (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
                cv2.putText(display_frame, f"Person: {self.person_name}", 
                           (10, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 0), 2)
                
                self.frame_captured.emit(display_frame)
                
                if len(faces) > 0:
                    x, y, w, h = faces[0]
                    face_roi = frame[y:y+h, x:x+w]  # Use color image, not grayscale
                    
                    # Resize to 160x160 for FaceNet
                    face_resized = cv2.resize(face_roi, (160, 160), interpolation=cv2.INTER_LINEAR)
                    
                    img_num = count + 1
                    filename = f"{name_no_space}. ({img_num}).jpg"
                    filepath = os.path.join(self.save_dir, filename)
                    cv2.imwrite(filepath, face_resized)
                    
                    count += 1
                    self.progress_updated.emit(count, self.max_images)
                
                self.msleep(100)  # 100ms delay between captures
            
            cap.release()
            self.collection_finished.emit(count)
            
        except Exception as e:
            self.collection_error.emit(str(e))


class TrainingWorker(QThread):
    """Worker thread for training the face recognition model
    
    Features:
    1. Data Augmentation (rotation, flip, brightness, contrast)
    2. Regularization (Cross-validation, class balancing)
    3. Training visualization (accuracy curves, confusion matrix)
    4. Incremental training support
    """
    
    progress_updated = Signal(str)  # status message
    training_finished = Signal(bool, str)  # success, message
    
    def __init__(self, data_dir, model_path, classifier_path, incremental=True):
        super().__init__()
        self.data_dir = data_dir
        self.model_path = model_path
        self.classifier_path = classifier_path
        self.incremental = incremental
        self.reports_dir = "training_reports"
        os.makedirs(self.reports_dir, exist_ok=True)
    
    def _load_existing_data(self):
        """Load existing classifier data including embeddings"""
        if not os.path.exists(self.classifier_path):
            return None, [], {}
        
        try:
            with open(self.classifier_path, 'rb') as f:
                data = pickle.load(f)
            
            if len(data) == 4:
                model, class_names, embeddings_dict, _ = data
                return model, class_names, embeddings_dict
            elif len(data) == 2:
                model, class_names = data
                return model, class_names, {}
            else:
                return None, [], {}
        except Exception as e:
            print(f"Error loading existing model: {e}")
            return None, [], {}
    
    def _save_classifier(self, model, class_names, embeddings_dict, training_info=None):
        """Save classifier with embeddings and training info"""
        with open(self.classifier_path, 'wb') as f:
            pickle.dump((model, class_names, embeddings_dict, 'v2'), f)
        
        # Save training info separately
        if training_info:
            info_path = self.classifier_path.replace('.pkl', '_info.pkl')
            with open(info_path, 'wb') as f:
                pickle.dump(training_info, f)
    
    def _augment_image(self, image):
        """Apply data augmentation to image
        
        Augmentations:
        - Random horizontal flip
        - Random rotation (-15 to +15 degrees)
        - Random brightness adjustment
        - Random contrast adjustment
        """
        augmented = []
        
        # Original
        augmented.append(image.copy())
        
        # Horizontal flip
        augmented.append(cv2.flip(image, 1))
        
        # Random rotations
        for angle in [-10, 10]:
            h, w = image.shape[:2]
            M = cv2.getRotationMatrix2D((w/2, h/2), angle, 1.0)
            rotated = cv2.warpAffine(image, M, (w, h), borderMode=cv2.BORDER_REPLICATE)
            augmented.append(rotated)
        
        # Brightness variations
        for beta in [-30, 30]:
            bright = cv2.convertScaleAbs(image, alpha=1.0, beta=beta)
            augmented.append(bright)
        
        # Contrast variations
        for alpha in [0.8, 1.2]:
            contrast = cv2.convertScaleAbs(image, alpha=alpha, beta=0)
            augmented.append(contrast)
        
        return augmented
    
    def _generate_training_plots(self, X, y, class_names, model, cv_scores, timestamp):
        """Generate training visualization plots"""
        import matplotlib
        matplotlib.use('Agg')  # Non-interactive backend
        import matplotlib.pyplot as plt
        from sklearn.metrics import confusion_matrix, classification_report, silhouette_score
        from sklearn.decomposition import PCA
        from sklearn.manifold import TSNE
        import seaborn as sns
        
        report_dir = os.path.join(self.reports_dir, timestamp)
        os.makedirs(report_dir, exist_ok=True)
        
        y_pred = model.predict(X)
        accuracy = np.mean(y_pred == y)
        
        # Set style
        plt.style.use('seaborn-v0_8-whitegrid')
        
        # ============================================
        # 1. Cross-validation scores plot
        # ============================================
        plt.figure(figsize=(10, 6))
        folds = range(1, len(cv_scores) + 1)
        bars = plt.bar(folds, cv_scores, color='steelblue', alpha=0.8, edgecolor='navy')
        plt.axhline(y=np.mean(cv_scores), color='red', linestyle='--', linewidth=2, label=f'Mean: {np.mean(cv_scores):.4f}')
        plt.fill_between([0.5, 5.5], np.mean(cv_scores) - np.std(cv_scores), np.mean(cv_scores) + np.std(cv_scores), 
                        alpha=0.2, color='red', label=f'Std: ±{np.std(cv_scores):.4f}')
        plt.xlabel('Fold', fontsize=12)
        plt.ylabel('Accuracy', fontsize=12)
        plt.title('5-Fold Stratified Cross-Validation Scores', fontsize=14, fontweight='bold')
        plt.legend(loc='lower right')
        plt.ylim(0.95, 1.01)
        for i, v in enumerate(cv_scores):
            plt.text(i + 1, v + 0.003, f'{v:.3f}', ha='center', fontsize=10, fontweight='bold')
        plt.tight_layout()
        plt.savefig(os.path.join(report_dir, '01_cv_scores.png'), dpi=150, bbox_inches='tight')
        plt.close()
        
        # ============================================
        # 2. Class distribution plot
        # ============================================
        plt.figure(figsize=(16, 6))
        unique, counts = np.unique(y, return_counts=True)
        colors = plt.cm.viridis(np.linspace(0, 0.8, len(unique)))
        bars = plt.bar(range(len(unique)), counts, color=colors, alpha=0.8, edgecolor='black', linewidth=0.5)
        plt.axhline(y=np.mean(counts), color='red', linestyle='--', linewidth=2, label=f'Mean: {np.mean(counts):.0f}')
        plt.xlabel('Class Index', fontsize=12)
        plt.ylabel('Number of Samples', fontsize=12)
        plt.title(f'Class Distribution ({len(class_names)} classes, {len(y):,} total samples)', fontsize=14, fontweight='bold')
        plt.legend()
        plt.tight_layout()
        plt.savefig(os.path.join(report_dir, '02_class_distribution.png'), dpi=150, bbox_inches='tight')
        plt.close()
        
        # ============================================
        # 3. PCA visualization (2D)
        # ============================================
        self.progress_updated.emit("  - Generating PCA visualization...")
        plt.figure(figsize=(14, 10))
        pca = PCA(n_components=2)
        X_pca = pca.fit_transform(X)
        
        colors = plt.cm.tab20(np.linspace(0, 1, min(20, len(class_names))))
        for i in range(min(20, len(class_names))):
            mask = y == i
            plt.scatter(X_pca[mask, 0], X_pca[mask, 1], 
                       c=[colors[i % 20]], label=class_names[i][:15], alpha=0.6, s=30)
        
        plt.xlabel(f'Principal Component 1 ({pca.explained_variance_ratio_[0]*100:.1f}% variance)', fontsize=12)
        plt.ylabel(f'Principal Component 2 ({pca.explained_variance_ratio_[1]*100:.1f}% variance)', fontsize=12)
        plt.title('PCA Visualization of Face Embeddings (First 20 Classes)', fontsize=14, fontweight='bold')
        plt.legend(bbox_to_anchor=(1.05, 1), loc='upper left', fontsize=8)
        plt.tight_layout()
        plt.savefig(os.path.join(report_dir, '03_pca_2d.png'), dpi=150, bbox_inches='tight')
        plt.close()
        
        # ============================================
        # 4. PCA Explained Variance
        # ============================================
        plt.figure(figsize=(10, 6))
        pca_full = PCA(n_components=min(50, X.shape[1]))
        pca_full.fit(X)
        
        cumsum = np.cumsum(pca_full.explained_variance_ratio_)
        plt.bar(range(1, len(pca_full.explained_variance_ratio_) + 1), 
               pca_full.explained_variance_ratio_, alpha=0.7, label='Individual')
        plt.plot(range(1, len(cumsum) + 1), cumsum, 'ro-', label='Cumulative')
        plt.axhline(y=0.95, color='g', linestyle='--', label='95% threshold')
        
        # Find number of components for 95% variance
        n_95 = np.argmax(cumsum >= 0.95) + 1
        plt.axvline(x=n_95, color='g', linestyle=':', alpha=0.7)
        plt.text(n_95 + 1, 0.5, f'{n_95} components\nfor 95% variance', fontsize=10)
        
        plt.xlabel('Principal Component', fontsize=12)
        plt.ylabel('Explained Variance Ratio', fontsize=12)
        plt.title('PCA Explained Variance Analysis', fontsize=14, fontweight='bold')
        plt.legend()
        plt.tight_layout()
        plt.savefig(os.path.join(report_dir, '04_pca_variance.png'), dpi=150, bbox_inches='tight')
        plt.close()
        
        # ============================================
        # 5. t-SNE visualization (if not too many samples)
        # ============================================
        if len(y) <= 10000:
            self.progress_updated.emit("  - Generating t-SNE visualization (this may take a while)...")
            plt.figure(figsize=(14, 10))
            
            # Sample if too many
            if len(y) > 5000:
                idx = np.random.choice(len(y), 5000, replace=False)
                X_sample, y_sample = X[idx], y[idx]
            else:
                X_sample, y_sample = X, y
            
            tsne = TSNE(n_components=2, random_state=42, perplexity=30, n_iter=1000)
            X_tsne = tsne.fit_transform(X_sample)
            
            colors = plt.cm.tab20(np.linspace(0, 1, min(20, len(class_names))))
            for i in range(min(20, len(class_names))):
                mask = y_sample == i
                if np.sum(mask) > 0:
                    plt.scatter(X_tsne[mask, 0], X_tsne[mask, 1], 
                               c=[colors[i % 20]], label=class_names[i][:15], alpha=0.6, s=30)
            
            plt.xlabel('t-SNE Dimension 1', fontsize=12)
            plt.ylabel('t-SNE Dimension 2', fontsize=12)
            plt.title('t-SNE Visualization of Face Embeddings', fontsize=14, fontweight='bold')
            plt.legend(bbox_to_anchor=(1.05, 1), loc='upper left', fontsize=8)
            plt.tight_layout()
            plt.savefig(os.path.join(report_dir, '05_tsne.png'), dpi=150, bbox_inches='tight')
            plt.close()
        
        # ============================================
        # 6. Embedding Statistics Heatmap
        # ============================================
        self.progress_updated.emit("  - Generating embedding statistics...")
        plt.figure(figsize=(12, 8))
        
        # Calculate mean embedding per class
        class_means = []
        for i in range(len(class_names)):
            mask = y == i
            class_means.append(np.mean(X[mask], axis=0))
        class_means = np.array(class_means)
        
        # Show first 50 dimensions
        sns.heatmap(class_means[:, :50], cmap='RdBu_r', center=0,
                   xticklabels=range(50), yticklabels=[n[:12] for n in class_names])
        plt.xlabel('Embedding Dimension (first 50)', fontsize=12)
        plt.ylabel('Class', fontsize=12)
        plt.title('Mean Embedding Values per Class (First 50 Dimensions)', fontsize=14, fontweight='bold')
        plt.tight_layout()
        plt.savefig(os.path.join(report_dir, '06_embedding_heatmap.png'), dpi=150, bbox_inches='tight')
        plt.close()
        
        # ============================================
        # 7. Inter-class Distance Matrix
        # ============================================
        self.progress_updated.emit("  - Generating inter-class distance matrix...")
        plt.figure(figsize=(14, 12))
        
        # Calculate pairwise distances between class centroids
        from scipy.spatial.distance import pdist, squareform
        distances = squareform(pdist(class_means, metric='euclidean'))
        
        mask = np.triu(np.ones_like(distances, dtype=bool), k=1)
        sns.heatmap(distances, mask=None, cmap='YlOrRd', annot=False,
                   xticklabels=[n[:10] for n in class_names],
                   yticklabels=[n[:10] for n in class_names])
        plt.title('Inter-Class Distance Matrix (Euclidean)', fontsize=14, fontweight='bold')
        plt.tight_layout()
        plt.savefig(os.path.join(report_dir, '07_class_distances.png'), dpi=150, bbox_inches='tight')
        plt.close()
        
        # ============================================
        # 8. Embedding Distribution (Histogram)
        # ============================================
        plt.figure(figsize=(12, 6))
        
        # Sample some dimensions
        dims_to_plot = [0, 100, 200, 300, 400, 511]
        for i, dim in enumerate(dims_to_plot):
            if dim < X.shape[1]:
                plt.subplot(2, 3, i + 1)
                plt.hist(X[:, dim], bins=50, alpha=0.7, color=plt.cm.tab10(i))
                plt.xlabel(f'Dimension {dim}')
                plt.ylabel('Frequency')
                plt.title(f'Dim {dim} Distribution')
        
        plt.suptitle('Embedding Value Distribution (Selected Dimensions)', fontsize=14, fontweight='bold')
        plt.tight_layout()
        plt.savefig(os.path.join(report_dir, '08_embedding_distribution.png'), dpi=150, bbox_inches='tight')
        plt.close()
        
        # ============================================
        # 9. Per-Class Accuracy (from CV predictions)
        # ============================================
        plt.figure(figsize=(16, 6))
        
        # Calculate per-class accuracy
        per_class_acc = []
        for i in range(len(class_names)):
            mask = y == i
            if np.sum(mask) > 0:
                class_acc = np.mean(y_pred[mask] == y[mask])
                per_class_acc.append(class_acc)
            else:
                per_class_acc.append(0)
        
        colors = ['green' if acc >= 0.99 else 'orange' if acc >= 0.95 else 'red' for acc in per_class_acc]
        bars = plt.bar(range(len(per_class_acc)), per_class_acc, color=colors, alpha=0.8, edgecolor='black', linewidth=0.5)
        plt.axhline(y=np.mean(per_class_acc), color='blue', linestyle='--', linewidth=2, label=f'Mean: {np.mean(per_class_acc):.4f}')
        plt.xlabel('Class Index', fontsize=12)
        plt.ylabel('Accuracy', fontsize=12)
        plt.title('Per-Class Training Accuracy', fontsize=14, fontweight='bold')
        plt.ylim(0.9, 1.01)
        plt.legend()
        plt.tight_layout()
        plt.savefig(os.path.join(report_dir, '09_per_class_accuracy.png'), dpi=150, bbox_inches='tight')
        plt.close()
        
        # ============================================
        # 10. Confusion Matrix
        # ============================================
        if len(class_names) <= 50:
            self.progress_updated.emit("  - Generating confusion matrix...")
            plt.figure(figsize=(20, 18))
            cm = confusion_matrix(y, y_pred)
            
            # Normalize
            cm_normalized = cm.astype('float') / cm.sum(axis=1)[:, np.newaxis]
            
            sns.heatmap(cm_normalized, annot=False, cmap='Blues',
                       xticklabels=[n[:8] for n in class_names],
                       yticklabels=[n[:8] for n in class_names])
            plt.xlabel('Predicted Label', fontsize=12)
            plt.ylabel('True Label', fontsize=12)
            plt.title('Normalized Confusion Matrix', fontsize=14, fontweight='bold')
            plt.tight_layout()
            plt.savefig(os.path.join(report_dir, '10_confusion_matrix.png'), dpi=150, bbox_inches='tight')
            plt.close()
        
        # ============================================
        # 11. Training Summary Report
        # ============================================
        plt.figure(figsize=(12, 10))
        plt.axis('off')
        
        summary_text = f"""
╔══════════════════════════════════════════════════════════════════╗
║                      TRAINING REPORT                              ║
╠══════════════════════════════════════════════════════════════════╣
║  Date: {timestamp}                                      ║
║  Model: SVM Classifier with RBF Kernel                           ║
╠══════════════════════════════════════════════════════════════════╣
║                    DATASET STATISTICS                             ║
╠══════════════════════════════════════════════════════════════════╣
║  Total Classes:        {len(class_names):>6}                                     ║
║  Total Samples:        {len(y):>6}                                     ║
║  Samples per Class:    {len(y) // len(class_names):>6} (avg)                               ║
║  Embedding Dimension:  {X.shape[1]:>6}                                     ║
║  Min Samples/Class:    {min(counts):>6}                                     ║
║  Max Samples/Class:    {max(counts):>6}                                     ║
╠══════════════════════════════════════════════════════════════════╣
║                    TRAINING RESULTS                               ║
╠══════════════════════════════════════════════════════════════════╣
║  Training Accuracy:    {accuracy * 100:>6.2f}%                                   ║
║  CV Mean Accuracy:     {np.mean(cv_scores) * 100:>6.2f}%                                   ║
║  CV Std Deviation:     {np.std(cv_scores) * 100:>6.2f}%                                   ║
║  CV Min Accuracy:      {np.min(cv_scores) * 100:>6.2f}%                                   ║
║  CV Max Accuracy:      {np.max(cv_scores) * 100:>6.2f}%                                   ║
╠══════════════════════════════════════════════════════════════════╣
║                    SVM PARAMETERS                                 ║
╠══════════════════════════════════════════════════════════════════╣
║  Kernel:               RBF (Radial Basis Function)               ║
║  C (Regularization):   1.0                                       ║
║  Gamma:                scale (auto)                              ║
║  Class Weight:         balanced                                  ║
╠══════════════════════════════════════════════════════════════════╣
║                    DATA AUGMENTATION                              ║
╠══════════════════════════════════════════════════════════════════╣
║  • Horizontal Flip                                               ║
║  • Rotation (±10°)                                               ║
║  • Brightness Adjustment (±30)                                   ║
║  • Contrast Adjustment (0.8x, 1.2x)                              ║
║  • Augmentation Factor: 8x                                       ║
╚══════════════════════════════════════════════════════════════════╝
"""
        plt.text(0.05, 0.95, summary_text, transform=plt.gca().transAxes,
                fontsize=10, verticalalignment='top', fontfamily='monospace',
                bbox=dict(boxstyle='round', facecolor='lightyellow', alpha=0.8, edgecolor='orange'))
        plt.tight_layout()
        plt.savefig(os.path.join(report_dir, '11_training_summary.png'), dpi=150, bbox_inches='tight')
        plt.close()
        
        # ============================================
        # 12. Model Architecture Diagram
        # ============================================
        plt.figure(figsize=(14, 8))
        plt.axis('off')
        
        arch_text = """
┌─────────────────────────────────────────────────────────────────────────────────┐
│                           FACE RECOGNITION PIPELINE                              │
└─────────────────────────────────────────────────────────────────────────────────┘

    ┌──────────────┐      ┌──────────────┐      ┌──────────────┐      ┌──────────────┐
    │              │      │              │      │              │      │              │
    │  Input Image │ ───► │    MTCNN     │ ───► │   FaceNet    │ ───► │     SVM      │
    │  (Camera)    │      │ Face Detect  │      │  Embedding   │      │  Classifier  │
    │              │      │              │      │              │      │              │
    └──────────────┘      └──────────────┘      └──────────────┘      └──────────────┘
          │                     │                     │                     │
          ▼                     ▼                     ▼                     ▼
    ┌──────────────┐      ┌──────────────┐      ┌──────────────┐      ┌──────────────┐
    │  Raw Frame   │      │  Face ROI    │      │  512-dim     │      │  Class Name  │
    │  (BGR)       │      │  160x160     │      │  Vector      │      │  + Confidence│
    └──────────────┘      └──────────────┘      └──────────────┘      └──────────────┘


    ┌─────────────────────────────────────────────────────────────────────────────┐
    │                              TRAINING FLOW                                   │
    └─────────────────────────────────────────────────────────────────────────────┘

    ┌──────────────┐      ┌──────────────┐      ┌──────────────┐      ┌──────────────┐
    │   Dataset    │      │    Data      │      │   FaceNet    │      │     SVM      │
    │   Images     │ ───► │ Augmentation │ ───► │  Embedding   │ ───► │   Training   │
    │  (Raw)       │      │   (8x)       │      │  Extraction  │      │  (RBF Kernel)│
    └──────────────┘      └──────────────┘      └──────────────┘      └──────────────┘
          │                     │                     │                     │
          ▼                     ▼                     ▼                     ▼
      200 imgs/class      1600 imgs/class        512-dim vectors      Trained Model
"""
        plt.text(0.02, 0.95, arch_text, transform=plt.gca().transAxes,
                fontsize=9, verticalalignment='top', fontfamily='monospace',
                bbox=dict(boxstyle='round', facecolor='lightcyan', alpha=0.8))
        plt.tight_layout()
        plt.savefig(os.path.join(report_dir, '12_architecture.png'), dpi=150, bbox_inches='tight')
        plt.close()
        
        # ============================================
        # 13. Augmentation Examples (if images available)
        # ============================================
        self.progress_updated.emit("  - Generating augmentation examples...")
        plt.figure(figsize=(14, 6))
        
        # Create sample augmentation visualization
        sample_img = np.random.randint(100, 200, (160, 160, 3), dtype=np.uint8)
        augmented = self._augment_image(sample_img)
        
        titles = ['Original', 'H-Flip', 'Rot -10°', 'Rot +10°', 
                 'Bright -30', 'Bright +30', 'Contrast 0.8x', 'Contrast 1.2x']
        
        for i, (img, title) in enumerate(zip(augmented, titles)):
            plt.subplot(2, 4, i + 1)
            plt.imshow(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))
            plt.title(title, fontsize=10)
            plt.axis('off')
        
        plt.suptitle('Data Augmentation Examples', fontsize=14, fontweight='bold')
        plt.tight_layout()
        plt.savefig(os.path.join(report_dir, '13_augmentation_examples.png'), dpi=150, bbox_inches='tight')
        plt.close()
        
        # ============================================
        # 14. Class Names List
        # ============================================
        plt.figure(figsize=(12, max(8, len(class_names) * 0.25)))
        plt.axis('off')
        
        # Create class list text
        class_list = "CLASS LIST\n" + "=" * 50 + "\n\n"
        for i, name in enumerate(class_names):
            mask = y == i
            count = np.sum(mask)
            class_list += f"{i:3d}. {name:<30} ({count:>5} samples)\n"
        
        plt.text(0.05, 0.95, class_list, transform=plt.gca().transAxes,
                fontsize=9, verticalalignment='top', fontfamily='monospace',
                bbox=dict(boxstyle='round', facecolor='white', alpha=0.8))
        plt.tight_layout()
        plt.savefig(os.path.join(report_dir, '14_class_list.png'), dpi=150, bbox_inches='tight')
        plt.close()
        
        self.progress_updated.emit(f"  - Generated 14 visualization files")
        
        return report_dir
    
    def run(self):
        """Train the classifier with augmentation and regularization"""
        try:
            import tensorflow as tf
            from src import facenet
            import math
            from sklearn.svm import SVC
            from sklearn.model_selection import cross_val_score, StratifiedKFold
            from sklearn.preprocessing import StandardScaler
            from datetime import datetime
            
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            
            self.progress_updated.emit("Loading face recognition model...")
            
            with tf.Graph().as_default():
                with tf.compat.v1.Session() as sess:
                    # Load current dataset from folder
                    self.progress_updated.emit("Loading dataset...")
                    dataset = facenet.get_dataset(self.data_dir)
                    
                    if len(dataset) == 0:
                        self.training_finished.emit(False, "No data found in dataset directory!")
                        return
                    
                    current_class_names = [cls.name.replace('_', ' ') for cls in dataset]
                    
                    # Load existing model data
                    existing_model, existing_classes, existing_embeddings = self._load_existing_data()
                    
                    # Determine which classes need embedding computation
                    if self.incremental and existing_embeddings:
                        self.progress_updated.emit("Incremental mode - checking for new/changed classes...")
                        classes_to_compute = []
                        
                        for cls in dataset:
                            cls_name = cls.name.replace('_', ' ')
                            current_count = len(cls.image_paths)
                            
                            if cls_name in existing_embeddings:
                                stored_count = existing_embeddings[cls_name].get('count', 0)
                                if current_count != stored_count:
                                    classes_to_compute.append(cls)
                                    self.progress_updated.emit(f"Class '{cls_name}' changed: {stored_count} -> {current_count} images")
                            else:
                                classes_to_compute.append(cls)
                                self.progress_updated.emit(f"New class found: '{cls_name}' ({current_count} images)")
                        
                        if not classes_to_compute:
                            self.progress_updated.emit("No changes detected - model is up to date")
                            self.training_finished.emit(True, "Model is already up to date!")
                            return
                    else:
                        classes_to_compute = dataset
                        existing_embeddings = {}
                    
                    # Load FaceNet model
                    self.progress_updated.emit("Loading FaceNet model...")
                    facenet.load_model(self.model_path)
                    
                    images_placeholder = tf.compat.v1.get_default_graph().get_tensor_by_name("input:0")
                    embeddings_tensor = tf.compat.v1.get_default_graph().get_tensor_by_name("embeddings:0")
                    phase_train_placeholder = tf.compat.v1.get_default_graph().get_tensor_by_name("phase_train:0")
                    embedding_size = embeddings_tensor.get_shape()[1]
                    
                    self.progress_updated.emit(f"[INFO] Embedding size: {embedding_size}")
                    self.progress_updated.emit("=" * 50)
                    self.progress_updated.emit("[PHASE 1: COMPUTING EMBEDDINGS WITH AUGMENTATION]")
                    self.progress_updated.emit("=" * 50)
                    
                    # Compute embeddings with augmentation
                    new_embeddings = {}
                    batch_size = 90
                    image_size = 160
                    total_augmented = 0
                    
                    for cls_idx, cls in enumerate(classes_to_compute):
                        cls_name = cls.name.replace('_', ' ')
                        paths = cls.image_paths
                        nrof_images = len(paths)
                        
                        self.progress_updated.emit(f"[Class {cls_idx+1}/{len(classes_to_compute)}] {cls_name}")
                        self.progress_updated.emit(f"  - Original images: {nrof_images}")
                        
                        # Load and augment images
                        all_images = []
                        for path in paths:
                            img = cv2.imread(path)
                            if img is None:
                                continue
                            img = cv2.resize(img, (image_size, image_size))
                            
                            # Apply augmentation
                            augmented = self._augment_image(img)
                            all_images.extend(augmented)
                        
                        if len(all_images) == 0:
                            self.progress_updated.emit(f"  - WARNING: No valid images found!")
                            continue
                        
                        # Convert to numpy and prewhiten
                        all_images = np.array(all_images)
                        
                        self.progress_updated.emit(f"  - After augmentation: {len(all_images)} images (x{len(all_images)//nrof_images})")
                        
                        # Compute embeddings in batches
                        nrof_aug_images = len(all_images)
                        nrof_batches = int(math.ceil(1.0 * nrof_aug_images / batch_size))
                        emb_array = np.zeros((nrof_aug_images, embedding_size))
                        
                        for i in range(nrof_batches):
                            start_idx = i * batch_size
                            end_idx = min((i + 1) * batch_size, nrof_aug_images)
                            batch_images = all_images[start_idx:end_idx]
                            
                            # Prewhiten each image
                            batch_prewhitened = np.array([facenet.prewhiten(img) for img in batch_images])
                            
                            feed_dict = {images_placeholder: batch_prewhitened, phase_train_placeholder: False}
                            emb_array[start_idx:end_idx, :] = sess.run(embeddings_tensor, feed_dict=feed_dict)
                            
                            self.progress_updated.emit(f"  - Computing embeddings: batch {i+1}/{nrof_batches}")
                        
                        new_embeddings[cls_name] = {
                            'embeddings': emb_array,
                            'count': nrof_images,  # Original count (not augmented)
                            'augmented_count': nrof_aug_images
                        }
                        total_augmented += nrof_aug_images
                        
                        self.progress_updated.emit(f"  - DONE: {nrof_aug_images} embeddings computed")
                    
                    self.progress_updated.emit("=" * 50)
                    self.progress_updated.emit(f"[PHASE 1 COMPLETE] Total augmented samples: {total_augmented}")
                    self.progress_updated.emit("=" * 50)
                    
                    # Merge embeddings
                    self.progress_updated.emit("[PHASE 2: MERGING EMBEDDINGS]")
                    final_embeddings = {}
                    
                    if self.incremental and existing_embeddings:
                        existing_count = sum(d['embeddings'].shape[0] for k, d in existing_embeddings.items() if k != '_scaler_')
                        self.progress_updated.emit(f"  - Existing embeddings: {len(existing_embeddings)-1 if '_scaler_' in existing_embeddings else len(existing_embeddings)} classes, {existing_count} samples")
                        for cls_name, emb_data in existing_embeddings.items():
                            if cls_name != '_scaler_':
                                final_embeddings[cls_name] = emb_data
                    
                    for cls_name, emb_data in new_embeddings.items():
                        final_embeddings[cls_name] = emb_data
                    
                    self.progress_updated.emit(f"  - New embeddings: {len(new_embeddings)} classes, {total_augmented} samples")
                    
                    # Build training arrays
                    all_embeddings = []
                    all_labels = []
                    final_class_names = sorted(final_embeddings.keys())
                    
                    for label_idx, cls_name in enumerate(final_class_names):
                        emb_data = final_embeddings[cls_name]
                        emb_array = emb_data['embeddings']
                        n_samples = emb_array.shape[0]
                        
                        all_embeddings.append(emb_array)
                        all_labels.extend([label_idx] * n_samples)
                    
                    if len(final_class_names) < 2:
                        self.training_finished.emit(
                            False, 
                            f"Need at least 2 classes to train SVM! Currently have: {len(final_class_names)}"
                        )
                        return
                    
                    X = np.vstack(all_embeddings)
                    y = np.array(all_labels)
                    
                    self.progress_updated.emit("=" * 50)
                    self.progress_updated.emit("[PHASE 3: TRAINING SVM CLASSIFIER]")
                    self.progress_updated.emit("=" * 50)
                    self.progress_updated.emit(f"[INFO] Dataset prepared: {len(final_class_names)} classes, {len(y)} samples")
                    self.progress_updated.emit(f"[INFO] Embedding dimension: {X.shape[1]}")
                    
                    # Normalize embeddings
                    self.progress_updated.emit("[STEP 1/5] Normalizing embeddings with StandardScaler...")
                    scaler = StandardScaler()
                    X_scaled = scaler.fit_transform(X)
                    self.progress_updated.emit(f"[DONE] Normalization complete - Mean: {np.mean(X_scaled):.6f}, Std: {np.std(X_scaled):.6f}")
                    
                    # Cross-validation with detailed logging
                    self.progress_updated.emit("[STEP 2/5] Performing 5-fold Stratified Cross-Validation...")
                    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
                    
                    # Train SVM with RBF kernel and class balancing
                    model = SVC(
                        kernel='rbf',
                        C=1.0,
                        gamma='scale',
                        probability=True,
                        class_weight='balanced',
                        random_state=42
                    )
                    
                    self.progress_updated.emit("[INFO] SVM Parameters: kernel=RBF, C=1.0, gamma=scale, class_weight=balanced")
                    
                    # Manual cross-validation with detailed logging
                    cv_scores = []
                    for fold_idx, (train_idx, val_idx) in enumerate(cv.split(X_scaled, y)):
                        X_train, X_val = X_scaled[train_idx], X_scaled[val_idx]
                        y_train, y_val = y[train_idx], y[val_idx]
                        
                        self.progress_updated.emit(f"[CV Fold {fold_idx+1}/5] Training on {len(train_idx)} samples, validating on {len(val_idx)} samples...")
                        
                        fold_model = SVC(kernel='rbf', C=1.0, gamma='scale', probability=True, class_weight='balanced', random_state=42)
                        fold_model.fit(X_train, y_train)
                        
                        fold_score = fold_model.score(X_val, y_val)
                        cv_scores.append(fold_score)
                        
                        self.progress_updated.emit(f"[CV Fold {fold_idx+1}/5] Accuracy: {fold_score*100:.2f}%")
                    
                    cv_scores = np.array(cv_scores)
                    self.progress_updated.emit(f"[RESULT] CV Mean Accuracy: {np.mean(cv_scores)*100:.2f}% (+/- {np.std(cv_scores)*100:.2f}%)")
                    
                    # Final training on all data
                    self.progress_updated.emit("[STEP 3/5] Training final model on all data...")
                    self.progress_updated.emit(f"[INFO] Training samples: {len(y)}, Features: {X_scaled.shape[1]}")
                    model.fit(X_scaled, y)
                    
                    # Training accuracy
                    train_accuracy = model.score(X_scaled, y)
                    self.progress_updated.emit(f"[RESULT] Training Accuracy: {train_accuracy*100:.2f}%")
                    self.progress_updated.emit(f"[INFO] Support Vectors: {model.n_support_.sum()} ({model.n_support_.sum()/len(y)*100:.1f}% of samples)")
                    
                    # Generate training plots
                    self.progress_updated.emit("[STEP 4/5] Generating training reports and visualizations...")
                    report_dir = self._generate_training_plots(X_scaled, y, final_class_names, model, cv_scores, timestamp)
                    self.progress_updated.emit(f"[DONE] Reports saved to: {report_dir}")
                    
                    # Save training info
                    self.progress_updated.emit("[STEP 5/5] Saving model and metadata...")
                    training_info = {
                        'timestamp': timestamp,
                        'n_classes': len(final_class_names),
                        'n_samples': len(y),
                        'cv_scores': cv_scores.tolist(),
                        'cv_mean': float(np.mean(cv_scores)),
                        'cv_std': float(np.std(cv_scores)),
                        'train_accuracy': float(train_accuracy),
                        'n_support_vectors': int(model.n_support_.sum()),
                        'scaler_mean': scaler.mean_.tolist(),
                        'scaler_scale': scaler.scale_.tolist(),
                        'augmentation': ['flip', 'rotation', 'brightness', 'contrast'],
                        'svm_params': {'kernel': 'rbf', 'C': 1.0, 'gamma': 'scale', 'class_weight': 'balanced'}
                    }
                    
                    # Save scaler with model for inference
                    final_embeddings['_scaler_'] = {
                        'mean': scaler.mean_,
                        'scale': scaler.scale_
                    }
                    
                    # Save classifier
                    self._save_classifier(model, final_class_names, final_embeddings, training_info)
                    self.progress_updated.emit(f"[DONE] Model saved to: {self.classifier_path}")
                    
                    self.progress_updated.emit("=" * 50)
                    self.progress_updated.emit("[TRAINING COMPLETE]")
                    self.progress_updated.emit(f"  Classes: {len(final_class_names)}")
                    self.progress_updated.emit(f"  Samples: {len(y)} (with augmentation)")
                    self.progress_updated.emit(f"  CV Accuracy: {np.mean(cv_scores)*100:.2f}%")
                    self.progress_updated.emit(f"  Train Accuracy: {train_accuracy*100:.2f}%")
                    self.progress_updated.emit("=" * 50)
                    
                    self.training_finished.emit(
                        True, 
                        f"Successfully trained with {len(final_class_names)} classes ({len(y)} samples)\n"
                        f"CV Accuracy: {np.mean(cv_scores)*100:.2f}%\n"
                        f"Train Accuracy: {train_accuracy*100:.2f}%\n"
                        f"Reports saved to: {report_dir}"
                    )
                    
        except Exception as e:
            import traceback
            traceback.print_exc()
            self.training_finished.emit(False, f"Training error: {str(e)}")


class TestRecognitionWorker(QThread):
    """Worker thread for testing face recognition"""
    
    frame_captured = Signal(object)  # frame for display
    recognition_error = Signal(str)
    
    def __init__(self, model_path, classifier_path):
        super().__init__()
        self.model_path = model_path
        self.classifier_path = classifier_path
        self.is_running = True
        
        # Recognition parameters (same as face_rec_cam.py)
        self.MINSIZE = 20
        self.THRESHOLD = [0.6, 0.7, 0.7]
        self.FACTOR = 0.709
        self.INPUT_IMAGE_SIZE = 160
        self.RECOGNITION_THRESHOLD = 0.8
    
    def stop(self):
        self.is_running = False
    
    def run(self):
        """Run face recognition test"""
        import tensorflow.compat.v1 as tf
        tf.disable_v2_behavior()
        
        try:
            # Load classifier
            if not os.path.exists(self.classifier_path):
                self.recognition_error.emit("No trained model found! Train the model first.")
                return
            
            with open(self.classifier_path, 'rb') as f:
                data = pickle.load(f)
            
            scaler_mean = None
            scaler_scale = None
            embeddings_dict = {}
            
            if len(data) == 4:
                model, class_names, embeddings_dict, _ = data
                # Check for scaler in embeddings_dict
                if '_scaler_' in embeddings_dict:
                    scaler_info = embeddings_dict['_scaler_']
                    scaler_mean = scaler_info['mean']
                    scaler_scale = scaler_info['scale']
            elif len(data) == 2:
                model, class_names = data
            else:
                self.recognition_error.emit("Invalid classifier format!")
                return
            
            # Initialize TensorFlow session
            gpu_options = tf.GPUOptions(per_process_gpu_memory_fraction=0.6)
            sess = tf.Session(config=tf.ConfigProto(
                gpu_options=gpu_options,
                log_device_placement=False
            ))
            
            with sess.as_default():
                # Load FaceNet model
                from src import facenet
                facenet.load_model(self.model_path)
                
                images_placeholder = tf.get_default_graph().get_tensor_by_name("input:0")
                embeddings_tensor = tf.get_default_graph().get_tensor_by_name("embeddings:0")
                phase_train_placeholder = tf.get_default_graph().get_tensor_by_name("phase_train:0")
                
                # Create MTCNN
                from src.align import detect_face
                pnet, rnet, onet = detect_face.create_mtcnn(sess, "src/align")
                
                # Open camera
                cap = cv2.VideoCapture(0)
                if not cap.isOpened():
                    self.recognition_error.emit("Cannot open camera!")
                    return
                
                while self.is_running:
                    ret, frame = cap.read()
                    if not ret:
                        continue
                    
                    frame = cv2.flip(frame, 1)
                    
                    # Detect faces using MTCNN
                    bounding_boxes, _ = detect_face.detect_face(
                        frame, self.MINSIZE, pnet, rnet, onet,
                        self.THRESHOLD, self.FACTOR
                    )
                    
                    faces_found = bounding_boxes.shape[0]
                    
                    if faces_found > 0:
                        for i in range(faces_found):
                            bb = bounding_boxes[i, 0:4].astype(int)
                            
                            # Check face size
                            face_height = bb[3] - bb[1]
                            frame_height = frame.shape[0]
                            
                            if (face_height / frame_height) > 0.15:
                                # Crop and preprocess face
                                cropped = frame[max(0, bb[1]):bb[3], max(0, bb[0]):bb[2], :]
                                if cropped.size == 0:
                                    cv2.rectangle(frame, (bb[0], bb[1]), (bb[2], bb[3]), (0, 0, 255), 2)
                                    self._draw_label(frame, "Unknown: 0.00%", bb, (0, 0, 255))
                                    continue
                                
                                scaled = cv2.resize(cropped, (self.INPUT_IMAGE_SIZE, self.INPUT_IMAGE_SIZE),
                                                   interpolation=cv2.INTER_CUBIC)
                                scaled = facenet.prewhiten(scaled)
                                scaled_reshape = scaled.reshape(-1, self.INPUT_IMAGE_SIZE, self.INPUT_IMAGE_SIZE, 3)
                                
                                # Get embedding
                                feed_dict = {
                                    images_placeholder: scaled_reshape,
                                    phase_train_placeholder: False
                                }
                                emb_array = sess.run(embeddings_tensor, feed_dict=feed_dict)
                                
                                # Apply scaler if available
                                if scaler_mean is not None and scaler_scale is not None:
                                    emb_array = (emb_array - scaler_mean) / scaler_scale
                                
                                # Predict
                                predictions = model.predict_proba(emb_array)
                                best_class_idx = np.argmax(predictions, axis=1)[0]
                                probability = predictions[0, best_class_idx]
                                
                                if probability > self.RECOGNITION_THRESHOLD:
                                    name = class_names[best_class_idx]
                                    label = f"{name}: {probability*100:.2f}%"
                                    color = (0, 255, 0)  # Green
                                else:
                                    label = f"Unknown: {probability*100:.2f}%"
                                    color = (0, 0, 255)  # Red
                                
                                cv2.rectangle(frame, (bb[0], bb[1]), (bb[2], bb[3]), color, 2)
                                self._draw_label(frame, label, bb, color)
                            else:
                                # Face too small
                                cv2.rectangle(frame, (bb[0], bb[1]), (bb[2], bb[3]), (0, 0, 255), 2)
                                self._draw_label(frame, "Too far", bb, (0, 0, 255))
                    
                    # Add test mode indicator
                    scaler_status = "with scaler" if scaler_mean is not None else "no scaler"
                    cv2.putText(frame, f"TEST MODE - Recognition Only ({scaler_status})", (10, 30),
                               cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)
                    cv2.putText(frame, f"Model: {len(class_names)} classes", (10, 60),
                               cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1)
                    
                    self.frame_captured.emit(frame)
                    self.msleep(30)  # ~30 FPS
                
                cap.release()
            
            sess.close()
            
        except Exception as e:
            import traceback
            traceback.print_exc()
            self.recognition_error.emit(f"Recognition error: {str(e)}")
    
    def _draw_label(self, frame, label, bb, color):
        """Draw label with background above bounding box"""
        font = cv2.FONT_HERSHEY_SIMPLEX
        font_scale = 0.6
        thickness = 2
        
        (text_width, text_height), _ = cv2.getTextSize(label, font, font_scale, thickness)
        
        label_x = bb[0]
        label_y = bb[1] - 10
        
        if label_y - text_height < 0:
            label_y = bb[1] + text_height + 10
        
        cv2.rectangle(frame, 
                     (label_x, label_y - text_height - 5),
                     (label_x + text_width + 10, label_y + 5),
                     color, -1)
        
        cv2.putText(frame, label, (label_x + 5, label_y),
                   font, font_scale, (255, 255, 255), thickness, cv2.LINE_AA)


class AddPersonDialog(QDialog):
    """Dialog for adding a new person to dataset"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Add New Person")
        self.setFixedSize(400, 200)
        self.setStyleSheet("""
            QDialog { background-color: #1a1a2e; }
            QLabel { color: #e0e0e0; }
            QLineEdit {
                padding: 8px;
                border: 1px solid #4a4a6a;
                border-radius: 4px;
                background-color: #2d2d4a;
                color: #e0e0e0;
            }
            QLineEdit:focus { border-color: #e53935; }
        """)
        
        layout = QFormLayout(self)
        layout.setSpacing(15)
        
        # Name field
        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("Enter person name (e.g., Nguyen Van A)")
        layout.addRow("Name:", self.name_edit)
        
        # Student ID field (optional)
        self.mssv_edit = QLineEdit()
        self.mssv_edit.setPlaceholderText("Optional - Student ID")
        layout.addRow("Student ID:", self.mssv_edit)
        
        # Buttons
        btn_layout = QHBoxLayout()
        
        save_btn = QPushButton("Start Collection")
        save_btn.setStyleSheet("""
            QPushButton {
                background-color: #43a047;
                color: white;
                border: none;
                padding: 10px 20px;
                border-radius: 4px;
                font-weight: bold;
            }
            QPushButton:hover { background-color: #4caf50; }
        """)
        save_btn.clicked.connect(self.accept)
        btn_layout.addWidget(save_btn)
        
        cancel_btn = QPushButton("Cancel")
        cancel_btn.setStyleSheet("""
            QPushButton {
                background-color: #2d2d4a;
                color: #e0e0e0;
                border: 1px solid #4a4a6a;
                padding: 10px 20px;
                border-radius: 4px;
            }
            QPushButton:hover { background-color: #3d3d5a; }
        """)
        cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(cancel_btn)
        
        layout.addRow(btn_layout)
    
    def get_data(self):
        return {
            'name': self.name_edit.text().strip(),
            'mssv': self.mssv_edit.text().strip()
        }


class CameraPreviewWidget(QWidget):
    """Widget to display camera preview during collection"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(480, 360)
        self.setStyleSheet("background-color: #0a0a1a; border-radius: 4px;")
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        
        self.image_label = QLabel()
        self.image_label.setAlignment(Qt.AlignCenter)
        self.image_label.setStyleSheet("color: #b0b0b0; font-size: 14px;")
        self.image_label.setText("Camera preview\n\nClick 'Start Collection' to begin")
        self.image_label.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        
        layout.addWidget(self.image_label)
    
    def update_frame(self, frame):
        """Update the camera frame"""
        if frame is None:
            return
        
        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        h, w, ch = frame_rgb.shape
        bytes_per_line = ch * w
        qt_image = QImage(frame_rgb.data, w, h, bytes_per_line, QImage.Format_RGB888)
        
        # Scale to fit widget
        scaled = qt_image.scaled(self.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation)
        self.image_label.setPixmap(QPixmap.fromImage(scaled))
    
    def show_idle(self):
        """Show idle message"""
        self.image_label.clear()
        self.image_label.setText("Camera preview\n\nClick 'Start Collection' to begin")


class DatasetManagementWidget(QWidget):
    """Widget for managing face dataset - collection and training"""
    
    schedule_tab_clicked = Signal()
    history_tab_clicked = Signal()
    
    def __init__(self, parent=None):
        super().__init__(parent)
        
        self.dataset_dir = "Dataset/FaceData/raw"
        self.processed_dir = "Dataset/FaceData/processed"
        self.model_path = "Models/20180402-114759.pb"
        self.classifier_path = "Models/facemodel.pkl"
        
        self.collection_worker = None
        self.training_worker = None
        self.test_worker = None
        
        self.setup_ui()
        self.load_trained_classes()
    
    def setup_ui(self):
        """Setup the dataset management UI"""
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(10, 5, 10, 10)
        main_layout.setSpacing(5)
        
        # Tab navigation bar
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
        self.schedule_tab_btn.clicked.connect(lambda: self.schedule_tab_clicked.emit())
        tab_layout.addWidget(self.schedule_tab_btn)
        
        # History tab button
        self.history_tab_btn = QPushButton("Attendance History")
        self.history_tab_btn.setStyleSheet("""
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
        self.history_tab_btn.clicked.connect(lambda: self.history_tab_clicked.emit())
        tab_layout.addWidget(self.history_tab_btn)

        # Dataset tab button (active)
        self.dataset_tab_btn = QPushButton("Dataset Management")
        self.dataset_tab_btn.setStyleSheet("""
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
        self.dataset_tab_btn.setEnabled(False)
        tab_layout.addWidget(self.dataset_tab_btn)
        
        tab_layout.addStretch()
        main_layout.addWidget(tab_frame)
        
        # Main content splitter
        splitter = QSplitter(Qt.Horizontal)
        splitter.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        
        # Left panel - Classes lists (Pending + Trained)
        left_panel = QFrame()
        left_layout = QVBoxLayout(left_panel)
        left_layout.setContentsMargins(0, 0, 5, 0)
        left_layout.setSpacing(5)
        
        # === PENDING CLASSES SECTION ===
        pending_header = QHBoxLayout()
        pending_label = QLabel("Pending (Not Trained):")
        pending_label.setFont(QFont("Arial", 11, QFont.Bold))
        pending_label.setStyleSheet("color: #ff9800;")
        pending_header.addWidget(pending_label)
        
        refresh_btn = QPushButton("Refresh")
        refresh_btn.setStyleSheet("""
            QPushButton {
                background-color: #1e88e5;
                color: white;
                border: none;
                padding: 5px 10px;
                border-radius: 4px;
                font-size: 11px;
            }
            QPushButton:hover { background-color: #42a5f5; }
        """)
        refresh_btn.clicked.connect(self.load_trained_classes)
        pending_header.addWidget(refresh_btn)
        
        left_layout.addLayout(pending_header)
        
        # Pending classes list (with checkboxes)
        self.pending_list = QListWidget()
        self.pending_list.setMinimumWidth(250)
        self.pending_list.setMaximumHeight(150)
        self.pending_list.setSelectionMode(QListWidget.MultiSelection)
        self.pending_list.setStyleSheet("""
            QListWidget {
                background-color: #3d3d2a;
                border: 1px solid #ff9800;
                border-radius: 4px;
                color: #e0e0e0;
            }
            QListWidget::item {
                padding: 8px;
                border-bottom: 1px solid #4a4a3a;
            }
            QListWidget::item:selected {
                background-color: #ff9800;
                color: white;
            }
            QListWidget::item:hover:!selected {
                background-color: #4d4d3a;
            }
        """)
        left_layout.addWidget(self.pending_list)
        
        # Pending stats and actions
        pending_actions = QHBoxLayout()
        self.pending_stats = QLabel("0 pending")
        self.pending_stats.setStyleSheet("color: #ff9800; font-size: 11px;")
        pending_actions.addWidget(self.pending_stats)
        
        pending_actions.addStretch()
        
        select_all_btn = QPushButton("Select All")
        select_all_btn.setStyleSheet("""
            QPushButton {
                background-color: transparent;
                color: #64b5f6;
                border: none;
                padding: 2px 8px;
                font-size: 11px;
            }
            QPushButton:hover { color: #90caf9; }
        """)
        select_all_btn.clicked.connect(self.select_all_pending)
        pending_actions.addWidget(select_all_btn)
        
        delete_pending_btn = QPushButton("Delete Selected")
        delete_pending_btn.setStyleSheet("""
            QPushButton {
                background-color: transparent;
                color: #e57373;
                border: none;
                padding: 2px 8px;
                font-size: 11px;
            }
            QPushButton:hover { color: #ef9a9a; }
        """)
        delete_pending_btn.clicked.connect(self.delete_selected_pending)
        pending_actions.addWidget(delete_pending_btn)
        
        left_layout.addLayout(pending_actions)
        
        # Separator
        separator = QFrame()
        separator.setFrameShape(QFrame.HLine)
        separator.setStyleSheet("background-color: #3a3a5a;")
        separator.setFixedHeight(2)
        left_layout.addWidget(separator)
        
        # === TRAINED CLASSES SECTION ===
        trained_header = QHBoxLayout()
        trained_label = QLabel("Trained Classes:")
        trained_label.setFont(QFont("Arial", 11, QFont.Bold))
        trained_label.setStyleSheet("color: #4caf50;")
        trained_header.addWidget(trained_label)
        left_layout.addLayout(trained_header)
        
        # Trained classes list
        self.classes_list = QListWidget()
        self.classes_list.setMinimumWidth(250)
        self.classes_list.setSelectionMode(QListWidget.MultiSelection)
        self.classes_list.setStyleSheet("""
            QListWidget {
                background-color: #252540;
                border: 1px solid #3a3a5a;
                border-radius: 4px;
                color: #e0e0e0;
            }
            QListWidget::item {
                padding: 10px;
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
        left_layout.addWidget(self.classes_list)

        # Trained classes actions
        trained_actions = QHBoxLayout()
        self.stats_label = QLabel("Total: 0 trained classes")
        self.stats_label.setStyleSheet("color: #b0b0b0; font-size: 11px;")
        trained_actions.addWidget(self.stats_label)
        
        trained_actions.addStretch()
        
        delete_trained_btn = QPushButton("Delete from Model")
        delete_trained_btn.setStyleSheet("""
            QPushButton {
                background-color: transparent;
                color: #e57373;
                border: none;
                padding: 2px 8px;
                font-size: 11px;
            }
            QPushButton:hover { color: #ef9a9a; }
        """)
        delete_trained_btn.clicked.connect(self.delete_selected_trained)
        trained_actions.addWidget(delete_trained_btn)
        
        left_layout.addLayout(trained_actions)
        
        splitter.addWidget(left_panel)
        
        # Right panel - Collection and Training
        right_panel = QFrame()
        right_layout = QVBoxLayout(right_panel)
        right_layout.setContentsMargins(5, 0, 0, 0)
        right_layout.setSpacing(10)
        
        # Collection section
        collection_group = QGroupBox("Face Data Collection")
        collection_group.setStyleSheet("""
            QGroupBox {
                font-weight: bold;
                border: 1px solid #3a3a5a;
                border-radius: 6px;
                margin-top: 10px;
                padding-top: 10px;
                color: #e0e0e0;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 5px;
            }
        """)
        collection_layout = QVBoxLayout(collection_group)
        
        # Camera preview
        self.camera_preview = CameraPreviewWidget()
        collection_layout.addWidget(self.camera_preview)
        
        # Progress bar
        self.collection_progress = QProgressBar()
        self.collection_progress.setStyleSheet("""
            QProgressBar {
                border: 1px solid #3a3a5a;
                border-radius: 4px;
                background-color: #252540;
                text-align: center;
                color: #e0e0e0;
            }
            QProgressBar::chunk {
                background-color: #43a047;
                border-radius: 3px;
            }
        """)
        self.collection_progress.setVisible(False)
        collection_layout.addWidget(self.collection_progress)
        
        # Collection status
        self.collection_status = QLabel("Ready to collect")
        self.collection_status.setStyleSheet("color: #b0b0b0;")
        self.collection_status.setAlignment(Qt.AlignCenter)
        collection_layout.addWidget(self.collection_status)

        # Collection buttons
        collection_btn_layout = QHBoxLayout()
        
        self.add_person_btn = QPushButton("Add New Person")
        self.add_person_btn.setStyleSheet("""
            QPushButton {
                background-color: #43a047;
                color: white;
                border: none;
                padding: 10px 20px;
                border-radius: 4px;
                font-weight: bold;
            }
            QPushButton:hover { background-color: #4caf50; }
        """)
        self.add_person_btn.clicked.connect(self.on_add_person)
        collection_btn_layout.addWidget(self.add_person_btn)
        
        self.stop_collection_btn = QPushButton("Stop Collection")
        self.stop_collection_btn.setStyleSheet("""
            QPushButton {
                background-color: #e53935;
                color: white;
                border: none;
                padding: 10px 20px;
                border-radius: 4px;
                font-weight: bold;
            }
            QPushButton:hover { background-color: #f44336; }
        """)
        self.stop_collection_btn.clicked.connect(self.on_stop_collection)
        self.stop_collection_btn.setEnabled(False)
        collection_btn_layout.addWidget(self.stop_collection_btn)
        
        collection_layout.addLayout(collection_btn_layout)
        right_layout.addWidget(collection_group)
        
        # Training section
        training_group = QGroupBox("Model Training")
        training_group.setStyleSheet("""
            QGroupBox {
                font-weight: bold;
                border: 1px solid #3a3a5a;
                border-radius: 6px;
                margin-top: 10px;
                padding-top: 10px;
                color: #e0e0e0;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 5px;
            }
        """)
        training_layout = QVBoxLayout(training_group)

        # Training info
        training_info = QLabel(
            "Train the face recognition model with collected data.\n"
            "Incremental training adds new faces without retraining from scratch."
        )
        training_info.setStyleSheet("color: #b0b0b0; font-size: 11px;")
        training_info.setWordWrap(True)
        training_layout.addWidget(training_info)
        
        # Training status
        self.training_status = QLabel("Ready to train")
        self.training_status.setStyleSheet("color: #b0b0b0;")
        training_layout.addWidget(self.training_status)
        
        # Training buttons
        training_btn_layout = QHBoxLayout()
        
        self.train_btn = QPushButton("Train Model (Incremental)")
        self.train_btn.setStyleSheet("""
            QPushButton {
                background-color: #1e88e5;
                color: white;
                border: none;
                padding: 10px 20px;
                border-radius: 4px;
                font-weight: bold;
            }
            QPushButton:hover { background-color: #42a5f5; }
        """)
        self.train_btn.clicked.connect(lambda: self.on_train(incremental=True))
        training_btn_layout.addWidget(self.train_btn)
        
        self.train_full_btn = QPushButton("Train Full (From Scratch)")
        self.train_full_btn.setStyleSheet("""
            QPushButton {
                background-color: #ff9800;
                color: white;
                border: none;
                padding: 10px 20px;
                border-radius: 4px;
                font-weight: bold;
            }
            QPushButton:hover { background-color: #ffa726; }
        """)
        self.train_full_btn.clicked.connect(lambda: self.on_train(incremental=False))
        training_btn_layout.addWidget(self.train_full_btn)
        
        training_layout.addLayout(training_btn_layout)
        
        # Test recognition buttons
        test_btn_layout = QHBoxLayout()
        
        self.test_recognition_btn = QPushButton("Test Recognition")
        self.test_recognition_btn.setStyleSheet("""
            QPushButton {
                background-color: #9c27b0;
                color: white;
                border: none;
                padding: 10px 20px;
                border-radius: 4px;
                font-weight: bold;
            }
            QPushButton:hover { background-color: #ab47bc; }
        """)
        self.test_recognition_btn.clicked.connect(self.on_start_test)
        test_btn_layout.addWidget(self.test_recognition_btn)
        
        self.stop_test_btn = QPushButton("Stop Test")
        self.stop_test_btn.setStyleSheet("""
            QPushButton {
                background-color: #e53935;
                color: white;
                border: none;
                padding: 10px 20px;
                border-radius: 4px;
                font-weight: bold;
            }
            QPushButton:hover { background-color: #f44336; }
        """)
        self.stop_test_btn.clicked.connect(self.on_stop_test)
        self.stop_test_btn.setEnabled(False)
        test_btn_layout.addWidget(self.stop_test_btn)
        
        training_layout.addLayout(test_btn_layout)
        right_layout.addWidget(training_group)
        
        splitter.addWidget(right_panel)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 2)
        
        main_layout.addWidget(splitter)

    def load_trained_classes(self):
        """Load list of trained classes and pending classes"""
        self.classes_list.clear()
        self.pending_list.clear()
        
        trained_classes = set()
        embeddings_dict = {}
        
        try:
            # Load trained classes from classifier file
            if os.path.exists(self.classifier_path):
                with open(self.classifier_path, 'rb') as f:
                    data = pickle.load(f)
                
                # Handle both old format and new format
                if len(data) == 4:
                    model, class_names, embeddings_dict, version = data
                elif len(data) == 2:
                    model, class_names = data
                else:
                    class_names = []
                
                trained_classes = set(class_names)
                
                # Add trained classes to list
                for name in sorted(class_names):
                    stored_count = embeddings_dict.get(name, {}).get('count', '?')
                    item = QListWidgetItem(f"{name} ({stored_count} images)")
                    item.setData(Qt.UserRole, name)  # Store class name for deletion
                    item.setForeground(QColor('#81c784'))
                    self.classes_list.addItem(item)
                
                self.stats_label.setText(f"Total: {len(class_names)} trained classes")
            else:
                self.stats_label.setText("No trained model yet")
            
            # Load pending classes from dataset folder
            pending_count = 0
            if os.path.exists(self.dataset_dir):
                folders = [f for f in os.listdir(self.dataset_dir) 
                          if os.path.isdir(os.path.join(self.dataset_dir, f))]
                
                for name in sorted(folders):
                    person_dir = os.path.join(self.dataset_dir, name)
                    img_count = len([f for f in os.listdir(person_dir) 
                                    if f.lower().endswith(('.jpg', '.png', '.jpeg'))])
                    
                    if img_count == 0:
                        continue  # Skip empty folders
                    
                    # Check if this class is already trained
                    if name in trained_classes:
                        # Check if image count changed (needs retrain)
                        stored_count = embeddings_dict.get(name, {}).get('count', 0)
                        if img_count != stored_count:
                            item = QListWidgetItem(f"{name} ({img_count} images) [Changed]")
                            item.setData(Qt.UserRole, name)  # Store folder name
                            self.pending_list.addItem(item)
                            pending_count += 1
                    else:
                        # New class not yet trained
                        item = QListWidgetItem(f"{name} ({img_count} images) [New]")
                        item.setData(Qt.UserRole, name)  # Store folder name
                        self.pending_list.addItem(item)
                        pending_count += 1
            
            self.pending_stats.setText(f"{pending_count} pending")
                    
        except Exception as e:
            self.stats_label.setText(f"Error loading: {str(e)}")
    
    def select_all_pending(self):
        """Select all pending classes"""
        for i in range(self.pending_list.count()):
            self.pending_list.item(i).setSelected(True)
    
    def delete_selected_pending(self):
        """Delete selected pending class folders"""
        selected = self.pending_list.selectedItems()
        if not selected:
            QMessageBox.warning(self, "Warning", "No classes selected!")
            return
        
        names = [item.data(Qt.UserRole) for item in selected]
        reply = QMessageBox.question(
            self, "Confirm Delete",
            f"Delete {len(names)} folder(s)?\n\n" + "\n".join(names) + "\n\nThis cannot be undone!",
            QMessageBox.Yes | QMessageBox.No
        )
        
        if reply == QMessageBox.Yes:
            import shutil
            deleted = 0
            for name in names:
                folder_path = os.path.join(self.dataset_dir, name)
                if os.path.exists(folder_path):
                    try:
                        shutil.rmtree(folder_path)
                        deleted += 1
                    except Exception as e:
                        print(f"Error deleting {folder_path}: {e}")
            
            self.load_trained_classes()
            QMessageBox.information(self, "Done", f"Deleted {deleted} folder(s)")

    def on_add_person(self):
        """Handle add new person button"""
        dialog = AddPersonDialog(self)
        if dialog.exec() != QDialog.Accepted:
            return
        
        data = dialog.get_data()
        if not data['name']:
            QMessageBox.warning(self, "Warning", "Please enter a name!")
            return
        
        # Create save directory
        person_name = data['name']
        save_dir = os.path.join(self.dataset_dir, person_name)
        
        if os.path.exists(save_dir) and os.listdir(save_dir):
            reply = QMessageBox.question(
                self, "Confirm",
                f"'{person_name}' already has data. Add more images?",
                QMessageBox.Yes | QMessageBox.No
            )
            if reply == QMessageBox.No:
                return
        
        # Start collection
        self.start_collection(person_name, save_dir)
    
    def start_collection(self, person_name, save_dir):
        """Start face collection for a person"""
        self.collection_worker = FaceCollectionWorker(person_name, save_dir, max_images=200)
        self.collection_worker.progress_updated.connect(self.on_collection_progress)
        self.collection_worker.frame_captured.connect(self.camera_preview.update_frame)
        self.collection_worker.collection_finished.connect(self.on_collection_finished)
        self.collection_worker.collection_error.connect(self.on_collection_error)
        
        self.collection_progress.setVisible(True)
        self.collection_progress.setValue(0)
        self.collection_progress.setMaximum(200)
        self.collection_status.setText(f"Collecting faces for: {person_name}")
        self.collection_status.setStyleSheet("color: #ff9800;")
        
        self.add_person_btn.setEnabled(False)
        self.stop_collection_btn.setEnabled(True)
        self.train_btn.setEnabled(False)
        self.train_full_btn.setEnabled(False)
        
        self.collection_worker.start()

    def on_stop_collection(self):
        """Stop face collection"""
        if self.collection_worker:
            self.collection_worker.stop()
    
    def on_collection_progress(self, current, total):
        """Update collection progress"""
        self.collection_progress.setValue(current)
        self.collection_status.setText(f"Collected: {current}/{total} images")
    
    def on_collection_finished(self, count):
        """Handle collection finished"""
        self.collection_progress.setVisible(False)
        self.collection_status.setText(f"Collection complete: {count} images")
        self.collection_status.setStyleSheet("color: #4caf50;")
        self.camera_preview.show_idle()
        
        self.add_person_btn.setEnabled(True)
        self.stop_collection_btn.setEnabled(False)
        self.train_btn.setEnabled(True)
        self.train_full_btn.setEnabled(True)
        
        self.load_trained_classes()
        
        QMessageBox.information(
            self, "Success",
            f"Collected {count} face images.\n\n"
            "Click 'Train Model' to update the recognition model."
        )
    
    def on_collection_error(self, error):
        """Handle collection error"""
        self.collection_progress.setVisible(False)
        self.collection_status.setText(f"Error: {error}")
        self.collection_status.setStyleSheet("color: #f44336;")
        self.camera_preview.show_idle()
        
        self.add_person_btn.setEnabled(True)
        self.stop_collection_btn.setEnabled(False)
        self.train_btn.setEnabled(True)
        self.train_full_btn.setEnabled(True)
        
        QMessageBox.critical(self, "Error", f"Collection failed:\n{error}")

    def on_train(self, incremental=True):
        """Start model training for selected pending classes"""
        # Get selected pending classes
        selected = self.pending_list.selectedItems()
        selected_names = [item.data(Qt.UserRole) for item in selected] if selected else []
        
        # Check if dataset exists
        if not os.path.exists(self.dataset_dir):
            QMessageBox.warning(self, "Warning", "No dataset found! Collect face data first.")
            return
        
        # Get all folders in dataset
        all_folders = [f for f in os.listdir(self.dataset_dir) 
                      if os.path.isdir(os.path.join(self.dataset_dir, f))]
        
        # Load existing model info
        existing_classes = []
        existing_embeddings = {}
        model_has_embeddings = False
        
        if os.path.exists(self.classifier_path):
            try:
                with open(self.classifier_path, 'rb') as f:
                    data = pickle.load(f)
                if len(data) == 4:
                    _, existing_classes, existing_embeddings, _ = data
                    model_has_embeddings = True
                elif len(data) == 2:
                    _, existing_classes = data
                    model_has_embeddings = False
            except:
                pass
        
        # If model exists but has no embeddings, require full retrain first
        if incremental and existing_classes and not model_has_embeddings:
            reply = QMessageBox.question(
                self, "Model Upgrade Required",
                f"Current model has {len(existing_classes)} classes but no stored embeddings.\n\n"
                "To enable incremental training, you need to do a FULL training first.\n"
                "This will compute and store embeddings for all existing classes.\n\n"
                "Do you want to do a full training now?",
                QMessageBox.Yes | QMessageBox.No
            )
            if reply == QMessageBox.Yes:
                incremental = False  # Force full training
            else:
                return
        
        # If no selection, use all pending folders
        if not selected_names:
            # Find pending folders
            for folder in all_folders:
                folder_path = os.path.join(self.dataset_dir, folder)
                img_count = len([f for f in os.listdir(folder_path) 
                                if f.lower().endswith(('.jpg', '.png', '.jpeg'))])
                if img_count == 0:
                    continue
                
                if folder not in existing_classes:
                    selected_names.append(folder)
                elif model_has_embeddings:
                    stored_count = existing_embeddings.get(folder, {}).get('count', 0)
                    if img_count != stored_count:
                        selected_names.append(folder)
        
        if not selected_names and incremental:
            QMessageBox.warning(self, "Warning", "No pending classes to train!\nSelect classes from the pending list or add new data.")
            return
        
        # Calculate total unique classes after merge
        if incremental and model_has_embeddings:
            all_classes = set(existing_classes) | set(selected_names)
        else:
            # Full training - only count folders with images
            all_classes = set()
            for folder in all_folders:
                folder_path = os.path.join(self.dataset_dir, folder)
                img_count = len([f for f in os.listdir(folder_path) 
                                if f.lower().endswith(('.jpg', '.png', '.jpeg'))])
                if img_count > 0:
                    all_classes.add(folder)
        
        total_classes = len(all_classes)
        
        # SVM requires at least 2 classes total
        if total_classes < 2:
            if incremental and len(existing_classes) > 0:
                QMessageBox.warning(
                    self, "Warning", 
                    f"Need at least 2 people total to train!\n\n"
                    f"Existing model: {len(existing_classes)} person(s)\n"
                    f"Selected to train: {len(selected_names)} person(s)\n"
                    f"Total unique: {total_classes} person(s)\n\n"
                    "Please add more people to the dataset."
                )
            else:
                QMessageBox.warning(
                    self, "Warning", 
                    "Need at least 2 people to train!\n\n"
                    f"Currently have: {total_classes} person(s)\n"
                    "Please add more people to the dataset."
                )
            return
        
        # Check model file
        if not os.path.exists(self.model_path):
            QMessageBox.critical(
                self, "Error",
                f"FaceNet model not found at:\n{self.model_path}\n\n"
                "Please download the model first."
            )
            return
        
        # Confirm training
        mode = "incremental" if incremental else "full"
        reply = QMessageBox.question(
            self, "Confirm Training",
            f"Start {mode} training with {len(selected_names)} new class(es)?\n\n"
            f"Classes: {', '.join(selected_names)}\n\n"
            "After training, image folders will be deleted\n"
            "(embeddings are stored in the model).\n\n"
            "This may take a few minutes.",
            QMessageBox.Yes | QMessageBox.No
        )
        if reply == QMessageBox.No:
            return
        
        # Store selected names for cleanup after training
        self._pending_to_delete = selected_names.copy()
        
        # Start training
        self.training_worker = TrainingWorker(
            self.dataset_dir,
            self.model_path,
            self.classifier_path,
            incremental
        )
        self.training_worker.progress_updated.connect(self.on_training_progress)
        self.training_worker.training_finished.connect(self.on_training_finished)
        
        self.training_status.setText("Starting training...")
        self.training_status.setStyleSheet("color: #ff9800;")
        
        self.train_btn.setEnabled(False)
        self.train_full_btn.setEnabled(False)
        self.add_person_btn.setEnabled(False)
        
        self.training_worker.start()

    def on_training_progress(self, message):
        """Update training progress"""
        self.training_status.setText(message)
    
    def on_training_finished(self, success, message):
        """Handle training finished"""
        self.train_btn.setEnabled(True)
        self.train_full_btn.setEnabled(True)
        self.add_person_btn.setEnabled(True)
        
        if success:
            self.training_status.setText(message)
            self.training_status.setStyleSheet("color: #4caf50;")
            
            # Delete trained folders
            deleted_count = 0
            if hasattr(self, '_pending_to_delete') and self._pending_to_delete:
                import shutil
                for name in self._pending_to_delete:
                    folder_path = os.path.join(self.dataset_dir, name)
                    if os.path.exists(folder_path):
                        try:
                            shutil.rmtree(folder_path)
                            deleted_count += 1
                            print(f"Deleted folder: {folder_path}")
                        except Exception as e:
                            print(f"Error deleting {folder_path}: {e}")
                self._pending_to_delete = []
            
            self.load_trained_classes()
            
            if deleted_count > 0:
                QMessageBox.information(
                    self, "Success", 
                    f"{message}\n\nDeleted {deleted_count} image folder(s).\n"
                    "Embeddings are stored in the model."
                )
            else:
                QMessageBox.information(self, "Success", message)
        else:
            self.training_status.setText(f"Error: {message}")
            self.training_status.setStyleSheet("color: #f44336;")
            QMessageBox.critical(self, "Error", message)

    def on_start_test(self):
        """Start test recognition"""
        if not os.path.exists(self.classifier_path):
            QMessageBox.warning(self, "Warning", "No trained model found!\nTrain the model first.")
            return
        
        # Disable buttons during test
        self.test_recognition_btn.setEnabled(False)
        self.stop_test_btn.setEnabled(True)
        self.train_btn.setEnabled(False)
        self.train_full_btn.setEnabled(False)
        self.add_person_btn.setEnabled(False)
        
        self.training_status.setText("Test mode running...")
        self.training_status.setStyleSheet("color: #9c27b0;")
        
        # Start test worker
        self.test_worker = TestRecognitionWorker(self.model_path, self.classifier_path)
        self.test_worker.frame_captured.connect(self.camera_preview.update_frame)
        self.test_worker.recognition_error.connect(self.on_test_error)
        self.test_worker.finished.connect(self.on_test_finished)
        self.test_worker.start()
    
    def on_stop_test(self):
        """Stop test recognition"""
        if self.test_worker:
            self.test_worker.stop()
    
    def on_test_error(self, error):
        """Handle test recognition error"""
        self.on_test_finished()
        QMessageBox.critical(self, "Error", error)
    
    def on_test_finished(self):
        """Handle test recognition finished"""
        self.test_recognition_btn.setEnabled(True)
        self.stop_test_btn.setEnabled(False)
        self.train_btn.setEnabled(True)
        self.train_full_btn.setEnabled(True)
        self.add_person_btn.setEnabled(True)
        
        self.training_status.setText("Test stopped")
        self.training_status.setStyleSheet("color: #b0b0b0;")
        self.camera_preview.show_idle()

    def delete_selected_trained(self):
        """Delete selected classes from trained model"""
        selected = self.classes_list.selectedItems()
        if not selected:
            QMessageBox.warning(self, "Warning", "No classes selected!\nSelect classes from the trained list to delete.")
            return
        
        names_to_delete = [item.data(Qt.UserRole) for item in selected]
        
        # Check if model has embeddings (v2 format)
        if not os.path.exists(self.classifier_path):
            QMessageBox.warning(self, "Warning", "No trained model found!")
            return
        
        try:
            with open(self.classifier_path, 'rb') as f:
                data = pickle.load(f)
            
            if len(data) != 4:
                QMessageBox.warning(
                    self, "Warning", 
                    "Model is in old format without embeddings.\n"
                    "Cannot delete individual classes.\n\n"
                    "Do a full retrain first to upgrade the model format."
                )
                return
            
            model, class_names, embeddings_dict, version = data
            
            # Check remaining classes after deletion
            remaining_classes = [c for c in class_names if c not in names_to_delete]
            
            if len(remaining_classes) < 2:
                QMessageBox.warning(
                    self, "Warning",
                    f"Cannot delete! SVM requires at least 2 classes.\n\n"
                    f"Current: {len(class_names)} classes\n"
                    f"Deleting: {len(names_to_delete)} classes\n"
                    f"Remaining: {len(remaining_classes)} classes"
                )
                return
            
            # Confirm deletion
            reply = QMessageBox.question(
                self, "Confirm Delete from Model",
                f"Delete {len(names_to_delete)} class(es) from model?\n\n"
                + "\n".join(names_to_delete) + 
                f"\n\nRemaining: {len(remaining_classes)} classes\n"
                "This will retrain the SVM with remaining embeddings.",
                QMessageBox.Yes | QMessageBox.No
            )
            
            if reply != QMessageBox.Yes:
                return
            
            # Remove classes from embeddings
            for name in names_to_delete:
                if name in embeddings_dict:
                    del embeddings_dict[name]
            
            # Rebuild training arrays
            from sklearn.svm import SVC
            
            all_embeddings = []
            all_labels = []
            final_class_names = sorted(embeddings_dict.keys())
            
            for label_idx, cls_name in enumerate(final_class_names):
                emb_data = embeddings_dict[cls_name]
                emb_array = emb_data['embeddings']
                n_samples = emb_array.shape[0]
                
                all_embeddings.append(emb_array)
                all_labels.extend([label_idx] * n_samples)
            
            X = np.vstack(all_embeddings)
            y = np.array(all_labels)
            
            # Retrain SVM
            self.training_status.setText("Retraining SVM after deletion...")
            self.training_status.setStyleSheet("color: #ff9800;")
            QApplication.processEvents()
            
            new_model = SVC(kernel='linear', probability=True)
            new_model.fit(X, y)
            
            # Save updated model
            with open(self.classifier_path, 'wb') as f:
                pickle.dump((new_model, final_class_names, embeddings_dict, 'v2'), f)
            
            self.training_status.setText(f"Deleted {len(names_to_delete)} class(es)")
            self.training_status.setStyleSheet("color: #4caf50;")
            
            # Reload list
            self.load_trained_classes()
            
            QMessageBox.information(
                self, "Success",
                f"Deleted {len(names_to_delete)} class(es) from model.\n"
                f"Model now has {len(final_class_names)} classes."
            )
            
        except Exception as e:
            import traceback
            traceback.print_exc()
            QMessageBox.critical(self, "Error", f"Failed to delete: {str(e)}")
