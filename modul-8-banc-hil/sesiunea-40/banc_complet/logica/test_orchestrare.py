"""Logica de orchestrare, fara hardware."""
import pytest
from orchestrare import (strat, ordoneaza, disponibile, lipsa, Sesiune, Scriitor, EroareInstrument,
                         amprenta, nume_placa)

MONTAJ = {"profiluri": {"complet": {"SIG": "D0", "BTN": "D4"}, "latenta": {"SIG": "D0", "TX": "D2"}},
          "echipamente": ["shunt"], "placi": {"S3-A": "AA:00"}}


def test_instrumentele_primele_ordinea_pastrata():
    teste = [("p1", []), ("i1", ["instrument"]), ("p2", ["buton"]), ("i2", ["instrument", "necesita"])]
    assert [t[0] for t in ordoneaza(teste, lambda t: t[1])] == ["i1", "i2", "p1", "p2"]
    assert strat(["buton"]) == 2 and strat(["instrument"]) == 1


def test_resurse_dupa_profil():
    assert lipsa(["SIG", "TX"], disponibile(MONTAJ, "complet")) == ["TX"]
    assert lipsa(["SIG", "TX", "shunt"], disponibile(MONTAJ, "latenta")) == []


@pytest.mark.parametrize("faze, asteptat", [
    ([("setup", "passed"), ("call", "passed"), ("teardown", "passed")], "passed"),
    ([("setup", "skipped"), ("teardown", "passed")], "skipped"),
    ([("setup", "passed"), ("call", "failed"), ("teardown", "passed")], "failed"),
    ([("setup", "failed"), ("teardown", "passed")], "error"),
    ([("setup", "passed"), ("call", "passed"), ("teardown", "failed")], "error"),
])
def test_rezumatul_fazelor(faze, asteptat):
    s = Scriitor()
    for faza, rez in faze:
        s.din_raport("t", faza, rez, 0.1)
    assert s.teste["t"]["rezultat"] == asteptat


def test_eroarea_bancului_in_corpul_testului_e_error():
    s = Scriitor()
    s.din_raport("t", "setup", "passed", 0.1)
    s.din_raport("t", "call", "failed", 0.1, "EroareCaptura: martorii...", de_banc=True)
    assert s.teste["t"]["rezultat"] == "error"      # pytest l-ar afisa FAILED; raportul nostru, ERROR


def test_instrument_picat_invalideaza_doar_testele_care_il_folosesc():
    s = Sesiune()
    s.verifica(["buton"], ["dut", "stim"])           # nimic picat: produsul poate rula
    s.inregistreaza("t_stim", ["stim"], "failed")
    s.verifica(["instrument"], ["stim", "banc"])     # celelalte instrumente ruleaza in continuare
    s.verifica(["iesiri"], ["dut", "banc"])          # LED-ul pe fir nu foloseste stimulul
    with pytest.raises(EroareInstrument, match="t_stim"):
        s.verifica(["buton"], ["dut", "stim", "ceas"])


def test_un_produs_picat_nu_invalideaza_nimic():
    s = Sesiune()
    s.inregistreaza("t_led", [], "failed")
    s.verifica(["buton"], ["stim", "banc"])


def test_amprenta_nu_depinde_de_placa_dar_depinde_de_firmware():
    c = {"fw_dut": "dut-1.1", "fw_stim": "stimuli-1.1", "profil": "complet", "montaj": "m", "analizor": "a"}
    assert amprenta(dict(c, placa_dut="S3-A")) == amprenta(dict(c, placa_dut="S3-B"))
    assert amprenta(c) != amprenta(dict(c, fw_dut="dut-1.2"))


def test_numele_placii_dupa_mac():
    assert nume_placa("aa:00", MONTAJ) == "S3-A"
    assert nume_placa("cc:00", MONTAJ).startswith("necunoscuta")


def test_masuratorile_ajung_in_document():
    s = Scriitor()
    s.config = {"fw_dut": "dut-1.1", "placa_dut": "S3-A"}
    s.din_raport("t", "call", "passed", 0.1)
    s.masura("t", "t_on_us", 0.9, 0.005, "µs")
    d = s.document()
    assert d["teste"][0]["masuratori"][0]["valoare"] == 0.9 and "amprenta" in d["config"]
