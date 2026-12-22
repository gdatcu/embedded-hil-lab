"""Oracole pe fir: ce a facut placa, citit de analizor, independent de ce raporteaza firmware-ul."""
from timpi import fronturi


def nivel_constant(col):
    """0 sau 1 daca semnalul nu se schimba deloc in captura; None daca are fronturi."""
    if not col:
        return None
    return None if fronturi(col) else col[0]


def pwm(col, rata):
    """(f in Hz, D) din perioadele complete. Semnal constant: (None, 0.0 sau 1.0)."""
    c = nivel_constant(col)
    if c is not None:
        return None, float(c)
    cresc = [i for i, _ in fronturi(col, 1)]
    desc = [i for i, _ in fronturi(col, 0)]
    per, sus = [], []
    for a, b in zip(cresc, cresc[1:]):
        d = next((x for x in desc if a < x < b), None)
        if d is not None:
            per.append(b - a)
            sus.append(d - a)
    if not per:                                     # mai putin de o perioada completa
        return None, sum(col) / len(col)
    return rata * len(per) / sum(per), sum(sus) / sum(per)


def impulsuri(col, rata, de_la=0):
    """Impulsurile „sus” dupa esantionul de_la: lista (t_start_s, durata_s), relativ la de_la."""
    rez, start = [], (de_la if col[de_la] else None)
    for i in range(de_la + 1, len(col)):
        if col[i] and not col[i - 1]:
            start = i
        elif not col[i] and col[i - 1] and start is not None:
            rez.append(((start - de_la) / rata, (i - start) / rata))
            start = None
    if start is not None:
        rez.append(((start - de_la) / rata, (len(col) - start) / rata))
    return rez
