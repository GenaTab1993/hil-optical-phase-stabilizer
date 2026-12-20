import time
import math
import struct
import signal
import sys
import csv

# --- Hardware & Pinout Configuration ---
I2C_BUS = 1
BME280_ADDR = 0x77
PIN_PZT_PWM = 18        # Pin 12: Drives RC low-pass filter (1kΩ + 10µF) for simulated PZT voltage
PIN_LOCK_LED = 23       # Pin 16: Status indicator (solid = locked, blinking = tracking)
V_MAX = 3.3             # Full-scale GPIO voltage, mapped to a 2π optical phase stroke
LOG_FILE = "hil_telemetry_log.csv"

# --- Optical Bench & Interferometer Constants (650 nm Laser) ---
WAVELENGTH_M = 650.0e-9
AIR_CAVITY_L = 0.15             # 15 cm optical path difference in open air
MOUNT_EFF_L = 0.05              # 5 cm effective length of mirror mounts
ALPHA_THERMAL = 1.6e-5          # Effective thermal expansion coefficient (1/°C)
THERMAL_LIMIT_C = 2.0           # Safety threshold for excessive thermal drift (°C)
LOCK_TOLERANCE_RAD = 0.12       # Residual phase error threshold for "LOCKED" state (~λ/52)


class HardwareInterface:
    """
    Abstracts GPIO and PWM control across Raspberry Pi OS versions.
    Prefers hardware-timed 20 kHz PWM via pigpio for minimal analog ripple after the RC filter,
    and falls back to gpiozero (2 kHz software PWM) on newer kernels like Debian Trixie.
    """
    def __init__(self, pwm_pin, led_pin):
        self.pwm_pin = pwm_pin
        self.led_pin = led_pin
        self.mode = None

        try:
            import pigpio
            pi = pigpio.pi()
            if pi.connected:
                self.pi = pi
                self.pi.set_mode(led_pin, pigpio.OUTPUT)
                # Start at 50% duty cycle (1.65 V bias) so the PZT sits mid-range
                self.pi.hardware_PWM(pwm_pin, 20000, 500000)
                self.mode = "pigpio (Hardware PWM 20kHz)"
                return
            else:
                pi.stop()
                print("[WARNING] pigpiod daemon not running. Falling back to gpiozero...")
        except Exception:
            pass

        from gpiozero import PWMOutputDevice, DigitalOutputDevice
        self.pwm = PWMOutputDevice(pwm_pin, frequency=2000, initial_value=0.5)
        self.led = DigitalOutputDevice(led_pin, initial_value=False)
        self.mode = "gpiozero (Software PWM 2kHz)"

    def set_pzt_voltage(self, voltage: float) -> float:
        # Clamp command within safe 0–3.3V logic rails before converting to duty cycle
        v_cmd = max(0.0, min(V_MAX, voltage))
        duty_ratio = v_cmd / V_MAX
        if self.mode.startswith("pigpio"):
            self.pi.hardware_PWM(self.pwm_pin, 20000, int(duty_ratio * 1_000_000))
        else:
            self.pwm.value = duty_ratio
        return v_cmd

    def set_led(self, state: bool) -> None:
        if self.mode.startswith("pigpio"):
            self.pi.write(self.led_pin, 1 if state else 0)
        else:
            if state:
                self.led.on()
            else:
                self.led.off()

    def cleanup(self) -> None:
        # Always zero out actuator voltage and indicators on exit so hardware isn't left energized
        self.set_pzt_voltage(0.0)
        self.set_led(False)
        if self.mode.startswith("pigpio"):
            self.pi.hardware_PWM(self.pwm_pin, 0, 0)
            self.pi.stop()
        else:
            self.pwm.close()
            self.led.close()


class BME280RegisterDriver:
    """
    Direct register-level I2C driver for the Bosch BME280.
    Keeps the last valid sample on transient I2C bus glitches so the control loop never stalls.
    """
    def __init__(self, bus_num=1, addr=0x77):
        import smbus2 as smbus
        self.bus = smbus.SMBus(bus_num)
        self.addr = addr
        self.last_t = None
        self.last_p = None
        self.i2c_errors = 0

        # Soft reset and verify silicon Chip ID (0x60 for BME280)
        self.bus.write_byte_data(self.addr, 0xE0, 0xB6)
        time.sleep(0.05)

        chip_id = self.bus.read_byte_data(self.addr, 0xD0)
        if chip_id != 0x60:
            raise RuntimeError(f"Unexpected Chip ID: 0x{chip_id:02X}")

        # Load factory calibration trimming parameters from non-volatile memory
        calib = self.bus.read_i2c_block_data(self.addr, 0x88, 24)
        self.dig_T1, self.dig_T2, self.dig_T3 = struct.unpack("<Hhh", bytes(calib[0:6]))
        self.dig_P1, self.dig_P2, self.dig_P3, self.dig_P4, self.dig_P5, \
            self.dig_P6, self.dig_P7, self.dig_P8, self.dig_P9 = struct.unpack("<Hhhhhhhhh", bytes(calib[6:24]))

        # Configure sensor: 62.5 ms standby, IIR filter coeff = 4, x4 oversampling in Normal mode
        self.bus.write_byte_data(self.addr, 0xF5, 0x28)
        self.bus.write_byte_data(self.addr, 0xF2, 0x01)
        self.bus.write_byte_data(self.addr, 0xF4, 0x6F)
        time.sleep(0.25)

    def read_temp_pressure(self):
        try:
            data = self.bus.read_i2c_block_data(self.addr, 0xF7, 6)
        except OSError:
            # Hold last valid reading if a momentary I2C NACK occurs
            self.i2c_errors += 1
            if self.last_t is not None:
                return self.last_t, self.last_p
            raise

        adc_P = (data[0] << 12) | (data[1] << 4) | (data[2] >> 4)
        adc_T = (data[3] << 12) | (data[4] << 4) | (data[5] >> 4)

        if (adc_T == 0x80000 or adc_P == 0x80000) and self.last_t is not None:
            return self.last_t, self.last_p

        # Bosch datasheet floating-point compensation formulas for temperature and pressure
        var1 = (adc_T / 16384.0 - self.dig_T1 / 1024.0) * self.dig_T2
        var2 = ((adc_T / 131072.0 - self.dig_T1 / 8192.0) ** 2) * self.dig_T3
        t_fine_f = var1 + var2
        temp_c = t_fine_f / 5120.0
        t_fine = int(t_fine_f)

        v1 = t_fine - 128000
        v2 = v1 * v1 * self.dig_P6
        v2 = v2 + ((v1 * self.dig_P5) << 17)
        v2 = v2 + (self.dig_P4 << 35)
        v1 = ((v1 * v1 * self.dig_P3) >> 8) + ((v1 * self.dig_P2) << 12)
        v1 = (((1 << 47) + v1) * self.dig_P1) >> 33
        if v1 == 0:
            press_hpa = 0.0
        else:
            p = 1048576 - adc_P
            p = (((p << 31) - v2) * 3125) // v1
            v1 = (self.dig_P9 * (p >> 13) * (p >> 13)) >> 25
            v2 = (self.dig_P8 * p) >> 19
            press_hpa = (((p + v1 + v2) >> 8) + (self.dig_P7 << 4)) / 25600.0

        self.last_t, self.last_p = temp_c, press_hpa
        return temp_c, press_hpa
def air_refractive_index_edlen(temp_c: float, press_hpa: float) -> float:
    """Simplified Edlén equation for the refractive index of dry air at 650 nm."""
    return 1.0 + 2.765e-4 * (press_hpa / 1013.25) * (288.15 / (temp_c + 273.15))


def compute_optical_phase_drift(t_curr: float, p_curr: float, t0: float, p0: float, t_elapsed: float) -> float:
    """
    Translates live environmental telemetry into open-loop optical phase drift (rad):
      1. Optical path length shift from air refractive index changes (Edlén).
      2. Thermal expansion of the optical mirror mounts.
      3. Low-amplitude ambient table vibration (0.4 Hz) for continuous disturbance rejection.
    """
    delta_n = air_refractive_index_edlen(t_curr, p_curr) - air_refractive_index_edlen(t0, p0)
    delta_t = t_curr - t0
    phase_air = (4.0 * math.pi / WAVELENGTH_M) * (AIR_CAVITY_L * delta_n)
    phase_mech = (4.0 * math.pi / WAVELENGTH_M) * (MOUNT_EFF_L * ALPHA_THERMAL * delta_t)
    micro_vib = 0.03 * math.sin(2.0 * math.pi * 0.4 * t_elapsed)
    return phase_air + phase_mech + micro_vib


def _handle_exit_signal(signum, frame):
    sys.exit(0)


def run_closed_loop_hil():
    # Catch SSH disconnects (SIGHUP) or kill signals so finally: always resets GPIO safely
    signal.signal(signal.SIGHUP, _handle_exit_signal)
    signal.signal(signal.SIGTERM, _handle_exit_signal)

    sensor = BME280RegisterDriver(I2C_BUS, BME280_ADDR)
    hw = None
    csv_file = None

    try:
        hw = HardwareInterface(PIN_PZT_PWM, PIN_LOCK_LED)

        # Average 10 initial readings (~0.9 s) to establish a stable thermal & pressure baseline
        t_samples, p_samples = [], []
        for _ in range(10):
            t_s, p_s = sensor.read_temp_pressure()
            t_samples.append(t_s)
            p_samples.append(p_s)
            time.sleep(0.09)
        t0 = sum(t_samples) / len(t_samples)
        p0 = sum(p_samples) / len(p_samples)

        csv_file = open(LOG_FILE, mode="w", newline="")
        writer = csv.writer(csv_file)
        writer.writerow(["time_s", "temp_c", "delta_t_c", "press_hpa", "env_drift_rad", "v_cmd_v", "residual_rad", "status"])

        # PI controller gains tuned for a 20 Hz control loop (dt = 50 ms)
        dt = 0.05
        kp = 0.65
        ki = 4.50
        integral_term = 0.0
        u_control = 0.0

        t_start = time.monotonic()
        next_tick = t_start
        last_print = t_start

        print(f"=== Closed-Loop HIL Optical Phase Stabilizer v5 ({hw.mode}) ===")
        print(f"Baseline: T0 = {t0:.4f} °C | P0 = {p0:.2f} hPa | Logging to: {LOG_FILE}")
        print("Resting point: v_cmd = 1.65 V. Sawtooth wrap every ~0.49°C. Press Ctrl+C to stop.\n")

        while True:
            now = time.monotonic()
            t_elapsed = now - t_start

            # 1. Measure real environment and compute optical phase disturbance
            t_curr, p_curr = sensor.read_temp_pressure()
            delta_t = t_curr - t0
            env_drift = compute_optical_phase_drift(t_curr, p_curr, t0, p0, t_elapsed)

            # 2. Wrap PZT control phase modulo 2π (sawtooth reset) to avoid rail saturation
            pzt_phase = (math.pi + u_control) % (2.0 * math.pi)
            v_cmd = hw.set_pzt_voltage((pzt_phase / (2.0 * math.pi)) * V_MAX)

            # 3. Simulate balanced homodyne photodetector error signal: sin(φ_residual)
            residual_phase = (u_control - env_drift + math.pi) % (2.0 * math.pi) - math.pi
            pd_error_signal = math.sin(residual_phase)

            # 4. Update PI controller with anti-windup clamping on the integrator
            integral_term = max(-25.0, min(25.0, integral_term - pd_error_signal * dt))
            u_control = (-kp * pd_error_signal) + (ki * integral_term)

            # 5. Evaluate lock status and drive status LED
            thermal_ok = abs(delta_t) < THERMAL_LIMIT_C
            phase_locked = abs(residual_phase) < LOCK_TOLERANCE_RAD

            if thermal_ok and phase_locked:
                hw.set_led(True)
                status = "LOCKED"
            else:
                hw.set_led(int(t_elapsed * 6) % 2 == 0)
                status = "THERMAL_WARN" if not thermal_ok else "TRACKING"

            writer.writerow([
                f"{t_elapsed:.3f}", f"{t_curr:.4f}", f"{delta_t:.4f}",
                f"{p_curr:.2f}", f"{env_drift:.4f}", f"{v_cmd:.4f}",
                f"{residual_phase:.4f}", status
            ])

            # Throttle terminal output to 2 Hz so console I/O never jitters the 20 Hz loop
            if now - last_print >= 0.5:
                print(
                    f"T={t_curr:7.4f}°C (ΔT={delta_t:+6.3f}°C) | P={p_curr:6.1f}hPa | "
                    f"Drift={env_drift:+6.2f}rad | v_cmd={v_cmd:4.2f}V | "
                    f"Err={residual_phase:+5.3f}rad | {status}"
                )
                last_print = now

            # Deterministic loop timing using monotonic clock to prevent cumulative sample drift
            next_tick += dt
            now_after = time.monotonic()
            if next_tick < now_after - dt:
                next_tick = now_after
            sleep_time = next_tick - now_after
            if sleep_time > 0:
                time.sleep(sleep_time)

    except (KeyboardInterrupt, SystemExit):
        print(f"\nStopping controller... Telemetry saved to {LOG_FILE} (I2C retries: {sensor.i2c_errors}).")
    finally:
        if csv_file is not None:
            csv_file.close()
        if hw is not None:
            hw.cleanup()
        print("Clean shutdown complete.")


if __name__ == "__main__":
    run_closed_loop_hil()
