# analiza_captura.py - frecventa, factor de umplere si intarzieri dintr-o captura CSV (PulseView / sigrok)
# Fara biblioteci externe. Rulare:
#   python analiza_captura.py captura.csv --rata 24000000            (analizeaza fisierul)
#   python analiza_captura.py                                        (autotest pe o captura sintetica)
import sys


def citeste_csv(cale, rata=None):
    """Citeste exportul CSV: liniile cu ';' sunt comentarii (din ele luam rata, daca apare),
    prima linie nenumerica e antetul. O coloana de timp, daca exista, e ignorata."""
    nume, coloane, are_timp = None, None, False
    with open(cale, encoding="utf-8", errors="replace") as f:
        for linie in f:
            linie = linie.strip()
            if not linie:
                continue
            if linie.startswith(";"):
                if rata is None and "samplerate" in linie.lower():
                    rata = rata_din_text(linie.split(":", 1)[1])
                continue
            campuri = [c.strip() for c in linie.split(",")]
            if nume is None and not all(c in ("0", "1") for c in campuri[-1:]):
                nume = campuri
                are_timp = "time" in campuri[0].lower()
                if are_timp:
                    nume = nume[1:]
                continue
            if are_timp:
                campuri = campuri[1:]
            if coloane is None:
                coloane = [[] for _ in campuri]
                if nume is None:
                    nume = [f"D{i}" for i in range(len(campuri))]
            for i, c in enumerate(campuri):
                coloane[i].append(1 if c == "1" else 0)
    if rata is None:
        raise ValueError("rata de esantionare nu apare in fisier: da-o cu --rata")
    return rata, nume, coloane


def rata_din_text(t):
    """'24 MHz' -> 24000000; '500 kHz' -> 500000."""
    t = t.strip().lower().replace(" ", "")
    for suf, k in (("mhz", 1e6), ("khz", 1e3), ("hz", 1.0)):
        if t.endswith(suf):
            return float(t[:-len(suf)]) * k
    return float(t)


def fronturi(col):
    """Lista (indicele esantionului, noua valoare) la fiecare schimbare."""
    return [(i, col[i]) for i in range(1, len(col)) if col[i] != col[i - 1]]


def masoara_pwm(col, rata):
    """Frecventa si factorul de umplere, din perioadele complete (front crescator -> front crescator)."""
    cresc = [i for i, v in fronturi(col) if v == 1]
    desc = [i for i, v in fronturi(col) if v == 0]
    if len(cresc) < 2:
        return None
    perioade, sus = [], []
    for a, b in zip(cresc, cresc[1:]):
        perioade.append(b - a)
        d = next((x for x in desc if a < x < b), None)
        if d is not None:
            sus.append(d - a)
    n = len(perioade)
    t_med = sum(perioade) / n / rata
    return {"f_Hz": 1 / t_med, "D": sum(sus) / sum(perioade[:len(sus)]),
            "perioade": n, "T_s_ns": 1e9 / rata,
            "u_f_rel": 1 / (sum(perioade)),            # +-1 esantion pe toata durata masurata
            "u_D_o_perioada": 1 / (sum(perioade) / n)}


def intarzieri(col_a, val_a, col_b, val_b, rata, fereastra_s=1e-4):
    """Pentru fiecare front al lui A (spre val_a), timpul pana la primul front al lui B (spre val_b)."""
    fa = [i for i, v in fronturi(col_a) if v == val_a]
    fb = [i for i, v in fronturi(col_b) if v == val_b]
    maxim = fereastra_s * rata
    rez, j = [], 0
    for i in fa:
        while j < len(fb) and fb[j] < i:
            j += 1
        if j < len(fb) and fb[j] - i <= maxim:
            rez.append((fb[j] - i) / rata)
    return rez


def frecventa_aparenta(f, f_s):
    """Frecventa pe care o 'vezi' cand esantionezi f cu f_s (pliere in 0 ... f_s/2)."""
    r = f % f_s
    return min(r, f_s - r)


def rezumat(nume, rata, col):
    m = masoara_pwm(col, rata)
    if m is None:
        return f"{nume}: mai putin de doua fronturi crescatoare"
    return (f"{nume}: f = {m['f_Hz']:.1f} Hz (+-{m['u_f_rel'] * 100:.3f} %), D = {m['D'] * 100:.2f} %, "
            f"{m['perioade']} perioade, T_s = {m['T_s_ns']:.1f} ns, "
            f"rezolutia lui D pe o perioada = {m['u_D_o_perioada'] * 100:.3f} %")


def sintetic(rata, f, d, durata_s, t_on_s=0.0, t_off_s=0.0):
    """D0 = comanda PWM; D1 = drena (inversata, cu intarzierile date)."""
    n = int(rata * durata_s)
    T = rata / f
    d0, d1 = [], []
    for i in range(n):
        faza = (i % T) / T
        d0.append(1 if faza < d else 0)
        t = (i % T) / rata                         # timpul de la ultimul front crescator
        pornit = t_on_s <= t < d / f + t_off_s
        d1.append(0 if pornit else 1)
    return d0, d1


def scrie_csv(cale, rata, nume, coloane):
    with open(cale, "w", encoding="utf-8") as f:
        f.write(f"; CSV sintetic (formatul exportului sigrok)\n; Samplerate: {rata / 1e6:g} MHz\n")
        f.write(",".join(nume) + "\n")
        for r in zip(*coloane):
            f.write(",".join(str(x) for x in r) + "\n")


if __name__ == "__main__":
    args = sys.argv[1:]
    rata = None
    if "--rata" in args:
        k = args.index("--rata")
        rata = float(args[k + 1])
        del args[k:k + 2]
    if args:
        rata, nume, col = citeste_csv(args[0], rata)
        for n_, c in zip(nume, col):
            print(rezumat(n_, rata, c))
        if len(col) >= 2:
            for sens, va, vb in (("pornire (D0 sus -> D1 jos)", 1, 0), ("oprire (D0 jos -> D1 sus)", 0, 1)):
                t = sorted(intarzieri(col[0], va, col[1], vb, rata))
                if t:
                    print(f"{sens}: min {t[0] * 1e6:.3f} us, mediana {t[len(t) // 2] * 1e6:.3f} us, "
                          f"max {t[-1] * 1e6:.3f} us, n = {len(t)}, +-{1e6 / rata:.3f} us")
    else:
        print("== Autotest: 1 kHz, D = 25 %, 24 MHz, 10 ms; drena cu t_on = 0,9 us, t_off = 0,3 us ==")
        r = 24e6
        d0, d1 = sintetic(r, 1000, 0.25, 0.010, 0.9e-6, 0.3e-6)
        scrie_csv("captura_sintetica.csv", r, ["D0", "D1"], [d0, d1])
        rata, nume, col = citeste_csv("captura_sintetica.csv")
        for n_, c in zip(nume, col):
            print(rezumat(n_, rata, c))
        ton = intarzieri(col[0], 1, col[1], 0, rata)
        toff = intarzieri(col[0], 0, col[1], 1, rata)
        print(f"t_on masurat {sum(ton) / len(ton) * 1e6:.3f} us, t_off {sum(toff) / len(toff) * 1e6:.3f} us "
              f"(+-{1e6 / rata:.3f} us)")
        print("== Aliasing: un PWM de 20 kHz, D = 25 %, esantionat cu diferite rate ==")
        for fs in (25e3, 50e3, 100e3, 1e6, 24e6):
            c, _ = sintetic(fs, 20000, 0.25, 0.01)
            m = masoara_pwm(c, fs)
            vazut = f"{m['f_Hz']:.0f} Hz, D = {m['D'] * 100:.0f} %" if m else "constant"
            print(f"f_s = {fs / 1e3:7.0f} kHz: {fs / 20000:6.2f} esantioane/perioada, vazut {vazut}; "
                  f"fundamentala pliata: {frecventa_aparenta(20000, fs):.0f} Hz")
