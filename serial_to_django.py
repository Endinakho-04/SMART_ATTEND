import serial
import serial.tools.list_ports
import requests
import json
import time
import sys
import os

# Add project root to Python path for Django
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'SMART_ATTEND.settings')

try:
    import django
    django.setup()
    print("✅ Django setup complete")
except Exception as e:
    print(f"⚠ Django setup warning: {e}")

# Configuration
BAUD_RATE = 9600
DJANGO_URL = 'http://127.0.0.1:8000/api/attendance/'
COURSE_CODE = "MC001"  # <-- Set the course you are scanning for

def find_arduino_port():
    ports = serial.tools.list_ports.comports()
    arduino_ports = [p.device for p in ports if any(k in p.description.upper() for k in ['ARDUINO', 'CH340', 'FTDI', 'USB SERIAL'])]
    ports_to_try = arduino_ports if arduino_ports else [p.device for p in ports]

    for port_name in ports_to_try:
        try:
            ser = serial.Serial(port_name, BAUD_RATE, timeout=1)
            time.sleep(2)
            print(f"✅ Connected to {port_name}")
            return ser
        except Exception:
            continue
    return None

def send_to_django(data):
    try:
        response = requests.post(DJANGO_URL, json=data, timeout=5)
        if response.status_code == 200:
            print(f"✅ Sent to Django: {data['student_id']}")
        else:
            print(f"❌ Django error {response.status_code}: {response.text}")
    except Exception as e:
        print(f"❌ Django connection failed: {e}")

def main():
    print("🚀 RFID Bridge Starting...")
    ser = find_arduino_port()
    if not ser:
        print("❌ Could not connect to Arduino. Close Arduino IDE and try again.")
        return

    print("📋 Ready! Scan RFID cards...")
    try:
        while True:
            if ser.in_waiting > 0:
                line = ser.readline().decode('utf-8', errors='ignore').strip()
                if not line:
                    continue

                print(f"📨 Received: {line}")

                if "ATTENDANCE:" in line:
                    parts = line.split(":")
                    if len(parts) >= 3:
                        data = {
                            "student_id": parts[2],
                            "course_code": COURSE_CODE
                        }
                        send_to_django(data)

                elif "UNKNOWN_CARD:" in line:
                    uid = line.replace("UNKNOWN_CARD:", "").strip()
                    data = {"uid": uid, "status": "unknown"}
                    send_to_django(data)

            time.sleep(0.1)

    except KeyboardInterrupt:
        print("\n🛑 Stopping...")
    finally:
        if ser.is_open:
            ser.close()
        print("👋 Bridge stopped")

if __name__ == "__main__":
    main()
