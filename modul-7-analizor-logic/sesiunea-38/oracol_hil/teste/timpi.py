"""Masuratori de timp din capturi: fronturi, intarzieri, statistici, sarituri de contact, decodor UART.
Fara biblioteci externe; functiile primesc liste de 0/1 (un element pe esantion) si rata (Hz)."""
import math


def citeste_csv(cale, rata=None):
    """Exportul CSV sigrok/PulseView -> (rata, nume_canale, coloane). Ca in 7.1."""
    nume, coloane, are_timp = None, None, False
    with open(cale, encoding="utf-8", errors="replace") as f:
        for linie in f:
            linie = linie.strip()
            if not linie:
                continue
            if linie.startswith(";"):
                if rata is None and "samplerate" in linie.lower():
                    rata = _rata(linie.split(":", 1)[1])
                continue
            c = [x.strip() for x in linie.split(",")]
            if nume is None and not all(x in ("0", "1") for x in c[-1:]):
                are_timp = "time" in c[0].lower()
                nume = c[1:] if are_timp else c
                continue
            if are_timp:
                c = c[1:]
            if coloane is None:
                coloane = [[] for _ in c]
                nume = nume or [f"D{i}" for i in range(len(c))]
            for i, x in enumerate(c):
                coloane[i].append(1 if x == "1" else 0)
    if rata is None:
        raise ValueError("rata nu apare in fisier: da-o explicit")
    return rata, nume, coloane


def _rata(t):
    t = t.strip().lower().replace(" ", "")
    for suf, k in (("mhz", 1e6), ("khz", 1e3), ("hz", 1.0)):
        if t.endswith(suf):
            return float(t[:-len(suf)]) * k
    return float(t)


def fronturi(col, val=None):
    """Indicii unde semnalul se schimba (spre val, daca e dat): lista de (indice, valoare_noua)."""
    return [(i, col[i]) for i in range(1, len(col))
            if col[i] != col[i - 1] and (val is None or col[i] == val)]


def urmatorul(fr, i0, i1=None):
    """Primul front din lista fr cu indicele in [i0, i1)."""
    return next(((i, v) for i, v in fr if i >= i0 and (i1 is None or i < i1)), None)


def intarzieri(col_a, val_a, col_b, val_b, rata, fereastra_s=1e-4):
    """Pentru fiecare front al lui A spre val_a: timpul pana la primul front al lui B spre val_b."""
    fb = fronturi(col_b, val_b)
    rez = []
    for i, _ in fronturi(col_a, val_a):
        f = urmatorul(fb, i, i + int(fereastra_s * rata) + 1)
        if f:
            rez.append((f[0] - i) / rata)
    return rez


def percentila(valori, q):
    """Percentila prin rangul cel mai apropiat (q intre 0 si 100)."""
    v = sorted(valori)
    k = max(0, min(len(v) - 1, math.ceil(q / 100 * len(v)) - 1))
    return v[k]


def statistici(valori):
    n = len(valori)
    if n == 0:
        return {"n": 0}
    m = sum(valori) / n
    s = math.sqrt(sum((x - m) ** 2 for x in valori) / (n - 1)) if n > 1 else 0.0
    return {"n": n, "min": min(valori), "mediana": percentila(valori, 50),
            "p95": percentila(valori, 95), "max": max(valori), "medie": m, "sigma": s}


def u_cuantizare(rata):
    """Incertitudinea standard a unei INTARZIERI (doua fronturi rotunjite la esantion):
    diferenta a doua erori uniforme pe [0, T_s) -> distributie triunghiulara, sigma = T_s / sqrt(6)."""
    return 1 / rata / math.sqrt(6)


def sarituri(col, i0, rata, liniste_s=2e-3, val=1):
    """Contactul unui releu dupa comanda de la i0: primul front spre val, ultimul front inainte de
    o liniste de liniste_s, numarul de fronturi. Rezultat in secunde fata de i0."""
    fr = [i for i, _ in fronturi(col) if i >= i0]
    if not fr or col[fr[0]] != val:
        return None
    ultim = fr[0]
    for i in fr[1:]:
        if i - ultim > liniste_s * rata:
            break
        ultim = i
    n = sum(1 for i in fr if i <= ultim)
    return {"t_primul": (fr[0] - i0) / rata, "t_stabil": (ultim - i0) / rata,
            "sarituri_s": (ultim - fr[0]) / rata, "fronturi": n, "stare_finala": col[ultim]}


def decodeaza_uart(col, rata, baud=115200):
    """Decodor UART 8N1, linie inactiva sus. Esantioneaza mijlocul fiecarui bit, dupa frontul de start.
    Rezultat: lista de dict(i_start, i_sfarsit, octet, stop_ok)."""
    spb = rata / baud                                   # esantioane pe bit
    rez, i, n = [], 1, len(col)
    while i < n:
        if col[i - 1] == 1 and col[i] == 0:             # frontul bitului de start
            mijloc = lambda k: int(i + spb * (k + 0.5))
            if mijloc(9) >= n:
                break
            if col[mijloc(0)] != 0:                     # zgomot, nu start
                i += 1
                continue
            octet = sum(col[mijloc(1 + b)] << b for b in range(8))   # LSB primul
            stop_ok = col[mijloc(9)] == 1
            rez.append({"i_start": i, "i_sfarsit": int(i + 10 * spb), "octet": octet, "stop_ok": stop_ok})
            i = mijloc(9)
            while i < n and col[i] == 0:                # la eroare de stop, asteptam linia sus
                i += 1
        i += 1
    return rez


def text_uart(octeti):
    return "".join(chr(o["octet"]) if 32 <= o["octet"] < 127 or o["octet"] == 10 else "?" for o in octeti)


def analiza_comenzi(rata, rx, tx, sig, drena, baud=115200):
    """Pentru fiecare linie primita de placa (pe RX): intarzierea pana la raspuns (TX),
    pana la frontul comenzii (SIG) si de la SIG pana la drena. None = n-a aparut."""
    linii = [o for o in decodeaza_uart(rx, rata, baud) if o["octet"] == 0x0A]
    rasp = decodeaza_uart(tx, rata, baud)
    f_sig, f_dr = fronturi(sig), fronturi(drena)
    rez = []
    for k, o in enumerate(linii):
        i0 = o["i_sfarsit"]
        i1 = linii[k + 1]["i_start"] if k + 1 < len(linii) else len(rx)
        r = next((x["i_start"] for x in rasp if i0 <= x["i_start"] < i1), None)
        s = urmatorul(f_sig, i0, i1)
        d = urmatorul(f_dr, s[0], i1) if s else None
        rez.append({"t_raspuns": None if r is None else (r - i0) / rata,
                    "t_comanda": None if s is None else (s[0] - i0) / rata,
                    "sens": None if s is None else s[1],
                    "t_sarcina": None if d is None or d[1] == s[1] else (d[0] - s[0]) / rata})
    return rez
