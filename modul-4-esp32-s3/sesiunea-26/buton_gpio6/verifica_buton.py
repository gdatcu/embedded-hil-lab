import time
import serial  # pyserial

PORT, BAUD = "COM5", 115200
N_APASARI = 10        # cate apasari faci tu in timpul testului
PRAG_MS = 30          # PRAG x PERIOADA_MS din main.c

def citeste(port, baud, durata_s):
    s = serial.Serial()
    s.port, s.baudrate, s.timeout = port, baud, 0.2
    s.dtr = s.rts = False                     # fara auto-reset (4.1)
    s.open()
    linii, t_fin = [], time.monotonic() + durata_s
    try:
        while time.monotonic() < t_fin:
            l = s.readline().decode(errors="replace").strip()
            if l.startswith("BTN,"):
                linii.append(l)
    finally:
        s.close()
    return linii

def analizeaza(linii, n_asteptat):
    ev = [l.split(",") for l in linii]
    apasari = [e for e in ev if e[2] == "0"]
    stari = [int(e[2]) for e in ev]
    alterneaza = all(a != b for a, b in zip(stari, stari[1:]))
    t_ms = [int(e[4]) / 1000 for e in ev]
    durate = [b - a for a, b in zip(t_ms, t_ms[1:])]           # cat a durat fiecare stare
    fronturi = [int(e[3]) for e in ev]
    pe_ciclu = [b - a for a, b in zip(fronturi[0::2], fronturi[2::2])]
    return {
        "apasari": len(apasari),
        "corect": len(apasari) == n_asteptat,
        "alterneaza": alterneaza,
        "durata_min_ms": min(durate) if durate else None,
        "fronturi_pe_apasare": pe_ciclu,
    }

if __name__ == "__main__":
    print(f"Apasa butonul de {N_APASARI} ori in urmatoarele 20 s ...")
    r = analizeaza(citeste(PORT, BAUD, 20), N_APASARI)
    for k, v in r.items():
        print(f"{k:>20}: {v}")
    ok = r["corect"] and r["alterneaza"] and (r["durata_min_ms"] or 0) >= PRAG_MS
    print("CONFORM" if ok else "NECONFORM / NECONCLUDENT: vezi detaliile de mai sus")
