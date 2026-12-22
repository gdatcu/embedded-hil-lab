"""Masuratori automate cu analizorul (Capitolul 7.2). Rulare pe Windows, din folderul captura_auto:
    python masoara.py simulat          analiza pe bancul simulat (fara hardware)
    python masoara.py latenta COM5     comenzi PWM pe serial; analizorul vede RX, TX, SIG, drena
    python masoara.py timpi            t_on / t_off la 24 MHz pe un PWM care ruleaza deja
    python masoara.py releu COM5       anclansarea, saririle si eliberarea unui releu (optional)
Placa ruleaza sarcina_hil (6.3). Canale: D0 = GPIO18 (SIG), D1 = drena / 2, D2 = TX (GPIO43), D3 = RX (GPIO44), D4 = contact."""
import json, random, sys, time
from timpi import analiza_comenzi, intarzieri, statistici, u_cuantizare, sarituri, fronturi, decodeaza_uart

PORNIRE_S = 1.5          # cat lasam sigrok-cli sa porneasca (incarca fx2lafw); MASOARA-L la tine


def raport(nume, valori, unitate=1e-6, simbol="us"):
    s = statistici([v for v in valori if v is not None])
    lipsa = sum(1 for v in valori if v is None)
    if s["n"] == 0:
        return f"{nume}: nicio valoare ({lipsa} lipsa)"
    f = lambda x: f"{x / unitate:.2f}"
    return (f"{nume}: n={s['n']} min={f(s['min'])} mediana={f(s['mediana'])} p95={f(s['p95'])} "
            f"max={f(s['max'])} {simbol}" + (f"  LIPSA: {lipsa}" if lipsa else ""))


def placa(port):
    import serial                                       # pyserial, ca in 4.5
    s = serial.Serial()
    s.port, s.baudrate, s.timeout = port, 115200, 1.0
    s.dtr = s.rts = False                               # nu atingem EN si GPIO0 (4.1)
    s.open()
    return s


def cere(s, cmd):
    s.reset_input_buffer()
    s.write((cmd + "\n").encode())
    return s.readline().decode(errors="replace").strip()


def latenta(port, n=20, f_pwm=1000, rata=2_000_000):
    from analizor import Analizor, EroareCaptura
    a, s = Analizor(), placa(port)
    cere(s, f"PWM {f_pwm} 0")
    durata = PORNIRE_S + 0.5 + n * 0.012
    proc = a.porneste(f"latenta_{f_pwm}", rata, durata, ["D0", "D1", "D2", "D3"])
    time.sleep(PORNIRE_S)
    for k in range(n):
        r = cere(s, f"PWM {f_pwm} {100 if k % 2 == 0 else 0}")
        assert r.startswith("OK,PWM"), r
        time.sleep(0.004 + random.random() * 0.003)     # pauza aleatoare: nu ne sincronizam cu PWM-ul
    cale = a.asteapta(proc)
    rata, _, (sig, dr, tx, rx) = a.citeste(cale)
    rez = analiza_comenzi(rata, rx, tx, sig, dr)
    if len(rez) != n:                                   # captura nu contine toate comenzile
        raise EroareCaptura(f"in captura sunt {len(rez)} comenzi din {n}: mareste PORNIRE_S")
    return rata, rez, cale


def afiseaza(rata, rez, f_pwm):
    print(raport("raspuns (\\n pe RX -> start pe TX)", [r["t_raspuns"] for r in rez]))
    print(raport("comanda (\\n pe RX -> front SIG)", [r["t_comanda"] for r in rez]))
    print(raport("sarcina (front SIG -> front drena)", [r["t_sarcina"] for r in rez]))
    print(f"asteptat pentru comanda: procesare + 0 ... {1e6 / f_pwm:.0f} us (o perioada PWM); "
          f"rezolutie +-{1e6 / rata:.2f} us, u = {u_cuantizare(rata) * 1e6:.3f} us")


def timpi(rata=24_000_000, durata=0.010):
    from analizor import Analizor
    a = Analizor()
    cale = a.asteapta(a.porneste("timpi", rata, durata, ["D0", "D1"], trigger="D0=r"))
    rata, _, (sig, dr) = a.citeste(cale)
    print(raport("t_on  (SIG sus -> drena jos)", intarzieri(sig, 1, dr, 0, rata), 1e-9, "ns"))
    print(raport("t_off (SIG jos -> drena sus)", intarzieri(sig, 0, dr, 1, rata), 1e-9, "ns"))
    print(f"T_s = {1e9 / rata:.1f} ns; u_cuantizare = {u_cuantizare(rata) * 1e9:.1f} ns; captura: {cale}")


def releu(port, n=5, rata=1_000_000):
    from analizor import Analizor
    a, s = Analizor(), placa(port)
    cere(s, "PWM 1000 0")
    proc = a.porneste("releu", rata, PORNIRE_S + n * 0.25 + 0.5, ["D0", "D4"])
    time.sleep(PORNIRE_S)
    for _ in range(n):
        cere(s, "PWM 1000 100"); time.sleep(0.1)
        cere(s, "PWM 1000 0"); time.sleep(0.1)
    rata, _, (cmd, cont) = a.citeste(a.asteapta(proc))
    porniri = [sarituri(cont, i, rata, val=1) for i, _ in fronturi(cmd, 1)]
    opriri = [sarituri(cont, i, rata, val=0) for i, _ in fronturi(cmd, 0)]
    ms = lambda lst, k: [x[k] if x else None for x in lst]
    print(raport("anclansare (pana la primul contact)", ms(porniri, "t_primul"), 1e-3, "ms"))
    print(raport("anclansare (contact stabil)", ms(porniri, "t_stabil"), 1e-3, "ms"))
    print(raport("durata saririlor", ms(porniri, "sarituri_s"), 1e-3, "ms"))
    print(raport("eliberare", ms(opriri, "t_primul"), 1e-3, "ms"))
    print("fisa SRD-05VDC: anclansare <= 10 ms, eliberare <= 5 ms")


if __name__ == "__main__":
    mod = sys.argv[1] if len(sys.argv) > 1 else "simulat"
    if mod == "simulat":
        from banc_fals import banc_fals
        for f in (1000, 20000):
            rata, (sig, dr, tx, rx), _ = banc_fals(f_pwm=f)
            print(f"== simulat, PWM {f} Hz ==")
            afiseaza(rata, analiza_comenzi(rata, rx, tx, sig, dr), f)
    elif mod == "latenta":
        for f in (1000, 20000):
            rata, rez, cale = latenta(sys.argv[2], f_pwm=f)
            print(f"== PWM {f} Hz, captura {cale} ==")
            afiseaza(rata, rez, f)
            with open(cale[:-3] + ".json", "w", encoding="utf-8") as g:
                json.dump(rez, g, indent=1)
    elif mod == "timpi":
        timpi()
    elif mod == "releu":
        releu(sys.argv[2])
