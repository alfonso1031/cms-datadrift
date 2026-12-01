"""Create reproducible figures from the experiment data and metrics."""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


def create_figures(reference, clean_batches, altered_manifest, altered_dir, metrics, output_dir):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    mass_cases = [case for case in altered_manifest if case["type"] == "mass_shift"]
    figure, axis = plt.subplots(figsize=(9, 5.2), constrained_layout=True)
    axis.hist(pd.to_numeric(reference.M, errors="coerce").dropna(), bins=50, density=True,
              alpha=0.55, label="Referencia")
    if clean_batches:
        axis.hist(pd.to_numeric(clean_batches[0][1].M, errors="coerce").dropna(), bins=50, density=True,
                  histtype="step", linewidth=2, label="Evaluación limpia")
    shown_intensities = set()
    for case in mass_cases:
        if case["intensity"] in shown_intensities:
            continue
        shown_intensities.add(case["intensity"])
        path = Path(altered_dir) / case["file"]
        data = pd.read_csv(path)
        axis.hist(pd.to_numeric(data.M, errors="coerce").dropna(), bins=50, density=True,
                  histtype="step", linewidth=1.8,
                  label=f"Cambio sintético {case['intensity']:.0%}")
    axis.set(title="Distribución de masa invariante M", xlabel="M (GeV)", ylabel="Densidad")
    axis.legend()
    axis.grid(alpha=0.2)
    figure.savefig(output_dir / "distributions.png", dpi=160)
    plt.close(figure)

    names = ("rules", "statistical", "combined")
    labels = ("Reglas", "KS", "Combinado")
    sensitivities = [metrics["overall"][name]["sensitivity"] or 0 for name in names]
    false_alarms = [metrics["overall"][name]["false_alarm_rate"] or 0 for name in names]
    x = np.arange(len(names))
    figure, axis = plt.subplots(figsize=(8.5, 5), constrained_layout=True)
    axis.bar(x - 0.18, sensitivities, width=0.36, label="Sensibilidad")
    axis.bar(x + 0.18, false_alarms, width=0.36, label="Tasa de falsas alarmas")
    axis.set(title="Comparación de resultados por método", ylabel="Proporción", ylim=(0, 1),
             xticks=x, xticklabels=labels)
    axis.grid(axis="y", alpha=0.2)
    axis.legend()
    figure.savefig(output_dir / "detection_metrics.png", dpi=160)
    plt.close(figure)
