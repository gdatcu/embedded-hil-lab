# Lab Note LN-92B41471: Bancul HIL QualiAdept: placa ESP32-S3 cu buton, LED și sarcină comandată

> ⚠️ **Originea rulărilor: simulat.** Exemplu generat din rulări SIMULATE (8.3): nu descrie hardware real. Un Lab Note e o dovadă despre hardware doar dacă toate rulările sunt reale.

| Câmp | Valoare |
|---|---|
| Autor | George Datcu |
| Data documentului | 2026-12-20 |
| Placa testată (DUT) | S3-A |
| Firmware DUT / stimul | dut-1.1 / stimuli-1.1 |
| Placa de stimuli | S3-B |
| Analizor | fx2lafw, 8 canale, VIL 0,8 V / VIH 1,4 V (7.1) |
| Rulări folosite / excluse | 7 / 6 (excluse = altă configurație) |
| Perioada | 2026-12-20T09:00:00 … 2026-12-22T09:30:00 |
| Profiluri rulate | complet, latenta |

## 1. Decizia

**ACCEPTAT CU OBSERVAȚII.** Toate cerințele au trecut; observațiile (derivele) sunt în secțiunea 6.

Regula de decizie: RESPINS dacă o cerință e respinsă; INCOMPLET dacă un instrument nu e valid sau o cerință e nedeterminată / netestată; altfel ACCEPTAT (cu observații, dacă există derive față de linia de bază).

## 2. Montajul

| De la | Prin | La |
|---|---|---|
| stim.GPIO17 | 1 kOhm | dut.GPIO6 (nodul butonului) |
| stim.GPIO18 | 1 kOhm | dut.EN |
| dut.GPIO18 | fir | modul.SIG |
| modul.GND | shunt 10 Ohm | dut.GND |
| shunt (nodul S) | 10 kOhm + 100 nF | dut.GPIO1 |
| modul.V- | 56k / 47k + 100 nF | dut.GPIO4 |
| modul.V- | 10k / 10k | analizor DRENA |
| stim.GND, analizor.GND | fire scurte | dut.GND |

Fire neverificate de testul bancului în vreuna dintre rulări: stim.GPIO17 -> dut.GPIO6.

## 3. Lanțul de măsură

| ID | Condiție | Verdict | Detalii |
|---|---|---|---|
| INS-1 | Martorii analizorului (GND = 0, 3V3 = 1) sunt constanți | ✅ ACCEPTAT | 7 execuții trecute, în 7 rulări |
| INS-2 | Stimulul produce duratele cerute (± 0,5 ms) și săriturile cerute | ✅ ACCEPTAT | 24 execuții trecute, în 6 rulări |

## 4. Cerințele

| ID | Cerință | Oracol | Verdict | Detalii |
|---|---|---|---|---|
| CER-01 | O apăsare se numără o singură dată, cu sau fără sărituri; două apăsări separate se numără de două ori | stimul extern + raportul DUT-ului | ✅ ACCEPTAT | 36 execuții trecute, în 6 rulări |
| CER-02 | Impulsurile mai scurte de (PRAG − 1) · T = 20 ms nu se numără | stimul extern + raportul DUT-ului | ✅ ACCEPTAT | 12 execuții trecute, în 6 rulări |
| CER-03 | Apăsările de cel puțin PRAG · T = 30 ms se numără; între 20 și 30 ms, proporția e compatibilă cu PRAG = 3 | stimul extern + raportul DUT-ului (statistic) | ✅ ACCEPTAT | 12 execuții trecute, în 6 rulări |
| CER-04 | Apăsarea se numără cât butonul e încă ținut, nu la eliberare | stimul extern + raportul DUT-ului | ✅ ACCEPTAT | 6 execuții trecute, în 6 rulări |
| CER-05 | După reset: contorul pornește de la 0, iar comanda sarcinii nu are impulsuri | stimul extern + analizor | ✅ ACCEPTAT | 6 execuții trecute, în 6 rulări |
| CER-06 | LED-ul de pe GPIO5 urmează comanda | analizor (fir) | ✅ ACCEPTAT | 12 execuții trecute, în 6 rulări |
| CER-07 | PWM: f ± 1 %, D ± 2 % pe SIG, iar drena urmează comanda (± 3 %) | analizor (fir) | ✅ ACCEPTAT | 56 execuții trecute, în 7 rulări |
| CER-08 | Comutarea sarcinii: t_on ≤ 5 µs | analizor (fir) | ✅ ACCEPTAT · derivă | 7 execuții trecute, în 7 rulări |
| CER-09 | Curentul măsurat de placă e corect (± 8 %) și e confirmat pe fir | ADC intern + analizor | ✅ ACCEPTAT | 28 execuții trecute, în 7 rulări |
| CER-10 | Latența: răspuns ≤ 200 µs; comanda aplicată în cel mult o perioadă PWM + 150 µs | analizor (fir) | ✅ ACCEPTAT | 2 execuții trecute, în 1 rulare; dovadă slabă: sub 3 rulări |

## 5. Măsurătorile (DUT)

| Test | Mărime | n | Media | s între rulări | u medie | Ultima |
|---|---|---|---|---|---|---|
| test_comutare | t_off_us | 7 | 0,3 µs | 0 µs | 0,005556 µs | 0,3 µs |
| test_comutare | t_on_us | 7 | 1,074 µs | 0,2922 µs | 0,006131 µs | 1,504 µs |
| test_latenta_comenzii[1000] | t_comanda_max_us | 1 | 1035 µs | — | — | 1035 µs |
| test_latenta_comenzii[1000] | t_raspuns_max_us | 1 | 83,5 µs | — | — | 83,5 µs |
| test_latenta_comenzii[20000] | t_comanda_max_us | 1 | 127,5 µs | — | — | 127,5 µs |
| test_latenta_comenzii[20000] | t_raspuns_max_us | 1 | 84,5 µs | — | — | 84,5 µs |
| test_meas_adc[100] | I_rel | 7 | 0,9948 | 0 | 0,037 | 0,9948 |
| test_pwm_pe_fir[25-1000-1000000.0] | D_sig | 7 | 0,25 | 0 | 0,0004082 | 0,25 |
| test_pwm_pe_fir[25-20000-4000000.0] | D_sig | 7 | 0,25 | 0 | 0,002041 | 0,25 |
| test_pwm_pe_fir[75-1000-1000000.0] | D_sig | 7 | 0,75 | 0 | 0,0004082 | 0,75 |
| test_pwm_pe_fir[75-20000-4000000.0] | D_sig | 7 | 0,75 | 0 | 0,002041 | 0,75 |
| test_zona_nedeterminata | proportie | 6 | 0,5042 | 0,06967 | 0,07906 | 0,4 |

## 6. Observații

- CER-08: test_comutare / t_on_us = 1,5 µs în rularea 2026-12-22T09:00:00, față de linia de bază 0,9056 µs (prag 0,02722 µs): testul trece, dar valoarea s-a schimbat.
- CER-08: test_comutare / t_on_us = 1,504 µs în rularea 2026-12-22T09:30:00, față de linia de bază 0,9056 µs (prag 0,02722 µs): testul trece, dar valoarea s-a schimbat.

## 7. Limitări

- Pragurile analizorului (VIL 0,8 V / VIH 1,4 V) definesc momentul fronturilor; t_on nu e comparabil direct cu fișa tranzistorului (7.2).
- Debouncing-ul e verificat pentru PRAG = 3 și T = 10 ms; zona 20–30 ms e verificată statistic (alarmă falsă ~1 / 7 000 de rulări, 8.1).
- Latența maximă e raportată fără incertitudine și nu e comparată între rulări (8.2).
- Cerințe netestate: niciuna.
- Cerințe acceptate pe mai puțin de 3 rulări (dovadă slabă): CER-10.

## 8. Anexa: rulările

| Început | Profil | Trec | Pică | ERROR | Sărite |
|---|---|---|---|---|---|
| 2026-12-20T09:00:00 | complet | 32 | 0 | 0 | 2 |
| 2026-12-20T09:30:00 | complet | 32 | 0 | 0 | 2 |
| 2026-12-20T10:00:00 | complet | 32 | 0 | 0 | 2 |
| 2026-12-20T10:30:00 | latenta | 16 | 0 | 0 | 18 |
| 2026-12-21T09:00:00 | complet | 32 | 0 | 0 | 2 |
| 2026-12-22T09:00:00 | complet | 32 | 0 | 0 | 2 |
| 2026-12-22T09:30:00 | complet | 32 | 0 | 0 | 2 |

Verificat de: ____________________    Data: ____________
