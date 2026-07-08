import os
import cv2
import numpy as np
import pickle
import json
from config import Config
from database import get_db_connection

# Try to import face_recognition
try:
    import face_recognition
    HAS_FACE_RECOGNITION = True
except ImportError:
    HAS_FACE_RECOGNITION = False

class FaceRecognitionEngine:
    def __init__(self):
        self.has_dlib = HAS_FACE_RECOGNITION
        self.trainer_path = os.path.join(Config.FACES_DIR, 'trainer.yml')
        self.encodings_path = os.path.join(Config.FACES_DIR, 'encodings.pickle')
        
        # Load Haar Cascade face detector for OpenCV mode
        self.face_cascade = cv2.CascadeClassifier(
            os.path.join(cv2.data.haarcascades, 'haarcascade_frontalface_default.xml')
        )
        
        # Initialize LBPH Face Recognizer for OpenCV fallback
        self.recognizer = cv2.face.LBPHFaceRecognizer_create()
        self.load_models()

    def load_models(self):
        """Loads the trained face recognizer or face encodings depending on the engine."""
        if self.has_dlib:
            self.loaded_encodings = {}
            if os.path.exists(self.encodings_path):
                try:
                    with open(self.encodings_path, 'rb') as f:
                        self.loaded_encodings = pickle.load(f)
                    print(f"Loaded {len(self.loaded_encodings)} face encodings (dlib mode).")
                except Exception as e:
                    print(f"Error loading dlib encodings: {e}")
        else:
            if os.path.exists(self.trainer_path):
                try:
                    self.recognizer.read(self.trainer_path)
                    print("Loaded OpenCV LBPH face recognizer trainer.")
                except Exception as e:
                    print(f"Error loading LBPH trainer: {e}")

    def detect_faces(self, gray_frame):
        """Detects faces in grayscale image. Returns list of (x, y, w, h)."""
        faces = self.face_cascade.detectMultiScale(
            gray_frame, 
            scaleFactor=1.2, 
            minNeighbors=5, 
            minSize=(50, 50)
        )
        return faces

    def train(self):
        """Trains the active face engine using enrolled students' photos."""
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT id, student_id FROM students")
        students = cursor.fetchall()
        conn.close()
        
        if not students:
            print("No students registered. Training skipped.")
            return False

        if self.has_dlib:
            # Generate encodings for each student
            known_encodings = {}
            for student in students:
                s_db_id = student['id']
                s_id = student['student_id']
                
                # Look for student images
                student_encodings = []
                for i in range(1, 21):
                    img_path = os.path.join(Config.FACES_DIR, f"{s_id}_{i}.jpg")
                    if os.path.exists(img_path):
                        try:
                            image = face_recognition.load_image_file(img_path)
                            encodings = face_recognition.face_encodings(image)
                            if encodings:
                                student_encodings.append(encodings[0])
                        except Exception as e:
                            print(f"Error encoding image {img_path}: {e}")
                
                if student_encodings:
                    # Store the average encoding or list of encodings
                    known_encodings[s_id] = {
                        'db_id': s_db_id,
                        'encodings': student_encodings
                    }
            
            # Save encodings
            with open(self.encodings_path, 'wb') as f:
                pickle.dump(known_encodings, f)
            self.loaded_encodings = known_encodings
            print("Successfully trained encodings (dlib mode).")
            return True
        else:
            # OpenCV LBPH training
            faces = []
            labels = []
            
            for student in students:
                s_db_id = student['id']
                s_id = student['student_id']
                
                for i in range(1, 21):
                    img_path = os.path.join(Config.FACES_DIR, f"{s_id}_{i}.jpg")
                    if os.path.exists(img_path):
                        img = cv2.imread(img_path, cv2.IMREAD_GRAYSCALE)
                        if img is not None:
                            # Standardize image size
                            img_resized = cv2.resize(img, (200, 200))
                            
                            # Detect face in the resized image to double check we train on the face ROI
                            rects = self.detect_faces(img_resized)
                            if len(rects) > 0:
                                x, y, w, h = rects[0]
                                face_roi = img_resized[y:y+h, x:x+w]
                                faces.append(cv2.resize(face_roi, (150, 150)))
                                labels.append(s_db_id)
                            else:
                                faces.append(cv2.resize(img_resized, (150, 150)))
                                labels.append(s_db_id)
            
            if faces and labels:
                self.recognizer.train(faces, np.array(labels))
                self.recognizer.write(self.trainer_path)
                print(f"Successfully trained LBPH model on {len(faces)} face samples.")
                return True
            else:
                print("No face samples found to train.")
                return False

    def recognize(self, frame, threshold=60.0):
        """Processes a frame, detects faces, recognizes them, and returns predictions.
           Returns a list of dicts: [{'student_id': s_id, 'db_id': db_id, 'rect': (x,y,w,h), 'confidence': conf, 'recognized': bool}]
        """
        predictions = []
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        
        # Detect faces
        faces = self.detect_faces(gray)
        
        # Load database student maps
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT id, student_id, name, department FROM students")
        students_db = {row['id']: {'student_id': row['student_id'], 'name': row['name'], 'department': row['department']} for row in cursor.fetchall()}
        conn.close()

        if self.has_dlib:
            # dlib recognition
            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            face_locations = face_recognition.face_locations(rgb_frame)
            face_encodings = face_recognition.face_encodings(rgb_frame, face_locations)
            
            for (top, right, bottom, left), face_encoding in zip(face_locations, face_encodings):
                # Convert location format to (x, y, w, h)
                x = left
                y = top
                w = right - left
                h = bottom - top
                
                best_match_s_id = None
                best_match_db_id = None
                best_confidence = 0.0
                
                # Check against loaded encodings
                for s_id, data in self.loaded_encodings.items():
                    db_id = data['db_id']
                    saved_encs = data['encodings']
                    
                    # Compare encodings (returns distance list)
                    distances = face_recognition.face_distance(saved_encs, face_encoding)
                    if len(distances) > 0:
                        min_dist = np.min(distances)
                        # Distance goes from 0.0 (exact match) to 1.0. 
                        # Tolerance threshold is default 0.6.
                        # Convert to confidence %
                        conf = max(0.0, min(100.0, (1.0 - min_dist) * 100.0))
                        
                        if min_dist < 0.6 and conf > best_confidence:
                            best_confidence = conf
                            best_match_s_id = s_id
                            best_match_db_id = db_id
                
                if best_match_s_id and best_match_db_id and best_match_db_id in students_db:
                    predictions.append({
                        'student_id': best_match_s_id,
                        'db_id': best_match_db_id,
                        'name': students_db[best_match_db_id]['name'],
                        'department': students_db[best_match_db_id]['department'],
                        'rect': (x, y, w, h),
                        'confidence': round(best_confidence, 1),
                        'recognized': True
                    })
                else:
                    predictions.append({
                        'student_id': 'unknown',
                        'db_id': None,
                        'name': 'Unknown Person',
                        'department': 'Unknown',
                        'rect': (x, y, w, h),
                        'confidence': 0.0,
                        'recognized': False
                    })
        else:
            # OpenCV LBPH recognition
            for (x, y, w, h) in faces:
                face_roi = gray[y:y+h, x:x+w]
                face_roi_resized = cv2.resize(face_roi, (150, 150))
                
                # Predict
                try:
                    db_id, distance = self.recognizer.predict(face_roi_resized)
                    
                    # For LBPH, distance is a metric where lower is better.
                    # distance values can range from 0 up to 100+ depending on the lighting.
                    # Standard matching distance is < 80.
                    # We map this distance to a confidence percentage.
                    confidence = max(0.0, min(100.0, 100.0 - (distance / 1.5)))
                    
                    # Verification criteria:
                    # Setting's threshold check: 
                    is_match = (confidence >= threshold) and (db_id in students_db)
                    
                    if is_match:
                        s_info = students_db[db_id]
                        predictions.append({
                            'student_id': s_info['student_id'],
                            'db_id': db_id,
                            'name': s_info['name'],
                            'department': s_info['department'],
                            'rect': (int(x), int(y), int(w), int(h)),
                            'confidence': round(confidence, 1),
                            'recognized': True
                        })
                    else:
                        predictions.append({
                            'student_id': 'unknown',
                            'db_id': None,
                            'name': 'Unknown Person',
                            'department': 'Unknown',
                            'rect': (int(x), int(y), int(w), int(h)),
                            'confidence': round(confidence, 1),
                            'recognized': False
                        })
                except Exception as e:
                    print(f"Error predicting in LBPH: {e}")
                    predictions.append({
                        'student_id': 'unknown',
                        'db_id': None,
                        'name': 'Unknown Person',
                        'department': 'Unknown',
                        'rect': (int(x), int(y), int(w), int(h)),
                        'confidence': 0.0,
                        'recognized': False
                    })
                    
        return predictions
