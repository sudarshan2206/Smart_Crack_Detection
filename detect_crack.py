import cv2
import urllib.request
import numpy as np
import tensorflow as tf
import time

# Load the trained model
model = tf.keras.models.load_model('railway_crack_model.keras')

# URL of the ESP32 camera stream
url = 'http://192.168.1.100/cam-hi.jpg'  # Replace with the ESP32-CAM IP from the serial monitor

def fetch_image(url):
    try:
        # Fetch the image from the URL
        img_resp = urllib.request.urlopen(url)
        imgnp = np.array(bytearray(img_resp.read()), dtype=np.uint8)
        im = cv2.imdecode(imgnp, -1)
        return im
    except Exception as e:
        print(f"Error fetching image: {e}")
        return None

def detect_crack(image, model):
    # Match the training script: RGB, 150x150, pixels scaled to 0-1
    rgb_image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
    resized_image = cv2.resize(rgb_image, (150, 150))
    resized_image = resized_image.reshape(-1, 150, 150, 3) / 255.0

    prediction = model.predict(resized_image, verbose=0)
    return float(prediction[0][0]) > 0.5

def display_live_transmission():
    cv2.namedWindow("Live Transmission", cv2.WINDOW_AUTOSIZE)
    while True:
        # Fetch the frame from the live stream
        im = fetch_image(url)
        if im is not None:
            # Detect crack
            if detect_crack(im, model):
                # If a crack is detected, outline the crack region
                gray = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
                contours, _ = cv2.findContours(cv2.Canny(gray, 50, 150), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
                if contours:
                    # Draw contours around the detected crack regions
                    cv2.drawContours(im, contours, -1, (0, 0, 255), 2)
                    cv2.putText(im, 'Crack Detected', (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 2, cv2.LINE_AA)
            
            # Display the processed frame
            cv2.imshow('Live Transmission', im)
        else:
            print("Failed to load image for live transmission.")
        
        # Exit the loop if 'q' is pressed
        if cv2.waitKey(5) & 0xFF == ord('q'):
            break
        
        # Optional delay
        time.sleep(0.1)
    
    cv2.destroyAllWindows()

# Run the live transmission display
if __name__ == '__main__':
    print("Starting live transmission...")
    display_live_transmission()
