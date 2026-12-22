import statistics, time
import serial  # pyserial

PORT, BAUD = "COM5", 115200
K = 47000 / (56000 + 47000)        # aceleasi valori ca R1_OHM, R2_OHM din main.c
U_ADC_MV = 50                      # eroarea totala din fisa, la pin, dupa calibrare

def u_dcv(v):                      # UT139C pe DCV, conservator: +-(0,7 % + 3 digiti) (1.6)
    return 0.007 * abs(v) + 0.003

def citeste(port, baud, durata_s):
    s = serial.Serial()
    s.port, s.baudrate, s.timeout = port, baud, 0.2
    s.dtr = s.rts = False          # fara auto-reset (4.1)
    s.open()
    linii, t_fin = [], time.monotonic() + durata_s
    try:
        while time.monotonic() < t_fin:
            l = s.readline().decode(errors="replace").strip()
            if l.startswith(("ADC,", "CFG,", "CALI,")):
                linii.append(l)
    finally:
        s.close()
    return linii

def rezumat(linii):
    adc = [l.split(",") for l in linii if l.startswith("ADC,")]
    brut = [float(c[2]) for c in adc]
    mv_pin = [int(c[4]) for c in adc if int(c[4]) >= 0]
    return {
        "rapoarte": len(adc),
        "brut_medie": statistics.mean(brut),
        "brut_sigma_intre_rapoarte": statistics.pstdev(brut),
        "sigma_in_raport": statistics.mean(float(c[3]) for c in adc),
        "mv_pin": statistics.mean(mv_pin) if mv_pin else None,
    }

def verdict(adc_v, ref_v, u_adc, u_ref):
    """Doua estimari ale aceleiasi tensiuni sunt compatibile daca diferenta < suma incertitudinilor."""
    return "COMPATIBIL" if abs(adc_v - ref_v) <= u_adc + u_ref else "INCOMPATIBIL"

def calibrare_2p(brut_a, v_a, brut_b, v_b):
    """Dreapta V_in = panta * brut + offset, din doua tensiuni de intrare cunoscute (3.3)."""
    panta = (v_b - v_a) / (brut_b - brut_a)
    return panta, v_a - panta * brut_a

if __name__ == "__main__":
    v_tp4 = float(input("TP4 masurat cu UT139C (V): "))
    v_5v = float(input("V(5V) masurat cu UT139C pe TP2 (V): "))
    r = rezumat(citeste(PORT, BAUD, 10))
    for cheie, val in r.items():
        print(f"{cheie:>26}: {val}")
    if r["mv_pin"] is not None:
        pin_v = r["mv_pin"] / 1000
        print("pin  :", f"{pin_v:.3f} V vs {v_tp4:.3f} V ->", verdict(pin_v, v_tp4, U_ADC_MV / 1000, u_dcv(v_tp4)))
        print("intr.:", f"{pin_v / K:.3f} V vs {v_5v:.3f} V ->",
              verdict(pin_v / K, v_5v, U_ADC_MV / 1000 / K + v_5v * 0.011, u_dcv(v_5v)))
