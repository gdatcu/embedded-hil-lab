"""Compara rezultatele a doua placi, test cu test (reproductibilitatea procedurii)."""
import csv, sys


def incarca(f):
    with open(f, encoding="utf-8") as fh:
        return {r["test"]: r for r in csv.DictReader(fh)}


def compara(a, b):
    diferente = 0
    for test in sorted(set(a) | set(b)):
        sa = a.get(test, {}).get("stare", "LIPSA")
        sb = b.get(test, {}).get("stare", "LIPSA")
        marcaj = "" if sa == sb else "  <-- DIFERIT"
        diferente += sa != sb
        print(f"{test:<45} {sa:<7} {sb:<7}{marcaj}")
    print(f"teste cu rezultat diferit: {diferente}")
    return diferente


if __name__ == "__main__":
    sys.exit(1 if compara(incarca(sys.argv[1]), incarca(sys.argv[2])) else 0)
