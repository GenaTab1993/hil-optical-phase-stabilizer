import csv
import matplotlib
# Use non-interactive 'Agg' backend so plots render cleanly over headless SSH sessions
matplotlib.use("Agg")
import matplotlib.pyplot as plt

LOG_FILE = "hil_telemetry_log.csv"
OUT_IMAGE = "hil_experiment_results.png"
LOCK_TOL_RAD = 0.12


def generate_hil_plot():
    t_s, delta_t, drift_rad, v_cmd, res_rad = [], [], [], [], []

    # Load recorded closed-loop telemetry samples from CSV
    with open(LOG_FILE, mode="r", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            t_s.append(float(row["time_s"]))
            delta_t.append(float(row["delta_t_c"]))
            drift_rad.append(float(row["env_drift_rad"]))
            v_cmd.append(float(row["v_cmd_v"]))
            res_rad.append(float(row["residual_rad"]))

    if not t_s:
        print("Error: CSV file is empty.")
        return

    # Build a 3-panel publication-grade figure sharing a common time axis
    fig, (ax1, ax2, ax3) = plt.subplots(3, 1, figsize=(10, 8), sharex=True, dpi=300)
    fig.patch.set_facecolor("white")

    # Panel 1: Environmental disturbance (measured ΔT vs. open-loop optical phase drift)
    color_t, color_p = "#d9534f", "#1f4e79"
    ax1.set_title("Hardware-in-the-Loop (HIL) Optical Phase Stabilization — Live Telemetry", fontsize=12, fontweight="bold", pad=10)
    l1 = ax1.plot(t_s, delta_t, color=color_t, linewidth=1.6, label=r"$\Delta T$ (°C) — BME280")
    ax1.set_ylabel(r"$\Delta T$ (°C)", color=color_t, fontsize=10, fontweight="bold")
    ax1.tick_params(axis="y", labelcolor=color_t)
    ax1.grid(True, linestyle="--", alpha=0.4)

    ax1_twin = ax1.twinx()
    l2 = ax1_twin.plot(t_s, drift_rad, color=color_p, linestyle="--", linewidth=1.4, label="Optical Phase Drift (rad)")
    ax1_twin.set_ylabel("Phase Drift (rad)", color=color_p, fontsize=10, fontweight="bold")
    ax1_twin.tick_params(axis="y", labelcolor=color_p)

    # Combine legends from both y-axes into a single clean box
    lines = l1 + l2
    ax1.legend(lines, [l.get_label() for l in lines], loc="upper left", fontsize=8.5, framealpha=0.9)

    # Panel 2: PZT control voltage showing 0–3.3V sawtooth phase wrapping
    ax2.plot(t_s, v_cmd, color="#2e7d32", linewidth=1.6, label=r"PZT Command $V_{\mathrm{cmd}}$ (GPIO 18 PWM)")
    ax2.axhline(1.65, color="gray", linestyle=":", linewidth=1.1, label="Mid-Range Bias (1.65 V)")
    ax2.set_ylabel("PZT Voltage (V)", fontsize=10, fontweight="bold")
    ax2.set_ylim(-0.15, 3.45)
    ax2.grid(True, linestyle="--", alpha=0.4)
    ax2.legend(loc="upper left", fontsize=8.5, framealpha=0.9)

    # Panel 3: Closed-loop residual phase error bounded within the ±0.12 rad lock band
    ax3.plot(t_s, res_rad, color="#333333", linewidth=1.2, label=r"Residual Phase Error $\phi_{\mathrm{res}}$ (rad)")
    ax3.axhline(LOCK_TOL_RAD, color="#d9534f", linestyle="--", linewidth=1.0, label=rf"Lock Threshold ($\pm {LOCK_TOL_RAD}$ rad)")
    ax3.axhline(-LOCK_TOL_RAD, color="#d9534f", linestyle="--", linewidth=1.0)
    ax3.fill_between(t_s, -LOCK_TOL_RAD, LOCK_TOL_RAD, color="#2e7d32", alpha=0.1)
    ax3.set_ylabel("Residual Error (rad)", fontsize=10, fontweight="bold")
    ax3.set_xlabel("Time (seconds)", fontsize=10, fontweight="bold")
    ax3.grid(True, linestyle="--", alpha=0.4)
    ax3.legend(loc="upper left", fontsize=8.5, framealpha=0.9)

    plt.tight_layout()
    plt.savefig(OUT_IMAGE)
    print(f"Success: Plot saved to {OUT_IMAGE} ({len(t_s)} samples processed).")


if __name__ == "__main__":
    generate_hil_plot()
