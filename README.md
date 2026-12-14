# Smart Crack Detection

A track-inspection rover that looks for cracks in a railway rail, confirms them with a camera and a trained model, then stops and texts the GPS location to a phone.

The rover drives on two DC motors. Infrared sensors over the rails and an ultrasonic sensor in front watch for a break. When a crack is found, the motors stop and a buzzer sounds. An ESP32-CAM photographs the same spot. A convolutional network, trained on crack and no-crack images, scores that photo. If the score says the frame is a crack, the picture is marked and the GPS coordinates go out over GSM as an SMS with a map link.

The motor, sensor, GPS, and GSM control was first written for Arduino. The same control loop was later moved to an STM32 Nucleo, with the pin map set in STM32CubeMX. The camera and the model stayed on the ESP32-CAM and a Python script.

![Crack regions marked on a live camera frame](assets/crackdetection.jpg)

A short recording of that live view is in [assets/demo.mp4](assets/demo.mp4).

## Workflow

```mermaid
flowchart TD
  start[Rover drives along the track] --> ir[Infrared sensors scan the left and right rails]
  ir --> ultra[Ultrasonic sensor measures the gap ahead]
  ultra --> decision{Crack or break detected?}
  decision -->|No| start
  decision -->|Yes| halt[Motors stop and the buzzer turns on]
  halt --> photo[ESP32-CAM captures the rail]
  photo --> score[Trained model scores the photo]
  score --> confirm{Crack score above 0.5?}
  confirm -->|No| resume[Rover starts moving again]
  resume --> start
  confirm -->|Yes| mark[Contours outline the visible crack]
  mark --> gps[GPS reads latitude and longitude]
  gps --> sms[GSM sends an SMS with a map link]
  sms --> phone[The phone shows where the rover stopped]
```

What each block is doing:

1. **Drive.** Both motors run forward until a sensor trips.
2. **Infrared scan.** A sensor on each rail reads the surface. In the firmware these inputs are `leftPirPin` and `rightPirPin`. A HIGH reading is treated as a crack.
3. **Ultrasonic check.** The sensor ahead measures distance. **15 cm or less** is treated as a break or an obstacle on the track, same as an infrared hit.
4. **Stop.** Both motors are cut and the buzzer or LED is turned on so the rover does not roll past the fault.
5. **Camera.** The ESP32-CAM serves a JPEG of the rail over Wi-Fi (`/cam-hi.jpg`, `/cam-mid.jpg`, `/cam-lo.jpg`).
6. **Model.** The live script downloads that JPEG and runs `railway_crack_model.keras`. The network was trained to separate crack images from sound rail. Its output is a score from 0 to 1. **Above 0.5** the frame is called a crack. That score is the camera’s check of how strongly the rail looks cracked, used together with the infrared reading.
7. **Mark.** On a positive score, Canny edges and contours are drawn on the frame and the window is labeled `Crack Detected`.
8. **Locate and alert.** The GPS module is read and the GSM module sends a text:

   `I'm here: http://www.google.com/maps/place/<latitude>,<longitude>`

The sensor controller and the camera model are separate programs. The Arduino and Nucleo sketches stop the rover and send the SMS as soon as an infrared input goes HIGH or the ultrasonic distance is 15 cm or less. The Python script does the photo check on its own. On the rover those two parts were used together: the sensors caught the crack, the camera confirmed it, and the text carried the place it happened.

## How the rover is built

```mermaid
flowchart LR
  ir[Infrared sensors] --> mcu[Arduino, later STM32 Nucleo]
  us[Ultrasonic sensor] --> mcu
  mcu --> motors[Two DC motors]
  mcu --> alert[Buzzer or LED]
  mcu --> gps[GPS module]
  gps --> mcu
  mcu --> gsm[GSM module]
  gsm --> phone[Maintainer phone]
  cam[ESP32-CAM] --> model[Crack model]
  model --> screen[Live view with the crack outlined]
```

| Part | Role |
| --- | --- |
| Two DC motors | Drive the rover along the rail. Each motor has an enable pin and two direction pins. |
| Infrared sensors | One on each rail. A HIGH reading means a crack under that sensor. |
| Ultrasonic sensor | Measures the gap in front. 15 cm or closer stops the rover. |
| Buzzer or LED | Local alarm while the rover is stopped on a fault. |
| GPS (NEO-6M, 9600 baud) | Supplies the latitude and longitude of the stop. |
| GSM (9600 baud, text mode) | Sends the map link to the phone with `AT+CMGS`. |
| ESP32-CAM | Hosts the still image the model scores. |
| Computer running the model | Confirms the crack and draws the region on the live view. |

### Crack model

Training images go in `dataset/train`. A file whose name contains `Crack` is labeled as a crack. Every other image is labeled as sound rail. Images are resized to **150×150**, converted to RGB, and scaled to 0–1. The set is shuffled and split **80% train / 20% validation**.

The network is a small classifier:

- Conv 32, 3×3, ReLU, then max pool
- Conv 64, 3×3, ReLU, then max pool
- Conv 128, 3×3, ReLU, then max pool
- Flatten, dense 512 ReLU, dense 1 sigmoid

It is trained with Adam and binary cross-entropy for 150 epochs, then saved as `railway_crack_model.keras`. Put your own images in `dataset/train` before training. The image set used for the original model is not in this repository.

### Move to the STM32 Nucleo

The same rover loop — read the two infrared inputs and the ultrasonic sensor, stop or run the motors, read GPS, send the SMS — was carried over to an **STM32F4 Nucleo**. Pins are assigned in STM32CubeMX, then the logic is added to the generated project. The notes and the ported listing are in [`firmware/stm32/nucleo_port.txt`](firmware/stm32/nucleo_port.txt).

That listing still calls Arduino functions (`pinMode`, `analogWrite`, `pulseIn`, `String`). It has to be rewritten with the STM32 HAL for GPIO, timer PWM, and UART before it will build in STM32CubeIDE. **PB10 is also assigned twice** in those notes (Motor B enable and USART3 TX). Choose a different PWM pin or a different UART for the GSM module in CubeMX.

The camera path was not part of the Nucleo listing. Capture and scoring stay in `firmware/esp32_cam/camera_server.ino` and `vision/detect_crack.py`.

## Repository layout

```text
firmware/arduino/rover_control.ino     Motors, sensors, GPS, GSM
firmware/esp32_cam/camera_server.ino   ESP32-CAM JPEG server
firmware/stm32/nucleo_port.txt         CubeMX pin map and Nucleo port
vision/train_crack_model.py            Train the crack classifier
vision/detect_crack.py                 Score the live camera and draw the crack
dataset/train/                         Your training images (not included)
assets/crackdetection.jpg              Still from the live detector
assets/demo.mp4                        Short recording of the detector
requirements.txt                       Python packages for the vision scripts
```

## Wiring

### Arduino rover

| Function | Pin |
| --- | --- |
| Left infrared sensor | D2 |
| Right infrared sensor | D3 |
| Motor A direction | D4, D6 |
| Motor A speed (PWM) | D5 |
| Ultrasonic trigger | D7 |
| Ultrasonic echo | D8 |
| Buzzer or LED | D9 |
| GPS RX, TX | D10, D11 |
| GSM RX, TX | D12, D13 |
| Motor B speed (PWM) | D14 |
| Motor B direction | D15, D16 |

GPS and GSM both use software serial at 9600 baud. Replace `+91XXXXXXXXXX` in `SendMessageWithLocation()` with the phone that should receive the alert.

The GPS helper still stores example coordinates (`12.971598`, `77.594566`) when it sees a comma in the serial stream. Swap that for a real NMEA parse (for example `$GPRMC` or `$GPGGA`) before using the SMS in the field.

### STM32 Nucleo

| Function | Pin | CubeMX setting |
| --- | --- | --- |
| Left infrared | PA0 | GPIO input |
| Right infrared | PA1 | GPIO input |
| Buzzer or LED | PA5 | GPIO output |
| Ultrasonic trigger | PA6 | GPIO output |
| Ultrasonic echo | PA7 | GPIO input |
| Motor A speed | PB0 | TIM3 Channel 1 PWM |
| Motor A direction | PB1, PB2 | GPIO output |
| Motor B speed | PB10 | TIM4 Channel 3 PWM |
| Motor B direction | PB11, PB12 | GPIO output |
| GPS | USART2 PA2 TX, PA3 RX | 9600 baud |
| GSM | USART3 | 9600 baud |

USART2 on a Nucleo is often the same port as the ST-Link virtual COM port. If the debugger already owns PA2/PA3, move the GPS UART to another instance. Do not leave Motor B enable and the GSM TX on PB10 at the same time.

Suggested PWM is about 1 kHz. The system clock note in the port file assumes an STM32F4 running near 84 MHz. Match the clock to the exact Nucleo you flash.

### ESP32-CAM

The camera sketch uses the AI-Thinker pin map and joins Wi-Fi as a station. Set `WIFI_SSID` and `WIFI_PASS` in `firmware/esp32_cam/camera_server.ino`, flash it, and read the IP address from the serial monitor at 115200 baud. Point `url` in `vision/detect_crack.py` at `http://<that-ip>/cam-hi.jpg`.

## Run the vision scripts

From the repository root, with Python 3.10 or newer:

```bash
python -m venv .venv
```

Windows:

```bash
.venv\Scripts\activate
pip install -r requirements.txt
```

macOS or Linux:

```bash
source .venv/bin/activate
pip install -r requirements.txt
```

Train, after crack and no-crack images are in `dataset/train`:

```bash
python vision/train_crack_model.py
```

This writes `railway_crack_model.keras` in the current directory. Then, with the ESP32-CAM on the same network:

```bash
python vision/detect_crack.py
```

Press `q` in the preview window to stop.

## Before you rely on an alert

- Put the real phone number in the Arduino sketch and in the Nucleo listing. The copies in this repo use `+91XXXXXXXXXX`.
- Put the real Wi-Fi name and password only in your local copy of the camera sketch.
- Replace the placeholder GPS coordinates with parsed NMEA sentences.
- Retrain on photos from the rail and camera you actually use. A model trained on one surface will miss cracks on another.
- Rewrite the Nucleo listing with HAL drivers, and separate the PB10 motor pin from the GSM UART, before flashing a board.

## License

No license file is included yet. Add one before you treat the code as reusable by other people.
