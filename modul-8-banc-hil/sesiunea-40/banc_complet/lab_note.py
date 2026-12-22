"""Lab Note QualiAdept (8.3): rezultatele unei sesiuni de banc -> decizie pe cerinte, intr-un document.
Rulare (din folderul banc_complet):
    python lab_note.py rezultate --fw-dut dut-1.1 --fw-stim stimuli-1.1 --placa S3-A [--docx] [--nota "..."]
Scrie lab_note_<placa>_<fw>.md (si .docx cu --docx, daca python-docx e instalat)."""
import argparse, hashlib, json, math, pathlib, re, time
from collections import defaultdict
from raport_banc import incarca, deriva, instabile

AICI = pathlib.Path(__file__).parent
SIMBOL = {"ACCEPTAT": "✅", "RESPINS": "❌", "NEDETERMINAT": "⚠️", "NETESTAT": "⬜"}
MIN_RULARI = 3            # sub atatea rulari, o cerinta acceptata e marcata „dovada slaba”


def _n(n, unu, mai_multe):
    """Acordul la numar: 1 test, 2 teste; o data, 3 ori."""
    return unu if n == 1 else f"{n} {mai_multe}"


def functie(test_id):
    return test_id.split("::")[-1].split("[")[0]


def selecteaza(rulari, fw_dut, fw_stim, placa):
    """Doar rularile cu EXACT configuratia declarata. Restul se numara, dar nu se folosesc."""
    alese = [r for r in rulari if (r["config"]["fw_dut"], r["config"]["fw_stim"], r["config"]["placa_dut"])
             == (fw_dut, fw_stim, placa)]
    return alese, len(rulari) - len(alese)


def pe_functie(rulari):
    """functia de test -> lista (inceputul rularii, id-ul testului, rezultatul)."""
    d = defaultdict(list)
    for r in rulari:
        for t in r["teste"]:
            d[functie(t["id"])].append((r["inceput"], t["id"], t["rezultat"]))
    return d


def verdict(teste, pf):
    """Regula de decizie pentru o cerinta (in aceasta ordine):
    1. RESPINS: cel putin un esec (FAILED) in vreo rulare; „intermitent” daca acelasi test a si trecut.
    2. NETESTAT: niciun test nu s-a executat (doar sarite sau absente) si nicio eroare de banc.
    3. NEDETERMINAT: cel putin un test (sau o parametrizare) nu are nicio executie trecuta.
    4. ACCEPTAT: fiecare test a trecut cel putin o data si niciunul n-a picat."""
    rez = [x for t in teste for x in pf.get(t, [])]
    picate = [x for x in rez if x[2] == "failed"]
    if picate:
        trecute = {x[1] for x in rez if x[2] == "passed"}
        inter = sorted({x[1] for x in picate if x[1] in trecute})
        ex = picate[0][1].split("::")[-1]
        return "RESPINS", (f"intermitent ({_n(len(inter), 'un test a', 'teste au')} și trecut, și picat); " if inter else "") + \
            f"{_n(len(picate), 'un eșec', 'eșecuri')}, primul: {ex}"
    if not any(x[2] in ("passed", "error") for x in rez):
        return "NETESTAT", "niciun test nu s-a executat (sărite: resursele lipseau în profilurile rulate)"
    ids = defaultdict(set)
    for x in rez:
        ids[x[1]].add(x[2])
    fara = sorted(i.split("::")[-1] for i, s in ids.items() if "passed" not in s)
    fara += [t for t in teste if t not in pf]
    if fara:
        return "NEDETERMINAT", "fără nicio execuție validă: " + ", ".join(fara[:4]) + (" ..." if len(fara) > 4 else "")
    rulari = len({x[0] for x in rez if x[2] == "passed"})
    det = f"{sum(1 for x in rez if x[2] == 'passed')} execuții trecute, în {rulari} " + ("rulare" if rulari == 1 else "rulări")
    if rulari < MIN_RULARI:
        det += f"; dovadă slabă: sub {MIN_RULARI} rulări"
    return "ACCEPTAT", det


def masuratori(rulari, teste):
    """(test, marime) -> n, media, s intre rulari, u medie, ultima valoare; doar subiectul DUT."""
    d = defaultdict(list)
    for r in rulari:
        for t in r["teste"]:
            if functie(t["id"]) in teste and t["rezultat"] in ("passed", "failed"):
                for m in t["masuratori"]:
                    if m.get("subiect", "dut") == "dut":
                        d[(t["id"].split("::")[-1], m["nume"])].append((m["valoare"], m["u"], m["unitate"]))
    rez = []
    for (tid, nume), l in sorted(d.items()):
        v = [x[0] for x in l]
        med = sum(v) / len(v)
        s = math.sqrt(sum((x - med) ** 2 for x in v) / (len(v) - 1)) if len(v) > 1 else None
        u = None if any(x[1] is None for x in l) else sum(x[1] for x in l) / len(l)
        rez.append({"test": tid, "nume": nume, "n": len(v), "media": med, "s": s, "u": u, "ultima": v[-1], "unitate": l[0][2]})
    return rez


def evalueaza(rulari, cerinte):
    pf = pe_functie(rulari)
    der = [d for d in deriva(rulari) if d["verdict"] == "schimbat"]
    ins = instabile(rulari)
    out = {"instrumente": [], "cerinte": []}
    for grupa in ("instrumente", "cerinte"):
        for c in cerinte[grupa]:
            v, det = verdict(c["teste"], pf)
            obs = [d for d in der if functie(d["test"]) in c["teste"] and d["subiect"] == "dut"]
            out[grupa].append(dict(c, verdict=v, detalii=det, derive=obs,
                                   instabile=[x for x in ins if functie(x["test"]) in c["teste"]]))
    v = [c["verdict"] for c in out["cerinte"]]
    if "RESPINS" in v:
        decizie = "RESPINS"
    elif any(c["verdict"] != "ACCEPTAT" for c in out["instrumente"]) or set(v) - {"ACCEPTAT"}:
        decizie = "INCOMPLET"
    else:
        decizie = "ACCEPTAT" + (" CU OBSERVAȚII" if any(c["derive"] for c in out["cerinte"]) else "")
    out["decizie"] = decizie
    return out


def _f(x, un=""):
    if x is None:
        return "—"
    return (f"{x:.4g} {un}").strip().replace(".", ",")


def document(rulari, excluse, cerinte, montaj, fw_dut, fw_stim, placa, autor, nota=""):
    ev = evalueaza(rulari, cerinte)
    cfg = rulari[0]["config"]
    ident = "LN-" + hashlib.sha1("|".join(sorted(r["inceput"] for r in rulari)).encode()).hexdigest()[:8].upper()
    moduri = sorted({r["config"].get("mod", "necunoscut") for r in rulari})
    profiluri = sorted({r["config"]["profil"] for r in rulari})
    neverif = sorted({f for r in rulari for f in r["config"].get("fire_neverificate", [])})
    L = [f"# Lab Note {ident}: {cerinte['titlu']}", ""]
    if moduri != ["real"] or nota:
        L += [f"> ⚠️ **Originea rulărilor: {', '.join(moduri)}.** " + (nota or "") +
              " Un Lab Note e o dovadă despre hardware doar dacă toate rulările sunt reale.", ""]
    L += ["| Câmp | Valoare |", "|---|---|",
          f"| Autor | {autor} |", f"| Data documentului | {time.strftime('%Y-%m-%d')} |",
          f"| Placa testată (DUT) | {placa} |", f"| Firmware DUT / stimul | {fw_dut} / {fw_stim} |",
          f"| Placa de stimuli | {', '.join(sorted({r['config']['placa_stim'] for r in rulari}))} |",
          f"| Analizor | {cfg['analizor']} |",
          f"| Rulări folosite / excluse | {len(rulari)} / {excluse} (excluse = altă configurație) |",
          f"| Perioada | {rulari[0]['inceput']} … {rulari[-1]['inceput']} |",
          f"| Profiluri rulate | {', '.join(profiluri)} |", "",
          "## 1. Decizia", "",
          f"**{ev['decizie']}.** " + {
              "RESPINS": "Cel puțin o cerință are un eșec observat; detaliile sunt în secțiunea 4.",
              "INCOMPLET": "Nicio cerință n-a picat, dar nu toate au un rezultat valid (vezi secțiunile 3 și 4).",
          }.get(ev["decizie"], "Toate cerințele au trecut; observațiile (derivele) sunt în secțiunea 6."), "",
          "Regula de decizie: RESPINS dacă o cerință e respinsă; INCOMPLET dacă un instrument nu e valid sau o cerință e "
          "nedeterminată / netestată; altfel ACCEPTAT (cu observații, dacă există derive față de linia de bază).", "",
          "## 2. Montajul", "", "| De la | Prin | La |", "|---|---|---|"]
    L += [f"| {a} | {p} | {c} |" for a, p, c in montaj["fire"]]
    L += ["", "Fire neverificate de testul bancului în vreuna dintre rulări: " + (", ".join(neverif) if neverif else "niciunul") + ".", "",
          "## 3. Lanțul de măsură", "", "| ID | Condiție | Verdict | Detalii |", "|---|---|---|---|"]
    L += [f"| {c['id']} | {c['text']} | {SIMBOL[c['verdict']]} {c['verdict']} | {c['detalii']} |" for c in ev["instrumente"]]
    L += ["", "## 4. Cerințele", "", "| ID | Cerință | Oracol | Verdict | Detalii |", "|---|---|---|---|---|"]
    for c in ev["cerinte"]:
        extra = " · derivă" if c["derive"] else ""
        L.append(f"| {c['id']} | {c['text']} | {c['oracol']} | {SIMBOL[c['verdict']]} {c['verdict']}{extra} | {c['detalii']} |")
    toate = sorted({t for c in cerinte["cerinte"] for t in c["teste"]})
    mas = masuratori(rulari, toate)
    L += ["", "## 5. Măsurătorile (DUT)", "", "| Test | Mărime | n | Media | s între rulări | u medie | Ultima |", "|---|---|---|---|---|---|---|"]
    L += [f"| {m['test']} | {m['nume']} | {m['n']} | {_f(m['media'], m['unitate'])} | {_f(m['s'], m['unitate'])} | "
          f"{_f(m['u'], m['unitate'])} | {_f(m['ultima'], m['unitate'])} |" for m in mas]
    L += ["", "## 6. Observații", ""]
    obs = [(c["id"], d) for c in ev["cerinte"] for d in c["derive"]]
    L += [f"- {cid}: {d['test'].split('::')[-1]} / {d['nume']} = {_f(d['valoare'], d['unitate'])} în rularea {d['rulare']}, "
          f"față de linia de bază {_f(d['baza'], d['unitate'])} (prag {_f(d['prag'], d['unitate'])}): testul trece, dar valoarea s-a schimbat."
          for cid, d in obs] or ["- nicio derivă față de linia de bază."]
    ins = [(c["id"], x) for c in ev["cerinte"] for x in c["instabile"]]
    L += [f"- {cid}: {x['test'].split('::')[-1]} a trecut {_n(x['trecut'], 'o dată', 'ori')} și a picat {_n(x['picat'], 'o dată', 'ori')}: posibil defect intermitent."
          for cid, x in ins]
    netest = [c["id"] for c in ev["cerinte"] if c["verdict"] == "NETESTAT"]
    slabe = [c["id"] for c in ev["cerinte"] if "dovadă slabă" in c["detalii"]]
    L += ["", "## 7. Limitări", "",
          "- Pragurile analizorului (VIL 0,8 V / VIH 1,4 V) definesc momentul fronturilor; t_on nu e comparabil direct cu fișa tranzistorului (7.2).",
          f"- Debouncing-ul e verificat pentru PRAG = {montaj['debounce']['prag']} și T = {montaj['debounce']['tick_ms']} ms; zona 20–30 ms e verificată statistic (alarmă falsă ~1 / 7 000 de rulări, 8.1).",
          "- Latența maximă e raportată fără incertitudine și nu e comparată între rulări (8.2).",
          "- Cerințe netestate: " + (", ".join(netest) if netest else "niciuna") + ".",
          f"- Cerințe acceptate pe mai puțin de {MIN_RULARI} rulări (dovadă slabă): " + (", ".join(slabe) if slabe else "niciuna") + ".", "",
          "## 8. Anexa: rulările", "", "| Început | Profil | Trec | Pică | ERROR | Sărite |", "|---|---|---|---|---|---|"]
    for r in rulari:
        n = defaultdict(int)
        for t in r["teste"]:
            n[t["rezultat"]] += 1
        L.append(f"| {r['inceput']} | {r['config']['profil']} | {n['passed']} | {n['failed']} | {n['error']} | {n['skipped']} |")
    L += ["", "Verificat de: ____________________    Data: ____________", ""]
    return "\n".join(L), ev


def scrie_docx(md, cale):
    """Varianta .docx: titluri, tabele, citate, liste si **ingrosat**. Cere python-docx."""
    from docx import Document
    from docx.shared import Pt, RGBColor
    doc = Document()
    doc.styles["Normal"].font.name, doc.styles["Normal"].font.size = "Calibri", Pt(10.5)

    def text(p, s):
        for k, bucata in enumerate(re.split(r"\*\*", s)):
            if bucata:
                p.add_run(bucata).bold = (k % 2 == 1)
    linii, i = md.split("\n"), 0
    while i < len(linii):
        l = linii[i]
        if l.startswith("# "):
            doc.add_heading(l[2:], level=0)
        elif l.startswith("## "):
            doc.add_heading(l[3:], level=1)
        elif l.startswith("|"):
            bloc = []
            while i < len(linii) and linii[i].startswith("|"):
                if not set(linii[i].replace("|", "").strip()) <= {"-"}:
                    bloc.append([c.strip() for c in linii[i].strip("|").split("|")])
                i += 1
            t = doc.add_table(rows=len(bloc), cols=len(bloc[0]))
            t.style = "Light Grid Accent 1"
            for r, rand in enumerate(bloc):
                for c, val in enumerate(rand):
                    text(t.cell(r, c).paragraphs[0], val)
            continue
        elif l.startswith("> "):
            p = doc.add_paragraph()
            text(p, l[2:])
            for run in p.runs:
                run.font.color.rgb = RGBColor(0xC0, 0x39, 0x2B)
        elif l.startswith("- "):
            text(doc.add_paragraph(style="List Bullet"), l[2:])
        elif l.strip():
            text(doc.add_paragraph(), l)
        i += 1
    doc.save(cale)


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("folder", nargs="?", default=str(AICI / "rezultate"))
    a.add_argument("--fw-dut", required=True)
    a.add_argument("--fw-stim", required=True)
    a.add_argument("--placa", required=True)
    a.add_argument("--autor", default="George Datcu")
    a.add_argument("--nota", default="")
    a.add_argument("--docx", action="store_true")
    x = a.parse_args()
    cerinte = json.loads((AICI / "cerinte.json").read_text(encoding="utf-8"))
    montaj = json.loads((AICI / "teste" / "montaj.json").read_text(encoding="utf-8"))
    rulari, excluse = selecteaza(incarca(x.folder), x.fw_dut, x.fw_stim, x.placa)
    if not rulari:
        raise SystemExit("nicio rulare cu aceasta configuratie")
    md, ev = document(rulari, excluse, cerinte, montaj, x.fw_dut, x.fw_stim, x.placa, x.autor, x.nota)
    cale = AICI / f"lab_note_{x.placa}_{x.fw_dut}.md"
    cale.write_text(md, encoding="utf-8")
    print(f"{ev['decizie']}: {cale}")
    if x.docx:
        scrie_docx(md, cale.with_suffix(".docx"))
        print(f"si {cale.with_suffix('.docx')}")
