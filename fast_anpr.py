import cv2
import easyocr
import pandas as pd
import numpy as np
import re
from generate_rto_document import create_rto_document
import os
from datetime import datetime

class FastANPR:
    def __init__(self, database_path='rto_database.csv'):
        print("🚀 Initializing FAST ANPR...")
        
        self.rto_df = pd.read_csv(database_path)
        print(f"✅ Loaded {len(self.rto_df)} plates")
        print(f"📋 {', '.join(self.rto_df['plate_number'].tolist()[:5])}...")
        
        print("📖 Loading OCR...")
        self.reader = easyocr.Reader(['en'], gpu=False)
        print("✅ Ready!\n")
        
        self.last_plate = None
        self.scan_counter = 0
        
        # Load Haar Cascade for Russian plates (works well for Indian plates too)
        cascade_path = cv2.data.haarcascades + 'haarcascade_russian_plate_number.xml'
        self.plate_cascade = cv2.CascadeClassifier(cascade_path)
        
        os.makedirs('detections', exist_ok=True)
        os.makedirs('rto_documents', exist_ok=True)
    
    def detect_plate_regions(self, image):
        """Detect potential license plate regions using multiple methods"""
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        
        # Method 1: Haar Cascade detection
        plates = self.plate_cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=4, minSize=(100, 30))
        
        regions = []
        for (x, y, w, h) in plates:
            # Add some padding
            padding = 10
            x = max(0, x - padding)
            y = max(0, y - padding)
            w = min(image.shape[1] - x, w + 2*padding)
            h = min(image.shape[0] - y, h + 2*padding)
            regions.append((x, y, w, h))
        
        # Method 2: Contour detection for rectangular regions
        # Apply edge detection
        bilateral = cv2.bilateralFilter(gray, 11, 17, 17)
        edged = cv2.Canny(bilateral, 30, 200)
        
        # Find contours
        contours, _ = cv2.findContours(edged.copy(), cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
        contours = sorted(contours, key=cv2.contourArea, reverse=True)[:30]
        
        for contour in contours:
            perimeter = cv2.arcLength(contour, True)
            approx = cv2.approxPolyDP(contour, 0.02 * perimeter, True)
            
            # Look for rectangles (4 corners)
            if len(approx) == 4:
                x, y, w, h = cv2.boundingRect(approx)
                
                # Check aspect ratio (license plates are wider than tall)
                aspect_ratio = w / float(h)
                
                # Indian plates typically have aspect ratio between 2:1 and 5:1
                if 2.0 <= aspect_ratio <= 5.5 and w > 80 and h > 20:
                    # Add padding
                    padding = 10
                    x = max(0, x - padding)
                    y = max(0, y - padding)
                    w = min(image.shape[1] - x, w + 2*padding)
                    h = min(image.shape[0] - y, h + 2*padding)
                    
                    # Check if not duplicate
                    is_duplicate = False
                    for (rx, ry, rw, rh) in regions:
                        if abs(x - rx) < 30 and abs(y - ry) < 30:
                            is_duplicate = True
                            break
                    
                    if not is_duplicate:
                        regions.append((x, y, w, h))
        
        return regions
    
    def preprocess_plate(self, plate_img):
        """Enhanced preprocessing specifically for license plates"""
        # Resize for better OCR if too small
        if plate_img.shape[1] < 200:
            scale = 200 / plate_img.shape[1]
            plate_img = cv2.resize(plate_img, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
        
        gray = cv2.cvtColor(plate_img, cv2.COLOR_BGR2GRAY)
        
        # Increase contrast
        clahe = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8,8))
        enhanced = clahe.apply(gray)
        
        # Bilateral filter to reduce noise while keeping edges
        denoised = cv2.bilateralFilter(enhanced, 11, 17, 17)
        
        # Adaptive threshold
        binary = cv2.adaptiveThreshold(denoised, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, 
                                       cv2.THRESH_BINARY, 11, 2)
        
        # Morphological operations to clean up
        kernel = np.ones((3,3), np.uint8)
        binary = cv2.morphologyEx(binary, cv2.MORPH_CLOSE, kernel)
        binary = cv2.morphologyEx(binary, cv2.MORPH_OPEN, kernel)
        
        return binary
    
    def extract_text_from_plate(self, plate_img):
        """Extract text from detected plate region"""
        # Preprocess
        processed = self.preprocess_plate(plate_img)
        
        # Try OCR on original color image first
        result1 = self.reader.readtext(plate_img, detail=0, paragraph=False, 
                                       allowlist='ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789')
        
        # Try OCR on processed image
        result2 = self.reader.readtext(processed, detail=0, paragraph=False,
                                       allowlist='ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789')
        
        # Combine results
        results = result1 + result2
        
        if results:
            # Join all detected text
            text = ''.join(results).upper()
            # Remove everything except letters and numbers
            cleaned = re.sub(r'[^A-Z0-9]', '', text)
            
            # Must be at least 6 chars with both letters AND numbers
            if len(cleaned) >= 6 and any(c.isalpha() for c in cleaned) and any(c.isdigit() for c in cleaned):
                return cleaned
        
        return None
    
    def lookup(self, plate_text):
        """Fast fuzzy lookup with better matching"""
        # Exact match first
        match = self.rto_df[self.rto_df['plate_number'] == plate_text]
        if not match.empty:
            return match.iloc[0].to_dict()
        
        # Fuzzy matching
        for _, row in self.rto_df.iterrows():
            db_plate = row['plate_number']
            clean_db = re.sub(r'[^A-Z0-9]', '', db_plate)
            
            # Check if database plate is contained in detected text
            if clean_db in plate_text or plate_text in clean_db:
                print(f"   🔍 Matched '{plate_text}' → '{db_plate}'")
                return row.to_dict()
            
            # Check character-by-character match (60% threshold)
            if len(clean_db) >= 6:
                matches = sum(1 for i, c in enumerate(clean_db) if i < len(plate_text) and plate_text[i] == c)
                if matches >= len(clean_db) * 0.6:
                    print(f"   🔍 Fuzzy matched '{plate_text}' → '{db_plate}' ({matches}/{len(clean_db)} chars)")
                    return row.to_dict()
        
        return None
    
    def create_rto_image(self, data):
        """Create HD authentic Indian RTO certificate with perfect alignment"""
        # Higher resolution for HD quality
        img = np.ones((1400, 1000, 3), dtype=np.uint8) * 255
        
        # Indian flag colors (BGR format)
        saffron = (51, 153, 255)
        green = (8, 136, 19)
        navy = (128, 0, 0)
        yellow = (0, 193, 255)
        
        # TRICOLOR HEADER
        cv2.rectangle(img, (0, 0), (1000, 50), saffron, -1)
        cv2.rectangle(img, (0, 50), (1000, 100), (255, 255, 255), -1)
        cv2.rectangle(img, (0, 100), (1000, 150), green, -1)
        
        # Ashoka Chakra
        cv2.circle(img, (500, 75), 32, navy, 2)
        for i in range(24):
            angle = i * 15
            x1 = int(500 + 32 * np.cos(np.radians(angle)))
            y1 = int(75 + 32 * np.sin(np.radians(angle)))
            cv2.line(img, (500, 75), (x1, y1), navy, 2)
        
        # GOVERNMENT HEADER - CENTERED
        y = 190
        
        text = "Satyameva Jayate"
        text_size = cv2.getTextSize(text, cv2.FONT_HERSHEY_COMPLEX, 0.9, 3)[0]
        x = (1000 - text_size[0]) // 2
        cv2.putText(img, text, (x, y), cv2.FONT_HERSHEY_COMPLEX, 0.9, navy, 3)
        
        y += 40
        text = "GOVERNMENT OF INDIA"
        text_size = cv2.getTextSize(text, cv2.FONT_HERSHEY_TRIPLEX, 1.3, 3)[0]
        x = (1000 - text_size[0]) // 2
        cv2.putText(img, text, (x, y), cv2.FONT_HERSHEY_TRIPLEX, 1.3, (0, 0, 0), 3)
        
        y += 35
        text = "MINISTRY OF ROAD TRANSPORT"
        text_size = cv2.getTextSize(text, cv2.FONT_HERSHEY_DUPLEX, 1.0, 2)[0]
        x = (1000 - text_size[0]) // 2
        cv2.putText(img, text, (x, y), cv2.FONT_HERSHEY_DUPLEX, 1.0, navy, 2)
        
        y += 30
        text = "AND HIGHWAYS"
        text_size = cv2.getTextSize(text, cv2.FONT_HERSHEY_DUPLEX, 1.0, 2)[0]
        x = (1000 - text_size[0]) // 2
        cv2.putText(img, text, (x, y), cv2.FONT_HERSHEY_DUPLEX, 1.0, navy, 2)
        
        y += 32
        text = "(Motor Vehicles Act, 1988)"
        text_size = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, 0.8, 2)[0]
        x = (1000 - text_size[0]) // 2
        cv2.putText(img, text, (x, y), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (80, 80, 80), 2)
        
        y += 20
        cv2.line(img, (80, y), (920, y), navy, 3)
        
        # CERTIFICATE TITLE - CENTERED
        y += 50
        text = "CERTIFICATE OF REGISTRATION"
        text_size = cv2.getTextSize(text, cv2.FONT_HERSHEY_DUPLEX, 1.3, 3)[0]
        x = (1000 - text_size[0]) // 2
        cv2.putText(img, text, (x, y), cv2.FONT_HERSHEY_DUPLEX, 1.3, (0, 0, 0), 3)
        
        y += 28
        text = "Form 23 (See Rule 47)"
        text_size = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, 0.75, 2)[0]
        x = (1000 - text_size[0]) // 2
        cv2.putText(img, text, (x, y), cv2.FONT_HERSHEY_SIMPLEX, 0.75, (100, 100, 100), 2)
        
        # INDIAN NUMBER PLATE - CENTERED
        y += 65
        
        plate_width = 620
        plate_x = (1000 - plate_width) // 2
        cv2.rectangle(img, (plate_x, y - 35), (plate_x + plate_width, y + 65), yellow, -1)
        cv2.rectangle(img, (plate_x, y - 35), (plate_x + plate_width, y + 65), (0, 0, 0), 4)
        
        cv2.putText(img, "IND", (plate_x + 25, y + 25),
                   cv2.FONT_HERSHEY_DUPLEX, 1.1, (0, 0, 0), 3)
        
        cv2.line(img, (plate_x + 110, y - 30), (plate_x + 110, y + 60), (0, 0, 0), 4)
        
        plate = data['plate_number']
        text_size = cv2.getTextSize(plate, cv2.FONT_HERSHEY_DUPLEX, 2.8, 6)[0]
        plate_text_x = plate_x + 110 + (plate_width - 110 - text_size[0]) // 2
        cv2.putText(img, plate, (plate_text_x, y + 35),
                   cv2.FONT_HERSHEY_DUPLEX, 2.8, (0, 0, 0), 6)
        
        cv2.putText(img, "HOLOGRAM", (plate_x + plate_width - 110, y + 55),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.5, (100, 100, 100), 1)
        
        # DETAILS TABLE
        y += 130
        
        table_left = 80
        table_right = 920
        
        cv2.rectangle(img, (table_left, y), (table_right, y + 570), (0, 0, 0), 3)
        cv2.rectangle(img, (table_left, y), (table_right, y + 45), (227, 242, 227), -1)
        cv2.rectangle(img, (table_left, y), (table_right, y + 45), (0, 0, 0), 2)
        
        cv2.putText(img, "OWNER AND VEHICLE PARTICULARS", (table_left + 15, y + 30),
                   cv2.FONT_HERSHEY_DUPLEX, 0.9, navy, 3)
        
        current_y = y + 45
        row_height = 52
        
        details = [
            ("Registration No.", data['plate_number']),
            ("Owner Name", data['owner_name']),
            ("Address", f"{data['rto_office']}, {data['state']}"),
            ("Registering Authority", data['rto_office']),
            ("Maker/Model", data['model']),
            ("Type of Body", data['vehicle_type']),
            ("Fuel Used", data['fuel_type']),
            ("Engine No.", data['engine_number']),
            ("Chassis No.", data['chassis_number']),
            ("Date of Registration", f"01-01-{data['registration_year']}"),
        ]
        
        for label, value in details:
            current_y += row_height
            cv2.line(img, (table_left, current_y - row_height), 
                    (table_right, current_y - row_height), (220, 220, 220), 1)
            cv2.putText(img, label, (table_left + 15, current_y - 22),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.7, (60, 60, 60), 2)
            cv2.putText(img, str(value), (table_left + 290, current_y - 22),
                       cv2.FONT_HERSHEY_DUPLEX, 0.75, (0, 0, 0), 2)
        
        # TAX & FITNESS SECTION
        current_y += 75
        cv2.putText(img, "TAX VALIDITY", (table_left + 15, current_y),
                   cv2.FONT_HERSHEY_DUPLEX, 0.8, navy, 3)
        cv2.putText(img, f"Valid From: 01-01-{data['registration_year']}", 
                   (table_left + 15, current_y + 30),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 0), 2)
        cv2.putText(img, "Valid Upto: Lifetime", 
                   (table_left + 15, current_y + 55),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 0), 2)
        
        cv2.putText(img, "FITNESS VALIDITY", (table_left + 430, current_y),
                   cv2.FONT_HERSHEY_DUPLEX, 0.8, navy, 3)
        cv2.putText(img, "N/A (Private Vehicle)", 
                   (table_left + 430, current_y + 30),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 0), 2)
        
        # SIGNATURE & SEAL
        current_y += 105
        cv2.putText(img, "Date of Issue:", (table_left + 15, current_y),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 0), 2)
        cv2.putText(img, datetime.now().strftime("%d-%m-%Y"), 
                   (table_left + 15, current_y + 30),
                   cv2.FONT_HERSHEY_DUPLEX, 0.8, (0, 0, 0), 2)
        
        cv2.putText(img, "Signature:", (table_left + 460, current_y),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 0), 2)
        cv2.line(img, (table_left + 460, current_y + 55), 
                (table_left + 700, current_y + 55), (0, 0, 0), 2)
        cv2.putText(img, "Registering Authority", (table_left + 490, current_y + 78),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, (100, 100, 100), 2)
        
        cv2.circle(img, (table_left + 580, current_y + 20), 40, (0, 0, 204), 3)
        cv2.putText(img, "OFFICIAL", (table_left + 545, current_y + 15),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 0, 204), 2)
        cv2.putText(img, "SEAL", (table_left + 555, current_y + 35),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 0, 204), 2)
        
        # FOOTER - CENTERED
        cv2.rectangle(img, (80, 1350), (920, 1380), (0, 0, 204), 2)
        text = "DEMONSTRATION DOCUMENT - NOT VALID FOR LEGAL USE"
        text_size = cv2.getTextSize(text, cv2.FONT_HERSHEY_DUPLEX, 0.65, 2)[0]
        x = (1000 - text_size[0]) // 2
        cv2.putText(img, text, (x, 1370), cv2.FONT_HERSHEY_DUPLEX, 0.65, (0, 0, 204), 2)
        
        return img
    
    def run(self):
        """Real-time license plate detection and recognition"""
        cap = cv2.VideoCapture(0)
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
        
        print("="*70)
        print("REAL-TIME LICENSE PLATE DETECTION")
        print("="*70)
        print("✅ Camera ready - Detecting license plates in video!")
        print("\n🚗 Point camera at vehicle number plates")
        print("\n⌨️  Press 'q' to quit")
        print("="*70 + "\n")
        
        # Create windows
        cv2.namedWindow("License Plate Detection", cv2.WINDOW_NORMAL)
        cv2.namedWindow("RTO Document", cv2.WINDOW_NORMAL)
        cv2.resizeWindow("RTO Document", 800, 1100)
        
        # Placeholder
        placeholder = np.ones((1100, 800, 3), dtype=np.uint8) * 245
        cv2.putText(placeholder, "Waiting for plate detection...", (150, 550),
                   cv2.FONT_HERSHEY_DUPLEX, 1.2, (100, 100, 100), 3)
        cv2.imshow("RTO Document", placeholder)
        
        frame_count = 0
        detection_cooldown = 0
        
        while True:
            ret, frame = cap.read()
            if not ret:
                break
            
            frame_count += 1
            display = frame.copy()
            
            # Detect plate regions every 3rd frame
            if frame_count % 3 == 0 and detection_cooldown == 0:
                regions = self.detect_plate_regions(frame)
                
                for (x, y, w, h) in regions:
                    # Draw rectangle around detected region
                    cv2.rectangle(display, (x, y), (x+w, y+h), (0, 255, 0), 2)
                    cv2.putText(display, "PLATE DETECTED", (x, y-10),
                               cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
                    
                    # Extract plate region
                    plate_img = frame[y:y+h, x:x+w]
                    
                    # Try to read text
                    text = self.extract_text_from_plate(plate_img)
                    
                    if text:
                        print(f"Frame {frame_count}: Detected '{text}'", end=' ')
                        
                        vehicle = self.lookup(text)
                        
                        if vehicle and text != self.last_plate:
                            print(f"\n{'='*70}")
                            print(f"✅✅✅ MATCH FOUND: {vehicle['plate_number']} ✅✅✅")
                            print(f"{'='*70}")
                            print(f"👤 {vehicle['owner_name']}")
                            print(f"📍 {vehicle['state']} - {vehicle['rto_office']}")
                            print(f"🚗 {vehicle['model']} ({vehicle['vehicle_type']})")
                            print(f"{'='*70}\n")
                            
                            # Save detection
                            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
                            cv2.imwrite(f"detections/found_{vehicle['plate_number']}_{ts}.jpg", frame)
                            cv2.imwrite(f"detections/plate_{vehicle['plate_number']}_{ts}.jpg", plate_img)
                            
                            # Generate PDF
                            pdf = f"rto_documents/rto_{vehicle['plate_number']}.pdf"
                            create_rto_document(vehicle, pdf)
                            
                            # Show RTO document
                            rto_img = self.create_rto_image(vehicle)
                            cv2.imshow("RTO Document", rto_img)
                            
                            # Draw info on frame
                            cv2.rectangle(display, (x, y), (x+w, y+h), (0, 255, 0), 3)
                            cv2.putText(display, f"FOUND: {vehicle['plate_number']}", (x, y-10),
                                       cv2.FONT_HERSHEY_DUPLEX, 0.8, (0, 255, 0), 2)
                            
                            self.last_plate = text
                            detection_cooldown = 60  # Cooldown for 60 frames
                        else:
                            print("❌")
            
            # Decrease cooldown
            if detection_cooldown > 0:
                detection_cooldown -= 1
            
            # Display info
            cv2.rectangle(display, (0, 0), (1280, 50), (0, 0, 0), -1)
            cv2.putText(display, f"Frame: {frame_count} | Scanning for plates...", (10, 35),
                       cv2.FONT_HERSHEY_DUPLEX, 0.8, (0, 255, 0), 2)
            
            cv2.imshow("License Plate Detection", display)
            
            # Key press
            key = cv2.waitKey(1) & 0xFF
            if key == ord('q'):
                print("\n👋 Exiting...")
                break
        
        cap.release()
        cv2.destroyAllWindows()
        print("✅ Done")

if __name__ == "__main__":
    anpr = FastANPR('rto_database.csv')
    anpr.run()