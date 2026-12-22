import csv, datetime

# Precizia UT139C pe DCV, conservator: ±(0,7 % + 3 digiti); pe domeniul de 6 V un digit = 1 mV
def u_dcv(v):
    return 0.007 * abs(v) + 0.003

R_LED, R1, R2, R_PU = 270.0, 56e3, 47e3, 10e3     # valorile MASURATE pe covor (3.2), nu cele marcate
T = 0.01                                           # toleranta rezistorilor, daca folosesti valorile marcate
R_V = 10e6                                         # rezistenta de intrare a aparatului pe DCV (1.2)

def verdict(masurat, centru, jumatate, u_aparat):
    """CONFORM in interval; NECONFORM daca iese si cu incertitudinea aparatului; altfel NECONCLUDENT."""
    d = abs(masurat - centru)
    if d <= jumatate:
        return "CONFORM"
    return "NECONFORM" if d > jumatate + u_aparat else "NECONCLUDENT"

def predictii(m):
    k = R2 / (R1 + R2)
    r_th = R1 * R2 / (R1 + R2)
    tp4 = m["V_5V"] * k * R_V / (R_V + r_th)             # include incarcarea de catre aparat (3.3)
    tol4 = tp4 * (1 - k) * 2 * T + k * u_dcv(m["V_5V"])  # toleranta in raport + incertitudinea lui V_5V
    tp3 = m["V_3V3"] * R_V / (R_V + R_PU)                # butonul eliberat: aparatul e un pull-down de 10 MOhm
    kirchhoff = m["V_3V3"]                               # V_R + V_LED trebuie sa dea V_3V3
    return [
        ("TP4 divizor", m["TP4"], tp4, tol4),
        ("TP3 eliberat", m["TP3_eliberat"], tp3, u_dcv(m["V_3V3"])),
        ("TP3 apasat", m["TP3_apasat"], 0.0, 0.005),
        ("V_R + V_LED", m["V_R"] + m["V_LED"], kirchhoff, u_dcv(m["V_R"]) + u_dcv(m["V_LED"])),
    ]

masurat = {"placa": "S3-A", "V_3V3": 3.31, "V_5V": 5.05, "TP4": 2.296,
           "TP3_eliberat": 3.307, "TP3_apasat": 0.001, "V_R": 1.31, "V_LED": 1.99}

print(f"curentul LED-ului din V_R: {masurat['V_R'] / R_LED * 1000:.2f} mA")
rand = []
for nume, v, centru, jum in predictii(masurat):
    u = u_dcv(v)
    vd = verdict(v, centru, jum, u)
    print(f"{nume:>13}: masurat {v:.3f} V, prezis {centru:.3f} ± {jum:.3f} V -> {vd}")
    rand.append([datetime.date.today().isoformat(), masurat["placa"], nume, v, round(centru, 4), round(jum, 4), vd])

with open("jurnal_montaj.csv", "a", newline="") as f:     # jurnalul plăcii: o linie pe măsurătoare
    csv.writer(f).writerows(rand)
