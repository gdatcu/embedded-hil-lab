# calculator_pwm.py - predictii pentru Capitolul 6.2 (fara biblioteci externe)
import math

def pwm_rezistiv(v, r, d):
    """Sarcina rezistiva comandata PWM: medii, RMS, putere."""
    return {"V_sarcina_medie": d * v, "V_DS_medie": (1 - d) * v,
            "I_medie_mA": d * v / r * 1000, "V_RMS": v * math.sqrt(d),
            "P_W": d * v * v / r}

def pierderi(v, i, d, f, r_ds, q_gd, v_plat, v_drive=3.3, r_out=25, r_g=100,
             r_th=55, t_a=25):
    """Pierderi in conductie si la comutare (model liniar, ILUSTRATIV)."""
    r_tot = r_out + r_g
    t_on = q_gd / ((v_drive - v_plat) / r_tot)      # platoul Miller la pornire
    t_off = q_gd / (v_plat / r_tot)                 # platoul Miller la oprire
    e_sw = 0.5 * v * i * (t_on + t_off)             # energia unei perioade
    p_cond = d * i * i * r_ds
    p_sw = e_sw * f
    p = p_cond + p_sw
    return {"t_on_us": t_on * 1e6, "t_off_us": t_off * 1e6, "E_uJ": e_sw * 1e6,
            "P_cond_mW": p_cond * 1000, "P_sw_mW": p_sw * 1000,
            "P_total_mW": p * 1000, "T_j": t_a + p * r_th,
            "tranzitii_din_perioada_%": (t_on + t_off) * f * 100}

def eliberare_releu(l, r, i0, i_rel, v_clamp):
    """Timpul pana cand curentul bobinei scade la curentul de eliberare.
    v_clamp = tensiunea care se opune curentului (dioda; dioda + zener)."""
    tau = l / r
    a = v_clamp / r
    return tau * math.log((i0 + a) / (i_rel + a))

if __name__ == "__main__":
    print("== Sarcina de test 220 ohm din 5 V ==")
    for d in (0, 0.25, 0.5, 0.75, 1):
        x = pwm_rezistiv(4.95, 220, d)
        print(f"D={d:4.0%}  sarcina {x['V_sarcina_medie']:.2f} V  V_DS {x['V_DS_medie']:.2f} V"
              f"  I {x['I_medie_mA']:.1f} mA  RMS {x['V_RMS']:.2f} V  P {x['P_W']*1000:.0f} mW")
    print("== AOD4184A, 12 V, 1 A, D=50 % (ILUSTRATIV: R_DS 15 mOhm la 3,3 V, Q_gd 6 nC, platou 2,5 V) ==")
    for r_g in (100, 1000):
        for f in (1000, 20000, 100000):
            x = pierderi(12, 1, 0.5, f, 0.015, 6e-9, 2.5, r_g=r_g)
            print(f"Rg={r_g:4d}  f={f/1000:5.0f} kHz  t_on {x['t_on_us']:.2f} us  t_off {x['t_off_us']:.2f} us"
                  f"  P_cond {x['P_cond_mW']:.1f} mW  P_sw {x['P_sw_mW']:.0f} mW  T_j {x['T_j']:.0f} C"
                  f"  tranzitii {x['tranzitii_din_perioada_%']:.1f} % din perioada")
    print("== Releu SRD-05VDC: 70 ohm, 71,4 mA; L = 0,1 H ILUSTRATIV; eliberare la 10 % ==")
    l, r, i0 = 0.1, 70, 5 / 70
    i_rel = 0.1 * i0
    for nume, vc in (("doar dioda (0,7 V)", 0.7), ("dioda + zener 15 V", 15.7)):
        t = eliberare_releu(l, r, i0, i_rel, vc)
        print(f"{nume:22s}: {t*1000:.2f} ms;  V_DS la oprire = {5 + vc:.1f} V")
    print(f"energia bobinei: {0.5*l*i0*i0*1000:.2f} mJ la fiecare oprire")
