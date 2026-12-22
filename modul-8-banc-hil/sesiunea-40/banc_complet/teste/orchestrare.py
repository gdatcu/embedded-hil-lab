"""Orchestrarea suitei (8.2): straturi, resurse, invalidare, identitate, rezultate.
Logica pura, fara pytest si fara hardware: o testeaza logica/test_orchestrare.py."""
import hashlib, json, pathlib, time

STRATURI = {"instrument": 1}     # testele marcate instrument: stratul 1; restul (produsul): stratul 2
                                 # stratul 0 e testul bancului (fixture-ul banc, 8.1)


class EroareBanc(RuntimeError):
    """Baza tuturor problemelor bancului (captura, montaj, instrumente): NU sunt verdicte despre produs."""


class EroareInstrument(EroareBanc):
    """Un instrument (stimulul, analizorul) a picat propriul test: verdictele de produs nu ar fi valide."""


def strat(markeri):
    return min([STRATURI[m] for m in markeri if m in STRATURI] or [2])


def ordoneaza(teste, markeri_de):
    """Sortare STABILA dupa strat: instrumentele primele, ordinea din fisiere pastrata in rest."""
    return sorted(teste, key=lambda t: strat(markeri_de(t)))


def disponibile(montaj, profil):
    """Resursele bancului in profilul ales: semnalele legate la analizor + echipamentele montate."""
    return set(montaj["profiluri"][profil]) | set(montaj.get("echipamente", []))


def lipsa(necesare, disp):
    return [r for r in necesare if r not in disp]


def _hash(obiect):
    return hashlib.sha1(json.dumps(obiect, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:10]


def amprenta_montaj(montaj, profil):
    cheie = {k: montaj.get(k) for k in ("fire", "echipamente", "debounce", "sarcina", "limite")}
    cheie["canale"] = montaj["profiluri"][profil]
    return _hash(cheie)


def amprenta(config):
    """Ce trebuie sa fie IDENTIC ca doua rulari sa fie comparabile.
    Placile nu intra: ele sunt chiar dimensiunea pe care vrem sa o comparam."""
    return _hash({k: config.get(k) for k in ("mod", "fw_dut", "fw_stim", "profil", "montaj", "analizor")})


def nume_placa(mac, montaj):
    for nume, m in montaj.get("placi", {}).items():
        if m.lower() == mac.lower():
            return nume
    return "necunoscuta:" + mac


FIXTURA = {"stim": "stim", "analizor": "banc"}   # instrumentul -> fixture-ul prin care il folosesc testele


class Sesiune:
    """Tine minte instrumentele picate. Dupa ele, devin ERROR doar testele de produs care FOLOSESC acel instrument."""

    def __init__(self):
        self.instrumente_picate = {}                # instrument -> testele lui care au picat

    def inregistreaza(self, test_id, instrumente, rezultat):
        if rezultat in ("failed", "error"):
            for i in instrumente:
                self.instrumente_picate.setdefault(i, []).append(test_id)

    def verifica(self, markeri, fixturi):
        if strat(markeri) != 2:
            return
        picate = [i for i in self.instrumente_picate if FIXTURA.get(i) in fixturi]
        if picate:
            teste = [t for i in picate for t in self.instrumente_picate[i]]
            raise EroareInstrument(f"instrumentul {', '.join(picate)} a picat ({', '.join(teste[:2])}): "
                                   "verdictul acestui test nu ar fi valid")


class Scriitor:
    """Rezultatele unei rulari: configuratia, fiecare test si masuratorile lui, intr-un fisier JSON."""

    ORDINE = {"passed": 0, "skipped": 1, "failed": 2, "error": 3}

    def __init__(self):
        self.config, self.teste, self.masuratori = {}, {}, {}
        self.inceput = time.strftime("%Y-%m-%dT%H:%M:%S")

    def masura(self, test_id, nume, valoare, u=None, unitate="", subiect="dut"):
        """subiect = placa pe care o caracterizeaza masuratoarea: „dut” sau „stim”."""
        self.masuratori.setdefault(test_id, []).append(
            {"nume": nume, "valoare": valoare, "u": u, "unitate": unitate, "subiect": subiect})

    def din_raport(self, test_id, faza, rezultat, durata_s, motiv="", de_banc=False):
        """pytest raporteaza fiecare test de trei ori (setup, call, teardown); il rezumam o data.
        pytest numeste ERROR doar ce pica in setup / teardown. O EroareBanc ridicata in corpul testului
        apare in pytest ca FAILED; aici o clasam corect, ca ERROR (de_banc=True)."""
        t = self.teste.setdefault(test_id, {"id": test_id, "rezultat": "passed", "durata_s": 0.0, "motiv": ""})
        t["durata_s"] = round(t["durata_s"] + durata_s, 4)
        if rezultat == "passed":
            return t["rezultat"]
        if rezultat == "skipped":
            nou = "skipped"
        elif faza == "call" and not de_banc:
            nou = "failed"                          # aserțiunea testului: verdict despre produs
        else:
            nou = "error"                           # setup / teardown sau EroareBanc: problema a bancului
        if self.ORDINE[nou] > self.ORDINE[t["rezultat"]]:
            t["rezultat"], t["motiv"] = nou, str(motiv)[-300:]
        return t["rezultat"]

    def document(self):
        cfg = dict(self.config)
        cfg["amprenta"] = amprenta(cfg)
        teste = [dict(t, masuratori=self.masuratori.get(tid, [])) for tid, t in self.teste.items()]
        return {"inceput": self.inceput, "config": cfg, "teste": teste}

    def scrie(self, folder, nume=None):
        folder = pathlib.Path(folder)
        folder.mkdir(parents=True, exist_ok=True)
        doc = self.document()
        nume = nume or f"{doc['inceput'].replace(':', '-')}_{doc['config'].get('placa_dut', 'x')}.json"
        cale = folder / nume
        cale.write_text(json.dumps(doc, indent=1, ensure_ascii=False), encoding="utf-8")
        return cale
