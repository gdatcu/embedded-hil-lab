"""Bancul complet simulat (8.2): DUT (buton, LED, PWM, MEAS, ID), stimulul si analizorul, pe timp virtual.
Combina simularile din 6.3, 7.3 si 8.1; proprietatile placilor sunt ILUSTRATIVE."""
import bisect, random
from analizor import EroareCaptura
from banc_fals import banc_fals
from porturi import identifica

T_TICK = 0.010
MAC = {"S3-A": "aa:aa:aa:00:00:0a", "S3-B": "bb:bb:bb:00:00:0b"}
PROPRIETATI = {                     # castigul ADC-ului, t_on / t_off cu modulul, abaterea ceasului (ppm)
    "S3-A": {"adc": 0.995, "t_on": 0.90e-6, "t_off": 0.30e-6, "ppm": 18},
    "S3-B": {"adc": 1.020, "t_on": 0.95e-6, "t_off": 0.31e-6, "ppm": -11},
}


class Lume:
    """Timpul virtual si firele bancului, ca liste de evenimente (momentul, noua valoare)."""

    def __init__(self, defect=None, seed=1):
        self.t, self.defect, self.rnd = 0.0, defect, random.Random(seed)
        self.fire = {"BTN": ([0.0], [1]), "EN": ([0.0], [1]), "LED": ([0.0], [0]), "PWM": ([0.0], [(1000, 0)])}

    def avans(self, dt):
        self.t += dt

    def pune(self, fir, v, intarziere=0.0):
        ts, vs = self.fire[fir]
        if vs[-1] != v:
            ts.append(max(self.t + intarziere, ts[-1]))
            vs.append(v)

    def eveniment(self, fir, t):
        ts, vs = self.fire[fir]
        k = bisect.bisect_right(ts, t) - 1
        return ts[k], vs[k]

    def nivel(self, fir, t):
        return self.eveniment(fir, t)[1]


class FakeDut:
    def __init__(self, lume, placa, montaj, defect=None):
        self.l, self.placa, self.defect = lume, placa, defect
        self.mac, self.p = MAC[placa], dict(PROPRIETATI[placa])
        if defect == "ton_lent":                    # alt Rg, contact imbatranit, modul incalzit
            self.p["t_on"] = 1.5e-6
        self.p["t_on"] += lume.rnd.gauss(0, 5e-9)   # variatia de la o zi la alta
        self.prag, self.s = montaj["debounce"]["prag"], montaj["sarcina"]
        self.ver = "dut-1.2" if defect == "btn_cursa" else "dut-1.1"
        self.mesaje, self.jurnal = [], []
        self.porneste()

    def porneste(self):
        self.stabil, self.contor, self.apasari = 1, 0, 0
        self.f, self.d, self.led = 1000, 0, 0
        self.l.pune("PWM", (1000, 0))
        self.l.pune("LED", 0)
        self.t_tick = self.l.t + 0.3 + self.l.rnd.random() * T_TICK
        self.mesaje.append(f"READY,{self.ver},1,1")

    def _proceseaza(self):
        while self.t_tick <= self.l.t:
            brut = self.l.nivel("BTN", self.t_tick)
            if brut != self.stabil:
                self.contor += 1
                if self.contor >= self.prag:
                    self.stabil, self.contor = brut, 0
                    pierdut = self.defect == "btn_cursa" and self.l.rnd.random() < 0.15
                    if brut == 0 and not pierdut:   # dut-1.2: incrementul se pierde uneori (o cursa)
                        self.apasari += 1
            else:
                self.contor = 0
            self.t_tick += T_TICK

    def cere(self, c):
        self.l.avans(0.0012)
        self._proceseaza()
        p = c.split(" ")
        if c == "PING":
            return "PONG"
        if c == "VER?":
            return f"VER,{self.ver}"
        if c == "ID?":
            return f"ID,{self.mac}"
        if c == "BTN?":
            return f"BTN,{self.stabil},{self.apasari}"
        if c == "BTN 0":
            self.apasari = 0
            return "OK,BTN,0"
        if c in ("LED 0", "LED 1"):
            self.led = int(c[-1])
            self.l.pune("LED", self.led)
            return f"OK,LED,{self.led}"
        if c == "LED?":
            return f"LED,{self.led}"
        if c == "PWM?":
            return f"PWM,{self.f},{self.d}"
        if p[0] == "PWM" and len(p) == 3 and p[1].isdigit() and p[2].isdigit():
            f, d = int(p[1]), int(p[2])
            if not (100 <= f <= 40000 and 0 <= d <= 100):
                return "ERR,arg"
            self.f, self.d = f, d
            self.jurnal.append((f, d))
            self.l.pune("PWM", (f, d))
            return f"OK,PWM,{f},{d}"
        if c == "MEAS?":
            s = self.s
            k = s["R2_ohm"] / (s["R1_ohm"] + s["R2_ohm"])
            d = self.d / 100
            i_on = s["V_plus_nominal_V"] / (s["R_sarcina_ohm"] + s["R_shunt_ohm"])
            mv_sh = d * i_on * s["R_shunt_ohm"] * 1000 * self.p["adc"]
            mv_dr = k * (d * i_on * s["R_shunt_ohm"] + (1 - d) * s["V_plus_nominal_V"]) * 1000
            return f"MEAS,{mv_sh:.1f},{mv_dr:.1f},0.0,1000"
        return "ERR,cmd"

    def asteapta(self, prefix, timeout_s=5.0):
        while self.mesaje:
            self.l.t = max(self.l.t, self.t_tick)
            m = self.mesaje.pop(0)
            if m.startswith(prefix):
                return m
        raise TimeoutError(f"niciun {prefix}")

    def reset(self):
        self.porneste()
        return self.asteapta("READY")

    def inchide(self):
        pass


class FakeStim:
    def __init__(self, lume, dut, placa, defect=None):
        self.l, self.dut, self.defect, self.pin = lume, dut, defect, 1
        self.mac = MAC[placa]
        self.ver = "stimuli-1.1-tick" if defect == "stim_tick" else "stimuli-1.1"

    def _durata(self, ms):
        if self.defect == "stim_tick":              # vTaskDelay: intre n-1 si n tick-uri (8.1)
            n = int(ms / 1000 / T_TICK)
            return max(0.0, (n - 1 + self.l.rnd.random()) * T_TICK)
        return ms / 1000 + self.l.rnd.gauss(0, 20e-6)

    def _sarituri(self, n):
        for _ in range(n):
            self.l.pune("BTN", 0)
            self.l.avans(self.l.rnd.uniform(0.3e-3, 1e-3))
            self.l.pune("BTN", 1)
            self.l.avans(self.l.rnd.uniform(0.2e-3, 0.8e-3))

    def cere(self, c):
        self.l.avans(0.0012)
        p = c.split(" ")
        if c == "PING":
            return "PONG"
        if c == "VER?":
            return f"VER,{self.ver}"
        if c == "ID?":
            return f"ID,{self.mac}"
        if c == "NOD?":
            return f"NOD,{self.pin}"
        if p[0] == "HOLD" and len(p) == 2 and p[1] in ("0", "1"):
            self.pin = 1 - int(p[1])
            self.l.pune("BTN", self.pin)
            return f"OK,HOLD,{p[1]}"
        if p[0] == "PRESS" and len(p) in (2, 3):
            ms, n = int(p[1]), (int(p[2]) if len(p) == 3 else 0)
            self._sarituri(n)
            self.l.pune("BTN", 0)
            self.l.avans(self._durata(ms))
            self.l.pune("BTN", 1)
            if n:
                self.l.avans(self.l.rnd.uniform(0.2e-3, 0.8e-3))
                self._sarituri(n)
            return f"OK,PRESS,{ms},{n}"
        if p[0] == "RSTDUT" and len(p) == 2:
            self.l.pune("PWM", (self.dut.f, 0))      # in reset, pinul SIG e tras jos de pull-down (6.1)
            self.l.pune("EN", 0, 0.0009)
            self.l.avans(self._durata(int(p[1])))
            self.l.pune("EN", 1, 0.0046)             # urcarea prin 10 kOhm / 1 uF (8.1)
            self.dut.porneste()
            return f"OK,RSTDUT,{p[1]}"
        return "ERR,cmd"

    def inchide(self):
        pass


class FakeBanc:
    """Analizorul simulat: deseneaza firele cerute dupa nume, doar daca sunt in profilul curent."""

    def __init__(self, lume, dut, canal):
        self.l, self.dut, self.canal = lume, dut, canal

    def _sig(self, t):
        t_ev, (f, d) = self.l.eveniment("PWM", t)
        if d <= 0:
            return 0
        if d >= 100:
            return 1
        f_real = f * (1 + self.dut.p["ppm"] * 1e-6)  # ceasul DUT-ului nu e ceasul analizorului
        return 1 if (((t - t_ev) * f_real + 0.37) % 1) < d / 100 else 0

    def captureaza(self, nume, actiune, durata_s, rata, semnale, in_timpul=False, incercari=2):
        semnale = list(semnale) + ["GND", "3V3"]
        absente = [s for s in semnale if s not in self.canal]
        if absente:
            raise EroareCaptura(f"semnalele {absente} nu sunt legate in profilul curent")
        if "TX" in semnale or "RX" in semnale:      # comenzi pe serial in timpul capturii (7.2)
            self.dut.jurnal = []
            actiune()
            j = self.dut.jurnal
            rata, (sig, dr, tx, rx), _ = banc_fals(rata=rata, n_comenzi=len(j), f_pwm=j[0][0] if j else 1000,
                                                   t_on=self.dut.p["t_on"], t_off=self.dut.p["t_off"],
                                                   seed=self.l.rnd.randrange(10 ** 6))
            n = len(sig)
            c = {"SIG": sig, "DRENA": dr, "TX": tx, "RX": rx, "EN": [1] * n, "GND": [0] * n, "3V3": [1] * n}
        else:
            if in_timpul:
                t0 = self.l.t
                actiune()
            else:
                actiune()
                self.l.avans(0.05)
                t0 = self.l.t
            n, dt = int(durata_s * rata), 1 / rata
            ton, toff = self.dut.p["t_on"], self.dut.p["t_off"]
            c = {}
            for s in semnale:
                if s == "GND":
                    c[s] = [0] * n
                elif s == "3V3":
                    c[s] = [1] * n
                elif s == "SIG":
                    c[s] = [self._sig(t0 + i * dt) for i in range(n)]
                elif s == "DRENA":
                    c[s] = [0 if self._sig(t0 + i * dt - ton) and self._sig(t0 + i * dt - toff) else 1
                            for i in range(n)]
                else:
                    c[s] = [self.l.nivel(s, t0 + i * dt) for i in range(n)]
            self.l.t = max(self.l.t, t0 + durata_s)
        c = {s: c[s] for s in semnale}
        if any(c["GND"]) or not all(c["3V3"]):
            raise EroareCaptura("martorii GND / 3V3 nu sunt constanti")
        return rata, c, f"(simulat) {nume}"


class CeasVirtual:
    def __init__(self, lume):
        self.l = lume

    def dormi(self, s):
        self.l.avans(s)


def porneste_simulat(montaj, canal, defect=None, placa_dut="S3-A", seed=1):
    """Doua placi simulate pe porturi „inversate”, plus un port care refuza deschiderea (8.1)."""
    lume = Lume(defect, seed)
    placa_stim = "S3-B" if placa_dut == "S3-A" else "S3-A"
    dut = FakeDut(lume, placa_dut, montaj, defect)
    stim = FakeStim(lume, dut, placa_stim, defect)
    porturi = {"COM3": None, "COM6": dut, "COM5": stim}

    def deschide(p):
        if porturi[p] is None:
            raise OSError(f"{p}: acces refuzat")
        return porturi[p]
    placi = identifica(deschide, list(porturi), montaj["roluri"])
    return lume, placi, FakeBanc(lume, dut, canal), CeasVirtual(lume)
