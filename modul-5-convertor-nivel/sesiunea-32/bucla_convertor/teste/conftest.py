import json, os, pathlib, time
import pytest

# MONTAJ=martor (GPIO7 -> GPIO8 direct) sau MONTAJ=convertor (bucla prin doua canale)
MONTAJ = os.environ.get("MONTAJ", "convertor")
BANC = json.loads((pathlib.Path(__file__).parent / "banc_bucla.json").read_text(encoding="utf-8"))


class Placa:
    """Placa reala: o linie trimisa, o linie primita, cu termen limita (4.5)."""

    def __init__(self, port, baud=115200):
        import serial
        self.s = serial.Serial()
        self.s.port, self.s.baudrate, self.s.timeout = port, baud, 0.05
        self.s.dtr = self.s.rts = False
        self.s.open()

    def reset(self):
        self.s.reset_input_buffer()
        self.s.rts = True
        time.sleep(0.1)
        self.s.rts = False
        t_fin = time.monotonic() + 5
        while time.monotonic() < t_fin:
            l = self.citeste(t_fin - time.monotonic())
            if l.startswith("READY"):
                return l
        raise TimeoutError("nicio linie READY")

    def citeste(self, timeout_s=3.0):
        t_fin, buf = time.monotonic() + timeout_s, b""
        while time.monotonic() < t_fin:
            buf += self.s.read(1)
            if buf.endswith(b"\n"):
                return buf.decode(errors="replace").strip()
        raise TimeoutError(f"raspuns incomplet: {buf!r}")

    def cere(self, comanda, timeout_s=3.0):        # LOOP dureaza pana la ~1 s
        self.s.reset_input_buffer()
        self.s.write((comanda + "\n").encode())
        return self.citeste(timeout_s)

    def inchide(self):
        self.s.close()


class FakeBucla:
    """Bucla simulata: modelul din 5.3 (prag la f_limita) plus defecte injectabile."""

    def __init__(self, f_limita=2.6e6, defect=None):
        self.f_limita, self.defect = f_limita, defect

    def reset(self):
        return "READY,bucla-1.0"

    def cere(self, comanda, timeout_s=3.0):
        if comanda == "PING":
            return "PONG"
        if comanda == "VER?":
            return "VER,bucla-1.0"
        if comanda.startswith("LOOP "):
            f = int(comanda[5:])
            poarta_us = min(max(20000 * 1_000_000 // f, 10_000), 1_000_000)
            trimise = f * poarta_us // 1_000_000
            if self.defect == "fara_hv":                 # partea de 5 V nealimentata
                primite = 0
            elif MONTAJ == "martor" or f < self.f_limita:
                primite = trimise + (1 if f > 1e6 else 0)  # +-1 front la marginea portii
            else:
                primite = 0
            return f"LOOP,{f},{f},{trimise},{primite},{poarta_us}"
        return "ERR,cmd"

    def inchide(self):
        pass


def pytest_addoption(parser):
    parser.addoption("--simulat", action="store_true", help="ruleaza pe FakeBucla, fara hardware")


@pytest.fixture(scope="session")
def placa(request):
    p = FakeBucla() if request.config.getoption("--simulat") else Placa(BANC["port"])
    p.ready = p.reset()
    yield p
    p.inchide()


@pytest.fixture(scope="session", autouse=True)
def metadate(record_testsuite_property, placa):
    record_testsuite_property("placa", BANC["placa"])
    record_testsuite_property("montaj", MONTAJ)
    record_testsuite_property("ready", placa.ready)
    record_testsuite_property("rp_extra_hv", str(BANC["rp_extra_hv_ohm"]))
