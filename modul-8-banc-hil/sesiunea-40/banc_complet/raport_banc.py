"""Raportul de banc (8.2): citeste rezultatele (un JSON pe rulare) si raspunde la cinci intrebari:
ce s-a schimbat fata de linia de baza, ce teste sunt instabile, ce s-a schimbat intre versiuni,
cum difera placile, ce nu s-a rulat deloc. Rulare: python raport_banc.py [folder_rezultate]"""
import json, math, pathlib, sys
from collections import defaultdict

K_SIGMA = 3.0          # cat de departe trebuie sa fie o valoare ca sa spunem „s-a schimbat”
N_BAZA = 3             # primele N rulari ale fiecarui grup formeaza linia de baza


def incarca(folder):
    rulari = []
    for f in sorted(pathlib.Path(folder).glob("*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        d["fisier"] = f.name
        rulari.append(d)
    return sorted(rulari, key=lambda r: r["inceput"])


def grup(r):
    """Doua rulari se compara direct doar daca au aceeasi configuratie si aceeasi placa DUT."""
    return r["config"]["amprenta"], r["config"]["placa_dut"]


def numara(r):
    n = {"passed": 0, "failed": 0, "error": 0, "skipped": 0}
    for t in r["teste"]:
        n[t["rezultat"]] += 1
    return n


def valori(rulari):
    """Toate masuratorile, fiecare cu placa pe care o caracterizeaza (DUT-ul sau stimulul)."""
    rez = []
    for r in rulari:
        c = r["config"]
        for t in r["teste"]:
            if t["rezultat"] not in ("passed", "failed"):
                continue                             # un test sarit sau ERROR nu a masurat nimic valid
            for m in t["masuratori"]:
                subiect = m.get("subiect", "dut")
                rez.append({"rulare": r["inceput"], "amprenta": c["amprenta"], "subiect": subiect,
                            "placa": c["placa_" + subiect], "test": t["id"], "nume": m["nume"],
                            "valoare": m["valoare"], "u": m["u"], "unitate": m["unitate"]})
    return rez


def serii(rulari):
    """(amprenta, subiect, placa, test, nume) -> valorile in ordinea rularilor."""
    s = defaultdict(list)
    for v in valori(rulari):
        s[(v["amprenta"], v["subiect"], v["placa"], v["test"], v["nume"])].append(v)
    return s


def baza(serie, n=N_BAZA):
    """Linia de baza: media primelor n valori, incertitudinea mediei si imprastierea intre rulari."""
    l = serie[:n]
    v = [x["valoare"] for x in l]
    m = sum(v) / len(v)
    s_rep = math.sqrt(sum((x - m) ** 2 for x in v) / (len(v) - 1)) if len(v) > 1 else 0.0
    u = None if any(x["u"] is None for x in l) else math.sqrt(sum(x["u"] ** 2 for x in l)) / len(l)
    return {"valoare": m, "u": u, "s_rep": s_rep, "unitate": l[0]["unitate"], "n": len(v)}


def compara(b, valoare, u, k=K_SIGMA):
    """b = linia de baza; (valoare, u) = rularea noua. Pragul include si imprastierea normala intre rulari."""
    if b["u"] is None or u is None:
        return valoare - b["valoare"], None, "fara_u"
    prag = k * math.sqrt(b["u"] ** 2 + b["s_rep"] ** 2 + u ** 2)
    return valoare - b["valoare"], prag, ("schimbat" if abs(valoare - b["valoare"]) > prag else "la_fel")


def deriva(rulari):
    rez = []
    for (a, subiect, placa, test, nume), serie in serii(rulari).items():
        b = baza(serie)
        for x in serie[N_BAZA:]:
            d, prag, verdict = compara(b, x["valoare"], x["u"])
            rez.append({"grup": (a, placa), "subiect": subiect, "rulare": x["rulare"], "test": test, "nume": nume,
                        "baza": b["valoare"], "valoare": x["valoare"], "diferenta": d, "prag": prag,
                        "verdict": verdict, "unitate": x["unitate"]})
    return rez


def _pe_grup(rulari):
    g = defaultdict(list)
    for r in rulari:
        g[grup(r)].append(r)
    return g


def instabile(rulari):
    """Teste care au si trecut si picat, in rulari cu aceeasi configuratie si aceeasi placa DUT."""
    rez = []
    for g, rg in _pe_grup(rulari).items():
        ist = defaultdict(list)
        for r in rg:
            for t in r["teste"]:
                ist[t["id"]].append(t["rezultat"])
        for tid, l in ist.items():
            p, f = l.count("passed"), l.count("failed")
            if p and f:
                rez.append({"grup": g, "test": tid, "trecut": p, "picat": f, "rulari": len(l)})
    return rez


def schimbari_intre_versiuni(rulari):
    """Aceeasi placa si acelasi profil, versiuni diferite de firmware: ce rezultate s-au schimbat."""
    rez = []
    pe = defaultdict(lambda: defaultdict(lambda: defaultdict(set)))
    ordine = defaultdict(list)
    for r in rulari:
        c = r["config"]
        cheie, v = (c["placa_dut"], c["profil"], c["fw_stim"]), c["fw_dut"]
        if v not in ordine[cheie]:
            ordine[cheie].append(v)
        for t in r["teste"]:
            pe[cheie][v][t["id"]].add(t["rezultat"])
    for cheie, versiuni in ordine.items():
        for v1, v2 in zip(versiuni, versiuni[1:]):
            a, b = pe[cheie][v1], pe[cheie][v2]
            for tid in sorted(set(a) | set(b)):
                if a.get(tid, set()) != b.get(tid, set()):
                    rez.append({"cheie": cheie, "de_la": v1, "la": v2, "test": tid,
                                "inainte": sorted(a.get(tid, {"absent"})), "acum": sorted(b.get(tid, {"absent"}))})
    return rez


def compara_placi(rulari):
    """Aceeasi configuratie, acelasi subiect (DUT sau stimul), placi diferite: liniile lor de baza."""
    pe = defaultdict(dict)
    for (a, subiect, placa, test, nume), serie in serii(rulari).items():
        pe[(a, subiect, test, nume)][placa] = baza(serie)
    rez = []
    for (a, subiect, test, nume), placi in sorted(pe.items()):
        p = sorted(placi)
        for i in range(len(p)):
            for j in range(i + 1, len(p)):
                x, y = placi[p[i]], placi[p[j]]
                if x["u"] is None or y["u"] is None:
                    prag, verdict = None, "fara_u"
                else:
                    prag = K_SIGMA * math.sqrt(x["u"] ** 2 + x["s_rep"] ** 2 + y["u"] ** 2 + y["s_rep"] ** 2)
                    verdict = "difera" if abs(y["valoare"] - x["valoare"]) > prag else "la_fel"
                rez.append({"amprenta": a, "subiect": subiect, "placi": (p[i], p[j]), "test": test, "nume": nume,
                            "a": x["valoare"], "b": y["valoare"], "prag": prag, "verdict": verdict,
                            "unitate": x["unitate"]})
    return rez


def neacoperite(rulari):
    """Pentru fiecare versiune de firmware DUT: testele care nu s-au executat in nicio rulare (in orice profil)."""
    toate, executate = set(), defaultdict(set)
    for r in rulari:
        for t in r["teste"]:
            toate.add(t["id"])
            if t["rezultat"] in ("passed", "failed"):
                executate[r["config"]["fw_dut"]].add(t["id"])
    return {v: sorted(toate - ex) for v, ex in executate.items()}


def _f(x, un=""):
    return "—" if x is None else (f"{x:.4g} {un}").strip()


def _scurt(tid):
    return tid.split("::")[-1]


def scrie_md(rulari):
    L = ["# Raportul de banc", "", f"{len(rulari)} rulări, între {rulari[0]['inceput']} și {rulari[-1]['inceput']}. "
         f"Prag: {K_SIGMA:g} σ; linia de bază = primele {N_BAZA} rulări ale fiecărui grup (configurație + placă DUT).", "",
         "## Rulările", "", "| # | început | DUT | STIM | firmware DUT / STIM | profil | amprentă | trec | pică | ERROR | sărite |",
         "|---|---|---|---|---|---|---|---|---|---|---|"]
    for i, r in enumerate(rulari, 1):
        c, n = r["config"], numara(r)
        L.append(f"| {i} | {r['inceput']} | {c['placa_dut']} | {c['placa_stim']} | {c['fw_dut']} / {c['fw_stim']} | "
                 f"{c['profil']} | {c['amprenta']} | {n['passed']} | {n['failed']} | {n['error']} | {n['skipped']} |")
    der = deriva(rulari)
    sch = [d for d in der if d["verdict"] == "schimbat"]
    L += ["", "## 1. Derive față de linia de bază", "",
          f"{len(der)} comparații: {len(sch)} schimbate, {sum(d['verdict'] == 'la_fel' for d in der)} la fel, "
          f"{sum(d['verdict'] == 'fara_u' for d in der)} fără incertitudine (nu se judecă).", ""]
    if sch:
        L += ["| rulare | placă | test | mărime | bază | acum | diferență | prag |", "|---|---|---|---|---|---|---|---|"]
        for d in sch:
            L.append(f"| {d['rulare']} | {d['grup'][1]} ({d['subiect']}) | {_scurt(d['test'])} | {d['nume']} | {_f(d['baza'], d['unitate'])} | "
                     f"{_f(d['valoare'], d['unitate'])} | {_f(d['diferenta'], d['unitate'])} | {_f(d['prag'], d['unitate'])} |")
    ins = instabile(rulari)
    L += ["", "## 2. Teste instabile (aceeași configurație și placă, rezultate diferite)", ""]
    L += [f"- {_scurt(x['test'])}: a trecut de {x['trecut']} ori, a picat de {x['picat']} ori din {x['rulari']} "
          f"(placa {x['grup'][1]}, amprenta {x['grup'][0]})" for x in ins] or ["- niciunul"]
    sv = schimbari_intre_versiuni(rulari)
    L += ["", "## 3. Schimbări de rezultat între versiuni de firmware (aceeași placă, același profil)", ""]
    L += [f"- {x['de_la']} → {x['la']} (placa {x['cheie'][0]}, profil {x['cheie'][1]}): {_scurt(x['test'])}: "
          f"{'/'.join(x['inainte'])} → {'/'.join(x['acum'])}" for x in sv] or ["- niciuna"]
    cp = compara_placi(rulari)
    L += ["", "## 4. Comparația plăcilor (liniile de bază, aceeași configurație)", ""]
    if cp:
        L += ["| rol | plăci | test | mărime | prima | a doua | prag | verdict |", "|---|---|---|---|---|---|---|---|"]
        for x in cp:
            L.append(f"| {x['subiect']} | {x['placi'][0]} / {x['placi'][1]} | {_scurt(x['test'])} | {x['nume']} | {_f(x['a'], x['unitate'])} | "
                     f"{_f(x['b'], x['unitate'])} | {_f(x['prag'], x['unitate'])} | {x['verdict']} |")
    else:
        L.append("- o singură placă DUT în rezultate")
    nc = neacoperite(rulari)
    L += ["", "## 5. Teste nerulate deloc, pe versiune de firmware DUT", ""]
    L += [f"- {v}: " + (", ".join(_scurt(t) for t in l) if l else "toate testele s-au executat cel puțin o dată")
          for v, l in sorted(nc.items())]
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    folder = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else pathlib.Path(__file__).parent / "rezultate")
    rulari = incarca(folder)
    if not rulari:
        sys.exit(f"nicio rulare in {folder}")
    cale = folder.parent / "raport_banc.md"
    cale.write_text(scrie_md(rulari), encoding="utf-8")
    print(f"{len(rulari)} rulari -> {cale}")
