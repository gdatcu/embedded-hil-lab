"""Latenta comenzilor (7.2-7.3). Cere TX si RX pe analizor: doar in profilul „latenta”."""
import random, time
import pytest
from conftest import LIMITE, ok
from analizor import EroareCaptura
from timpi import analiza_comenzi

pytestmark = [pytest.mark.timp, pytest.mark.necesita("SIG", "DRENA", "TX", "RX")]


@pytest.mark.parametrize("f", [1000, 20000])
def test_latenta_comenzii(dut, banc, f, masura, record_property):
    n = 10
    ok(dut, f"PWM {f} 0")

    def act():
        for k in range(n):
            ok(dut, f"PWM {f} {100 if k % 2 == 0 else 0}")
            time.sleep(0.004 + random.random() * 0.003)
    rata, c, cale = banc.captureaza(f"latenta_{f}", act, n * 0.012, 2e6, ["SIG", "DRENA", "TX", "RX"], in_timpul=True)
    record_property("captura", cale)
    r = analiza_comenzi(rata, c["RX"], c["TX"], c["SIG"], c["DRENA"])
    if len(r) != n:
        raise EroareCaptura(f"in captura sunt {len(r)} comenzi din {n}: mareste pornire_s")
    assert not [k for k, x in enumerate(r) if x["t_comanda"] is None], "comenzi confirmate fara efect pe SIG"
    t_r = max(x["t_raspuns"] for x in r)
    t_c = max(x["t_comanda"] for x in r)
    masura("t_raspuns_max_us", t_r * 1e6, unitate="µs")      # un maxim, fara incertitudine
    masura("t_comanda_max_us", t_c * 1e6, unitate="µs")
    assert t_r <= LIMITE["t_raspuns_max_s"]
    assert t_c <= 1 / f + LIMITE["t_proc_max_s"]
