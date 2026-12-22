"""Iesirile DUT-ului: pe fir (7.3) si prin ADC-ul placii (6.3), cu masuratorile inregistrate (8.2)."""
import math, time
import pytest
from conftest import SARCINA, LIMITE, ok
from oracol import nivel_constant, pwm
from timpi import intarzieri

pytestmark = [pytest.mark.iesiri]
R_TOT = SARCINA["R_sarcina_ohm"] + SARCINA["R_shunt_ohm"]
K = SARCINA["R2_ohm"] / (SARCINA["R1_ohm"] + SARCINA["R2_ohm"])


def meas(dut):
    c = dut.cere("MEAS?").split(",")
    assert c[0] == "MEAS" and len(c) == 5, f"raspuns neasteptat: {c!r}"
    return float(c[1]) / SARCINA["R_shunt_ohm"], float(c[2]) / K / 1000     # I (mA), V_drena (V)


@pytest.mark.necesita("LED")
@pytest.mark.parametrize("x", [1, 0])
def test_led_pe_fir(dut, banc, x, record_property):
    def act():
        ok(dut, f"LED {1 - x}")
        ok(dut, f"LED {x}")
    _, c, cale = banc.captureaza(f"led_{x}", act, 0.02, 1e6, ["LED"])
    record_property("captura", cale)
    assert nivel_constant(c["LED"]) == x


@pytest.mark.necesita("SIG", "DRENA")
@pytest.mark.parametrize("f, rata", [(1000, 1e6), (20000, 4e6)])
@pytest.mark.parametrize("d", [0, 25, 75, 100])
def test_pwm_pe_fir(dut, banc, f, rata, d, masura, record_property):
    def act():
        ok(dut, f"PWM {f} {100 if d == 0 else 0}")      # din starea opusa (7.3)
        ok(dut, f"PWM {f} {d}")
    rata, c, cale = banc.captureaza(f"pwm_{f}_{d}", act, 20 / f, rata, ["SIG", "DRENA"])
    record_property("captura", cale)
    f_sig, d_sig = pwm(c["SIG"], rata)
    _, sus = pwm(c["DRENA"], rata)
    if 0 < d < 100:
        masura("D_sig", d_sig, u=f / rata / math.sqrt(6))
        assert abs(f_sig - f) <= 0.01 * f, f"f pe SIG = {f_sig:.0f} Hz, comandat {f} Hz"
    assert abs(d_sig - d / 100) <= 0.02, f"D pe SIG = {d_sig:.3f}, comandat {d} %"
    assert abs(sus - (1 - d / 100)) <= 0.03, f"drena sus {sus:.3f}, asteptat {1 - d / 100:.3f}"


@pytest.mark.necesita("SIG", "DRENA")
def test_comutare(dut, banc, masura, record_property):
    def act():
        ok(dut, "PWM 1000 0")
        ok(dut, "PWM 1000 25")
    rata, c, cale = banc.captureaza("comutare", act, 0.01, 24e6, ["SIG", "DRENA"])
    record_property("captura", cale)
    t_s, medii = 1 / rata, {}
    for nume, front_sig, front_drena in (("t_on_us", 1, 0), ("t_off_us", 0, 1)):
        v = intarzieri(c["SIG"], front_sig, c["DRENA"], front_drena, rata)
        assert len(v) >= 5, f"{nume}: doar {len(v)} fronturi in captura"
        m = sum(v) / len(v)
        s = math.sqrt(sum((x - m) ** 2 for x in v) / (len(v) - 1))
        medii[nume] = m * 1e6
        masura(nume, m * 1e6, u=max(s, t_s / math.sqrt(6)) / math.sqrt(len(v)) * 1e6, unitate="µs")
    assert medii["t_on_us"] <= LIMITE["t_on_max_us"], f"t_on = {medii['t_on_us']:.2f} µs"


@pytest.mark.necesita("shunt")
@pytest.mark.parametrize("d", [0, 50, 100])
def test_meas_adc(dut, d, masura):
    ok(dut, "PWM 1000 0")
    time.sleep(0.05)
    v_plus = meas(dut)[1]                               # tara (6.3)
    ok(dut, f"PWM 1000 {100 if d == 0 else 0}")
    ok(dut, f"PWM 1000 {d}")
    time.sleep(0.05)
    i_rel = meas(dut)[0] / (v_plus / R_TOT * 1000)
    if d == 100:
        masura("I_rel", i_rel, u=SARCINA["u_I_rel"])
    assert abs(i_rel - d / 100) <= SARCINA["toleranta_I"], f"I / I_prezis = {i_rel:.3f}, comandat {d} %"


@pytest.mark.necesita("shunt", "DRENA")
def test_masurarea_e_reala(dut, banc, record_property):
    def act():
        ok(dut, "PWM 1000 0")
        ok(dut, "PWM 1000 50")
    rata, c, cale = banc.captureaza("meas_vs_fir", act, 0.02, 1e6, ["DRENA"])
    record_property("captura", cale)
    d_adc = meas(dut)[0] / (SARCINA["V_plus_nominal_V"] / R_TOT * 1000)
    d_fir = 1 - pwm(c["DRENA"], rata)[1]
    assert abs(d_adc - d_fir) <= 0.10, f"ADC-ul spune D = {d_adc:.2f}, firul spune D = {d_fir:.2f}"
