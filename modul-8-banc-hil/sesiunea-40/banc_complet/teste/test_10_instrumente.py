"""Stratul 1: instrumentele. Ruleaza primele; daca pica, testele de produs devin ERROR (8.2)."""
import math
import pytest
from conftest import ok, jos, LIMITE
from timpi import fronturi

@pytest.mark.instrument("analizor")
@pytest.mark.necesita("GND", "3V3")
def test_martorii(banc):
    rata, c, _ = banc.captureaza("martori", lambda: None, 0.05, 1e6, [])
    assert not any(c["GND"]) and all(c["3V3"])


@pytest.mark.instrument("stim")
@pytest.mark.necesita("BTN")
@pytest.mark.usefixtures("buton_eliberat")
@pytest.mark.parametrize("ms", [5, 25, 100])
def test_precizia_stimulului(stim, banc, ceas, ms, masura, record_property):
    n = 5                                            # mai multe apasari: vedem si cat variaza stimulul

    def act():
        for _ in range(n):
            ok(stim, f"PRESS {ms} 0")
            ceas.dormi(0.03)
    rata, c, cale = banc.captureaza(f"stim_{ms}", act, n * (ms / 1000 + 0.035) + 0.05, 2e5, ["BTN"], in_timpul=True)
    record_property("captura", cale)
    d = [x[1] * 1e3 for x in jos(c["BTN"], rata)]
    assert len(d) == n, f"stimulul a produs {len(d)} impulsuri, nu {n}"
    m = sum(d) / n
    s = math.sqrt(sum((x - m) ** 2 for x in d) / (n - 1))
    masura("durata_ms", m, u=max(s, 1e3 / rata / math.sqrt(6)) / math.sqrt(n), unitate="ms", subiect="stim")
    assert all(abs(x - ms) <= LIMITE["stim_toleranta_ms"] for x in d), f"apasarile au durat {d} ms, nu {ms} ms"


@pytest.mark.instrument("stim")
@pytest.mark.necesita("BTN")
@pytest.mark.usefixtures("buton_eliberat")
def test_stimulul_produce_sarituri(stim, banc, record_property):
    n = 3
    rata, c, cale = banc.captureaza("sarituri", lambda: ok(stim, f"PRESS 100 {n}"), 0.15, 2e5, ["BTN"], in_timpul=True)
    record_property("captura", cale)
    assert len(fronturi(c["BTN"])) == 4 * n + 2
