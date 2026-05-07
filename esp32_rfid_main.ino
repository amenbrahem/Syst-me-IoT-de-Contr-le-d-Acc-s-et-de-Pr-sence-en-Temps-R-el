#include <WiFi.h>
#include <PubSubClient.h>
#include <SPI.h>
#include <MFRC522.h>
#include <ArduinoJson.h>

// ─── Wi-Fi ───────────────────────────────────────────────────
const char *WIFI_SSID = "Galaxy A51 CF00";
const char *WIFI_PASSWORD = "ayoub@123";

// ─── MQTT ────────────────────────────────────────────────────
const char *MQTT_BROKER = "10.253.109.93";
const int MQTT_PORT = 1883;
const char *MQTT_CLIENT = "mobile_reader";

// ─── Topics ──────────────────────────────────────────────────
const char *TOPIC_SCAN = "rfid/scan";
const char *TOPIC_RESULT = "rfid/result";
const char *TOPIC_SET_LOCATION = "rfid/set_location";

// ─── Pins ────────────────────────────────────────────────────
#define RFID_SS_PIN 5
#define RFID_RST_PIN 22
#define LED_GREEN 26
#define LED_RED 25
#define BUZZER_PIN 27

// ─── Anti-duplicate ──────────────────────────────────────────
#define DEBOUNCE_MS 3000
unsigned long lastScanTime = 0;
String lastUID = "";

// ─── State ───────────────────────────────────────────────────
String currentLocation = "entrance";

// ─── Objects ─────────────────────────────────────────────────
WiFiClient wifiClient;
PubSubClient mqttClient(wifiClient);
MFRC522 rfid(RFID_SS_PIN, RFID_RST_PIN);

// ─── Forward declarations ────────────────────────────────────
void connectWiFi();
void connectMQTT();
void processRFID();
void buzzerOK();
void buzzerFail();
void mqttCallback(char *topic, byte *payload, unsigned int length);

// ============================================================
//  SETUP
// ============================================================
void setup() {
  Serial.begin(115200);

  // GPIO
  pinMode(LED_GREEN, OUTPUT);
  pinMode(LED_RED, OUTPUT);
  pinMode(BUZZER_PIN, OUTPUT);
  digitalWrite(LED_GREEN, LOW);
  digitalWrite(LED_RED, LOW);
  digitalWrite(BUZZER_PIN, LOW);

  // SPI + RFID
  SPI.begin();
  rfid.PCD_Init();
  Serial.println("[RFID] Ready");

  // WiFi
  connectWiFi();

  // MQTT
  mqttClient.setServer(MQTT_BROKER, MQTT_PORT);
  mqttClient.setCallback(mqttCallback);
  connectMQTT();

  Serial.println("[INFO] System ready. Scan a card...");
}

// ============================================================
//  LOOP
// ============================================================
void loop() {
  if (!mqttClient.connected()) {
    connectMQTT();
  }
  mqttClient.loop();

  if (rfid.PICC_IsNewCardPresent() && rfid.PICC_ReadCardSerial()) {
    processRFID();
    rfid.PICC_HaltA();
    rfid.PCD_StopCrypto1();
  }
}

// ============================================================
//  WiFi
// ============================================================
void connectWiFi() {
  Serial.print("[WIFI] Connecting to ");
  Serial.println(WIFI_SSID);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  int tries = 0;
  while (WiFi.status() != WL_CONNECTED && tries < 30) {
    delay(500);
    Serial.print(".");
    tries++;
  }
  if (WiFi.status() == WL_CONNECTED) {
    Serial.println("\n[WIFI] Connected: " + WiFi.localIP().toString());
  } else {
    Serial.println("\n[WIFI] Failed!");
  }
}

// ============================================================
//  MQTT
// ============================================================
void connectMQTT() {
  int tries = 0;
  while (!mqttClient.connected() && tries < 5) {
    Serial.print("[MQTT] Connecting...");
    if (mqttClient.connect(MQTT_CLIENT)) {
      Serial.println(" OK");
      mqttClient.subscribe(TOPIC_RESULT);
      mqttClient.subscribe(TOPIC_SET_LOCATION);
    } else {
      Serial.print(" Failed rc=");
      Serial.print(mqttClient.state());
      Serial.println(" retry in 2s");
      delay(2000);
      tries++;
    }
  }
}

// ============================================================
//  MQTT Callback
// ============================================================
void mqttCallback(char *topic, byte *payload, unsigned int length) {
  String topicStr(topic);
  String msg = "";
  for (unsigned int i = 0; i < length; i++)
    msg += (char)payload[i];

  Serial.println("[MQTT] <-- " + topicStr + " : " + msg);

  // Location update
  if (topicStr == TOPIC_SET_LOCATION) {
    currentLocation = msg;
    currentLocation.trim();
    Serial.println("[INFO] Location: " + currentLocation);
    return;
  }

  // Access result
  if (topicStr == TOPIC_RESULT) {
    StaticJsonDocument<256> doc;
    DeserializationError err = deserializeJson(doc, msg);
    if (err) {
      Serial.println("[ERR] JSON parse failed");
      return;
    }

    String status = doc["status"] | "denied";
    String name = doc["name"] | "Unknown";
    String role = doc["role"] | "";

    Serial.println("[RESULT] " + status + " — " + name + " (" + role + ")");

    if (status == "granted") {
      Serial.println("[LED] GREEN ON");
      digitalWrite(LED_RED, LOW);
      digitalWrite(LED_GREEN, HIGH);
      buzzerOK();
      delay(2500);
      digitalWrite(LED_GREEN, LOW);
    } else {
      Serial.println("[LED] RED ON");
      digitalWrite(LED_GREEN, LOW);
      digitalWrite(LED_RED, HIGH);
      buzzerFail();
      delay(2500);
      digitalWrite(LED_RED, LOW);
    }
  }
}

// ============================================================
//  RFID
// ============================================================
void processRFID() {
  String uid = "";
  for (byte i = 0; i < rfid.uid.size; i++) {
    if (rfid.uid.uidByte[i] < 0x10) uid += "0";
    uid += String(rfid.uid.uidByte[i], HEX);
  }
  uid.toUpperCase();

  // Anti-duplicate
  unsigned long now = millis();
  if (uid == lastUID && (now - lastScanTime) < DEBOUNCE_MS) {
    Serial.println("[INFO] Duplicate ignored: " + uid);
    return;
  }
  lastUID = uid;
  lastScanTime = now;

  Serial.println("[RFID] Card: " + uid + " @ " + currentLocation);

  // Build JSON
  StaticJsonDocument<128> doc;
  doc["uid"] = uid;
  doc["location"] = currentLocation;
  doc["device_id"] = MQTT_CLIENT;

  char buf[128];
  serializeJson(doc, buf);

  mqttClient.publish(TOPIC_SCAN, buf);
  Serial.println("[MQTT] --> rfid/scan : " + String(buf));
}

// ============================================================
//  Buzzer
// ============================================================
void buzzerOK() {
  digitalWrite(BUZZER_PIN, HIGH);
  delay(100);
  digitalWrite(BUZZER_PIN, LOW);
  delay(80);
  digitalWrite(BUZZER_PIN, HIGH);
  delay(100);
  digitalWrite(BUZZER_PIN, LOW);
}

void buzzerFail() {
  digitalWrite(BUZZER_PIN, HIGH);
  delay(600);
  digitalWrite(BUZZER_PIN, LOW);
}