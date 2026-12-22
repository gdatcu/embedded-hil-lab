"""Placa, condusa de firmware, comparata cu fisa montajului (3.5), masurata cu UT139C."""
import statistics
import pytest
from conftest import BANC

K = BANC["R2_ohm"] / (BANC["R1_ohm"] + BANC["R2_ohm"])


def u_dcv(v):                                      # UT139C pe DCV, conservator (1.6)
    return 0.007 * abs(v) + 0.003


def adc(placa):
    _, _, mv_pin, mv_in = placa.cere("ADC?").split(",")[1:]
    return int(mv_pin) / 1000, float(mv_in) / 1000


def test_versiunea_e_cea_din_fisa(placa):
    assert placa.cere("VER?") == f"VER,{BANC['versiune']}"


def test_buton_eliberat_vede_unu(placa):
    # in fisa, TP3 eliberat ~ V(3V3): firmware-ul trebuie sa citeasca 1
    assert BANC["TP3_V"] > 0.75 * 3.3, "referinta TP3 sub pragul V_IH: fisa sau montajul e gresit"
    assert placa.cere("BTN?").startswith("BTN,1,")


def test_adc_intrare_compatibil_cu_tp2(placa):
    _, v_in = adc(placa)
    u = BANC["u_adc_pin_V"] / K + 0.011 * BANC["TP2_V"] + u_dcv(BANC["TP2_V"])
    assert abs(v_in - BANC["TP2_V"]) <= u, f"intrare {v_in:.3f} V vs TP2 {BANC['TP2_V']:.3f} V (u = {u:.3f} V)"


def test_raportul_divizorului(placa):
    # k masurat de placa (pin / intrare reala) vs k din rezistori: depinde doar de montaj
    v_pin, _ = adc(placa)
    k_masurat = v_pin / BANC["TP2_V"]
    u = (BANC["u_adc_pin_V"] + K * u_dcv(BANC["TP2_V"])) / BANC["TP2_V"]
    assert abs(k_masurat - K) <= u + 0.011 * K, f"k = {k_masurat:.4f} vs {K:.4f}"


def test_adc_stabil_intre_cereri(placa):
    v = [adc(placa)[0] * 1000 for _ in range(10)]
    s = statistics.pstdev(v)
    print(f"ADC pe pin: medie {statistics.mean(v):.1f} mV, sigma intre cereri {s:.2f} mV")
    assert s <= BANC["adc_sigma_max_mV"]
