"""Analizorul ca oracol: ce face placa se verifica pe fir, nu pe cuvantul firmware-ului."""
import random, time
import pytest
from conftest import BANC
from analizor import EroareCaptura
from oracol import nivel_constant, pwm, impulsuri
from timpi import fronturi, analiza_comenzi

R_TOT = BANC["R_sarcina_ohm"] + BANC["R_shunt_ohm"]
K = BANC["R2_ohm"] / (BANC["R1_ohm"] + BANC["R2_ohm"])


def ok(placa, cmd):
    r = placa.cere(cmd)
    assert r.startswith("OK,"), f"{cmd!r} -> {r!r}"
    return r


def meas(placa):
    c = placa.cere("MEAS?").split(",")
    assert c[0] == "MEAS" and len(c) == 5, f"raspuns neasteptat: {c!r}"
    return float(c[1]) / BANC["R_shunt_ohm"], float(c[2]) / K / 1000      # I (mA), V_drena (V)


# ---------- 1. oracolul auto-raportat: firmware-ul despre el insusi ----------
@pytest.mark.parametrize("x", [1, 0])
def test_led_autoraportat(placa, x):
    ok(placa, f"LED {1 - x}")
    ok(placa, f"LED {x}")
    assert placa.cere("LED?") == f"LED,{x}"


def test_pwm_autoraportat(placa):
    ok(placa, "PWM 1000 0")
    ok(placa, "PWM 1000 25")
    assert placa.cere("PWM?") == "PWM,1000,25"


# ---------- 2. oracolul intern: ADC-ul placii (6.3) ----------
@pytest.mark.parametrize("d", [0, 50, 100])
def test_meas_adc(placa, d):
    ok(placa, "PWM 1000 0")
    time.sleep(0.05)
    v_plus = meas(placa)[1]                               # tara: oprit, drena „vede” V+ (6.3)
    ok(placa, f"PWM 1000 {100 if d == 0 else 0}")         # pornim din starea OPUSA
    ok(placa, f"PWM 1000 {d}")
    time.sleep(0.05)
    i, _ = meas(placa)
    i_rel = i / (v_plus / R_TOT * 1000)
    assert abs(i_rel - d / 100) <= BANC["toleranta_I"], f"I / I_prezis = {i_rel:.3f}, comandat {d} %"


# ---------- 3. oracolul extern: analizorul pe fir ----------
@pytest.mark.parametrize("x", [1, 0])
def test_led_pe_fir(placa, banc, x, record_property):
    def act():
        ok(placa, f"LED {1 - x}")
        ok(placa, f"LED {x}")
    rata, c, cale = banc.captureaza(f"led_{x}", act, 0.02, 1e6, ["D5"])
    record_property("captura", cale)
    assert nivel_constant(c["D5"]) == x, f"GPIO5 pe fir: {nivel_constant(c['D5'])}, cerut {x}"


@pytest.mark.parametrize("f, rata", [(1000, 1e6), (20000, 4e6)])
@pytest.mark.parametrize("d", [0, 25, 75, 100])
def test_pwm_pe_fir(placa, banc, f, rata, d, record_property):
    def act():
        ok(placa, f"PWM {f} {100 if d == 0 else 0}")      # din starea opusa
        ok(placa, f"PWM {f} {d}")
    rata, c, cale = banc.captureaza(f"pwm_{f}_{d}", act, 20 / f, rata, ["D0", "D1"])
    record_property("captura", cale)
    f_sig, d_sig = pwm(c["D0"], rata)
    _, sus_drena = pwm(c["D1"], rata)
    assert abs(d_sig - d / 100) <= 0.02, f"D pe SIG = {d_sig:.3f}, comandat {d} %"
    if 0 < d < 100:
        assert abs(f_sig - f) <= 0.01 * f, f"f pe SIG = {f_sig:.0f} Hz, comandat {f} Hz"
    assert abs(sus_drena - (1 - d / 100)) <= 0.03, \
        f"drena sus {sus_drena:.3f} din timp, asteptat {1 - d / 100:.3f}: tranzistorul nu urmareste comanda"


def test_masurarea_e_reala(placa, banc, record_property):
    """ADC-ul placii (oracolul intern) si drena pe fir (oracolul extern) trebuie sa spuna acelasi lucru."""
    def act():
        ok(placa, "PWM 1000 0")
        ok(placa, "PWM 1000 50")
    rata, c, cale = banc.captureaza("meas_vs_fir", act, 0.02, 1e6, ["D1"])
    record_property("captura", cale)
    time.sleep(0.05)
    i, _ = meas(placa)
    d_adc = i / (BANC["V_plus_nominal_V"] / R_TOT * 1000)
    d_fir = 1 - pwm(c["D1"], rata)[1]
    assert abs(d_adc - d_fir) <= 0.10, f"ADC-ul spune D = {d_adc:.2f}, firul spune D = {d_fir:.2f}"


def test_reset_fara_impuls_pe_sarcina(placa, banc, record_property):
    ok(placa, "PWM 1000 75")
    rata, c, cale = banc.captureaza("reset", placa.reset, 0.6, 500e3, ["D0", "D4"], in_timpul=True)
    record_property("captura", cale)
    en = fronturi(c["D4"], 1)
    if not en:
        raise EroareCaptura("resetul nu apare in captura (EN pe D4)")
    i0 = en[-1][0]                                        # ultimul front: EN are un RC lent (4.1)
    imp = impulsuri(c["D0"], rata, de_la=i0)
    assert not imp, (f"dupa reset, SIG a avut {len(imp)} impuls(uri); primul la "
                     f"{imp[0][0] * 1e3:.2f} ms, lung de {imp[0][1] * 1e6:.0f} us")


@pytest.mark.parametrize("f", [1000, 20000])
def test_latenta_comenzii(placa, banc, f, record_property):
    n = 10
    ok(placa, f"PWM {f} 0")

    def act():
        for k in range(n):
            ok(placa, f"PWM {f} {100 if k % 2 == 0 else 0}")
            time.sleep(0.004 + random.random() * 0.003)  # nu ne sincronizam cu PWM-ul (7.2)
    rata, c, cale = banc.captureaza(f"latenta_{f}", act, n * 0.012, 2e6, ["D0", "D1", "D2", "D3"], in_timpul=True)
    record_property("captura", cale)
    r = analiza_comenzi(rata, c["D3"], c["D2"], c["D0"], c["D1"])
    if len(r) != n:
        raise EroareCaptura(f"in captura sunt {len(r)} comenzi din {n}: mareste pornire_s in banc.json")
    lipsa = [k for k, x in enumerate(r) if x["t_comanda"] is None]
    assert not lipsa, f"comenzi confirmate cu OK, dar fara efect pe SIG: {lipsa}"
    t_r = max(x["t_raspuns"] for x in r)
    t_c = max(x["t_comanda"] for x in r)
    assert t_r <= BANC["t_raspuns_max_s"], f"raspuns maxim {t_r * 1e6:.0f} us"
    assert t_c <= 1 / f + BANC["t_proc_max_s"], f"comanda aplicata dupa {t_c * 1e6:.0f} us (perioada {1e6 / f:.0f} us)"
