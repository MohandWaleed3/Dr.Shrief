import cv2
import numpy as np
import os
import json
from mtcnn import MTCNN

class FaceService:
    def __init__(self, data_dir='face_data'):
        self.data_dir = data_dir
        self.detector = MTCNN()
        self.known_face_encodings = {}
        self.load_known_faces()

    def load_known_faces(self):
        """Load registered face encodings from the database or files."""
        # For a full implementation, you would load this from the SQLite DB 
        # or from stored numpy arrays in the face_data directory.
        if not os.path.exists(self.data_dir):
            os.makedirs(self.data_dir)
            
        # Example: iterate through data_dir and load encodings
        # For this prototype, we'll keep it simple.
        pass

    def extract_face(self, image):
        """Detect and extract face from an image using MTCNN."""
        results = self.detector.detect_faces(image)
        if len(results) == 0:
            return None, None
            
        # Get the most prominent face (usually the first one)
        bounding_box = results[0]['box']
        x, y, width, height = bounding_box
        
        # Crop face
        face = image[y:y+height, x:x+width]
        return face, bounding_box

    def encode_face(self, face_image):
        """
        Encode the face into a feature vector. 
        In a real scenario with Keras/TensorFlow, you'd pass this through FaceNet/VGG-Face.
        Here we use a simplified placeholder to represent the vector.
        """
        # Resize to standard size
        try:
            face = cv2.resize(face_image, (160, 160))
            # Placeholder for actual Keras model prediction:
            # return model.predict(np.expand_dims(face, axis=0))[0]
            
            # Dummy encoding for prototype:
            return np.mean(face, axis=(0, 1))
        except Exception as e:
            print(f"Encoding error: {e}")
            return None

    def register_face(self, student_id, image):
        """Extract, encode and save a face for a new student."""
        face, box = self.extract_face(image)
        if face is None:
            return False, "No face detected"
            
        encoding = self.encode_face(face)
        if encoding is None:
            return False, "Failed to encode face"
            
        # Save encoding (e.g., to a numpy file or database)
        np.save(os.path.join(self.data_dir, f"{student_id}.npy"), encoding)
        self.known_face_encodings[student_id] = encoding
        
        return True, "Face registered successfully"

    def recognize_face(self, image):
        """Detect a face in the image and match it against known encodings."""
        face, box = self.extract_face(image)
        if face is None:
            return None, None, 0.0
            
        encoding = self.encode_face(face)
        if encoding is None:
            return None, box, 0.0
            
        # Simple distance comparison (Euclidean)
        min_dist = float('inf')
        best_match_id = None
        
        for student_id, known_enc in self.known_face_encodings.items():
            dist = np.linalg.norm(encoding - known_enc)
            if dist < min_dist:
                min_dist = dist
                best_match_id = student_id
                
        # Define a threshold for acceptance
        threshold = 50.0 # Arbitrary threshold for this dummy encoding
        if min_dist < threshold and best_match_id is not None:
            # Calculate a mock confidence score
            confidence = max(0, 100 - (min_dist / threshold) * 100)
            return best_match_id, box, confidence
            
        return None, box, 0.0

# Singleton instance
face_service = FaceService()
