"""Calculatorul unui canal BSS138: timpul de urcare, frecventa maxima, I2C, media pe DCV."""
import math

VDD_HV = 5.0
V_IH = 3.5          # intrare CMOS de 5 V (0,7 x 5 V); pentru TTL pune 2.0


def tau(rp_lv, rp_hv, c_lv, c_hv):
    """Cat timp canalul e deschis, pull-up-urile lucreaza in paralel pe ambele noduri."""
    rp = rp_lv * rp_hv / (rp_lv + rp_hv)
    return rp * (c_lv + c_hv)


def t_pana_la(nivel, t):
    return t * math.log(VDD_HV / (VDD_HV - nivel))


def f_max(t, marja=3.0):
    """Frecventa la care urcarea pana la V_IH ocupa 1/marja din jumatatea de perioada."""
    return 1 / (2 * marja * t_pana_la(V_IH, t))


def i2c_ok(t, mod_khz):
    """Timpul de urcare I2C se masoara intre 30 % si 70 %: 0,847 x tau."""
    limita_ns = {100: 1000, 400: 300}[mod_khz]
    tr_ns = 0.847 * t * 1e9
    return tr_ns, tr_ns <= limita_ns


def media_dcv(f, t):
    """Media unui semnal 50 % cu coborare instantanee si urcare exponentiala (ce arata UT139C)."""
    T = 1 / f
    return VDD_HV / T * (T / 2 - t * (1 - math.exp(-T / (2 * t))))


if __name__ == "__main__":
    for nume, c_hv in [("fara sonda", 15e-12), ("cu sonda UT139C (+80 pF, ILUSTRATIV)", 95e-12)]:
        t = tau(10e3, 10e3, 15e-12, c_hv)
        print(f"{nume}: tau = {t * 1e9:.0f} ns, t pana la {V_IH} V = {t_pana_la(V_IH, t) * 1e9:.0f} ns, "
              f"f_max (marja 3) = {f_max(t) / 1e3:.0f} kHz")
        for mod in (100, 400):
            tr, ok = i2c_ok(t, mod)
            print(f"   I2C {mod} kHz: t_r = {tr:.0f} ns -> {'OK' if ok else 'PREA LENT'}")
        print("   media pe HV1:", ", ".join(f"{f/1e3:g} kHz: {media_dcv(f, t):.2f} V"
                                          for f in (5e3, 1e4, 1e5, 5e5, 1e6, 2e6)))
