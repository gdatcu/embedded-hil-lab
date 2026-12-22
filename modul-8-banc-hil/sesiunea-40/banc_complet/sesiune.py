"""Sesiunea de banc (8.3): pasii in ordine, cu reguli de oprire, si un jurnal al sesiunii.
    python sesiune.py --plan        doar afiseaza pasii
    python sesiune.py --simulat     sesiunea pe bancul simulat (fara pasi manuali)
    python sesiune.py               sesiunea reala; se opreste la pasii manuali (mutarea sondelor)"""
import argparse, os, pathlib, subprocess, sys, time

AICI = pathlib.Path(__file__).parent
PY = sys.executable or "python"


def pas(nume, tip, explicatie, cmd=None, cwd=".", env=None, regula="continua"):
    """tip: 'cmd' sau 'manual'. regula: 'opreste' (orice cod != 0 opreste sesiunea) sau
    'continua' (codul 1 = teste picate e un REZULTAT; 2-5 = pytest intrerupt / eroare de utilizare: opreste)."""
    return {"nume": nume, "tip": tip, "explicatie": explicatie, "cmd": cmd or [], "cwd": cwd,
            "env": env or {}, "regula": regula}


def plan(simulat=False, rulari_baza=3, latenta=True, fw_dut="dut-1.1", fw_stim="stimuli-1.1", placa="S3-A"):
    sim = ["--simulat"] if simulat else []
    p = [pas("logica", "cmd", "testele de logica: daca pica, nici bancul, nici raportul nu sunt de incredere",
             [PY, "-m", "pytest", "-q", "logica"], regula="opreste")]
    if not simulat:
        p.append(pas("pregatire", "manual", "ESD (bratara/covor), firele ca in montaj.json, sondele pe profilul "
                     "„complet”, GND-ul analizorului legat primul, ambele placi pe USB"))
    for k in range(rulari_baza):
        p.append(pas(f"complet_{k + 1}", "cmd", "linia de baza: profilul complet",
                     [PY, "-m", "pytest", "-q", *sim, f"--junitxml=junit_complet_{k + 1}.xml"], cwd="teste",
                     env={"PROFIL": "complet", "SEED": str(k + 1)}))
    if latenta:
        if not simulat:
            p.append(pas("sonde_latenta", "manual", "USB-urile scoase; sondele pe profilul „latenta” (TX pe D2, RX pe D3, EN pe D4)"))
        p.append(pas("latenta", "cmd", "profilul latenta: TX si RX pe analizor",
                     [PY, "-m", "pytest", "-q", *sim, "--junitxml=junit_latenta.xml"], cwd="teste",
                     env={"PROFIL": "latenta", "SEED": "9"}))
        if not simulat:
            p.append(pas("sonde_complet", "manual", "sondele inapoi pe profilul „complet” (bancul ramane pregatit pentru data viitoare)"))
    p.append(pas("raport", "cmd", "raportul de banc din toate rularile", [PY, "raport_banc.py", "rezultate"], regula="opreste"))
    p.append(pas("lab_note", "cmd", "Lab Note-ul pentru configuratia testata",
                 [PY, "lab_note.py", "rezultate", "--fw-dut", fw_dut, "--fw-stim", fw_stim, "--placa", placa, "--docx"]
                 + (["--nota", "Sesiune pe bancul SIMULAT."] if simulat else []), regula="opreste"))
    return p


def ruleaza(pasi, executa=None, intreaba=input, jurnal=print):
    """executa(cmd, cwd, env) -> cod de iesire. Intoarce lista (nume, cod) si motivul opririi (sau None)."""
    if executa is None:
        def executa(cmd, cwd, env):
            return subprocess.run(cmd, cwd=AICI / cwd, env=dict(os.environ, **env)).returncode
    istoric = []
    for p in pasi:
        t0 = time.monotonic()
        if p["tip"] == "manual":
            r = intreaba(f"\n[{p['nume']}] {p['explicatie']}\nApasa Enter cand e gata (sau scrie STOP): ")
            if r.strip().upper() == "STOP":
                return istoric, f"oprit de operator la {p['nume']}"
            istoric.append((p["nume"], "manual"))
            continue
        cod = executa(p["cmd"], p["cwd"], p["env"])
        istoric.append((p["nume"], cod))
        jurnal(f"[{p['nume']}] cod {cod} in {time.monotonic() - t0:.1f} s: {p['explicatie']}")
        if p["regula"] == "opreste" and cod != 0:
            return istoric, f"{p['nume']} a esuat (cod {cod})"
        if p["regula"] == "continua" and cod not in (0, 1):
            return istoric, f"{p['nume']}: pytest nu a rulat normal (cod {cod})"
    return istoric, None


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--plan", action="store_true")
    a.add_argument("--simulat", action="store_true")
    a.add_argument("--fara-latenta", action="store_true")
    a.add_argument("--fw-dut", default="dut-1.1")
    a.add_argument("--fw-stim", default="stimuli-1.1")
    a.add_argument("--placa", default="S3-A")
    x = a.parse_args()
    pasi = plan(x.simulat, latenta=not x.fara_latenta, fw_dut=x.fw_dut, fw_stim=x.fw_stim, placa=x.placa)
    if x.plan:
        for k, p in enumerate(pasi, 1):
            print(f"{k:2d}. [{p['tip']:6s}] {p['nume']}: {p['explicatie']}")
            if p["cmd"]:
                print("        " + " ".join(p["cmd"]) + (f"   (in {p['cwd']}, {p['env']})" if p["env"] else ""))
        raise SystemExit(0)
    jurnal_cale = AICI / f"sesiune_{time.strftime('%Y-%m-%dT%H-%M-%S')}.log"
    with open(jurnal_cale, "w", encoding="utf-8") as f:
        def scrie(m):
            print(m)
            f.write(m + "\n")
            f.flush()
        istoric, motiv = ruleaza(pasi, jurnal=scrie)
        scrie("SESIUNE INCHEIATA" if motiv is None else f"SESIUNE OPRITA: {motiv}")
    raise SystemExit(0 if motiv is None else 1)
