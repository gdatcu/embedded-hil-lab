"""Planul sesiunii si regulile de oprire, fara hardware si fara pytest real."""
from sesiune import plan, ruleaza


def nume(p):
    return [x["nume"] for x in p]


def test_planul_real_are_pasii_manuali_in_ordine():
    n = nume(plan())
    assert n[:2] == ["logica", "pregatire"] and n[-2:] == ["raport", "lab_note"]
    assert n.index("complet_3") < n.index("sonde_latenta") < n.index("latenta") < n.index("sonde_complet")


def test_planul_simulat_nu_are_pasi_manuali():
    assert all(x["tip"] == "cmd" for x in plan(simulat=True))
    assert all("--simulat" in x["cmd"] for x in plan(simulat=True) if x["nume"].startswith(("complet", "latenta")))


def test_logica_picata_opreste_tot():
    ist, motiv = ruleaza(plan(simulat=True), executa=lambda c, d, e: 1 if "logica" in c else 0, jurnal=lambda m: None)
    assert ist == [("logica", 1)] and "logica" in motiv


def test_teste_picate_pe_banc_sunt_un_rezultat_nu_o_oprire():
    coduri = {"complet_2": 1}
    pasi = plan(simulat=True)
    it = iter(pasi)
    ist, motiv = ruleaza(pasi, executa=lambda c, d, e: coduri.get(next(it)["nume"], 0), jurnal=lambda m: None)
    assert motiv is None and ("complet_2", 1) in ist and ist[-1][0] == "lab_note"


def test_pytest_intrerupt_opreste():
    pasi = plan(simulat=True)
    it = iter(pasi)
    ist, motiv = ruleaza(pasi, executa=lambda c, d, e: 2 if next(it)["nume"] == "complet_1" else 0, jurnal=lambda m: None)
    assert ist[-1] == ("complet_1", 2) and "cod 2" in motiv


def test_operatorul_poate_opri_la_un_pas_manual():
    ist, motiv = ruleaza(plan(), executa=lambda c, d, e: 0, intreaba=lambda q: "STOP", jurnal=lambda m: None)
    assert ist == [("logica", 0)] and "operator" in motiv
