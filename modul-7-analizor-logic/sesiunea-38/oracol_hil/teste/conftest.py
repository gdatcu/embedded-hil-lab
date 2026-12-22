import json, os, pathlib, random, time
import pytest
from analizor import Analizor, EroareCaptura
from banc_fals import banc_fals

BANC = json.loads((pathlib.Path(__file__).parent / "banc.json").read_text(encoding="utf-8"))
PORNIRE_S = BANC["pornire_s"]


def verifica_martori(c):
    """D6 legat la GND, D7 la 3V3 al placii. Daca nu sunt constanti, lantul de masura e stricat."""
    if any(c["D6"]) or not all(c["D7"]):
        raise EroareCaptura("martorii D6 = GND / D7 = 3V3 nu sunt constanti: masa analizorului, firele sau pragurile")


class Placa:
    """Placa reala: o linie trimisa, o linie primita, cu termen limita (4.5)."""

    def __init__(self, port, baud=115200, timeout_s=2.0):
        import serial
        self.s = serial.Serial()
        self.s.port, self.s.baudrate, self.s.timeout = port, baud, 0.05
        self.s.dtr = self.s.rts = False            # nu atingem EN si GPIO0 la deschidere (4.1)
        self.timeout_s = timeout_s
        self.s.open()

    def reset(self):
        self.s.reset_input_buffer()
        self.s.rts = True                          # RTS -> EN: reset hardware (4.1)
        time.sleep(0.1)
        self.s.rts = False
        t_fin = time.monotonic() + 5.0
        while time.monotonic() < t_fin:
            linie = self.s.readline().decode(errors="replace").strip()
            if linie.startswith("READY"):
                return linie
        raise TimeoutError("placa nu a trimis READY dupa reset")

    def cere(self, comanda):
        self.s.reset_input_buffer()
        self.s.write((comanda + "\n").encode())
        t_fin = time.monotonic() + self.timeout_s
        buf = b""
        while time.monotonic() < t_fin:
            buf += self.s.read(1)
            if buf.endswith(b"\n"):
                return buf.decode(errors="replace").strip()
        raise TimeoutError(f"niciun raspuns la {comanda!r} (primit: {buf!r})")

    def inchide(self):
        self.s.close()


class Banc:
    """Analizorul real (7.2). Fiecare captura isi poarta martorii D6 / D7."""

    def __init__(self, analizor):
        self.a = analizor

    def captureaza(self, nume, actiune, durata_s, rata, canale, in_timpul=False, incercari=2):
        canale = list(canale) + ["D6", "D7"]
        for k in range(incercari):
            try:
                if in_timpul:                       # EVENIMENTUL trebuie sa cada in captura
                    proc = self.a.porneste(nume, rata, PORNIRE_S + durata_s, canale)
                    time.sleep(PORNIRE_S)
                    actiune()
                else:                               # STAREA se stabileste intai, apoi o „fotografiem”
                    actiune()
                    time.sleep(0.02)                # LEDC aplica noul D la perioada urmatoare (7.2)
                    proc = self.a.porneste(nume, rata, durata_s, canale)
                cale = self.a.asteapta(proc)
                rata_r, _, col = self.a.citeste(cale)
                c = dict(zip(canale, col))
                verifica_martori(c)
                return rata_r, c, cale
            except EroareCaptura:
                if k == incercari - 1:
                    raise                           # reincercam DOAR lantul de masura, niciodata produsul


def _pwm(n, rata, f, d, faza=0.37):
    if d <= 0:
        return [0] * n
    if d >= 1:
        return [1] * n
    T = rata / f
    return [1 if ((i / T + faza) % 1) < d else 0 for i in range(n)]


class FakeHil:
    """Placa oracol_hil + modulul + sarcina, simulate. DEFECT strica firmware-ul sau montajul."""

    def __init__(self, defect=None, v_plus=4.95):
        self.defect, self.v_plus = defect, v_plus
        self.f, self.d, self.raport, self.led, self.boot, self.jurnal = 1000, 0, (1000, 0), 0, False, []

    def reset(self):
        self.f, self.led, self.boot, self.jurnal = 1000, 0, True, []
        self.d = 100 if self.defect == "porneste_aprins" else 0
        self.raport = (1000, 0)
        return "READY,oracol-1.0,1,1"

    # --- ce face hardware-ul, adica ce vede firul ---
    def f_iesire(self):
        return self.f * (2 if self.defect == "frecventa_dubla" else 1)

    def d_iesire(self):
        d = self.d / 100
        if self.defect == "duty_inversat":
            d = 1 - d
        if self.defect == "duty_jumatate":
            d = d / 2
        return d

    def deschide(self):
        return self.defect != "fara_masurare"      # in acest scenariu tranzistorul real nu conduce

    def led_pin(self):
        return 0 if self.defect == "led_fara_gpio" else self.led

    def _meas(self):
        b = BANC
        k = b["R2_ohm"] / (b["R1_ohm"] + b["R2_ohm"])
        d = self.d / 100 if self.defect == "fara_masurare" else self.d_iesire()   # minte: raporteaza modelul
        i_on = self.v_plus / (b["R_sarcina_ohm"] + b["R_shunt_ohm"])
        v_on = i_on * b["R_shunt_ohm"]
        return (f"MEAS,{d * i_on * b['R_shunt_ohm'] * 1000:.1f},"
                f"{k * (d * v_on + (1 - d) * self.v_plus) * 1000:.1f},0.0,1000")

    def cere(self, c):
        if c == "PING":
            return "PONG"
        if c == "VER?":
            return "VER,oracol-1.0"
        if c == "LED?":
            return f"LED,{self.led}"
        if c in ("LED 0", "LED 1"):
            self.led = int(c[-1])
            return f"OK,LED,{self.led}"
        if c == "PWM?":
            return f"PWM,{self.raport[0]},{self.raport[1]}"
        if c.startswith("PWM "):
            p = c[4:].split(" ")
            if len(p) != 2 or not all(x.isdigit() for x in p):
                return "ERR,arg"
            f, d = int(p[0]), int(p[1])
            if not (100 <= f <= 40000 and 0 <= d <= 100):
                return "ERR,arg"
            self.jurnal.append((f, d))
            self.raport = (f, d)                   # firmware-ul tine minte ce i s-a cerut...
            if not (self.defect == "off_ignorat" and d == 0):
                self.f, self.d = f, d              # ...si (de obicei) chiar aplica
            return f"OK,PWM,{f},{d}"
        if c == "MEAS?":
            return self._meas()
        if c == "RESET":
            return "OK,RESET"
        return "ERR,cmd"

    def inchide(self):
        pass


class FakeBanc:
    """Analizorul simulat: „deseneaza” firele din starea lui FakeHil, pe aceleasi canale ca montajul."""

    def __init__(self, placa, defect_lant=None):
        self.p, self.defect_lant = placa, defect_lant

    def captureaza(self, nume, actiune, durata_s, rata, canale, in_timpul=False, incercari=2):
        p = self.p
        p.boot, p.jurnal = False, []
        actiune()
        n = int(durata_s * rata)
        canale = list(canale) + ["D6", "D7"]
        if "D3" in canale and p.jurnal:            # comenzi pe serial in timpul capturii (7.2)
            rata, (sig, dr, tx, rx), _ = banc_fals(rata=rata, n_comenzi=len(p.jurnal), f_pwm=p.jurnal[0][0],
                                                   defect="lent" if p.defect == "lent" else None)
            n = len(sig)
            c = {"D0": sig, "D1": dr, "D2": tx, "D3": rx, "D4": [1] * n, "D5": [0] * n}
        else:
            sig = _pwm(n, rata, p.f_iesire(), p.d_iesire())
            c = {"D2": [1] * n, "D3": [1] * n, "D4": [1] * n}
            if p.boot:                              # captura a prins un reset
                t_en, t_app = int(0.002 * rata), int(0.050 * rata)
                c["D4"] = [0] * t_en + [1] * (n - t_en)
                sig = [0] * t_app + sig[t_app:]
                if p.defect == "impuls_pornire":    # impulsul de ~60 us la pornire (4.1)
                    a, L = int(0.005 * rata), int(60e-6 * rata)
                    sig[a:a + L] = [1] * L
            c["D0"] = sig
            c["D1"] = [1 - x for x in sig] if p.deschide() else [1] * n
            c["D5"] = [p.led_pin()] * n
        c["D6"], c["D7"] = [0] * n, [1] * n
        if self.defect_lant == "masa_analizor":     # masa analizorului desfacuta: martorul plutește
            rnd = random.Random(5)
            c["D6"] = [1 if rnd.random() < 0.01 else 0 for _ in range(n)]
        c = {k: c[k] for k in canale}
        verifica_martori(c)
        return rata, c, f"(simulat) {nume}"


def pytest_addoption(parser):
    parser.addoption("--simulat", action="store_true", help="placa si analizorul simulate")


@pytest.fixture(scope="session")
def placa(request):
    p = FakeHil(os.environ.get("DEFECT")) if request.config.getoption("--simulat") else Placa(BANC["port"])
    p.ready = p.reset()
    yield p
    p.cere("PWM 1000 0")                           # la final: sarcina oprita, LED stins
    p.cere("LED 0")
    p.inchide()


@pytest.fixture(scope="session")
def banc(request, placa, record_testsuite_property):
    if request.config.getoption("--simulat"):
        b = FakeBanc(placa, os.environ.get("DEFECT_LANT"))
    else:
        b = Banc(Analizor(folder="capturi"))
        b.a.scan()
    for k in ("placa", "modul", "analizor"):        # configuratia intra in raportul JUnit (4.6)
        record_testsuite_property(k, BANC[k])
    record_testsuite_property("firmware", placa.ready)
    return b
