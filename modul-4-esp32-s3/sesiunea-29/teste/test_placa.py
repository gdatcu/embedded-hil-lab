import statistics, time
import pytest
from conftest import BANC


def u_dcv(v):                                      # UT139C pe DCV, conservator (1.6)
    return 0.007 * abs(v) + 0.003


def campuri(raspuns, prefix):
    assert raspuns.startswith(prefix + ","), f"raspuns neasteptat: {raspuns!r}"
    return raspuns.split(",")[1:]


def test_ready_dupa_reset(placa):
    versiune, motiv, cali = campuri(placa.ready, "READY")
    assert versiune == "banc-1.0"
    assert cali == "1", "lipseste calibrarea ADC din fabrica (eFuse)"


def test_ping(placa):
    assert placa.cere("PING") == "PONG"


@pytest.mark.parametrize("stare", ["0", "1"])
def test_led_seteaza_si_citeste(placa, stare):
    assert placa.cere(f"LED {stare}") == f"OK,LED,{stare}"
    assert placa.cere("LED?") == f"LED,{stare}"    # a doua cale: citim inapoi starea


@pytest.mark.parametrize("comanda, asteptat", [
    ("LED 7", "ERR,arg"),
    ("LED", "ERR,cmd"),
    ("ping", "ERR,cmd"),                           # protocolul e sensibil la majuscule
    ("XYZ", "ERR,cmd"),
    ("A" * 80, "ERR,linie_lunga"),
])
def test_erori(placa, comanda, asteptat):
    assert placa.cere(comanda) == asteptat
    assert placa.cere("PING") == "PONG"            # dupa o eroare, placa raspunde in continuare


def test_adc_compatibil_cu_ut139c(placa):
    _, _, mv_pin, mv_in = campuri(placa.cere("ADC?"), "ADC")
    pin_v = int(mv_pin) / 1000
    assert pin_v >= 0, "ADC fara calibrare"
    u = BANC["u_adc_pin_V"] + u_dcv(BANC["TP4_V"])
    assert abs(pin_v - BANC["TP4_V"]) <= u, f"pin {pin_v:.3f} V vs TP4 {BANC['TP4_V']:.3f} V (u = {u:.3f} V)"


def test_latenta_ping(placa):
    t = []
    for _ in range(100):
        t0 = time.perf_counter()
        assert placa.cere("PING") == "PONG"
        t.append((time.perf_counter() - t0) * 1000)
    p95 = statistics.quantiles(t, n=20)[18]
    print(f"latenta PING: p50 = {statistics.median(t):.1f} ms, p95 = {p95:.1f} ms, max = {max(t):.1f} ms")
    assert p95 < BANC["latenta_p95_ms"]


@pytest.mark.manual
def test_buton_numara_apasari(placa):
    n0 = int(campuri(placa.cere("BTN?"), "BTN")[1])
    input("Apasa butonul de 3 ori, apoi Enter ... ")
    n1 = int(campuri(placa.cere("BTN?"), "BTN")[1])
    assert n1 - n0 == 3
