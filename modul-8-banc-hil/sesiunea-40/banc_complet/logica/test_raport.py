"""Logica raportului de banc, pe rulari construite de mana (adevarul e cunoscut)."""
from orchestrare import amprenta
from raport_banc import deriva, instabile, compara_placi, neacoperite, schimbari_intre_versiuni, scrie_md


def rulare(inceput, teste, placa="S3-A", fw="dut-1.1", profil="complet"):
    cfg = {"fw_dut": fw, "fw_stim": "stimuli-1.1", "profil": profil, "montaj": "m1", "analizor": "x",
           "placa_dut": placa, "placa_stim": "S3-B" if placa == "S3-A" else "S3-A"}
    cfg["amprenta"] = amprenta(cfg)
    return {"inceput": inceput, "config": cfg, "teste": [
        {"id": tid, "rezultat": rez, "durata_s": 0, "motiv": "",
         "masuratori": [{"nume": x[0], "valoare": x[1], "u": x[2], "unitate": "",
                         "subiect": x[3] if len(x) > 3 else "dut"} for x in mas]}
        for tid, rez, mas in teste]}


def ton(v, u=0.005, rez="passed"):
    return [("t::test_comutare", rez, [("t_on_us", v, u)])]


def test_fara_deriva_pe_rulari_normale():
    r = [rulare(f"0{i}", ton(v)) for i, v in enumerate([0.900, 0.905, 0.898, 0.903, 0.899])]
    assert all(d["verdict"] == "la_fel" for d in deriva(r))


def test_deriva_cand_trece_inca():
    r = [rulare(f"0{i}", ton(v)) for i, v in enumerate([0.900, 0.905, 0.898, 1.5])]
    d = deriva(r)
    assert d[-1]["verdict"] == "schimbat" and abs(d[-1]["diferenta"] - 0.6) < 0.01


def test_fara_incertitudine_nu_se_judeca():
    r = [rulare(f"0{i}", ton(v, u=None)) for i, v in enumerate([0.9, 0.9, 0.9, 5.0])]
    assert deriva(r)[-1]["verdict"] == "fara_u"


def test_configuratii_diferite_nu_se_compara():
    r = [rulare(f"0{i}", ton(0.9)) for i in range(3)] + [rulare("09", ton(1.5), fw="dut-1.2")]
    assert deriva(r) == []                           # dut-1.2 are o singura rulare: e propria baza


def test_testul_instabil():
    teste = lambda rez: [("t::test_apasare", rez, [])]
    r = [rulare(f"0{i}", teste(x)) for i, x in enumerate(["passed", "failed", "passed", "passed"])]
    assert instabile(r) == [{"grup": (r[0]["config"]["amprenta"], "S3-A"), "test": "t::test_apasare",
                             "trecut": 3, "picat": 1, "rulari": 4}]


def test_placile_se_compara_pe_liniile_de_baza():
    r = [rulare(f"0{i}", ton(0.900)) for i in range(3)] + [rulare("05", ton(0.950), placa="S3-B")]
    c = compara_placi(r)
    assert c[0]["placi"] == ("S3-A", "S3-B") and c[0]["verdict"] == "difera"


def test_acoperirea_e_reuniunea_profilurilor():
    a = rulare("01", [("t::a", "passed", []), ("t::lat", "skipped", [])], profil="complet")
    b = rulare("02", [("t::a", "skipped", []), ("t::lat", "passed", [])], profil="latenta")
    assert neacoperite([a, b]) == {"dut-1.1": []}
    assert neacoperite([a]) == {"dut-1.1": ["t::lat"]}


def test_schimbare_intre_versiuni():
    a = rulare("01", [("t::x", "passed", [])])
    b = rulare("02", [("t::x", "failed", [])], fw="dut-1.2")
    s = schimbari_intre_versiuni([a, b])
    assert s[0]["inainte"] == ["passed"] and s[0]["acum"] == ["failed"]


def test_raportul_se_scrie():
    r = [rulare(f"0{i}", ton(v)) for i, v in enumerate([0.9, 0.9, 0.9, 1.5])]
    md = scrie_md(r)
    assert "## 1. Derive" in md and "t_on_us" in md


def test_masuratoarea_stimulului_tine_de_placa_de_stimuli():
    stim = lambda v: [("t::test_precizia", "passed", [("durata_ms", v, 0.01, "stim")])]
    r = [rulare(f"0{i}", stim(25.00)) for i in range(3)]       # DUT = S3-A, stimul = S3-B
    r.append(rulare("05", stim(25.30), placa="S3-B"))          # rolurile inversate: stimul = S3-A
    c = compara_placi(r)
    assert c[0]["subiect"] == "stim" and c[0]["placi"] == ("S3-A", "S3-B")
    assert c[0]["a"] == 25.30                                 # valoarea 25,30 e a lui S3-A, ca STIMUL
