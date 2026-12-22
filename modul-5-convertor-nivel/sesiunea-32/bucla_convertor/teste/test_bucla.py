"""Bucla ESP32 -> convertor -> ESP32: numaram fronturile trimise si primite."""
import pytest
from conftest import BANC, MONTAJ


def masoara(placa, f):
    _, f_obt, trimise, primite, poarta_us = placa.cere(f"LOOP {f}").split(",")[1:]
    return int(f_obt), int(trimise), int(primite), int(poarta_us)


def fara_pierderi(trimise, primite):
    """Toleranta: +-2 fronturi la marginea portii, plus o fractie din cele trimise."""
    return abs(primite - trimise) <= 2 + BANC["toleranta_fronturi"] * trimise


def test_ping(placa):
    assert placa.cere("PING") == "PONG"


@pytest.mark.parametrize("f", BANC["frecvente_hz"])
def test_generatorul_da_frecventa_ceruta(placa, f):
    f_obt, _, _, _ = masoara(placa, f)
    assert abs(f_obt - f) <= BANC["toleranta_frecventa"] * f, f"cerut {f} Hz, obtinut {f_obt} Hz"


@pytest.mark.parametrize("f", [x for x in BANC["frecvente_hz"] if x <= BANC["f_garantat_hz"]])
def test_fara_pierderi_pana_la_frecventa_garantata(placa, f):
    _, trimise, primite, _ = masoara(placa, f)
    assert fara_pierderi(trimise, primite), f"{f} Hz: trimise {trimise}, primite {primite}"


def test_caracterizare(placa, record_property):
    """Nu verifica un numar fix: masoara limita si o pune in raport."""
    rezultate = []
    for f in BANC["frecvente_hz"]:
        _, trimise, primite, _ = masoara(placa, f)
        rezultate.append((f, trimise, primite, fara_pierderi(trimise, primite)))
        print(f"{f / 1e3:>8.0f} kHz: trimise {trimise:>6}, primite {primite:>6}, "
              f"{'OK' if rezultate[-1][3] else 'PIERDERI'}")
    ok = [f for f, _, _, bun in rezultate if bun]
    limita = max(ok) if ok else 0
    record_property("f_max_fara_pierderi_hz", limita)
    if MONTAJ == "martor":
        assert len(ok) == len(rezultate), "martorul (fir direct) nu are voie sa piarda fronturi"
    else:
        assert limita >= BANC["f_garantat_hz"]
        # dupa primul esec nu ar trebui sa reapara succese: altfel masurarea e instabila
        primul_esec = next((i for i, r in enumerate(rezultate) if not r[3]), len(rezultate))
        assert all(not r[3] for r in rezultate[primul_esec:]), "rezultat nemonoton: repeta masurarea"
