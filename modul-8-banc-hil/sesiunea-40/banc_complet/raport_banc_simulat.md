# Raportul de banc

13 rulări, între 2026-12-20T09:00:00 și 2026-12-23T11:00:00. Prag: 3 σ; linia de bază = primele 3 rulări ale fiecărui grup (configurație + placă DUT).

## Rulările

| # | început | DUT | STIM | firmware DUT / STIM | profil | amprentă | trec | pică | ERROR | sărite |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 2026-12-20T09:00:00 | S3-A | S3-B | dut-1.1 / stimuli-1.1 | complet | 55f92c56a1 | 32 | 0 | 0 | 2 |
| 2 | 2026-12-20T09:30:00 | S3-A | S3-B | dut-1.1 / stimuli-1.1 | complet | 55f92c56a1 | 32 | 0 | 0 | 2 |
| 3 | 2026-12-20T10:00:00 | S3-A | S3-B | dut-1.1 / stimuli-1.1 | complet | 55f92c56a1 | 32 | 0 | 0 | 2 |
| 4 | 2026-12-20T10:30:00 | S3-A | S3-B | dut-1.1 / stimuli-1.1 | latenta | 59162d3dc7 | 16 | 0 | 0 | 18 |
| 5 | 2026-12-20T11:00:00 | S3-B | S3-A | dut-1.1 / stimuli-1.1 | complet | 55f92c56a1 | 32 | 0 | 0 | 2 |
| 6 | 2026-12-21T09:00:00 | S3-A | S3-B | dut-1.1 / stimuli-1.1 | complet | 55f92c56a1 | 32 | 0 | 0 | 2 |
| 7 | 2026-12-22T09:00:00 | S3-A | S3-B | dut-1.1 / stimuli-1.1 | complet | 55f92c56a1 | 32 | 0 | 0 | 2 |
| 8 | 2026-12-22T09:30:00 | S3-A | S3-B | dut-1.1 / stimuli-1.1 | complet | 55f92c56a1 | 32 | 0 | 0 | 2 |
| 9 | 2026-12-23T09:00:00 | S3-A | S3-B | dut-1.2 / stimuli-1.1 | complet | 6df3f7083e | 30 | 2 | 0 | 2 |
| 10 | 2026-12-23T09:30:00 | S3-A | S3-B | dut-1.2 / stimuli-1.1 | complet | 6df3f7083e | 31 | 1 | 0 | 2 |
| 11 | 2026-12-23T10:00:00 | S3-A | S3-B | dut-1.2 / stimuli-1.1 | complet | 6df3f7083e | 30 | 2 | 0 | 2 |
| 12 | 2026-12-23T10:30:00 | S3-A | S3-B | dut-1.2 / stimuli-1.1 | complet | 6df3f7083e | 31 | 1 | 0 | 2 |
| 13 | 2026-12-23T11:00:00 | S3-A | S3-B | dut-1.1 / stimuli-1.1-tick | complet | a3c027d534 | 17 | 3 | 12 | 2 |

## 1. Derive față de linia de bază

44 comparații: 2 schimbate, 42 la fel, 0 fără incertitudine (nu se judecă).

| rulare | placă | test | mărime | bază | acum | diferență | prag |
|---|---|---|---|---|---|---|---|
| 2026-12-22T09:00:00 | S3-A (dut) | test_comutare | t_on_us | 0,9056 µs | 1,5 µs | 0,5944 µs | 0,02722 µs |
| 2026-12-22T09:30:00 | S3-A (dut) | test_comutare | t_on_us | 0,9056 µs | 1,504 µs | 0,5986 µs | 0,02722 µs |

## 2. Teste instabile (aceeași configurație și placă, rezultate diferite)

- test_apasare_curata[100]: a trecut de 3 ori, a picat de 1 ori din 4 (placa S3-A, amprenta 6df3f7083e)
- test_apasare_curata[300]: a trecut de 3 ori, a picat de 1 ori din 4 (placa S3-A, amprenta 6df3f7083e)
- test_apasare_cu_sarituri[6]: a trecut de 3 ori, a picat de 1 ori din 4 (placa S3-A, amprenta 6df3f7083e)
- test_apasare_scurta_dar_sigura: a trecut de 3 ori, a picat de 1 ori din 4 (placa S3-A, amprenta 6df3f7083e)
- test_doua_apasari[10-1]: a trecut de 3 ori, a picat de 1 ori din 4 (placa S3-A, amprenta 6df3f7083e)
- test_numara_la_apasare_nu_la_eliberare: a trecut de 3 ori, a picat de 1 ori din 4 (placa S3-A, amprenta 6df3f7083e)

## 3. Schimbări de rezultat între versiuni de firmware (aceeași placă, același profil)

- dut-1.1 → dut-1.2 (placa S3-A, profil complet): test_apasare_cu_sarituri[6]: passed → failed/passed
- dut-1.1 → dut-1.2 (placa S3-A, profil complet): test_apasare_curata[100]: passed → failed/passed
- dut-1.1 → dut-1.2 (placa S3-A, profil complet): test_apasare_curata[300]: passed → failed/passed
- dut-1.1 → dut-1.2 (placa S3-A, profil complet): test_apasare_scurta_dar_sigura: passed → failed/passed
- dut-1.1 → dut-1.2 (placa S3-A, profil complet): test_doua_apasari[10-1]: passed → failed/passed
- dut-1.1 → dut-1.2 (placa S3-A, profil complet): test_numara_la_apasare_nu_la_eliberare: passed → failed/passed

## 4. Comparația plăcilor (liniile de bază, aceeași configurație)

| rol | plăci | test | mărime | prima | a doua | prag | verdict |
|---|---|---|---|---|---|---|---|
| dut | S3-A / S3-B | test_zona_nedeterminata | proportie | 0,55 | 0,575 | 0,3031 | la_fel |
| dut | S3-A / S3-B | test_comutare | t_off_us | 0,3 µs | 0,3083 µs | 0,02257 µs | la_fel |
| dut | S3-A / S3-B | test_comutare | t_on_us | 0,9056 µs | 0,95 µs | 0,02753 µs | difera |
| dut | S3-A / S3-B | test_meas_adc[100] | I_rel | 0,9948 | 1,02 | 0,1282 | la_fel |
| dut | S3-A / S3-B | test_pwm_pe_fir[25-1000-1000000.0] | D_sig | 0,25 | 0,25 | 0,001414 | la_fel |
| dut | S3-A / S3-B | test_pwm_pe_fir[25-20000-4000000.0] | D_sig | 0,25 | 0,25 | 0,007071 | la_fel |
| dut | S3-A / S3-B | test_pwm_pe_fir[75-1000-1000000.0] | D_sig | 0,75 | 0,75 | 0,001414 | la_fel |
| dut | S3-A / S3-B | test_pwm_pe_fir[75-20000-4000000.0] | D_sig | 0,75 | 0,75 | 0,007071 | la_fel |
| stim | S3-A / S3-B | test_precizia_stimulului[100] | durata_ms | 100 ms | 100 ms | 0,02638 ms | la_fel |
| stim | S3-A / S3-B | test_precizia_stimulului[25] | durata_ms | 25,01 ms | 25 ms | 0,03711 ms | la_fel |
| stim | S3-A / S3-B | test_precizia_stimulului[5] | durata_ms | 4,988 ms | 4,999 ms | 0,03938 ms | la_fel |

## 5. Teste nerulate deloc, pe versiune de firmware DUT

- dut-1.1: toate testele s-au executat cel puțin o dată
- dut-1.2: test_latenta_comenzii[1000], test_latenta_comenzii[20000]
