import json, os, pathlib, time
import pytest

# fisierul bancului se alege din variabila de mediu BANC (implicit banc_S3-A.json)
BANC_FISIER = os.environ.get("BANC", "banc_S3-A.json")
BANC = json.loads((pathlib.Path(__file__).parent / BANC_FISIER).read_text(encoding="utf-8"))


class Placa:
    """Legatura cu placa reala: o linie trimisa, o linie primita, cu termen limita."""

    def __init__(self, port, baud=115200, timeout_s=1.0):
        import serial                              # pyserial: doar pentru placa reala
        self.s = serial.Serial()
        self.s.port, self.s.baudrate, self.s.timeout = port, baud, 0.05
        self.s.dtr = self.s.rts = False            # nu atingem EN si GPIO0 la deschidere (4.1)
        self.timeout_s = timeout_s
        self.s.open()

    def reset(self):
        """Reset prin RTS -> EN (auto-reset, 4.1), apoi asteapta linia READY."""
        self.s.reset_input_buffer()
        self.s.rts = True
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
        raise TimeoutError(f"niciun raspuns complet in {timeout_s or self.timeout_s} s (primit: {buf!r})")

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
        self.s.reset_input_buffer()                # nu amestecam raspunsuri vechi cu cel nou
        self.s.write((comanda + "\n").encode())
        return self.citeste_linie()

    def inchide(self):
        self.s.close()


class FakePlaca:
    """Placa simulata: acelasi protocol, fara hardware. Testeaza testele (in CI sau acasa)."""

    def __init__(self, tp4_v=2.298, defect=None):
        self.led, self.apasari, self.tp4_v, self.defect = 0, 0, tp4_v, defect

    def reset(self):
        self.led = 0
        return "READY,banc-1.0,1,1"

    def cere(self, comanda):
        if self.defect == "mut":
            raise TimeoutError("niciun raspuns complet in 1.0 s (primit: b'')")
        if len(comanda) >= 63:
            return "ERR,linie_lunga"
        if comanda == "PING":
            return "PONG"
        if comanda == "VER?":
            return "VER,banc-1.0"
        if comanda == "LED?":
            return f"LED,{self.led}"
        if comanda.startswith("LED "):
            a = comanda[4:]
            if a in ("0", "1"):
                self.led = int(a) if self.defect != "led_blocat" else 0
                return f"OK,LED,{a}"
            return "ERR,arg"
        if comanda == "BTN?":
            return f"BTN,1,{self.apasari}"
        if comanda == "ADC?":
            k = BANC["R2_ohm"] / (BANC["R1_ohm"] + BANC["R2_ohm"])
            mv = round(self.tp4_v * 1000)
            return f"ADC,2959.6,5.9,{mv},{mv / k:.0f}"
        return "ERR,cmd"

    def inchide(self):
        pass


def pytest_addoption(parser):
    parser.addoption("--simulat", action="store_true", help="ruleaza pe FakePlaca, fara hardware")
    parser.addoption("--manual", action="store_true", help="include testele care cer un om la banc")


@pytest.fixture(scope="session")
def placa(request):
    p = FakePlaca() if request.config.getoption("--simulat") else Placa(BANC["port"])
    p.ready = p.reset()                            # setup scump: o data pe sesiune
    yield p
    p.inchide()                                    # teardown


@pytest.fixture(scope="session", autouse=True)
def metadate(record_testsuite_property, placa):
    """Scrie in raportul JUnit cine, ce si cand: placa, firmware-ul, linia READY, referintele."""
    record_testsuite_property("placa", BANC["placa"])
    record_testsuite_property("fisier_banc", BANC_FISIER)
    record_testsuite_property("ready", placa.ready)
    record_testsuite_property("referinta", f"TP2={BANC['TP2_V']} TP3={BANC['TP3_V']} TP4={BANC['TP4_V']} (UT139C)")
    record_testsuite_property("data", time.strftime("%Y-%m-%d %H:%M"))


@pytest.fixture(autouse=True)
def stare_curata(placa):
    assert placa.cere("LED 0") == "OK,LED,0"       # fiecare test porneste din aceeasi stare
    yield


def pytest_collection_modifyitems(config, items):
    if config.getoption("--manual"):
        return
    sari = pytest.mark.skip(reason="cere un om la banc: ruleaza cu --manual")
    for item in items:
        if "manual" in item.keywords:
            item.add_marker(sari)
