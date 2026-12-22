"""Gaseste placile dupa IDENTITATE (raspunsul la VER?), nu dupa numarul portului COM."""


from orchestrare import EroareBanc


class EroareMontaj(EroareBanc):
    """Bancul nu e montat cum spune montaj.json: problema a bancului, nu a produsului."""


def identifica(deschide, porturi, roluri):
    """deschide(port) -> obiect cu cere()/inchide(); roluri = {"dut": "dut-", "stim": "stimuli-"}.
    Intoarce {rol: obiect}. Fiecare rol trebuie gasit exact o data."""
    gasit = {}
    for p in porturi:
        try:
            c = deschide(p)
        except Exception:
            continue                               # port ocupat sau inexistent (Bluetooth etc.)
        try:
            r = c.cere("VER?")
        except Exception:
            c.inchide()
            continue                               # nu raspunde la protocolul nostru
        rol = next((k for k, pref in roluri.items() if r.startswith("VER," + pref)), None)
        if rol is None:
            c.inchide()
            continue
        if rol in gasit:
            raise EroareMontaj(f"doua placi raspund ca {rol!r}: {gasit[rol].port} si {p}")
        c.port = p
        gasit[rol] = c
    lipsa = [k for k in roluri if k not in gasit]
    if lipsa:
        raise EroareMontaj(f"nu gasesc placile {lipsa} pe porturile {list(porturi)}")
    return gasit


def deschide_fix(deschide, port, rol, prefix):
    """Varianta naiva: rolul e legat de numarul portului. O folosim doar ca sa vedem de ce e fragila."""
    c = deschide(port)
    r = c.cere("VER?")
    if not r.startswith("VER," + prefix):
        raise EroareMontaj(f"{port} raspunde {r!r}, asteptam {rol} ({prefix}...)")
    return c


def porturi_seriale():
    from serial.tools import list_ports            # pyserial
    return [p.device for p in list_ports.comports()]
