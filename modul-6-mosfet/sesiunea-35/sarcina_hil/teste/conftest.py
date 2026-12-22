import json, os, pathlib, time
import pytest

BANC = json.loads((pathlib.Path(__file__).parent / "banc.json").read_text(encoding="utf-8"))
MONTAJ = os.environ.get("MONTAJ", "normal")       # "normal" sau "fara_sarcina" (martorul din 5.3)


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
        return self.asteapta("READY", timeout_s=5.0)

    def citeste_linie(self, timeout_s=None):
        t_fin = time.monotonic() + (timeout_s or self.timeout_s)
        buf = b""
        while time.monotonic() < t_fin:
            buf += self.s.read(1)
            if buf.endswith(b"\n"):
                return buf.decode(errors="replace").strip()
        raise TimeoutError(f"niciun raspuns complet (primit: {buf!r})")

    def asteapta(self, prefix, timeout_s=None):
        t_fin = time.monotonic() + (timeout_s or self.timeout_s)
        while True:
            rest = t_fin - time.monotonic()
            if rest <= 0:
                raise TimeoutError(f"nicio linie care incepe cu {prefix!r}")
            linie = self.citeste_linie(rest)
            if linie.startswith(prefix):
                return linie

    def cere(self, comanda):
        self.s.reset_input_buffer()
        self.s.write((comanda + "\n").encode())
        return self.citeste_linie()

    def inchide(self):
        self.s.close()


class FakeSarcina:
    """Placa + modul + sarcina, simulate cu legile din 6.1-6.2.
    DEFECT imita un montaj sau un firmware stricat (verificam ca testele le prind)."""

    def __init__(self, defect=None, v_plus=4.95):
        self.defect, self.v_plus, self.f, self.d = defect, v_plus, 1000, 0

    def reset(self):
        self.d = 100 if self.defect == "porneste_aprins" else 0
        return "READY,sarcina-1.0,1,1"

    def _d_efectiv(self):
        d = self.d / 100
        if self.defect == "duty_inversat":
            d = 1 - d
        if self.defect == "duty_jumatate":
            d = d / 2
        if self.defect == "scurt":
            d = 1.0                                # drena-sursa in scurt: mereu "deschis"
        return d

    def _circuit(self, defect):
        """Mediile la cei doi pini ADC (mV) si tensiunea medie pe sarcina (V)."""
        b, d = BANC, self._d_efectiv()
        r_div = b["R1_ohm"] + b["R2_ohm"]
        k = b["R2_ohm"] / r_div
        if defect == "deconectata":
            return 0.0, 0.0, 0.0                   # divizorul trage drena la masa
        v_off = self.v_plus * r_div / (r_div + b["R_sarcina_ohm"])
        if defect == "nu_deschide":
            i_on, v_on = 0.0, v_off
        else:
            r_ds = 60.0 if defect == "partial" else 0.0095
            i_on = self.v_plus / (b["R_sarcina_ohm"] + b["R_shunt_ohm"] + r_ds)
            v_on = i_on * (b["R_shunt_ohm"] + r_ds)
        mv_shunt = min(d * i_on * b["R_shunt_ohm"] * 1000, 950.0)   # 0 dB satureaza la ~950 mV
        mv_drena = k * (d * v_on + (1 - d) * v_off) * 1000
        return mv_shunt, mv_drena, d * i_on * b["R_sarcina_ohm"]

    def adevar_v_sarcina(self):
        """Ce ar arata UT139C pe rezistorul de sarcina (circuitul REAL)."""
        real = "nu_deschide" if self.defect == "fara_masurare" else self.defect
        return round(self._circuit(real)[2], 3)

    def cere(self, c):
        if c == "PING":
            return "PONG"
        if c == "VER?":
            return "VER,sarcina-1.0"
        if c == "PWM?":
            return f"PWM,{self.f},{self.d}"
        if c.startswith("PWM "):
            p = c[4:].split(" ")
            if len(p) != 2 or not all(x.isdigit() for x in p):
                return "ERR,arg"
            f, d = int(p[0]), int(p[1])
            if not (100 <= f <= 40000 and 0 <= d <= 100):
                return "ERR,arg"
            if not (self.defect == "off_ignorat" and d == 0):
                self.f, self.d = f, d
            return f"OK,PWM,{f},{d}"
        if c == "MEAS?":
            # mutantul "fara_masurare" raporteaza fizica IDEALA, nu ce se intampla in circuit
            a, b, _ = self._circuit(None if self.defect == "fara_masurare" else self.defect)
            if self.defect == "canale_inversate":
                a, b = b, a
            return f"MEAS,{a:.1f},{b:.1f},0.0,1000"
        if c == "RESET":
            return "OK,RESET"
        return "ERR,cmd"

    def inchide(self):
        pass


def pytest_addoption(parser):
    parser.addoption("--simulat", action="store_true", help="ruleaza pe FakeSarcina, fara hardware")
    parser.addoption("--manual", action="store_true", help="include testele care cer un om la banc")


@pytest.fixture(scope="session")
def placa(request):
    if request.config.getoption("--simulat"):
        p = FakeSarcina(os.environ.get("DEFECT"))
    else:
        p = Placa(BANC["port"])
    p.ready = p.reset()
    yield p
    p.cere("PWM 1000 0")                           # la final, sarcina ramane oprita
    p.inchide()


@pytest.fixture
def ut139c(request, placa):
    """Al doilea instrument: valoarea citita de om pe UT139C (sau adevarul simulat)."""
    if request.config.getoption("--simulat"):
        return lambda intrebare: placa.adevar_v_sarcina()
    return lambda intrebare: float(input(f"\n{intrebare} ").replace(",", "."))


def pytest_collection_modifyitems(config, items):
    if config.getoption("--manual"):
        return
    sari = pytest.mark.skip(reason="cere un om la banc: ruleaza cu --manual -s")
    for item in items:
        if "manual" in item.keywords:
            item.add_marker(sari)
