"""Masuratori ADC -> marimi fizice -> diagnostic. Fara hardware, fara biblioteci externe."""
import math


def k_divizor(banc):
    return banc["R2_ohm"] / (banc["R1_ohm"] + banc["R2_ohm"])


def marimi(mv_shunt, mv_drena_pin, banc):
    """Tensiunile medii de la pini (mV) -> curentul sarcinii si tensiunea drenei."""
    i_ma = mv_shunt / banc["R_shunt_ohm"]                  # mV / ohm = mA (legea lui Ohm, 0.1)
    v_drena = mv_drena_pin / k_divizor(banc) / 1000        # V, fata de masa placii
    return {"I_mA": i_ma, "V_drena_V": v_drena, "V_DS_V": v_drena - mv_shunt / 1000}


def curent_prezis_ma(v_plus, banc):
    """Modelul: sursa, sarcina si shuntul in serie; R_DS(on) ~ 10 mOhm se neglijeaza."""
    return v_plus / (banc["R_sarcina_ohm"] + banc["R_shunt_ohm"]) * 1000


def buget(banc):
    """Incertitudinile relative ale comparatiei I_masurat vs I_prezis, combinate RSS (1.6)."""
    v = banc["V_plus_nominal_V"]
    v_shunt_mv = curent_prezis_ma(v, banc) * banc["R_shunt_ohm"]
    parti = {
        "R_sarcina masurata cu UT139C, +-(1 % + 2 digiti)": 0.01 + 0.2 / banc["R_sarcina_ohm"],
        "R_shunt, toleranta 1 %": 0.01,
        "ADC 0 dB pe shunt, +-5 mV": 5 / v_shunt_mv,
        "ADC 12 dB pe drena (V+), +-50 mV la pin": 0.050 / (v * k_divizor(banc)),
        "raportul divizorului (rezistori masurati)": 0.01,
    }
    return parti, math.sqrt(sum(x * x for x in parti.values()))


def sigma_d(d, n):
    """Eroarea de esantionare a lui D, cu n esantioane la momente aleatoare."""
    return math.sqrt(d * (1 - d) / n)


def clasifica(d, m, v_ref, banc):
    """d = factorul comandat (0 sau 0,2 ... 1); m = marimi(); v_ref = V+ asteptat."""
    if 0 < d < 0.2:
        raise ValueError("sub 20 %, curentul mediu e prea mic pentru diagnostic")
    i_rel = m["I_mA"] / curent_prezis_ma(v_ref, banc)       # 0 = nimic, 1 = cat prezice modelul
    v_rel = m["V_drena_V"] / v_ref                          # 1 = drena la V+, 0 = drena la masa
    if i_rel < 0.05:                                        # nu curge curent
        if v_rel > 0.8:
            return "OK_OPRIT" if d == 0 else "NU_SE_DESCHIDE"
        if v_rel < 0.2:
            return "FARA_SARCINA_SAU_ALIMENTARE"            # cele doua nu se pot deosebi de aici
        return "NEDETERMINAT"
    if d == 0:
        return "TRANZISTOR_SCURT"                           # curge curent fara comanda
    tol = banc["toleranta_I"]
    if abs(i_rel - d) <= tol:
        return "OK_PORNIT"
    if i_rel > d + tol:
        return "CURENT_PREA_MARE"
    r_sh = banc["R_shunt_ohm"] / (banc["R_sarcina_ohm"] + banc["R_shunt_ohm"])
    v_asteptat = (1 - d) + d * r_sh                         # media drenei, raportata la V+
    return "DESCHIS_PARTIAL" if v_rel > v_asteptat + 0.1 else "CURENT_PREA_MIC"


if __name__ == "__main__":
    import json, pathlib
    banc = json.loads((pathlib.Path(__file__).parent / "banc.json").read_text(encoding="utf-8"))
    i = curent_prezis_ma(banc["V_plus_nominal_V"], banc)
    print(f"I prezis = {i:.2f} mA; V_shunt = {i * banc['R_shunt_ohm']:.0f} mV; "
          f"V_drena la pin, oprit = {banc['V_plus_nominal_V'] * k_divizor(banc):.3f} V")
    parti, rss = buget(banc)
    for nume, x in parti.items():
        print(f"  {nume:48s} {x * 100:5.2f} %")
    print(f"  {'RSS':48s} {rss * 100:5.2f} %  -> toleranta {banc['toleranta_I'] * 100:.0f} % "
          f"= {banc['toleranta_I'] / rss:.1f} x RSS")
    for d in (0.25, 0.5, 0.75):
        print(f"sigma_D la D = {d:.0%}, N = 1000: {sigma_d(d, 1000) * 100:.2f} %")
