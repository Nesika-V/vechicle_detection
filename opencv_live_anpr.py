import cv2
import easyocr
import pandas as pd
import numpy as np
import re
import time
from generate_rto_document import create_rto_document
import os
from datetime import datetime

class OpenCVANPR:
    def __init__(self, database_path='rto_database.csv'):
        print("🚀 Initializing OpenCV ANPR System...")
        
        self.rto_df = pd.read_csv(database_path)
        print(f"✅ Loaded {len(self.rto_df)} vehicle records")
        print(f"📋 Available plates: {', '.join(self.rto_df['plate_number'].tolist())}")
        
        print("📖 Loading OCR engine...")
        self.reader = easyocr.Reader(['en'], gpu=False)
        print("✅ OCR engine ready")
        
        self.last_detected_plate = None
        self.detection_cooldown = 2  # Reduced cooldown
        self.last_detection_time = 0
        
        os.makedirs('detections', exist_ok=True)
        os.makedirs('rto_documents', exist_ok=True)
    
    def extract_text_from_image(self, image):
        """Extract text using OCR - IMPROVED"""
        all_results = []
        
        # Method 1: Direct OCR
        try:
            ocr_result = self.reader.readtext(image, detail=0, paragraph=False)
            all_results.extend(ocr_result)
        except:
            pass
        
        # Method 2: Grayscale enhanced
        try:
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            _, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
            ocr_result = self.reader.readtext(binary, detail=0, paragraph=False)
            all_results.extend(ocr_result)
        except:
            pass
        
        # Combine all text found
        combined_text = ''.join(all_results)
        cleaned = re.sub(r'[^A-Z0-9]', '', combined_text.upper())
        
        # Return if valid
        if len(cleaned) >= 6:
            return cleaned
        
        return None
    
    def lookup_vehicle(self, plate_number):
        """Lookup vehicle with AGGRESSIVE fuzzy matching"""
        # Direct exact match
        result = self.rto_df[self.rto_df['plate_number'] == plate_number]
        if not result.empty:
            return result.iloc[0].to_dict()
        
        # Fuzzy matching - check each database plate
        best_match = None
        best_score = 0
        
        for idx, row in self.rto_df.iterrows():
            db_plate = row['plate_number']
            
            # Calculate similarity score
            score = 0
            min_len = min(len(plate_number), len(db_plate))
            
            for i in range(min_len):
                if i < len(plate_number) and i < len(db_plate):
                    if plate_number[i] == db_plate[i]:
                        score += 1
            
            # Calculate percentage match
            match_percent = score / len(db_plate) if len(db_plate) > 0 else 0
            
            # If 70% or more characters match, consider it
            if match_percent >= 0.7 and match_percent > best_score:
                best_score = match_percent
                best_match = row.to_dict()
        
        if best_match:
            print(f"🔍 Fuzzy match: '{plate_number}' → '{best_match['plate_number']}' ({int(best_score*100)}% match)")
            return best_match
        
        return None
    
    def create_rto_display(self, vehicle_data):
        """Create RTO document display"""
        doc_img = np.ones((900, 700, 3), dtype=np.uint8) * 255
        
        # Header
        cv2.rectangle(doc_img, (0, 0), (700, 100), (30, 100, 200), -1)
        cv2.putText(doc_img, "RTO CERTIFICATE", (120, 50), 
                   cv2.FONT_HERSHEY_DUPLEX, 1.5, (255, 255, 255), 3)
        cv2.putText(doc_img, "Government of India", (200, 85), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)
        
        # Plate number box
        cv2.rectangle(doc_img, (100, 130), (600, 220), (30, 100, 200), 4)
        cv2.putText(doc_img, vehicle_data['plate_number'], (160, 185), 
                   cv2.FONT_HERSHEY_DUPLEX, 2.2, (30, 100, 200), 5)
        
        # Details
        y_pos = 280
        line_height = 65
        
        details = [
            ("Owner Name:", vehicle_data['owner_name']),
            ("State:", vehicle_data['state']),
            ("RTO Office:", vehicle_data['rto_office']),
            ("Vehicle Type:", vehicle_data['vehicle_type']),
            ("Model:", vehicle_data['model']),
            ("Fuel Type:", vehicle_data['fuel_type']),
            ("Reg. Year:", str(vehicle_data['registration_year'])),
            ("Engine No:", vehicle_data['engine_number']),
            ("Chassis No:", vehicle_data['chassis_number']),
        ]
        
        for label, value in details:
            cv2.putText(doc_img, label, (60, y_pos), 
                       cv2.FONT_HERSHEY_DUPLEX, 0.9, (0, 0, 0), 2)
            cv2.putText(doc_img, str(value), (300, y_pos), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.85, (50, 50, 50), 2)
            y_pos += line_height
        
        # Footer
        cv2.rectangle(doc_img, (0, 850), (700, 900), (240, 240, 240), -1)
        cv2.putText(doc_img, "DEMO - COLLEGE PROJECT", (200, 880), 
                   cv2.FONT_HERSHEY_DUPLEX, 0.9, (100, 100, 100), 2)
        
        return doc_img
    
    def run(self):
        """Main detection loop - FAST MODE"""
        print("\n🎥 Opening camera...")
        cap = cv2.VideoCapture(0)
        
        if not cap.isOpened():
            print("❌ Camera not found!")
            return
        
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        cap.set(cv2.CAP_PROP_FPS, 30)  # Smooth 30 FPS
        
        print("✅ Camera started!")
        print("\n" + "="*70)
        print("FAST ANPR SYSTEM - OPTIMIZED SCANNING")
        print("="*70)
        print("📌 Show your handwritten plate to camera")
        print("📌 System scans EVERY 10 FRAMES (3x per second)")
        print("\nControls:")
        print("  's' = Force scan NOW")
        print("  'c' = Clear RTO window")
        print("  'q' = Quit")
        print("="*70 + "\n")
        
        frame_count = 0
        
        # Create windows
        cv2.namedWindow("Camera Feed", cv2.WINDOW_NORMAL)
        cv2.namedWindow("RTO Document", cv2.WINDOW_NORMAL)
        cv2.resizeWindow("RTO Document", 700, 900)
        
        # Placeholder
        placeholder = np.ones((900, 700, 3), dtype=np.uint8) * 240
        cv2.putText(placeholder, "Show Number Plate", (180, 430),
                   cv2.FONT_HERSHEY_DUPLEX, 1.4, (100, 100, 100), 3)
        cv2.putText(placeholder, "to Camera", (250, 490),
                   cv2.FONT_HERSHEY_DUPLEX, 1.4, (100, 100, 100), 3)
        cv2.imshow("RTO Document", placeholder)
        
        while True:
            ret, frame = cap.read()
            if not ret:
                break
            
            frame_count += 1
            display_frame = frame.copy()
            
            # UI Overlay
            cv2.rectangle(display_frame, (0, 0), (640, 50), (0, 0, 0), -1)
            cv2.putText(display_frame, "ANPR - Live Detection", (10, 35),
                       cv2.FONT_HERSHEY_DUPLEX, 0.9, (0, 255, 0), 2)
            
            cv2.putText(display_frame, f"Frame: {frame_count}", (10, 470),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
            cv2.putText(display_frame, "s=scan | c=clear | q=quit", (330, 470),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
            
            cv2.imshow("Camera Feed", display_frame)
            
            # SCAN EVERY 10 FRAMES (not 30!)
            current_time = time.time()
            if frame_count % 10 == 0 and (current_time - self.last_detection_time > self.detection_cooldown):
                
                print(f"🔍 Scanning frame {frame_count}...", end=' ')
                plate_text = self.extract_text_from_image(frame)
                
                if plate_text:
                    print(f"Detected: '{plate_text}'")
                    
                    vehicle_data = self.lookup_vehicle(plate_text)
                    
                    if vehicle_data:
                        print(f"\n{'='*70}")
                        print(f"✅ FOUND: {vehicle_data['plate_number']}")
                        print(f"👤 {vehicle_data['owner_name']} | {vehicle_data['state']}")
                        print(f"🚗 {vehicle_data['model']} ({vehicle_data['vehicle_type']})")
                        print(f"{'='*70}\n")
                        
                        # Save
                        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                        cv2.imwrite(f"detections/detected_{vehicle_data['plate_number']}_{timestamp}.jpg", frame)
                        
                        # PDF
                        pdf_path = f"rto_documents/rto_{vehicle_data['plate_number']}.pdf"
                        create_rto_document(vehicle_data, pdf_path)
                        
                        # Show RTO
                        rto_img = self.create_rto_display(vehicle_data)
                        cv2.imshow("RTO Document", rto_img)
                        
                        self.last_detected_plate = plate_text
                        self.last_detection_time = current_time
                    else:
                        print(f"Not in database")
                else:
                    print("No text")
            
            # Keyboard
            key = cv2.waitKey(1) & 0xFF
            
            if key == ord('q'):
                print("\n👋 Exiting...")
                break
            
            elif key == ord('s'):
                print("\n📸 MANUAL SCAN...")
                plate_text = self.extract_text_from_image(frame)
                
                if plate_text:
                    print(f"   Detected: '{plate_text}'")
                    vehicle_data = self.lookup_vehicle(plate_text)
                    
                    if vehicle_data:
                        rto_img = self.create_rto_display(vehicle_data)
                        cv2.imshow("RTO Document", rto_img)
                        pdf_path = f"rto_documents/rto_{vehicle_data['plate_number']}.pdf"
                        create_rto_document(vehicle_data, pdf_path)
                        print(f"   ✅ Saved: {pdf_path}")
                    else:
                        print(f"   ⚠️  '{plate_text}' not found")
                else:
                    print("   ❌ No text detected")
            
            elif key == ord('c'):
                print("🗑️  Cleared")
                cv2.imshow("RTO Document", placeholder)
                self.last_detected_plate = None
        
        cap.release()
        cv2.destroyAllWindows()
        print("✅ Done")

if __name__ == "__main__":
    anpr = OpenCVANPR('rto_database.csv')
    anpr.run()