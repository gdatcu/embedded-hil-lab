import bisect, json, os, pathlib, random, time
import pytest
from analizor import Analizor, EroareCaptura
from placa import Placa
from porturi import identifica, porturi_seriale, EroareMontaj
from timpi import fronturi
from oracol import nivel_constant, impulsuri

MONTAJ = json.loads((pathlib.Path(__file__).parent / "montaj.json").read_text(encoding="utf-8"))
CANAL = MONTAJ["analizor"]                       # nume -> canal: "BTN" -> "D4"
PRAG = MONTAJ["debounce"]["prag"]
T_TICK = MONTAJ["debounce"]["tick_ms"] / 1000


def ok(p, cmd):
    r = p.cere(cmd)
    assert r.startswith("OK,"), f"{cmd!r} -> {r!r}"
    return r


def jos(col, rata, de_la=0):
    """Impulsurile JOS (apasarile, EN tinut jos) ca (t_start, durata)."""
    return impulsuri([1 - x for x in col], rata, de_la)


def verifica_martori(c):
    if any(c["GND"]) or not all(c["3V3"]):
        raise EroareCaptura("martorii GND / 3V3 nu sunt constanti: masa analizorului, firele sau pragurile")


# ======================= bancul real =======================
class Banc:
    """Analizorul real (7.2-7.3), cu semnalele cerute DUPA NUME, prin montaj.json."""

    def __init__(self, analizor):
        self.a = analizor

    def captureaza(self, nume, actiune, durata_s, rata, semnale, in_timpul=False, incercari=2):
        semnale = list(semnale) + ["GND", "3V3"]
        canale = [CANAL[s] for s in semnale]
        for k in range(incercari):
            try:
                if in_timpul:                      # evenimentul cade in captura (7.3)
                    proc = self.a.porneste(nume, rata, MONTAJ["pornire_s"] + durata_s, canale)
                    time.sleep(MONTAJ["pornire_s"])
                    actiune()
                else:                              # starea se stabileste, apoi o „fotografiem”
                    actiune()
                    time.sleep(0.05)
                    proc = self.a.porneste(nume, rata, durata_s, canale)
                cale = self.a.asteapta(proc)
                rata_r, _, col = self.a.citeste(cale)
                c = dict(zip(semnale, col))
                verifica_martori(c)
                return rata_r, c, cale
            except EroareCaptura:
                if k == incercari - 1:
                    raise


class Ceas:
    def dormi(self, s):
        time.sleep(s)


def verifica_montaj(dut, stim, banc, ceas):
    """Testul bancului: fiecare fir din montaj.json, verificat INAINTE de orice test de produs."""
    # 1. stimul -> nodul butonului: vazut la sursa (NOD?), pe fir (analizor) si de DUT (BTN?)
    for apasat, nivel in ((1, 0), (0, 1)):
        rata, c, _ = banc.captureaza(f"montaj_btn_{apasat}", lambda: ok(stim, f"HOLD {apasat}"),
                                     0.02, 1e5, ["BTN"])
        pe_fir = nivel_constant(c["BTN"])
        sursa = stim.cere("NOD?")
        ceas.dormi(0.05)
        la_dut = dut.cere("BTN?").split(",")[1]
        if pe_fir is None:
            raise EroareMontaj(f"sonda BTN ({CANAL['BTN']}) vede fronturi pe un nod static: e flotanta")
        if sursa != f"NOD,{nivel}":
            raise EroareMontaj(f"stimulul nu-si poate seta pinul GPIO17 (NOD? -> {sursa!r})")
        if pe_fir != nivel:
            raise EroareMontaj(f"stimulul isi vede pinul la {nivel}, dar nodul butonului e la {pe_fir}: "
                               "firul stim.GPIO17 -> dut.GPIO6 lipseste (sau sonda BTN e pe alt nod)")
        if la_dut != str(nivel):
            raise EroareMontaj(f"nodul e la {nivel} pe fir, dar DUT-ul citeste {la_dut}: dut.GPIO6 nelegat la nod")
    # 2. sonda LED
    for x in (1, 0):
        _, c, _ = banc.captureaza(f"montaj_led_{x}", lambda: ok(dut, f"LED {x}"), 0.02, 1e5, ["LED"])
        if nivel_constant(c["LED"]) != x:
            raise EroareMontaj(f"LED {x} cerut, sonda LED ({CANAL['LED']}) vede {nivel_constant(c['LED'])}")
    # 3. stimul -> EN: un reset scurt, vazut pe fir, urmat de READY
    rata, c, _ = banc.captureaza("montaj_en", lambda: ok(stim, "RSTDUT 20"), 0.3, 1e5, ["EN"], in_timpul=True)
    if not any(0.002 < d < 0.2 for _, d in jos(c["EN"], rata)):   # doar „exista firul”; durata o verifica testele
        raise EroareMontaj(f"RSTDUT nu apare pe EN: firul stim.GPIO18 -> dut.EN sau sonda EN ({CANAL['EN']})")
    if not dut.asteapta("READY").startswith("READY,dut-"):
        raise EroareMontaj("DUT-ul nu a repornit dupa RSTDUT")


# ======================= bancul simulat =======================
class Lume:
    """Timp virtual + firele bancului: nodul butonului si EN-ul DUT-ului, ca liste de evenimente."""

    def __init__(self, defect=None, seed=1):
        self.t, self.defect, self.rnd = 0.0, defect, random.Random(seed)
        self.btn_t, self.btn_v = [0.0], [1]
        self.en_t, self.en_v = [0.0], [1]

    def avans(self, dt):
        self.t += dt

    def _pune(self, ts, vs, v, intarziere=0.0):
        if vs[-1] != v:
            ts.append(self.t + intarziere)
            vs.append(v)

    def btn(self, v):                              # stimulul trage nodul (0) sau il elibereaza (1)
        if self.defect != "fir_stimul_lipsa":
            self._pune(self.btn_t, self.btn_v, v)

    def en(self, v):
        if self.defect != "fir_en_lipsa":          # urcarea lui EN prin 10 kOhm / 1 uF: ~4,6 ms pana la prag
            self._pune(self.en_t, self.en_v, v, 0.0009 if v == 0 else 0.0046)

    @staticmethod
    def nivel(ts, vs, t):
        return vs[bisect.bisect_right(ts, t) - 1]


class FakeDut:
    """Placa testata simulata: debouncing la 10 ms cu faza aleatoare, PRAG din montaj."""

    def __init__(self, lume, defect=None):
        self.l, self.defect = lume, defect
        self.prag = {"prag_mic": 2, "prag_mare": 6}.get(defect, PRAG)
        self.led, self.mesaje = 0, []
        self.porneste()

    def porneste(self):
        self.stabil, self.contor = 1, 0
        if self.defect != "contor_nereset" or not hasattr(self, "apasari"):
            self.apasari = 0
        self.t_tick = self.l.t + 0.3 + self.l.rnd.random() * T_TICK   # boot ~0,3 s, faza aleatoare
        self.t_ultim = self.l.t
        self.mesaje.append("READY,dut-1.0,1,1")

    def _proceseaza(self):
        l = self.l
        if self.defect == "fara_debounce":         # numara fiecare front descrescator (o intrerupere pe front)
            i0 = bisect.bisect_right(l.btn_t, self.t_ultim)
            i1 = bisect.bisect_right(l.btn_t, l.t)
            self.apasari += sum(1 for k in range(i0, i1) if l.btn_v[k] == 0)
            self.stabil, self.t_ultim = l.nivel(l.btn_t, l.btn_v, l.t), l.t
            return
        while self.t_tick <= l.t:
            brut = l.nivel(l.btn_t, l.btn_v, self.t_tick)
            if brut != self.stabil:
                self.contor += 1
                if self.contor >= self.prag:
                    self.stabil, self.contor = brut, 0
                    if (brut == 0) != (self.defect == "numara_eliberarea"):
                        self.apasari += 1
            else:
                self.contor = 0
            self.t_tick += T_TICK
        self.t_ultim = l.t

    def cere(self, c):
        self.l.avans(0.0012)                        # comanda + raspunsul pe serial (~1 ms)
        self._proceseaza()
        if c == "VER?":
            return "VER,dut-1.0"
        if c == "PING":
            return "PONG"
        if c == "BTN?":
            return f"BTN,{self.stabil},{self.apasari}"
        if c == "BTN 0":
            self.apasari = 0
            return "OK,BTN,0"
        if c in ("LED 0", "LED 1"):
            self.led = int(c[-1])
            return f"OK,LED,{self.led}"
        if c.startswith("PWM "):
            return "OK,PWM," + ",".join(c.split(" ")[1:])
        return "ERR,cmd"

    def asteapta(self, prefix, timeout_s=5.0):
        if self.mesaje:
            self.l.t = max(self.l.t, self.t_tick)
            return self.mesaje.pop(0)
        raise TimeoutError("niciun READY")

    def reset(self):
        self.porneste()
        return self.asteapta("READY")

    def inchide(self):
        pass


class FakeStim:
    """Placa de stimuli simulata. Defectul stim_tick: duratele trec prin vTaskDelay (rotunjite la tick)."""

    def __init__(self, lume, dut, defect=None):
        self.l, self.dut, self.defect, self.pin = lume, dut, defect, 1

    def _durata(self, ms):
        if self.defect == "stim_tick":             # vTaskDelay(n): intre n-1 si n tick-uri (4.2)
            n = int(ms / 1000 / T_TICK)
            return max(0.0, (n - 1 + self.l.rnd.random()) * T_TICK)
        return ms / 1000 + self.l.rnd.gauss(0, 20e-6)

    def _sarituri(self, n):
        for _ in range(n):
            self.l.btn(0); self.l.avans(self.l.rnd.uniform(0.3e-3, 1e-3))
            self.l.btn(1); self.l.avans(self.l.rnd.uniform(0.2e-3, 0.8e-3))

    def cere(self, c):
        self.l.avans(0.0012)
        p = c.split(" ")
        if c == "VER?":
            return "VER,stimuli-1.0"
        if c == "PING":
            return "PONG"
        if c == "NOD?":
            return f"NOD,{self.pin}"               # pinul PROPRIU al stimulului, nu nodul DUT-ului
        if p[0] == "HOLD" and len(p) == 2 and p[1] in ("0", "1"):
            self.pin = 1 - int(p[1])
            self.l.btn(self.pin)
            return f"OK,HOLD,{p[1]}"
        if p[0] == "PRESS" and len(p) in (2, 3):
            ms, n = int(p[1]), int(p[2]) if len(p) == 3 else 0
            self._sarituri(n)
            self.l.btn(0); self.l.avans(self._durata(ms)); self.l.btn(1)
            if n:
                self.l.avans(self.l.rnd.uniform(0.2e-3, 0.8e-3))
                self._sarituri(n)
            return f"OK,PRESS,{ms},{n}"
        if p[0] == "RSTDUT" and len(p) == 2:
            ms = int(p[1])
            self.l.en(0); self.l.avans(self._durata(ms)); self.l.en(1)
            if self.defect != "fir_en_lipsa":
                self.dut.porneste()
            return f"OK,RSTDUT,{ms}"
        return "ERR,cmd"

    def inchide(self):
        pass


class FakeBanc:
    """Analizorul simulat: deseneaza firele din Lume, pe numele din montaj.json."""

    def __init__(self, lume, dut):
        self.l, self.dut = lume, dut

    def _col(self, nume, t0, n, rata):
        l = self.l
        if nume == "BTN":
            if l.defect == "sonda_btn_lipsa":
                return [l.rnd.random() < 0.5 for _ in range(n)]
            ts, vs = l.btn_t, l.btn_v
        elif nume == "EN":
            ts, vs = l.en_t, l.en_v
        else:
            v = {"GND": 0, "3V3": 1, "LED": self.dut.led, "SIG": 0, "DRENA": 1}[nume]
            return [v] * n
        col, k = [], bisect.bisect_right(ts, t0) - 1
        for i in range(n):
            t = t0 + i / rata
            while k + 1 < len(ts) and ts[k + 1] <= t:
                k += 1
            col.append(vs[k])
        return col

    def captureaza(self, nume, actiune, durata_s, rata, semnale, in_timpul=False, incercari=2):
        semnale = list(semnale) + ["GND", "3V3"]
        if in_timpul:
            t0 = self.l.t
            actiune()
        else:
            actiune()
            self.l.avans(0.05)
            t0 = self.l.t
        n = int(durata_s * rata)
        c = {s: [int(x) for x in self._col(s, t0, n, rata)] for s in semnale}
        self.l.t = max(self.l.t, t0 + durata_s)
        verifica_martori(c)
        return rata, c, f"(simulat) {nume}"


class CeasVirtual:
    def __init__(self, lume):
        self.l = lume

    def dormi(self, s):
        self.l.avans(s)


# ======================= fixture-uri =======================
def pytest_addoption(parser):
    parser.addoption("--simulat", action="store_true", help="placile si analizorul simulate")


@pytest.fixture(scope="session")
def lume(request):
    return Lume(os.environ.get("DEFECT")) if request.config.getoption("--simulat") else None


@pytest.fixture(scope="session")
def placi(request, lume):
    roluri = {"dut": MONTAJ["dut"]["ver"], "stim": MONTAJ["stim"]["ver"]}
    if lume is not None:
        d = FakeDut(lume, lume.defect)
        s = FakeStim(lume, d, lume.defect)
        fals = {"COM3": None, "COM6": d, "COM5": s}       # inversate fata de port_preferat, plus un port mut

        def deschide(p):
            if fals[p] is None:
                raise OSError(f"{p}: acces refuzat")
            return fals[p]
        gasit = identifica(deschide, list(fals), roluri)
    else:
        gasit = identifica(Placa, MONTAJ["porturi_candidate"] or porturi_seriale(), roluri)
    gasit["dut"].ready = gasit["dut"].reset()
    yield gasit
    for rol in ("stim", "dut"):
        try:
            gasit[rol].cere("HOLD 0" if rol == "stim" else "PWM 1000 0")
        finally:
            gasit[rol].inchide()


@pytest.fixture(scope="session")
def dut(placi):
    return placi["dut"]


@pytest.fixture(scope="session")
def stim(placi):
    return placi["stim"]


@pytest.fixture(scope="session")
def ceas(lume):
    return CeasVirtual(lume) if lume is not None else Ceas()


@pytest.fixture(scope="session")
def banc(lume, dut, stim, ceas, record_testsuite_property):
    b = FakeBanc(lume, dut) if lume is not None else Banc(Analizor(folder="capturi"))
    verifica_montaj(dut, stim, b, ceas)            # daca pica: toate testele devin ERROR
    record_testsuite_property("dut", f"{dut.port}: {dut.ready}")
    record_testsuite_property("stim", f"{stim.port}: {stim.cere('VER?')}")
    record_testsuite_property("montaj", json.dumps(MONTAJ["fire"], ensure_ascii=False))
    return b


@pytest.fixture(autouse=True)
def stare_curata(banc, dut, stim, ceas):
    ok(stim, "HOLD 0")                             # butonul eliberat
    ceas.dormi(0.05)                               # > PRAG * tick: DUT-ul vede eliberarea
    ok(dut, "BTN 0")
    yield
