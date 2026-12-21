# HIL Optical Phase Stabilizer

**Raspberry Pi 3B+ • Bosch BME280 (Qwiic I²C) • 20 kHz PWM & RC Filter • Python**

![Raspberry Pi](https://img.shields.io/badge/Hardware-Raspberry_Pi_3B%2B-C51A4A.svg)
![Sensor](https://img.shields.io/badge/Sensor-BME280_(I%C2%B2C_0x77)-red.svg)
![Python](https://img.shields.io/badge/Python-3.8%2B-green.svg)
![Status](https://img.shields.io/badge/Loop-20_Hz_PI-blue.svg)

---

A Hardware-in-the-Loop (HIL) phase stabilization test bench running on a Raspberry Pi 3 Model B+. Live temperature and barometric pressure readings from a Bosch BME280 feed a 20 Hz PI control loop that models 650 nm optical path drift (air refractive index and mirror-mount thermal expansion) and drives a filtered 0–3.3 V PWM signal representing a piezo actuator with modulo-2π sawtooth resets.

![As-Built Wiring Diagram](docs/wiring_diagram_as_built.png)

---

## Key Findings

* **Ambient Drift Run (37.45 s, 750 samples):** Under normal room drift (`ΔT = −0.0460 °C` to `−0.0112 °C`), the loop stayed `LOCKED` within `±0.12 rad` (`~λ/52`) for **99.87%** of samples (749/750) with **0.0168 rad RMS** residual error (0.0160 rad while locked) and no phase wraps.
* **Thermal Step Run (40.00 s, 801 samples):** With a deliberate thermal disturbance up to `+0.3553 °C`, the controller executed two clean modulo-2π sawtooth wraps at **11.65 s** and **20.55 s**, staying `LOCKED` for **86.52%** of samples (693/801) with **0.0849 rad RMS** overall and **0.0364 rad RMS** while locked.
* **Bench Diagnostics:** Using a parallel LED branch off the PWM node instead of loading `V_out` lets the red LED track actuator command level visually without changing the RC filter time constant (`τ = 10 ms`, `f_c ≈ 15.9 Hz`).

---

## Where the Data Comes From

* **Measured on Hardware:** Ambient temperature and barometric pressure read directly from the Bosch BME280 over I²C (bus 1, `0x77`) via a register-level `smbus2` driver, with real GPIO PWM output driving the RC filter and status LEDs.
* **Simulated in Loop:** Dry-air refractive index shifts (simplified Edlén equation at 650 nm), mount thermal expansion, a 0.4 Hz `0.03 rad` micro-vibration term, and the homodyne error detector (`sin(φ_res)`).
* **Engineering Assumptions:** `L_air = 0.15 m`, `L_mount = 0.05 m`, effective thermal expansion coefficient `α = 1.6×10⁻⁵ /°C`, and full-scale `0–3.3 V` mapped to a `2π` piezo stroke centered at `1.65 V`.

---

## As-Built Hardware & Wiring

The BME280 connects directly to Raspberry Pi Pins 1, 3, 5, and 9 through a SparkFun Qwiic SHIM and 4-wire Qwiic cable. No 3.3 V wire runs to the breadboard, so both `+` rails remain unused. Four extra loose jumper wires on the Pi header only hold the Qwiic SHIM in place mechanically and are not part of the circuit.

On the breadboard, Pin 12 (`GPIO 18`) enters a single PWM node that splits into **two parallel branches**: the unloaded RC filter (`R1 = 1 kΩ → V_out → C1 = 10 µF → GND`) and the PZT activity LED branch (`R3 = 330 Ω → LED → brown jumper → GND`). Both physical LEDs have clear domes; red and green denote their logical roles.

| Pin / Branch | Signal | Wire Color | Connection | Role |
| :--- | :--- | :--- | :--- | :--- |
| Pins 1, 3, 5, 9 | `3.3V · SDA · SCL · GND` | Qwiic cable | Qwiic SHIM → BME280 (`0x77`) | Direct I²C bus (no breadboard 3.3 V) |
| Pin 6 | `GND` | Black | Top `−` rail + black GND bridge | Common ground across both `−` rails |
| Pin 12 | `GPIO 18 (PWM0)` | Yellow | PWM node (parallel split) | 20 kHz PWM feeding `R1` and `R3` |
| Branch A | `V_out` (RC output) | Node | `R1 (1 kΩ) → V_out → C1 (10 µF) → GND` | Unloaded 0–3.3 V analog filter output |
| Branch B | PZT activity LED | Brown (cathode) | `R3 (330 Ω) → Red LED → − rail` | Brightness follows `V_cmd` |
| Pin 16 | `GPIO 23` | Blue | `R2 (330 Ω) → Green LED → − rail` | Solid = `LOCKED`, blinking = `TRACKING` / warning |

### Electrical Schematic & Lit Bench Reference

![Electrical Schematic](docs/electrical_schematic.png)

![Lit Bench Photo (Simulated LED Glow)](docs/wiring_diagram_as_built_lit.png)

*Original untouched bench photograph with simulated red (`#4`, PZT activity) and green (`#11`, Lock) LED glow composited directly inside the clear domes — zero moved wires, resistors, capacitor leads, or junction dots.*

<details>
<summary><strong>Additional Hardware Reference Views (GPIO Pinout, 22-Column Overview &amp; Original Annotated Photo)</strong></summary>

#### Raspberry Pi 3B+ 40-Pin Header Mapping
![Raspberry Pi 3B+ 40-Pin GPIO Pinout](docs/rpi_gpio_pinout.png)

#### Logical 22-Column Breadboard Overview
![Logical 22-Column System Overview](docs/overview_schematic.png)

#### Original Annotated Bench Photo (Unlit)
![Original Annotated As-Built Wiring Photo](docs/wiring_diagram_as_built_original.png)

</details>

### Documentation Files (`docs/`)

| File | Description |
| :--- | :--- |
| [`docs/wiring_diagram_as_built.png`](docs/wiring_diagram_as_built.png) / [`.svg`](docs/wiring_diagram_as_built.svg) | Main as-built vector wiring diagram (shown at top) |
| [`docs/electrical_schematic.png`](docs/electrical_schematic.png) / [`.svg`](docs/electrical_schematic.svg) | Layout-independent electrical schematic (shown above) |
| [`docs/wiring_diagram_as_built_lit.png`](docs/wiring_diagram_as_built_lit.png) | Bench photo with simulated LED glow overlaid on original wiring |
| [`docs/wiring_diagram_as_built_original.png`](docs/wiring_diagram_as_built_original.png) | Original unlit annotated bench photo (source of truth) |
| [`docs/rpi_gpio_pinout.png`](docs/rpi_gpio_pinout.png) | Raspberry Pi 3B+ 40-pin header mapping |
| [`docs/overview_schematic.png`](docs/overview_schematic.png) | Logical 22-column breadboard overview |
| [`docs/wiring_ascii_diagram.txt`](docs/wiring_ascii_diagram.txt) | Plain-text ASCII block diagram for terminals and docs |
| [`docs/pinout_bom.csv`](docs/pinout_bom.csv) | Machine-readable pinout and bill of materials table |
| [`docs/hil_experiment_results.png`](docs/hil_experiment_results.png) | 3-panel plot of the baseline ambient drift run (300 DPI) |
| [`docs/hil_thermal_step_results.png`](docs/hil_thermal_step_results.png) | 3-panel plot of the thermal step-response run (300 DPI) |

---

## Code & How to Run the Experiment

Both Python scripts live directly in the repository root:

* [`hil_phase_stabilizer.py`](hil_phase_stabilizer.py) — Hardware abstraction (`pigpio` 20 kHz hardware PWM with automatic `gpiozero` 2 kHz software fallback), register-level `BME280RegisterDriver` (`0x77`, Chip ID check `0x60`, NVM calibration trimming, NACK retry hold), Edlén optical drift model, and the 20 Hz monotonic-clock PI loop (`kp = 0.65`, `ki = 4.50`).
* [`plot_hil_telemetry.py`](plot_hil_telemetry.py) — Reads `hil_telemetry_log.csv` using headless Matplotlib (`Agg`) and saves a 3-panel, 300 DPI plot (`hil_experiment_results.png`).

### 1. Setup on Raspberry Pi OS

Enable I²C (`sudo raspi-config` → Interface Options → I2C), install dependencies, start `pigpiod`, and check that the BME280 appears at address `0x77`:

```bash
sudo apt update && sudo apt install -y python3-smbus python3-matplotlib pigpio python3-pigpio
pip3 install smbus2 gpiozero
sudo systemctl enable --now pigpiod
i2cdetect -y 1
```

### 2. Run the Closed-Loop Experiment

```bash
python3 hil_phase_stabilizer.py
```

On startup the script averages 10 readings (~0.9 s) to set the baseline `T0` and `P0`, starts PWM at **1.65 V** (50% duty cycle), prints status at 2 Hz, and writes every 20 Hz sample to `hil_telemetry_log.csv` in the repo root.

* **Baseline drift run:** Leave the sensor undisturbed on the bench for ~35–40 s. The green Lock LED should stay solid (`LOCKED`).
* **Thermal step run:** Gently warm the BME280 briefly (e.g., hand proximity or warm airflow) while logging. The red PZT activity LED brightness ramps with `V_cmd` and wraps modulo-2π every ~0.49 °C, while the green LED blinks during `TRACKING` or `THERMAL_WARN` (`|ΔT| ≥ 2.0 °C`).
* **Stop cleanly:** Press `Ctrl+C` (also handles `SIGHUP` / `SIGTERM` on SSH disconnect). The script closes the CSV file, resets PWM to `0 V`, and turns both LEDs off.

### 3. Generate the Telemetry Plot

```bash
python3 plot_hil_telemetry.py
```

This reads `hil_telemetry_log.csv` from the root folder and writes `hil_experiment_results.png` (300 DPI: `ΔT` & optical drift, `V_cmd` sawtooth wraps, residual error vs. `±0.12 rad` band). To re-plot one of the archived runs in [`data/`](data/), either copy it to the root as `hil_telemetry_log.csv` or change `LOG_FILE` at the top of `plot_hil_telemetry.py` (e.g., `LOG_FILE = "data/thermal_step_log.csv"`).

---

## Experimental Results & Telemetry Tables

![Baseline HIL Telemetry](docs/hil_experiment_results.png)
![Thermal Step Response](docs/hil_thermal_step_results.png)

Both plots above were generated directly from the raw 20 Hz CSV logs recorded during the bench runs:

* **Ambient Drift Log:** [`data/hil_telemetry_log.csv`](data/hil_telemetry_log.csv) — 750 rows (`0.000`–`37.450 s`), undisturbed room drift.
* **Thermal Step Log:** [`data/thermal_step_log.csv`](data/thermal_step_log.csv) — 801 rows (`0.000`–`40.000 s`), deliberate heating disturbance triggering two modulo-2π wraps at **11.65 s** and **20.55 s**.

### Run Summary

| Metric | Ambient Drift ([CSV](data/hil_telemetry_log.csv)) | Thermal Step ([CSV](data/thermal_step_log.csv)) |
| :--- | :---: | :---: |
| Samples / Duration | 750 / 37.45 s | 801 / 40.00 s |
| Temperature (`temp_c`) | `19.1915` – `19.2263 °C` (mean `19.2056 °C`) | `18.9429` – `19.3034 °C` (mean `19.0875 °C`) |
| Delta T (`delta_t_c`) | `−0.0460` – `−0.0112 °C` | `−0.0052` – `+0.3553 °C` |
| Pressure (`press_hpa`) | `1020.49` – `1020.56 hPa` | `1020.56` – `1020.64 hPa` |
| Optical Drift (`env_drift_rad`) | `−0.6232` – `−0.1361 rad` | `−0.0719` – `+4.5308 rad` |
| Command Voltage (`v_cmd_v`) | `1.3285` – `1.6500 V` | `0.0036` – `3.2773 V` |
| Lock Ratio (`status`) | **99.87%** (749 `LOCKED`, 1 `TRACKING`) | **86.52%** (693 `LOCKED`, 108 `TRACKING`) |
| Residual RMS (All / Locked) | `0.0168` / `0.0160 rad` | `0.0849` / `0.0364 rad` |
| Modulo-2π Wraps | 0 | 2 (at `11.65 s`, `20.55 s`) |

### CSV Column Schema

Both files share the same 8-column header:

| Column | Unit | Meaning |
| :--- | :---: | :--- |
| `time_s` | s | Elapsed monotonic loop time since start (`dt = 0.05 s`, 20 Hz) |
| `temp_c` | °C | Live temperature read from the Bosch BME280 (`0x77`) |
| `delta_t_c` | °C | Temperature offset relative to baseline `T0` (`temp_c − T0`) |
| `press_hpa` | hPa | Live barometric pressure read from the Bosch BME280 (`0x77`) |
| `env_drift_rad` | rad | Simulated optical phase drift (Edlén air model, mount expansion, 0.4 Hz vibration) |
| `v_cmd_v` | V | PI actuator command sent to PWM (`0–3.3 V`, centered at `1.65 V`, modulo-2π wrap) |
| `residual_rad` | rad | Uncompensated residual phase error after piezo correction |
| `status` | — | Loop state: `LOCKED` (`\|residual_rad\| < 0.12 rad`), `TRACKING`, or `THERMAL_WARN` (`\|ΔT\| ≥ 2.0 °C`) |

---

## Related Repositories

* **Hardware Telemetry Baseline (Raspberry Pi):** [bme280-telemetry-validator](https://github.com/GenaTab1993/bme280-telemetry-validator)
* **Quantum Metrology & Optical Control:** [quantum-metrology-open-systems](https://github.com/GenaTab1993/quantum-metrology-open-systems)
* **Capstone System Integration & ATP (Project 12):** [capstone-atp-validation](https://github.com/GenaTab1993/capstone-atp-validation)
* **Electro-Optical Circuit & Channel (Project 11):** [ltspice-electro-optical-transceiver](https://github.com/GenaTab1993/ltspice-electro-optical-transceiver)

For complete optical design reports, acceptance test procedure (ATP) logs, thermal wavefront analyses, and multi-system validation documentation across additional projects, view the full portfolio:
* **[Engineering Portfolio – Genady Tabachnik (Google Docs)](https://docs.google.com/document/d/1Tb6pgupiTu2QQavw6dolYQGQl6Y3FALmsouG02qJByU/edit?usp=drive_link)**

---

## Repository Structure

* [`hil_phase_stabilizer.py`](hil_phase_stabilizer.py) — Register-level BME280 driver, Edlén phase-drift model, PWM interface (`pigpio` with `gpiozero` fallback), and 20 Hz PI control loop.
* [`plot_hil_telemetry.py`](plot_hil_telemetry.py) — Headless Matplotlib (`Agg`) script producing 300 DPI 3-panel telemetry plots.
* `data/` — Raw 20 Hz telemetry logs: [`hil_telemetry_log.csv`](data/hil_telemetry_log.csv) (ambient drift, 750 rows) and [`thermal_step_log.csv`](data/thermal_step_log.csv) (thermal step response, 801 rows).
* [`docs/`](docs/) — All 12 hardware schematics (PNG/SVG), lit and original bench photos, GPIO pinout, 22-column overview, ASCII diagram, BOM CSV, and 300 DPI telemetry plots (indexed above).

---

## Known Limitations & Next Steps

* The optical error signal (`sin(φ_res)`) is simulated inside the loop rather than measured from a physical laser interferometer. Next step is replacing it with a real photodiode and 16-bit ADC (`ADS1115`) on the Pi.
* On newer Raspberry Pi OS kernels where `pigpiod` is unavailable, the script falls back automatically to `gpiozero` 2 kHz software PWM, which produces higher analog ripple after the RC filter.
* Loop gains (`Kp = 0.65`, `Ki = 4.50`) were tuned on the bench for slow thermal drift and a `±2.0 °C` warning limit; faster mechanical disturbances need higher bandwidth and feed-forward compensation.
* Next planned test compares this classical PI baseline directly against the differential PyTorch compensator in `quantum-metrology-open-systems` using `data/thermal_step_log.csv`.

## License

MIT License.
