"""Testele ANALIZEI: ruleaza fara hardware, pe capturi sintetice cu adevarul cunoscut."""
import pytest
from timpi import (decodeaza_uart, text_uart, intarzieri, statistici, u_cuantizare, sarituri,
                   analiza_comenzi, percentila)
from banc_fals import banc_fals, pwm_fals, releu_fals, _uart


def test_uart_decodeaza_textul():
    rata, text = 2e6, "PWM 1000 50\nOK\n"
    col = _uart([(0.0005, text)], rata, int(rata * 0.003))
    o = decodeaza_uart(col, rata)
    assert text_uart(o) == text and all(x["stop_ok"] for x in o)


def test_uart_viteza_gresita_se_vede():
    rata = 2e6
    col = _uart([(0.0005, "PWM 1000 50\n")], rata, int(rata * 0.003))
    o = decodeaza_uart(col, rata, baud=57600)          # viteza pe jumatate: alt text, erori de stop
    assert text_uart(o) != "PWM 1000 50\n"


@pytest.mark.parametrize("t_on", [0.30e-6, 0.917e-6, 2.5e-6])
def test_intarzierea_in_limita_unui_esantion(t_on):
    rata, sig, dr = pwm_fals(rata=24e6, t_on=t_on)
    m = intarzieri(sig, 1, dr, 0, rata)
    assert len(m) >= 9
    assert all(abs(x - t_on) <= 1.001 / rata for x in m)   # ambele fronturi rotunjite: cel mult 1 esantion


def test_jitterul_apare_in_statistici():
    rata, sig, dr = pwm_fals(rata=24e6, jitter=0.2e-6, durata=0.05)
    s = statistici(intarzieri(sig, 1, dr, 0, rata))
    assert 0.6e-6 < s["min"] < s["mediana"] < s["max"] < 1.2e-6
    assert s["sigma"] > 3 * u_cuantizare(rata)          # jitterul real domina cuantizarea


def test_percentila():
    assert percentila(list(range(1, 101)), 95) == 95
    assert percentila([5.0], 95) == 5.0


def test_sarituri_releu():
    rata, cmd, cont = releu_fals()
    s = sarituri(cont, 2000, rata)                      # comanda la 2 ms = esantionul 2000
    assert abs(s["t_primul"] - 6e-3) < 2e-6
    assert 0 < s["sarituri_s"] < 1e-3 and s["fronturi"] >= 3 and s["stare_finala"] == 1


def test_eliberare_releu():
    rata, cmd, cont = releu_fals()
    s = sarituri(cont, 30000, rata, val=0)
    assert abs(s["t_primul"] - 3.5e-3) < 2e-6


@pytest.mark.parametrize("f_pwm", [1000, 20000])
def test_latenta_include_asteptarea_perioadei(f_pwm):
    rata, (sig, dr, tx, rx), adevar = banc_fals(f_pwm=f_pwm)
    r = analiza_comenzi(rata, rx, tx, sig, dr)
    assert len(r) == len(adevar) == 20
    for m, a in zip(r, adevar):
        assert abs(m["t_comanda"] - a["t_comanda"]) <= 2 / rata
        assert abs(m["t_raspuns"] - a["t_raspuns"]) <= 2 / rata
    t = [m["t_comanda"] for m in r]
    assert max(t) <= 60e-6 + 20e-6 + 1 / f_pwm + 2 / rata   # procesare + o perioada PWM, cel mult


def test_comanda_ignorata_e_raportata_ca_lipsa():
    rata, (sig, dr, tx, rx), _ = banc_fals(defect="ignora")
    r = analiza_comenzi(rata, rx, tx, sig, dr)
    assert r[4]["t_comanda"] is None and r[4]["t_raspuns"] is not None   # raspunde OK, dar nu face


def test_procesare_lenta_se_vede_in_raspuns():
    rata, (sig, dr, tx, rx), _ = banc_fals(defect="lent")
    s = statistici([m["t_raspuns"] for m in analiza_comenzi(rata, rx, tx, sig, dr)])
    assert s["min"] > 500e-6
