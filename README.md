# ISTIC Borj Cedria — IoT Access Control System
## Step-by-Step Installation & Usage Guide

---

## 📁 Project Structure

```
istic_rfid/
├── esp32_rfid_main/
│   ├── esp32_rfid_main.ino    ← ESP32 Arduino sketch
│   └── images.h               ← TFT image data
├── server.py                  ← Python Flask + MQTT backend
├── dashboard.html             ← Web dashboard (open in browser)
├── users.csv                  ← User database
├── logs.csv                   ← Access log (auto-generated)
└── README.md                  ← This file
```

---

## 🔧 PART 1 — Hardware Setup

### Components Required
| Component      | Model           | Qty |
|----------------|-----------------|-----|
| Microcontroller| ESP32 Dev Module| 1   |
| RFID Reader    | MFRC522         | 1   |
| TFT Display    | ILI9341 (240x320)| 1  |
| LED Green      | 5mm             | 1   |
| LED Red        | 5mm             | 1   |
| Buzzer         | Active          | 1   |
| Resistors      | 220Ω            | 2   |

### Wiring Diagram

#### MFRC522 (RFID) → ESP32
```
MFRC522   →   ESP32
SDA/SS    →   GPIO 5
SCK       →   GPIO 18
MOSI      →   GPIO 23
MISO      →   GPIO 19
RST       →   GPIO 22
3.3V      →   3.3V
GND       →   GND
```

#### ILI9341 (TFT) → ESP32
```
TFT       →   ESP32
CS        →   GPIO 15
DC/RS     →   GPIO 2
RST       →   GPIO 4
SCK       →   GPIO 18   (shared SPI bus with RFID)
MOSI      →   GPIO 23   (shared SPI bus with RFID)
MISO      →   GPIO 19   (shared SPI bus with RFID)
LED/BL    →   3.3V (or PWM pin for brightness)
VCC       →   3.3V
GND       →   GND
```

#### LEDs & Buzzer → ESP32
```
GREEN LED (+ 220Ω)  →  GPIO 25
RED LED   (+ 220Ω)  →  GPIO 26
BUZZER              →  GPIO 27
(all with GND on other pin)
```

---

## 💻 PART 2 — Software Setup

### Step 1: Install Mosquitto MQTT Broker

#### Windows
1. Download from: https://mosquitto.org/download/
2. Install with defaults
3. Open Services → find "Mosquitto Broker" → Start
4. Or run manually:
   ```
   cd "C:\Program Files\mosquitto"
   mosquitto.exe -v
   ```

#### Ubuntu / Debian Linux
```bash
sudo apt update
sudo apt install -y mosquitto mosquitto-clients
sudo systemctl enable mosquitto
sudo systemctl start mosquitto
```

#### macOS
```bash
brew install mosquitto
brew services start mosquitto
```

#### Test the broker
Open two terminals:
```bash
# Terminal 1 — subscribe
mosquitto_sub -h localhost -t "test"

# Terminal 2 — publish
mosquitto_pub -h localhost -t "test" -m "hello"
```
If "hello" appears in Terminal 1 → broker is working ✅

---

### Step 2: Install Python Dependencies

```bash
pip install flask paho-mqtt flask-cors
```

---

### Step 3: Configure server.py

Open `server.py` and check:
```python
MQTT_BROKER = "localhost"   # OK if broker runs on same PC
MQTT_PORT   = 1883          # Default Mosquitto port
```

---

### Step 4: Set Up users.csv

The file is already pre-populated with 3 users:

```csv
uid,name,role,status,last_entry,last_exit,allowed_locations
A1B2C3D4,Amen Brahem,Professor,outside,,,entrance;bibliotheque;bureau_admin;salle1;salle2
E5F6A7B8,Ayoub Karoui,Student,outside,,,entrance;bibliotheque;salle1;salle2
C9D0E1F2,Malek Ben Attia,Student,outside,,,entrance;bibliotheque;salle1;salle2
```

#### ⚠️ IMPORTANT: Update UIDs with real card UIDs

1. Run the server: `python server.py`
2. Scan each card at the ESP32
3. Watch the server console — it will print the actual UID
4. Edit `users.csv` and replace `A1B2C3D4`, `E5F6A7B8`, `C9D0E1F2`
   with the real UIDs printed in the console

---

### Step 5: Configure Arduino IDE for ESP32

1. Open Arduino IDE
2. Go to **File > Preferences**
3. Add this URL to "Additional Board Manager URLs":
   ```
   https://raw.githubusercontent.com/espressif/arduino-esp32/gh-pages/package_esp32_index.json
   ```
4. Go to **Tools > Board > Boards Manager**
5. Search "esp32" → Install "esp32 by Espressif"

---

### Step 6: Install Arduino Libraries

In Arduino IDE go to **Tools > Manage Libraries**, search and install:
- `MFRC522` by GithubCommunity
- `TFT_eSPI` by Bodmer
- `PubSubClient` by Nick O'Leary
- `ArduinoJson` by Benoit Blanchon (version 6.x)

---

### Step 7: Configure TFT_eSPI

1. Find the TFT_eSPI library folder
   - Windows: `C:\Users\<You>\Documents\Arduino\libraries\TFT_eSPI\`
   - Linux: `~/Arduino/libraries/TFT_eSPI/`
2. Open `User_Setup.h`
3. Comment out the default driver and uncomment ILI9341:
   ```cpp
   // Comment out all other #define *_DRIVER lines, then add:
   #define ILI9341_DRIVER
   ```
4. Set the pin numbers:
   ```cpp
   #define TFT_MISO 19
   #define TFT_MOSI 23
   #define TFT_SCLK 18
   #define TFT_CS   15
   #define TFT_DC    2
   #define TFT_RST   4
   #define SPI_FREQUENCY 27000000
   ```

---

### Step 8: Configure esp32_rfid_main.ino

Open the `.ino` file and edit:
```cpp
const char* WIFI_SSID     = "YOUR_WIFI_SSID";       // ← Your Wi-Fi name
const char* WIFI_PASSWORD = "YOUR_WIFI_PASSWORD";    // ← Your Wi-Fi password
const char* MQTT_BROKER   = "192.168.1.100";         // ← Your PC's IP address
```

**Find your PC's IP address:**
- Windows: run `ipconfig` in CMD → look for IPv4 Address
- Linux/Mac: run `ip addr` or `ifconfig`

---

### Step 9: Upload to ESP32

1. Connect ESP32 via USB
2. In Arduino IDE:
   - **Tools > Board** → ESP32 Dev Module
   - **Tools > Port** → Select your COM port
3. Open `esp32_rfid_main.ino`
4. Click **Upload** (→ button)

---

## 🚀 PART 3 — Running the System

### Start in this order:

**1. Start Mosquitto broker** (if not auto-started):
```bash
# Linux
sudo systemctl start mosquitto

# Windows — open CMD as Administrator
cd "C:\Program Files\mosquitto"
mosquitto.exe -v
```

**2. Start Python server:**
```bash
cd /path/to/istic_rfid
python server.py
```
You should see:
```
[MQTT] Connected to broker localhost:1883
[MQTT] Subscribed to rfid/scan
[SERVER] Flask running on http://0.0.0.0:5000
```

**3. Open Dashboard:**
- Open `dashboard.html` in your browser (double-click, or drag into Chrome/Firefox)
- Login: username `admin`, password `istic2024`

**4. Power on ESP32:**
- The TFT shows ISTIC splash screen
- Then shows "Present your card"

---

## 📱 PART 4 — Using the System

### Set Reader Location
1. In the dashboard, use the **location dropdown** at the top
2. Select a location (entrance, bibliothèque, etc.)
3. Click **"Send to Reader"**
4. ESP32 TFT updates to show the new location

### Entry/Exit (Entrance)
1. Set location to "entrance"
2. Person scans card:
   - First scan → marks them as **inside** (entry)
   - Second scan → marks them as **outside** (exit)

### Room Access
1. Set location to desired room (e.g., "salle1")
2. Person scans card:
   - If authorized → green LED + 2 beeps ✅
   - If unauthorized → red LED + long beep ❌
   - Unknown card → denied

### Dashboard Features
- **Users table**: shows real-time status (inside/outside) + last entry/exit times
- **Access Logs**: last 40 events with result, reason, and timestamp
- **Stats**: people inside, denied attempts, scans today
- **Export CSV**: downloads logs.csv for Excel/reporting

---

## 🔐 Access Rules Summary

| Location         | Professor | Student |
|------------------|-----------|---------|
| entrance         | ✅        | ✅      |
| bibliothèque     | ✅        | ✅      |
| bureau_admin     | ✅        | ❌      |
| salle 1          | ✅        | ✅      |
| salle 2          | ✅        | ✅      |

> Students must scan at entrance first (be "inside") before accessing rooms.

---

## 🖼️ PART 5 — Adding Real TFT Images

### Convert images to RGB565 arrays

1. Prepare 3 images (100×120 pixels recommended, PNG or JPG):
   - `image_prof.png` — photo of Prof. Amen Brahem
   - `image_student1.png` — photo of Ayoub Karoui
   - `image_student2.png` — photo of Malek Ben Attia

2. Run the Python converter (included in `images.h` comments):
```bash
python convert_image.py image_prof.png IMG_PROF
python convert_image.py image_student1.png IMG_STUDENT1
python convert_image.py image_student2.png IMG_STUDENT2
```

3. Replace the placeholder arrays in `images.h` with the generated output.

4. Update the width/height defines:
```cpp
#define IMG_PROF_W     100
#define IMG_PROF_H     120
```

5. Re-upload to ESP32.

---

## 🐛 Troubleshooting

| Problem | Solution |
|---------|----------|
| ESP32 won't connect to Wi-Fi | Check SSID/password, ensure 2.4GHz (not 5GHz) |
| MQTT connection failed | Check broker IP in `.ino`, ensure Mosquitto is running |
| TFT blank/wrong colors | Check `User_Setup.h` pin config, check wiring |
| RFID not reading | Check SPI wiring (MOSI/MISO/SCK), ensure 3.3V power |
| Dashboard can't reach server | Check API URL in `dashboard.html`, allow firewall port 5000 |
| Unknown UID in logs | Scan card, note UID from server console, update `users.csv` |
| "not_inside_campus" denied | User must scan entrance first before accessing rooms |

---

## 📊 BONUS — Working Hours Calculation

To check working hours from logs.csv, run this in Python:
```python
import csv
from datetime import datetime

with open("logs.csv") as f:
    logs = list(csv.DictReader(f))

users = {}
for l in logs:
    if l["result"] != "granted": continue
    name = l["name"]
    ts = datetime.strptime(l["timestamp"], "%Y-%m-%d %H:%M:%S")
    if name not in users:
        users[name] = []
    users[name].append((l["action"], ts))

for name, events in users.items():
    entries = [t for a,t in events if a == "entry"]
    exits   = [t for a,t in events if a == "exit"]
    pairs   = list(zip(entries, exits))
    total   = sum((x - e).seconds for e, x in pairs)
    print(f"{name}: {total // 3600}h {(total % 3600) // 60}m")
```

---

*System designed for ISTIC Borj Cedria — IoT Access Control Project*
