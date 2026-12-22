"""Transforma raportul JUnit al pytest intr-un rezumat lizibil si un CSV pe placa."""
import csv, sys
import xml.etree.ElementTree as ET


def citeste(fisier):
    rad = ET.parse(fisier).getroot()
    suita = rad if rad.tag == "testsuite" else rad.find("testsuite")
    prop = {p.get("name"): p.get("value") for p in suita.iter("property")}
    teste = []
    for tc in suita.iter("testcase"):
        if tc.find("failure") is not None or tc.find("error") is not None:
            stare = "PICAT"
            nod = tc.find("failure") if tc.find("failure") is not None else tc.find("error")
            detaliu = (nod.get("message") or "").splitlines()[0][:90]
        elif tc.find("skipped") is not None:
            stare, detaliu = "SARIT", (tc.find("skipped").get("message") or "")[:90]
        else:
            stare, detaliu = "TRECUT", ""
        teste.append({"test": tc.get("name"), "stare": stare, "timp_s": tc.get("time"), "detaliu": detaliu})
    return prop, teste


def scrie(prop, teste, csv_iesire):
    print(f"Placa {prop.get('placa')} | {prop.get('ready')} | {prop.get('data')}")
    print(f"Referinta: {prop.get('referinta')}")
    for t in teste:
        print(f"  {t['stare']:<7} {t['test']:<45} {t['detaliu']}")
    n = {s: sum(t['stare'] == s for t in teste) for s in ("TRECUT", "PICAT", "SARIT")}
    print(f"Total: {len(teste)} | trecute {n['TRECUT']} | picate {n['PICAT']} | sarite {n['SARIT']}")
    with open(csv_iesire, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["placa", "test", "stare", "timp_s", "detaliu"])
        w.writeheader()
        for t in teste:
            w.writerow({"placa": prop.get("placa"), **t})
    return n


if __name__ == "__main__":
    prop, teste = citeste(sys.argv[1])                       # de ex. raport_S3-A.xml
    n = scrie(prop, teste, sys.argv[2] if len(sys.argv) > 2 else "rezultate.csv")
    sys.exit(1 if n["PICAT"] else 0)                         # util in CI: cod de iesire nenul
