"""Lab Note-ul si regula de decizie, pe rulari construite de mana."""
from lab_note import verdict, pe_functie, evalueaza, selecteaza, document
from test_raport import rulare, ton

CER = {"titlu": "t", "instrumente": [{"id": "INS-1", "text": "stim", "teste": ["test_stim"]}],
       "cerinte": [{"id": "CER-A", "text": "a", "oracol": "fir", "teste": ["test_a"]},
                   {"id": "CER-B", "text": "b", "oracol": "fir", "teste": ["test_b"]}]}
MONTAJ = {"fire": [["x", "1 kOhm", "y"]], "debounce": {"prag": 3, "tick_ms": 10}}


def r(inceput, a="passed", b="passed", stim="passed", **kw):
    return rulare(inceput, [("m::test_stim", stim, []), ("m::test_a", a, []), ("m::test_b[1]", b, [])], **kw)


def test_toate_trec():
    assert evalueaza([r("01"), r("02")], CER)["decizie"] == "ACCEPTAT"


def test_un_esec_respinge_si_spune_ca_e_intermitent():
    v, det = verdict(["test_a"], pe_functie([r("01"), r("02", a="failed")]))
    assert v == "RESPINS" and det.startswith("intermitent")


def test_doar_sarit_e_netestat_si_decizia_e_incompleta():
    ev = evalueaza([r("01", b="skipped")], CER)
    assert [c["verdict"] for c in ev["cerinte"]] == ["ACCEPTAT", "NETESTAT"] and ev["decizie"] == "INCOMPLET"


def test_doar_error_e_nedeterminat():
    v, _ = verdict(["test_b"], pe_functie([r("01", b="error")]))
    assert v == "NEDETERMINAT"


def test_error_intr_o_rulare_trecut_in_alta_e_acceptat():
    v, _ = verdict(["test_b"], pe_functie([r("01", b="error"), r("02")]))
    assert v == "ACCEPTAT"


def test_instrumentul_invalid_face_decizia_incompleta():
    assert evalueaza([r("01", stim="failed", a="error", b="error")], CER)["decizie"] == "INCOMPLET"


def test_deriva_da_observatii():
    cer = {"titlu": "t", "instrumente": [], "cerinte": [{"id": "C", "text": "t_on", "oracol": "fir", "teste": ["test_comutare"]}]}
    rul = [rulare(f"0{i}", ton(v)) for i, v in enumerate([0.900, 0.905, 0.898, 1.5])]
    assert evalueaza(rul, cer)["decizie"] == "ACCEPTAT CU OBSERVAȚII"


def test_selectia_exclude_alta_configuratie():
    alese, excluse = selecteaza([r("01"), r("02", fw="dut-1.2")], "dut-1.1", "stimuli-1.1", "S3-A")
    assert len(alese) == 1 and excluse == 1


def test_documentul_avertizeaza_cand_rularile_nu_sunt_reale():
    md, _ = document([r("01")], 0, CER, MONTAJ, "dut-1.1", "stimuli-1.1", "S3-A", "autor")
    assert "Originea rulărilor: necunoscut" in md and "## 4. Cerințele" in md


def test_acceptat_pe_putine_rulari_e_dovada_slaba():
    v, det = verdict(["test_a"], pe_functie([r("01"), r("02")]))
    assert v == "ACCEPTAT" and "dovadă slabă" in det
    v, det = verdict(["test_a"], pe_functie([r("01"), r("02"), r("03")]))
    assert "dovadă slabă" not in det
