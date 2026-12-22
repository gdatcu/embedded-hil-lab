from serial.tools import list_ports   # pyserial: pip install pyserial

# VID:PID cunoscute (hexazecimal). Espressif e confirmat; celelalte sunt valori tipice, de verificat.
CUNOSCUTE = {
    (0x303A, 0x1001): "ESP32-S3: USB nativ (USB Serial/JTAG)",
    (0x10C4, 0xEA60): "convertor CP210x (Silicon Labs)",
    (0x1A86, 0x55D3): "convertor CH343 (WCH)",
    (0x1A86, 0x7523): "convertor CH340 (WCH)",
}

def descrie(port):
    if port.vid is None:
        return "fara VID/PID (port intern sau virtual)"
    eticheta = CUNOSCUTE.get((port.vid, port.pid), "necunoscut: noteaza-l in checklist")
    return f"VID:PID = {port.vid:04X}:{port.pid:04X} -> {eticheta}"

for p in sorted(list_ports.comports(), key=lambda x: x.device):
    print(f"{p.device:>7}  {p.description[:40]:<40}  {descrie(p)}")
