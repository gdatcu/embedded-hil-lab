"""Sarcina comandata de ESP32 si verificata automat: shunt + divizor pe drena, citite de ADC."""
import time
import pytest
from conftest import BANC, MONTAJ
from diagnostic import marimi, clasifica, curent_prezis_ma

normal = pytest.mark.skipif(MONTAJ != "normal", reason="montaj martor: ruleaza doar testele martor")
martor = pytest.mark.skipif(MONTAJ != "fara_sarcina", reason="ruleaza cu $env:MONTAJ='fara_sarcina'")
V_NOM = BANC["V_plus_nominal_V"]


def comanda(placa, f, d_pct):
    r = placa.cere(f"PWM {f} {d_pct}")
    assert r.startswith("OK,PWM,") and r.endswith(f",{d_pct}"), f"raspuns neasteptat: {r!r}"
    time.sleep(BANC["asteptare_s"])                # filtrele RC de la pini se stabilizeaza (5 tau)


def masoara(placa):
    c = placa.cere("MEAS?").split(",")
    assert c[0] == "MEAS" and len(c) == 5, f"raspuns neasteptat: {c!r}"
    return marimi(float(c[1]), float(c[2]), BANC)


@pytest.fixture(scope="module")
def referinte(placa):
    """Doua puncte de referinta, ca la calibrarea din 4.4: complet oprit si complet pornit."""
    comanda(placa, 1000, 0)
    oprit = masoara(placa)
    comanda(placa, 1000, 100)
    pornit = masoara(placa)
    comanda(placa, 1000, 0)
    return oprit, pornit


# ---------- protocolul ----------
def test_ping(placa):
    assert placa.cere("PING") == "PONG"


def test_versiune(placa):
    assert placa.cere("VER?") == "VER,sarcina-1.0"


@pytest.mark.parametrize("cmd, asteptat", [
    ("PWM 1000 101", "ERR,arg"), ("PWM 50 50", "ERR,arg"), ("PWM 1000", "ERR,arg"),
    ("PWM 1000 50 ", "ERR,arg"), ("MEAS", "ERR,cmd"),
])
def test_erori(placa, cmd, asteptat):
    assert placa.cere(cmd) == asteptat
    assert placa.cere("PING") == "PONG"


# ---------- logica de diagnostic (fara placa) ----------
I_ON = curent_prezis_ma(V_NOM, BANC)


@pytest.mark.parametrize("d, i_rel, v_drena, asteptat", [
    (0, 0.00, 4.94, "OK_OPRIT"),
    (1, 1.00, 0.22, "OK_PORNIT"),
    (0.5, 0.50, 2.58, "OK_PORNIT"),
    (1, 0.00, 4.94, "NU_SE_DESCHIDE"),
    (0, 0.00, 0.00, "FARA_SARCINA_SAU_ALIMENTARE"),
    (1, 0.00, 0.00, "FARA_SARCINA_SAU_ALIMENTARE"),
    (0, 1.00, 0.22, "TRANZISTOR_SCURT"),
    (1, 0.51, 2.50, "DESCHIS_PARTIAL"),
    (1, 0.50, 0.11, "CURENT_PREA_MIC"),
    (1, 1.90, 0.40, "CURENT_PREA_MARE"),
])
def test_diagnostic(d, i_rel, v_drena, asteptat):
    m = {"I_mA": i_rel * I_ON, "V_drena_V": v_drena}
    assert clasifica(d, m, V_NOM, BANC) == asteptat


# ---------- sarcina reala ----------
@normal
def test_dupa_reset_sarcina_oprita(placa):
    comanda(placa, 1000, 75)
    placa.reset()                                  # starea dupa reset trebuie sa fie cea sigura
    time.sleep(BANC["asteptare_s"])
    assert clasifica(0, masoara(placa), V_NOM, BANC) == "OK_OPRIT"


@normal
def test_pornita_curent_prezis(placa, referinte):
    oprit, pornit = referinte
    v_plus = oprit["V_drena_V"]                    # oprit, drena "vede" V+: tara cantarului
    i_pred = curent_prezis_ma(v_plus, BANC)
    assert abs(pornit["I_mA"] - i_pred) <= BANC["toleranta_I"] * i_pred, \
        f"I = {pornit['I_mA']:.2f} mA, prezis {i_pred:.2f} mA"
    assert clasifica(1, pornit, v_plus, BANC) == "OK_PORNIT"


@normal
@pytest.mark.parametrize("f", [1000, 20000])
@pytest.mark.parametrize("d_pct", [25, 50, 75])
def test_pwm_doua_oracole(placa, referinte, f, d_pct):
    oprit, pornit = referinte
    comanda(placa, f, d_pct)
    m = masoara(placa)
    d = d_pct / 100
    d_i = m["I_mA"] / pornit["I_mA"]                                   # oracolul 1: curentul mediu
    d_v = (oprit["V_drena_V"] - m["V_drena_V"]) / (oprit["V_drena_V"] - pornit["V_drena_V"])  # 2: drena
    tol = BANC["toleranta_D"]
    assert abs(d_i - d) <= tol, f"D din curent = {d_i:.3f}, comandat {d}"
    assert abs(d_v - d) <= tol, f"D din drena = {d_v:.3f}, comandat {d}"
    assert abs(d_i - d_v) <= tol, f"oracolele nu se potrivesc: {d_i:.3f} vs {d_v:.3f}"


@normal
def test_oprire_dupa_pornire(placa):
    comanda(placa, 1000, 100)
    comanda(placa, 1000, 0)
    assert clasifica(0, masoara(placa), V_NOM, BANC) == "OK_OPRIT"


# ---------- montajul martor: sarcina scoasa intentionat ----------
@martor
@pytest.mark.parametrize("d_pct", [0, 100])
def test_martor_fara_sarcina(placa, d_pct):
    comanda(placa, 1000, d_pct)
    assert clasifica(d_pct / 100, masoara(placa), V_NOM, BANC) == "FARA_SARCINA_SAU_ALIMENTARE"


# ---------- al doilea instrument ----------
@normal
@pytest.mark.manual
def test_manual_ut139c(placa, ut139c):
    comanda(placa, 1000, 100)
    m = masoara(placa)
    v = ut139c("UT139C pe DCV, pe rezistorul de sarcina: cati volti?")
    i_ext = v / BANC["R_sarcina_ohm"] * 1000
    assert abs(m["I_mA"] - i_ext) <= BANC["toleranta_I"] * max(i_ext, 1.0), \
        f"placa raporteaza {m['I_mA']:.2f} mA, UT139C arata {i_ext:.2f} mA"
