import time
import serial  # pyserial

PORT = "COM5"     # portul "COM" al placii (scriptul de porturi din 4.1)
BAUD = 115200
TINTA_MS = 500    # PERIOADA_MS din main.c
TOL_MS = 15       # ~1 tick (10 ms) + marja; ales INAINTE de masurare

def citeste_linii(port, baud, durata_s):
    s = serial.Serial()
    s.port, s.baudrate, s.timeout = port, baud, 0.2
    s.dtr = False     # nu atingem EN si GPIO0 la deschidere (auto-reset, 4.1)
    s.rts = False
    s.open()
    linii, t_fin = [], time.monotonic() + durata_s
    try:
        while time.monotonic() < t_fin:
            l = s.readline().decode(errors="replace").strip()
            if l.startswith("LED,"):
                linii.append(l)
    finally:
        s.close()
    return linii

def analizeaza(linii):
    campuri = [l.split(",") for l in linii]
    stari = [int(c[2]) for c in campuri]
    t_ms = [int(c[3]) / 1000 for c in campuri]
    alterneaza = all(a != b for a, b in zip(stari, stari[1:]))
    intervale = [b - a for a, b in zip(t_ms, t_ms[1:])]
    return alterneaza, intervale

if __name__ == "__main__":
    linii = citeste_linii(PORT, BAUD, durata_s=12)
    alterneaza, iv = analizeaza(linii)
    abateri = [x - TINTA_MS for x in iv]
    in_tol = all(abs(a) <= TOL_MS for a in abateri)
    print(f"linii LED: {len(linii)}, intervale: {len(iv)}")
    print(f"starea alterneaza: {alterneaza}")
    if iv:
        print(f"interval min/max: {min(iv):.1f} / {max(iv):.1f} ms (tinta {TINTA_MS} +/- {TOL_MS})")
    ok = len(iv) >= 10 and alterneaza and in_tol
    print("CONFORM" if ok else "NECONFORM / NECONCLUDENT: vezi detaliile de mai sus")
