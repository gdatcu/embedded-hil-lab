"""Banc simulat: placa sarcina_hil + modulul + analizorul, ca sa testam ANALIZA fara hardware.
Genereaza o captura cu RX (comenzile), TX (raspunsurile), SIG si drena, cu legile din 6.2 si 7.1."""
import math, random

BAUD = 115200


def _uart(cadre, rata, n, baud=BAUD):
    """cadre = lista (t_start_s, text). Linia inactiva e sus."""
    col = [1] * n
    spb = rata / baud
    for t0, text in cadre:
        i0 = t0 * rata
        for c, ch in enumerate(text.encode()):
            i = i0 + c * 10 * spb                       # fara rotunjiri acumulate de la un caracter la altul
            biti = [0] + [(ch >> k) & 1 for k in range(8)] + [1]
            for k, b in enumerate(biti):
                a, z = int(i + k * spb), int(i + (k + 1) * spb)
                for j in range(a, min(z, n)):
                    col[j] = b
    return col


def _durata(text, baud=BAUD):
    return len(text.encode()) * 10 / baud


def banc_fals(rata=2e6, n_comenzi=20, f_pwm=1000, t_proc=60e-6, jitter=20e-6, t_on=0.9e-6, t_off=0.3e-6,
              defect=None, seed=1):
    """Intoarce (rata, coloane [D0 SIG, D1 drena, D2 TX, D3 RX], adevarul pentru fiecare comanda).
    defect: None, 'ignora' (a 5-a comanda nu schimba iesirea), 'lent' (procesare de 10 ori mai lunga)."""
    rnd = random.Random(seed)
    T = 1 / f_pwm
    t, d = 0.002, 0
    rx_cadre, tx_cadre, evenimente, adevar = [], [], [], []
    for k in range(n_comenzi):
        d_nou = 100 if k % 2 == 0 else 0
        cmd = f"PWM {f_pwm} {d_nou}\n"
        t_sfarsit = t + _durata(cmd)
        tp = (t_proc * (10 if defect == "lent" else 1)) + rnd.random() * jitter
        t_aplica = t_sfarsit + tp
        t_iesire = math.ceil(t_aplica / T) * T              # LEDC: efect la urmatoarea perioada
        ignorata = defect == "ignora" and k == 4
        rx_cadre.append((t, cmd))
        tx_cadre.append((t_aplica + 5e-6, f"OK,PWM,{f_pwm},{d_nou}\n"))
        if not ignorata and d_nou != d:
            evenimente.append((t_iesire, d_nou))
            d = d_nou
        adevar.append({"t_raspuns": t_aplica + 5e-6 - t_sfarsit,
                       "t_comanda": None if ignorata else t_iesire - t_sfarsit})
        t = max(t_aplica + _durata(tx_cadre[-1][1]), t_iesire) + 0.004 + rnd.random() * 0.003
    n = int((t + 0.002) * rata)
    sig, drena = [0] * n, [1] * n
    for (te, dv), urm in zip(evenimente, evenimente[1:] + [(t + 1, None)]):
        a, z = int(te * rata), min(int(urm[0] * rata), n)
        for j in range(a, z):
            sig[j] = 1 if dv == 100 else 0
        intarziere = t_on if dv == 100 else t_off
        a2, z2 = int((te + intarziere) * rata), min(int((urm[0] + (t_on if urm[1] == 100 else t_off)) * rata), n)
        for j in range(a2, z2):
            drena[j] = 0 if dv == 100 else 1
    return rata, [sig, drena, _uart(tx_cadre, rata, n), _uart(rx_cadre, rata, n)], adevar


def pwm_fals(rata=24e6, f=1000, d=0.25, durata=0.010, t_on=0.9e-6, t_off=0.3e-6, jitter=0.0, seed=2):
    """PWM continuu pe D0 si drena inversata, cu intarzieri (si jitter optional) pe D1."""
    rnd = random.Random(seed)
    n, T = int(rata * durata), 1 / f
    sig, drena = [0] * n, [1] * n
    k = 0
    while k * T < durata:
        a = k * T
        z = a + d * T
        for j in range(int(a * rata), min(int(z * rata), n)):
            sig[j] = 1
        a2 = a + t_on + rnd.uniform(-jitter, jitter)
        z2 = z + t_off + rnd.uniform(-jitter, jitter)
        for j in range(int(a2 * rata), min(int(z2 * rata), n)):
            drena[j] = 0
        k += 1
    return rata, sig, drena


def releu_fals(rata=1e6, t_anclansare=6e-3, t_eliberare=3.5e-3, sarituri=5, durata_sarit=0.8e-3, seed=3):
    """Comanda pe D0 la 2 ms (pornit) si la 30 ms (oprit); contactul NO pe D4, cu sarituri la inchidere."""
    rnd = random.Random(seed)
    n = int(0.050 * rata)
    cmd, cont = [0] * n, [0] * n
    for j in range(int(0.002 * rata), int(0.030 * rata)):
        cmd[j] = 1
    t_inchis = 0.002 + t_anclansare
    for j in range(int(t_inchis * rata), int((0.030 + t_eliberare) * rata)):
        cont[j] = 1
    t = t_inchis
    for _ in range(sarituri):                               # contactul ricoseaza: scurte deschideri
        t += rnd.uniform(0.5, 1.0) * durata_sarit / sarituri
        lung = rnd.uniform(20e-6, 80e-6)
        for j in range(int(t * rata), int((t + lung) * rata)):
            cont[j] = 0
        t += lung
    return rata, cmd, cont
