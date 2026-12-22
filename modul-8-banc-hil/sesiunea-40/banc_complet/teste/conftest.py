"""Bancul complet (8.2): o singura suita, straturi, profiluri, masuratori inregistrate."""
import json, os, pathlib, time
import pytest
from analizor import Analizor, EroareCaptura
from placa import Placa
from porturi import identifica, porturi_seriale, EroareMontaj
from oracol import nivel_constant, impulsuri
from orchestrare import (Sesiune, Scriitor, EroareBanc, ordoneaza, disponibile, lipsa, nume_placa, amprenta_montaj)
from fals_hil import porneste_simulat

AICI = pathlib.Path(__file__).parent
MONTAJ = json.loads((AICI / "montaj.json").read_text(encoding="utf-8"))
PROFIL = os.environ.get("PROFIL", MONTAJ["profil_implicit"])
CANAL = MONTAJ["profiluri"][PROFIL]                 # semnal -> canal, doar pentru profilul ales
DISPONIBILE = disponibile(MONTAJ, PROFIL)
PRAG = MONTAJ["debounce"]["prag"]
T_TICK = MONTAJ["debounce"]["tick_ms"] / 1000
SARCINA, LIMITE = MONTAJ["sarcina"], MONTAJ["limite"]
SESIUNE, SCRIITOR = Sesiune(), Scriitor()


def ok(p, cmd):
    r = p.cere(cmd)
    assert r.startswith("OK,"), f"{cmd!r} -> {r!r}"
    return r


def jos(col, rata, de_la=0):
    return impulsuri([1 - x for x in col], rata, de_la)


def verifica_martori(c):
    if any(c["GND"]) or not all(c["3V3"]):
        raise EroareCaptura("martorii GND / 3V3 nu sunt constanti: masa analizorului, firele sau pragurile")


class Banc:
    """Analizorul real (7.2), cu semnalele cerute dupa nume, in profilul ales."""

    def __init__(self, analizor):
        self.a = analizor

    def captureaza(self, nume, actiune, durata_s, rata, semnale, in_timpul=False, incercari=2):
        semnale = list(semnale) + ["GND", "3V3"]
        absente = [s for s in semnale if s not in CANAL]
        if absente:
            raise EroareCaptura(f"semnalele {absente} nu sunt legate in profilul {PROFIL!r}")
        canale = [CANAL[s] for s in semnale]
        for k in range(incercari):
            try:
                if in_timpul:
                    proc = self.a.porneste(nume, rata, MONTAJ["pornire_s"] + durata_s, canale)
                    time.sleep(MONTAJ["pornire_s"])
                    actiune()
                else:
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


def configureaza(dut, stim, mod):
    """Configuratia rularii, inregistrata INAINTE de orice test: identitatea vine de la placi, nu de la porturi."""
    SCRIITOR.config.update({
        "mod": mod,                                  # "real" sau "simulat": intra si in amprenta (8.3)
        "fw_dut": dut.cere("VER?").split(",")[1], "fw_stim": stim.cere("VER?").split(",")[1],
        "placa_dut": nume_placa(dut.cere("ID?").split(",")[1], MONTAJ),
        "placa_stim": nume_placa(stim.cere("ID?").split(",")[1], MONTAJ),
        "port_dut": dut.port, "port_stim": stim.port, "profil": PROFIL,
        "montaj": amprenta_montaj(MONTAJ, PROFIL), "analizor": MONTAJ["analizor_descriere"]})


def verifica_montaj(dut, stim, banc, ceas):
    """Testul bancului (8.1), restrans la ce se poate observa in profilul curent."""
    neverificate = []
    if "BTN" in CANAL:
        for apasat, nivel in ((1, 0), (0, 1)):
            _, c, _ = banc.captureaza(f"montaj_btn_{apasat}", lambda: ok(stim, f"HOLD {apasat}"), 0.02, 1e5, ["BTN"])
            pe_fir, sursa = nivel_constant(c["BTN"]), stim.cere("NOD?")
            ceas.dormi(0.05)
            la_dut = dut.cere("BTN?").split(",")[1]
            if pe_fir is None:
                raise EroareMontaj(f"sonda BTN ({CANAL['BTN']}) vede fronturi pe un nod static: e flotanta")
            if sursa != f"NOD,{nivel}":
                raise EroareMontaj(f"stimulul nu-si poate seta pinul GPIO17 (NOD? -> {sursa!r})")
            if pe_fir != nivel:
                raise EroareMontaj("firul stim.GPIO17 -> dut.GPIO6 lipseste (sau sonda BTN e pe alt nod)")
            if la_dut != str(nivel):
                raise EroareMontaj(f"nodul e la {nivel} pe fir, dar DUT-ul citeste {la_dut}")
    else:
        neverificate.append("stim.GPIO17 -> dut.GPIO6")
    if "LED" in CANAL:
        for x in (1, 0):
            _, c, _ = banc.captureaza(f"montaj_led_{x}", lambda: ok(dut, f"LED {x}"), 0.02, 1e5, ["LED"])
            if nivel_constant(c["LED"]) != x:
                raise EroareMontaj(f"LED {x} cerut, sonda LED ({CANAL['LED']}) vede {nivel_constant(c['LED'])}")
    rata, c, _ = banc.captureaza("montaj_en", lambda: ok(stim, "RSTDUT 20"), 0.3, 1e5, ["EN"], in_timpul=True)
    if not any(0.002 < d < 0.2 for _, d in jos(c["EN"], rata)):
        raise EroareMontaj(f"RSTDUT nu apare pe EN: firul stim.GPIO18 -> dut.EN sau sonda EN ({CANAL['EN']})")
    if not dut.asteapta("READY").startswith("READY,dut-"):
        raise EroareMontaj("DUT-ul nu a repornit dupa RSTDUT")
    SCRIITOR.config["fire_neverificate"] = neverificate


def elibereaza_butonul(dut, stim, ceas):
    ok(stim, "HOLD 0")
    ceas.dormi(0.05)                                 # > PRAG * tick: DUT-ul vede eliberarea
    ok(dut, "BTN 0")


# ======================= hook-uri pytest =======================
def _markeri(item):
    return [m.name for m in item.iter_markers()]


def _instrumente(item):
    return [a for m in item.iter_markers("instrument") for a in m.args]


def pytest_addoption(parser):
    parser.addoption("--simulat", action="store_true", help="placile si analizorul simulate")
    parser.addoption("--rezultate", default=str(AICI.parent / "rezultate"), help="folderul cu un JSON pe rulare")


def pytest_configure(config):
    for m in ("instrument(nume): testeaza un instrument al bancului, stim sau analizor (stratul 1)",
              "buton: butonul DUT-ului", "iesiri: LED, PWM, sarcina", "timp: latenta comenzilor",
              "necesita(*resurse): semnale ale analizorului sau echipamente necesare"):
        config.addinivalue_line("markers", m)


def pytest_collection_modifyitems(config, items):
    items[:] = ordoneaza(items, _markeri)            # instrumentele inaintea produsului
    for item in items:
        necesare = [r for m in item.iter_markers("necesita") for r in m.args]
        absente = lipsa(necesare, DISPONIBILE)
        if absente:
            item.add_marker(pytest.mark.skip(reason=f"profilul {PROFIL!r} nu are {absente}"))


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    iesire = yield
    rep = iesire.get_result()
    motiv = str(rep.longrepr) if rep.longrepr else ""
    de_banc = call.excinfo is not None and call.excinfo.errisinstance(EroareBanc)   # captura, montaj, instrument
    rez = SCRIITOR.din_raport(item.nodeid, rep.when, rep.outcome, rep.duration, motiv, de_banc)
    if rep.when == "teardown":
        SESIUNE.inregistreaza(item.nodeid, _instrumente(item), rez)


def pytest_sessionfinish(session, exitstatus):
    if SCRIITOR.config:                              # doar daca placile au fost gasite
        cale = SCRIITOR.scrie(session.config.getoption("--rezultate"))
        tr = session.config.pluginmanager.get_plugin("terminalreporter")
        if tr:
            tr.write_line(f"rezultatele rularii: {cale}")


# ======================= fixture-uri =======================
@pytest.fixture(scope="session")
def bancul(request):
    if request.config.getoption("--simulat"):
        _, placi, banc, ceas = porneste_simulat(MONTAJ, CANAL, os.environ.get("DEFECT"),
                                                os.environ.get("SIM_DUT", "S3-A"), int(os.environ.get("SEED", "1")))
    else:
        placi = identifica(Placa, MONTAJ["porturi_candidate"] or porturi_seriale(), MONTAJ["roluri"])
        banc, ceas = Banc(Analizor(folder=str(AICI.parent / "capturi"))), Ceas()
        banc.a.scan()
    dut, stim = placi["dut"], placi["stim"]
    dut.ready = dut.reset()
    configureaza(dut, stim, "simulat" if request.config.getoption("--simulat") else "real")
    yield dut, stim, banc, ceas
    for p, cmd in ((stim, "HOLD 0"), (dut, "PWM 1000 0")):
        try:
            p.cere(cmd)
        finally:
            p.inchide()


@pytest.fixture(scope="session")
def dut(bancul):
    return bancul[0]


@pytest.fixture(scope="session")
def stim(bancul):
    return bancul[1]


@pytest.fixture(scope="session")
def ceas(bancul):
    return bancul[3]


@pytest.fixture(scope="session")
def banc(bancul, record_testsuite_property):
    dut, stim, b, ceas = bancul
    verifica_montaj(dut, stim, b, ceas)              # daca pica: toate testele sunt ERROR (8.1)
    for k, v in SCRIITOR.config.items():
        record_testsuite_property(k, str(v))
    return b


@pytest.fixture(autouse=True)
def pregatire(request):
    request.getfixturevalue("banc")                  # stratul 0: bancul, o data pe sesiune
    SESIUNE.verifica(_markeri(request.node), request.fixturenames)   # instrument picat -> ERROR doar unde e folosit


@pytest.fixture
def buton_eliberat(dut, stim, ceas):
    elibereaza_butonul(dut, stim, ceas)


@pytest.fixture
def masura(request):
    """masura(nume, valoare, u, unitate, subiect): intra in JSON-ul rularii si in raportul JUnit."""
    def f(nume, valoare, u=None, unitate="", subiect="dut"):
        SCRIITOR.masura(request.node.nodeid, nume, valoare, u, unitate, subiect)
        text = f"{valoare:.6g}" + (f" ± {u:.2g}" if u is not None else "") + (f" {unitate}" if unitate else "")
        request.node.user_properties.append((nume, text))
    return f
