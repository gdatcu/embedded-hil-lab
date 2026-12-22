"""Butonul DUT-ului, apasat de placa de stimuli (8.1), cu masuratorile inregistrate (8.2)."""
import math, random
import pytest
from conftest import PRAG, T_TICK, ok, jos
from oracol import impulsuri

pytestmark = [pytest.mark.buton, pytest.mark.necesita("BTN"), pytest.mark.usefixtures("buton_eliberat")]
SIGUR_RESPINS, SIGUR_ACCEPTAT = (PRAG - 1) * T_TICK, PRAG * T_TICK


def apasari(dut):
    r = dut.cere("BTN?").split(",")
    assert r[0] == "BTN" and len(r) == 3, f"raspuns neasteptat: {r!r}"
    return int(r[1]), int(r[2])


@pytest.mark.parametrize("ms", [100, 300])
def test_apasare_curata(dut, stim, ceas, ms):
    ok(stim, f"PRESS {ms} 0")
    ceas.dormi(0.05)
    assert apasari(dut) == (1, 1)


@pytest.mark.parametrize("n", [3, 6])
def test_apasare_cu_sarituri(dut, stim, ceas, n):
    ok(stim, f"PRESS 100 {n}")
    ceas.dormi(0.05)
    assert apasari(dut) == (1, 1), "o apasare cu sarituri se numara o singura data"


@pytest.mark.parametrize("ms", [5, 15])
def test_glitch_respins(dut, stim, ceas, ms):
    assert ms / 1000 < SIGUR_RESPINS
    ok(stim, f"PRESS {ms} 0")
    ceas.dormi(0.05)
    assert apasari(dut) == (1, 0), f"un impuls de {ms} ms a fost numarat ca apasare"


def test_apasare_scurta_dar_sigura(dut, stim, ceas):
    ok(stim, "PRESS 40 0")
    ceas.dormi(0.05)
    assert apasari(dut) == (1, 1)


def test_zona_nedeterminata(dut, stim, ceas, masura):
    n, ms = 40, 25
    for _ in range(n):
        ok(stim, f"PRESS {ms} 0")
        ceas.dormi(0.06 + random.random() * 0.01)
    p = apasari(dut)[1] / n
    masura("proportie", p, u=math.sqrt(0.25 / n))
    assert 0.2 <= p <= 0.8, f"{p:.0%} din {n} apasari de {ms} ms numarate (asteptat ~50 %)"


@pytest.mark.parametrize("pauza_ms, asteptat", [(100, 2), (10, 1)])
def test_doua_apasari(dut, stim, ceas, pauza_ms, asteptat):
    ok(stim, "PRESS 100 0")
    ceas.dormi(pauza_ms / 1000)
    ok(stim, "PRESS 100 0")
    ceas.dormi(0.05)
    assert apasari(dut) == (1, asteptat)


def test_numara_la_apasare_nu_la_eliberare(dut, stim, ceas):
    ok(stim, "HOLD 1")
    ceas.dormi(0.1)
    assert apasari(dut) == (0, 1)
    ok(stim, "HOLD 0")
    ceas.dormi(0.1)
    assert apasari(dut) == (1, 1)


@pytest.mark.necesita("EN", "SIG")
def test_reset_din_stimul(dut, stim, banc, ceas, record_property):
    ok(dut, "PWM 1000 75")                           # sarcina pornita inainte de reset
    ok(stim, "PRESS 100 0")
    ceas.dormi(0.05)
    assert apasari(dut) == (1, 1)
    rata, c, cale = banc.captureaza("reset_en", lambda: ok(stim, "RSTDUT 50"), 0.4, 1e5, ["EN", "SIG"], in_timpul=True)
    record_property("captura", cale)
    imp = jos(c["EN"], rata)
    assert len(imp) == 1 and 0.050 <= imp[0][1] <= 0.080, f"EN jos: {imp}"
    assert dut.asteapta("READY").startswith("READY,dut-")
    assert apasari(dut) == (1, 0), "dupa reset, contorul trebuie sa porneasca de la 0"
    i0 = int((imp[0][0] + imp[0][1]) * rata)
    assert not impulsuri(c["SIG"], rata, de_la=i0), "SIG a avut impulsuri dupa reset"
