"""Bancul HIL cu doua placi: stimulul apasa butonul DUT-ului, analizorul confirma, DUT-ul raporteaza."""
import random
import pytest
from conftest import PRAG, T_TICK, ok, jos
from timpi import fronturi
from oracol import impulsuri

SIGUR_RESPINS = (PRAG - 1) * T_TICK      # mai scurt de atat: nicio apasare nu poate fi numarata
SIGUR_ACCEPTAT = PRAG * T_TICK           # de la atat in sus: orice apasare e numarata


def apasari(dut):
    r = dut.cere("BTN?").split(",")
    assert r[0] == "BTN" and len(r) == 3, f"raspuns neasteptat: {r!r}"
    return int(r[1]), int(r[2])          # (nivelul stabil, numarul de apasari)


# ---------- 1. intai stimulul: face ce spune? ----------
@pytest.mark.parametrize("ms", [5, 15, 25, 40, 100])
def test_precizia_stimulului(stim, banc, ms, record_property):
    rata, c, cale = banc.captureaza(f"stim_{ms}", lambda: ok(stim, f"PRESS {ms} 0"),
                                    ms / 1000 + 0.05, 2e5, ["BTN"], in_timpul=True)
    record_property("captura", cale)
    imp = jos(c["BTN"], rata)
    assert len(imp) == 1, f"stimulul a produs {len(imp)} impulsuri, nu unul"
    assert abs(imp[0][1] - ms / 1000) <= 0.0005, f"apasarea a durat {imp[0][1] * 1e3:.2f} ms, nu {ms} ms"


@pytest.mark.parametrize("n", [3, 6])
def test_stimulul_produce_sarituri(stim, banc, n, record_property):
    rata, c, cale = banc.captureaza(f"sarituri_{n}", lambda: ok(stim, f"PRESS 100 {n}"),
                                    0.15, 2e5, ["BTN"], in_timpul=True)
    record_property("captura", cale)
    nf = len(fronturi(c["BTN"]))
    assert nf == 4 * n + 2, f"pe fir sunt {nf} fronturi, asteptat {4 * n + 2}"


# ---------- 2. apoi produsul: debouncing-ul DUT-ului ----------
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
    ms = 40
    assert ms / 1000 >= SIGUR_ACCEPTAT + T_TICK / 2
    ok(stim, f"PRESS {ms} 0")
    ceas.dormi(0.05)
    assert apasari(dut) == (1, 1), f"o apasare de {ms} ms nu a fost numarata"


def test_zona_nedeterminata(dut, stim, ceas):
    n, ms = 40, 25                       # intre (PRAG-1)*T = 20 ms si PRAG*T = 30 ms: P = 50 %
    for _ in range(n):
        ok(stim, f"PRESS {ms} 0")
        ceas.dormi(0.06 + random.random() * 0.01)
    k = apasari(dut)[1]
    assert 0.2 <= k / n <= 0.8, f"{k} din {n} apasari de {ms} ms numarate (asteptat ~50 %): PRAG nu e {PRAG}?"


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
    assert apasari(dut) == (0, 1), "apasarea trebuie numarata cat butonul e inca tinut"
    ok(stim, "HOLD 0")
    ceas.dormi(0.1)
    assert apasari(dut) == (1, 1)


def test_reset_din_stimul(dut, stim, banc, ceas, record_property):
    ok(stim, "PRESS 100 0")
    ceas.dormi(0.05)
    assert apasari(dut) == (1, 1)
    rata, c, cale = banc.captureaza("reset_en", lambda: ok(stim, "RSTDUT 50"), 0.4, 1e5,
                                    ["EN", "SIG"], in_timpul=True)
    record_property("captura", cale)
    imp = jos(c["EN"], rata)
    assert len(imp) == 1 and 0.050 <= imp[0][1] <= 0.080, f"EN jos: {imp}"
    assert dut.asteapta("READY").startswith("READY,dut-")
    assert apasari(dut) == (1, 0), "dupa reset, contorul trebuie sa porneasca de la 0"
    i0 = int((imp[0][0] + imp[0][1]) * rata)
    assert not impulsuri(c["SIG"], rata, de_la=i0), "SIG a avut impulsuri dupa reset"
