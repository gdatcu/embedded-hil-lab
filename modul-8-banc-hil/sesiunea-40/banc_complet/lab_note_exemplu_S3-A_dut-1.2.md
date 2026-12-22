# Lab Note LN-01233C16: Bancul HIL QualiAdept: placa ESP32-S3 cu buton, LED și sarcină comandată

> ⚠️ **Originea rulărilor: simulat.** Exemplu generat din rulări SIMULATE (8.3): nu descrie hardware real. Un Lab Note e o dovadă despre hardware doar dacă toate rulările sunt reale.

| Câmp | Valoare |
|---|---|
| Autor | George Datcu |
| Data documentului | 2026-12-20 |
| Placa testată (DUT) | S3-A |
| Firmware DUT / stimul | dut-1.2 / stimuli-1.1 |
| Placa de stimuli | S3-B |
| Analizor | fx2lafw, 8 canale, VIL 0,8 V / VIH 1,4 V (7.1) |
| Rulări folosite / excluse | 4 / 9 (excluse = altă configurație) |
| Perioada | 2026-12-23T09:00:00 … 2026-12-23T10:30:00 |
| Profiluri rulate | complet |

## 1. Decizia

**RESPINS.** Cel puțin o cerință are un eșec observat; detaliile sunt în secțiunea 4.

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

Fire neverificate de testul bancului în vreuna dintre rulări: niciunul.

## 3. Lanțul de măsură

| ID | Condiție | Verdict | Detalii |
|---|---|---|---|
| INS-1 | Martorii analizorului (GND = 0, 3V3 = 1) sunt constanți | ✅ ACCEPTAT | 4 execuții trecute, în 4 rulări |
| INS-2 | Stimulul produce duratele cerute (± 0,5 ms) și săriturile cerute | ✅ ACCEPTAT | 16 execuții trecute, în 4 rulări |

## 4. Cerințele

| ID | Cerință | Oracol | Verdict | Detalii |
|---|---|---|---|---|
| CER-01 | O apăsare se numără o singură dată, cu sau fără sărituri; două apăsări separate se numără de două ori | stimul extern + raportul DUT-ului | ❌ RESPINS | intermitent (4 teste au și trecut, și picat); 4 eșecuri, primul: test_apasare_curata[300] |
| CER-02 | Impulsurile mai scurte de (PRAG − 1) · T = 20 ms nu se numără | stimul extern + raportul DUT-ului | ✅ ACCEPTAT | 8 execuții trecute, în 4 rulări |
| CER-03 | Apăsările de cel puțin PRAG · T = 30 ms se numără; între 20 și 30 ms, proporția e compatibilă cu PRAG = 3 | stimul extern + raportul DUT-ului (statistic) | ❌ RESPINS | intermitent (un test a și trecut, și picat); un eșec, primul: test_apasare_scurta_dar_sigura |
| CER-04 | Apăsarea se numără cât butonul e încă ținut, nu la eliberare | stimul extern + raportul DUT-ului | ❌ RESPINS | intermitent (un test a și trecut, și picat); un eșec, primul: test_numara_la_apasare_nu_la_eliberare |
| CER-05 | După reset: contorul pornește de la 0, iar comanda sarcinii nu are impulsuri | stimul extern + analizor | ✅ ACCEPTAT | 4 execuții trecute, în 4 rulări |
| CER-06 | LED-ul de pe GPIO5 urmează comanda | analizor (fir) | ✅ ACCEPTAT | 8 execuții trecute, în 4 rulări |
| CER-07 | PWM: f ± 1 %, D ± 2 % pe SIG, iar drena urmează comanda (± 3 %) | analizor (fir) | ✅ ACCEPTAT | 32 execuții trecute, în 4 rulări |
| CER-08 | Comutarea sarcinii: t_on ≤ 5 µs | analizor (fir) | ✅ ACCEPTAT | 4 execuții trecute, în 4 rulări |
| CER-09 | Curentul măsurat de placă e corect (± 8 %) și e confirmat pe fir | ADC intern + analizor | ✅ ACCEPTAT | 16 execuții trecute, în 4 rulări |
| CER-10 | Latența: răspuns ≤ 200 µs; comanda aplicată în cel mult o perioadă PWM + 150 µs | analizor (fir) | ⬜ NETESTAT | niciun test nu s-a executat (sărite: resursele lipseau în profilurile rulate) |

## 5. Măsurătorile (DUT)

| Test | Mărime | n | Media | s între rulări | u medie | Ultima |
|---|---|---|---|---|---|---|
| test_comutare | t_off_us | 4 | 0,3 µs | 0 µs | 0,005556 µs | 0,3 µs |
| test_comutare | t_on_us | 4 | 0,8938 µs | 0,002406 µs | 0,006874 µs | 0,8917 µs |
| test_meas_adc[100] | I_rel | 4 | 0,9948 | 0 | 0,037 | 0,9948 |
| test_pwm_pe_fir[25-1000-1000000.0] | D_sig | 4 | 0,25 | 0 | 0,0004082 | 0,25 |
| test_pwm_pe_fir[25-20000-4000000.0] | D_sig | 4 | 0,25 | 0 | 0,002041 | 0,25 |
| test_pwm_pe_fir[75-1000-1000000.0] | D_sig | 4 | 0,75 | 0 | 0,0004082 | 0,75 |
| test_pwm_pe_fir[75-20000-4000000.0] | D_sig | 4 | 0,75 | 0 | 0,002041 | 0,75 |
| test_zona_nedeterminata | proportie | 4 | 0,3625 | 0,1315 | 0,07906 | 0,475 |

## 6. Observații

- nicio derivă față de linia de bază.
- CER-01: test_apasare_curata[100] a trecut 3 ori și a picat o dată: posibil defect intermitent.
- CER-01: test_apasare_curata[300] a trecut 3 ori și a picat o dată: posibil defect intermitent.
- CER-01: test_apasare_cu_sarituri[6] a trecut 3 ori și a picat o dată: posibil defect intermitent.
- CER-01: test_doua_apasari[10-1] a trecut 3 ori și a picat o dată: posibil defect intermitent.
- CER-03: test_apasare_scurta_dar_sigura a trecut 3 ori și a picat o dată: posibil defect intermitent.
- CER-04: test_numara_la_apasare_nu_la_eliberare a trecut 3 ori și a picat o dată: posibil defect intermitent.

## 7. Limitări

- Pragurile analizorului (VIL 0,8 V / VIH 1,4 V) definesc momentul fronturilor; t_on nu e comparabil direct cu fișa tranzistorului (7.2).
- Debouncing-ul e verificat pentru PRAG = 3 și T = 10 ms; zona 20–30 ms e verificată statistic (alarmă falsă ~1 / 7 000 de rulări, 8.1).
- Latența maximă e raportată fără incertitudine și nu e comparată între rulări (8.2).
- Cerințe netestate: CER-10.
- Cerințe acceptate pe mai puțin de 3 rulări (dovadă slabă): niciuna.

## 8. Anexa: rulările

| Început | Profil | Trec | Pică | ERROR | Sărite |
|---|---|---|---|---|---|
| 2026-12-23T09:00:00 | complet | 30 | 2 | 0 | 2 |
| 2026-12-23T09:30:00 | complet | 31 | 1 | 0 | 2 |
| 2026-12-23T10:00:00 | complet | 30 | 2 | 0 | 2 |
| 2026-12-23T10:30:00 | complet | 31 | 1 | 0 | 2 |

Verificat de: ____________________    Data: ____________
