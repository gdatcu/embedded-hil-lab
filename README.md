# Laboratorul Embedded & HIL — codul cursului

[![Firmware & teste de logică](https://github.com/gdatcu/embedded-hil-lab/actions/workflows/firmware.yml/badge.svg)](https://github.com/gdatcu/embedded-hil-lab/actions/workflows/firmware.yml)

Codul sursă pentru cursul gratuit **[Laboratorul Embedded & HIL](https://qualiadept.eu/ro/sessions/embedded-hil/syllabus)** de pe QualiAdept: firmware ESP-IDF pentru ESP32-S3 N16R8, scripturi Python și suite pytest + pyserial care testează placa pe un banc HIL (hardware-in-the-loop).

Fiecare folder corespunde unei sesiuni din curs. Lecția explică fiecare linie de cod, de ce e acolo și ce test o verifică.

## Ce găsești unde

| Sesiune | Capitol | Folder | Proiecte |
|---|---|---|---|
| [Sesiunea 23](https://qualiadept.eu/ro/sessions/embedded-hil/session-23) | 3.5 — Practic: ESP32-S3 pe breadboard, alimentarea și primul circuit măsurat | [`modul-3-prototipare/sesiunea-23`](modul-3-prototipare/sesiunea-23) | `predictii_montaj.py` |
| [Sesiunea 24](https://qualiadept.eu/ro/sessions/embedded-hil/session-24) | 4.1 — Cipul, modulul și placa: ce e fizic pe ESP32-S3 N16R8 | [`modul-4-esp32-s3/sesiunea-24`](modul-4-esp32-s3/sesiunea-24) | `porturi_seriale.py` |
| [Sesiunea 25](https://qualiadept.eu/ro/sessions/embedded-hil/session-25) | 4.2 — Uneltele: ESP-IDF în VS Code și primul program | [`modul-4-esp32-s3/sesiunea-25`](modul-4-esp32-s3/sesiunea-25) | `blink_gpio5` |
| [Sesiunea 26](https://qualiadept.eu/ro/sessions/embedded-hil/session-26) | 4.3 — GPIO din firmware: butonul, pull-up-ul intern, vibrația contactelor și întreruperile | [`modul-4-esp32-s3/sesiunea-26`](modul-4-esp32-s3/sesiunea-26) | `buton_gpio6` |
| [Sesiunea 27](https://qualiadept.eu/ro/sessions/embedded-hil/session-27) | 4.4 — ADC din firmware: citirea TP4, zgomotul, medierea și calibrarea | [`modul-4-esp32-s3/sesiunea-27`](modul-4-esp32-s3/sesiunea-27) | `adc_gpio4` |
| [Sesiunea 28](https://qualiadept.eu/ro/sessions/embedded-hil/session-28) | 4.5 — Comunicarea serială și primul test automat: pytest + pyserial | [`modul-4-esp32-s3/sesiunea-28`](modul-4-esp32-s3/sesiunea-28) | `banc_cmd` |
| [Sesiunea 29](https://qualiadept.eu/ro/sessions/embedded-hil/session-29) | 4.6 — Practic: montajul condus de firmware, verificat automat, cu raport | [`modul-4-esp32-s3/sesiunea-29`](modul-4-esp32-s3/sesiunea-29) | `teste` |
| [Sesiunea 31](https://qualiadept.eu/ro/sessions/embedded-hil/session-31) | 5.2 — Dinamica și limitele convertorului; comparația cu alte tipuri | [`modul-5-convertor-nivel/sesiunea-31`](modul-5-convertor-nivel/sesiunea-31) | `generator_ledc` |
| [Sesiunea 32](https://qualiadept.eu/ro/sessions/embedded-hil/session-32) | 5.3 — Practic: bucla prin convertor, condusă de firmware și verificată automat | [`modul-5-convertor-nivel/sesiunea-32`](modul-5-convertor-nivel/sesiunea-32) | `bucla_convertor` |
| [Sesiunea 34](https://qualiadept.eu/ro/sessions/embedded-hil/session-34) | 6.2 — Sarcini reale: PWM, comutare, sarcini inductive și sursa separată | [`modul-6-mosfet/sesiunea-34`](modul-6-mosfet/sesiunea-34) | `pwm_sarcina` |
| [Sesiunea 35](https://qualiadept.eu/ro/sessions/embedded-hil/session-35) | 6.3 — Practic: sarcina comandată de firmware și verificată automat | [`modul-6-mosfet/sesiunea-35`](modul-6-mosfet/sesiunea-35) | `sarcina_hil` |
| [Sesiunea 36](https://qualiadept.eu/ro/sessions/embedded-hil/session-36) | 7.1 — Analizorul logic: eșantionarea, Nyquist, pragurile, masa și prima captură | [`modul-7-analizor-logic/sesiunea-36`](modul-7-analizor-logic/sesiunea-36) | `analiza_captura` |
| [Sesiunea 37](https://qualiadept.eu/ro/sessions/embedded-hil/session-37) | 7.2 — Capturi automate: sigrok-cli din Python, decodoare și timpi cu incertitudine | [`modul-7-analizor-logic/sesiunea-37`](modul-7-analizor-logic/sesiunea-37) | `captura_auto` |
| [Sesiunea 38](https://qualiadept.eu/ro/sessions/embedded-hil/session-38) | 7.3 — Practic: analizorul ca oracol automat în pytest | [`modul-7-analizor-logic/sesiunea-38`](modul-7-analizor-logic/sesiunea-38) | `oracol_hil` |
| [Sesiunea 39](https://qualiadept.eu/ro/sessions/embedded-hil/session-39) | 8.1 — A doua placă: generatorul de stimuli și testul bancului | [`modul-8-banc-hil/sesiunea-39`](modul-8-banc-hil/sesiunea-39) | `hil_banc` |
| [Sesiunea 40](https://qualiadept.eu/ro/sessions/embedded-hil/session-40) | 8.2 — Orchestrarea: o singură suită pentru tot bancul și raportul care compară rulări | [`modul-8-banc-hil/sesiunea-40`](modul-8-banc-hil/sesiunea-40) | `banc_complet` |

Sesiunea 41 (sesiunea de banc, Lab Note-ul și decizia) continuă proiectul `banc_complet` din Sesiunea 40.

## De ce ai nevoie

- **Placa:** ESP32-S3 N16R8 (DevKitC-1 sau compatibilă). Din Modulul 8 ai nevoie de două plăci.
- **Firmware:** [ESP-IDF](https://docs.espressif.com/projects/esp-idf/) v6.x, instalat cu EIM, plus extensia ESP-IDF pentru VS Code (Sesiunea 25).
- **Teste:** Python 3.10+, `pip install pytest pyserial`.
- **Analizorul logic (Modulul 7+):** `sigrok-cli` (PulseView/sigrok) și un analizor compatibil fx2lafw.

## Cum rulezi

Firmware (din folderul proiectului, de exemplu `modul-4-esp32-s3/sesiunea-25/blink_gpio5`):

```bash
idf.py set-target esp32s3
idf.py build flash monitor
```

Teste (din folderul `teste`, cu placa conectată):

```bash
pip install pytest pyserial
pytest -v
```

Portul serial și setările bancului sunt în fișierele `banc*.json`; fiecare sesiune spune ce trebuie completat.

## Arhive ZIP

Tot depozitul: butonul **Code → Download ZIP** sau [main.zip](https://github.com/gdatcu/embedded-hil-lab/archive/refs/heads/main.zip). Arhive pe sesiune, cu doar proiectele acelei sesiuni, sunt în folderul [`arhive/`](arhive).

## Ediția beta: ce înseamnă

Cursul e scris și verificat pe documentație (fișe tehnice, manuale), iar logica testelor a fost verificată pe simulări (plăci și instrumente simulate, de tipul `FakePlaca` / `banc_fals`).

**Ce verifică automat GitHub Actions la fiecare modificare** ([`firmware.yml`](.github/workflows/firmware.yml)):

- toate cele 13 proiecte de firmware se compilează pentru `esp32s3` cu ESP-IDF **v6.1.1**, în containerul oficial `espressif/idf:v6.1.1` (aceeași versiune ca în Sesiunea 25);
- binarele rezultate (bootloader, tabela de partiții, aplicația și `flasher_args.json`) se descarcă din pagina rulării, la **Artifacts**, timp de 30 de zile;
- toate scripturile Python trec de verificarea de sintaxă, iar testele de logică din `modul-8-banc-hil/sesiunea-40/banc_complet/logica` (fără placă) trec.

**Ce nu poate verifica CI:** comportamentul pe placa reală. Firmware-ul compilează, dar nu a fost încă rulat integral pe hardware; suitele pytest care vorbesc cu placa (`teste/`) rulează doar pe banc. Pe măsură ce montajele sunt rulate, codul se actualizează aici. Dacă găsești un test care nu se potrivește cu placa ta, deschide un issue.

## Licență

© George Datcu, QualiAdept. Codul e oferit pentru învățare, împreună cu cursul.
