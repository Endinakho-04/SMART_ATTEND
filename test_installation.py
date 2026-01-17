print("🧪 Testing package installation...")

# Test pyserial
try:
    import serial
    import serial.tools.list_ports
    print("✅ pyserial installed successfully!")
    
    # List available ports
    ports = serial.tools.list_ports.comports()
    print(f"🔌 Found {len(ports)} serial port(s):")
    for port in ports:
        print(f"   - {port.device}: {port.description}")
        
except ImportError as e:
    print("❌ pyserial error:", e)

# Test requests
try:
    import requests
    print("✅ requests installed successfully!")
except ImportError as e:
    print("❌ requests error:", e)

# Test Django
try:
    import django
    print("✅ Django imported successfully!")
except ImportError as e:
    print("❌ Django error:", e)

print("\n🎯 Installation test complete!")