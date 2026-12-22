"""Logica de identificare a placilor, fara hardware."""
import pytest
from porturi import identifica, deschide_fix, EroareMontaj


class P:
    def __init__(self, ver):
        self.ver = ver

    def cere(self, c):
        return self.ver

    def inchide(self):
        pass


ROLURI = {"dut": "dut-", "stim": "stimuli-"}


def test_porturi_inversate_se_gasesc():
    lista = {"COM5": P("VER,stimuli-1.0"), "COM6": P("VER,dut-1.0")}
    g = identifica(lambda p: lista[p], list(lista), ROLURI)
    assert g["dut"].port == "COM6" and g["stim"].port == "COM5"


def test_portul_fix_greseste_la_inversare():
    lista = {"COM5": P("VER,stimuli-1.0")}
    with pytest.raises(EroareMontaj):
        deschide_fix(lambda p: lista[p], "COM5", "dut", "dut-")


def test_lipsa_unei_placi():
    with pytest.raises(EroareMontaj, match="stim"):
        identifica(lambda p: P("VER,dut-1.0"), ["COM5"], ROLURI)


def test_doua_placi_cu_acelasi_rol():
    with pytest.raises(EroareMontaj, match="doua placi"):
        identifica(lambda p: P("VER,dut-1.0"), ["COM5", "COM6"], ROLURI)


def test_port_care_nu_se_deschide_e_ignorat():
    def d(p):
        if p == "COM3":
            raise OSError("acces refuzat")
        return {"COM5": P("VER,dut-1.0"), "COM6": P("VER,stimuli-1.0")}[p]
    assert set(identifica(d, ["COM3", "COM5", "COM6"], ROLURI)) == {"dut", "stim"}
