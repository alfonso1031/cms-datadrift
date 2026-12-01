"""Explainable rule and two-sample KS detectors with clean-only calibration."""
import hashlib

import numpy as np
import pandas as pd
from scipy.stats import ks_2samp

MEASUREMENTS = ("M", "pt1", "pt2")
IDENTIFIERS = ("Run", "Event")
REQUIRED = IDENTIFIERS + MEASUREMENTS


def _numeric(series):
    return pd.to_numeric(series, errors="coerce").to_numpy(dtype=float)


def _finite_values(series):
    values = _numeric(series)
    return values[np.isfinite(values)]


def _sample(values, size, seed):
    values = np.asarray(values, dtype=float)
    if len(values) > size:
        rng = np.random.default_rng(seed)
        values = values[rng.choice(len(values), size=size, replace=False)]
    return values


def _seed(base, case_id, variable):
    digest = hashlib.sha256(f"{base}:{case_id}:{variable}".encode()).digest()
    return int.from_bytes(digest[:8], "big")


def _quality(frame):
    missing = sum(int(frame[name].isna().sum()) for name in MEASUREMENTS if name in frame)
    denominator = max(1, len(frame) * len([name for name in MEASUREMENTS if name in frame]))
    duplicate_rows = int(frame.duplicated(list(IDENTIFIERS), keep="first").sum()) if set(IDENTIFIERS).issubset(frame.columns) else 0
    negative = 0
    invalid = 0
    nonfinite = 0
    for name in MEASUREMENTS:
        if name not in frame:
            continue
        raw = frame[name]
        numeric = pd.to_numeric(raw, errors="coerce")
        invalid += int((raw.notna() & numeric.isna()).sum())
        values = numeric.to_numpy(dtype=float)
        nonfinite += int((~np.isfinite(values) & ~np.isnan(values)).sum())
        negative += int((np.isfinite(values) & (values < 0)).sum())
    return {"missing_count": missing, "missing_rate": missing / denominator,
            "duplicate_rows": duplicate_rows, "duplicate_rate": duplicate_rows / max(1, len(frame)),
            "negative_count": negative, "invalid_numeric_count": invalid, "nonfinite_count": nonfinite}


def calibrate_detectors(reference, calibration_batches, seed=2027, variables=("M", "pt1"), sample_size=1600):
    """Fix thresholds from reference-vs-clean comparisons before evaluation."""
    if len(calibration_batches) < 1:
        raise ValueError("At least one clean calibration batch is required")
    rules = [_quality(batch) for batch in calibration_batches]
    statistical = {}
    for variable in variables:
        if variable not in reference:
            raise ValueError(f"Reference is missing statistical variable {variable}")
        ref_values = _finite_values(reference[variable])
        ds = []
        sizes = []
        for index, batch in enumerate(calibration_batches):
            values = _finite_values(batch[variable])
            if len(values) < 2 or len(ref_values) < 2:
                continue
            values = _sample(values, sample_size, seed + index)
            d = float(ks_2samp(ref_values, values, method="auto").statistic)
            ds.append(d)
            sizes.append(len(values))
        if not ds:
            raise ValueError(f"No valid clean calibration comparisons for {variable}")
        statistical[variable] = {"threshold": max(ds), "method": "maximum_clean_calibration_D",
                                 "calibration_D": ds, "reference_n": len(ref_values),
                                 "calibration_batch_n": sizes, "sample_size_limit": sample_size}
    return {"seed": seed, "variables": list(variables),
            "rules": {"missing_rate_threshold": max(item["missing_rate"] for item in rules),
                      "duplicate_rate_threshold": max(item["duplicate_rate"] for item in rules),
                      "calibration_batches": rules, "method": "maximum_clean_calibration_rate"},
            "statistical": statistical}


def analyze_batch(frame, reference, thresholds, case_id, seed=2027, variables=("M", "pt1"), sample_size=1600):
    """Return decisions and reasons without consuming ground-truth labels."""
    missing_columns = [name for name in REQUIRED if name not in frame]
    if missing_columns:
        return {"case_id": case_id, "decisions": {"rules": True, "statistical": None, "combined": True},
                "rule_reasons": ["missing_columns:" + ",".join(missing_columns)], "quality": {}, "statistics": {}}
    quality = _quality(frame)
    reasons = []
    rule_limits = thresholds["rules"]
    if quality["missing_rate"] > rule_limits["missing_rate_threshold"]:
        reasons.append("missing_values_above_clean_threshold")
    if quality["duplicate_rate"] > rule_limits["duplicate_rate_threshold"]:
        reasons.append("duplicate_rows_above_clean_threshold")
    for key in ("negative_count", "invalid_numeric_count", "nonfinite_count"):
        if quality[key]:
            reasons.append(f"{key}:{quality[key]}")
    rule_alert = bool(reasons)
    statistics = {}
    alerts = []
    unavailable = []
    for variable in variables:
        ref = _finite_values(reference[variable])
        sample = _finite_values(frame[variable])
        chosen = _sample(sample, sample_size, _seed(seed, case_id, variable))
        threshold = thresholds["statistical"][variable]["threshold"]
        if len(ref) < 2 or len(chosen) < 2:
            statistics[variable] = {"D": None, "threshold": threshold, "reference_n": len(ref),
                                    "sample_n": len(chosen), "alert": None}
            unavailable.append(variable)
            continue
        d = float(ks_2samp(ref, chosen, method="auto").statistic)
        alert = d > threshold
        statistics[variable] = {"D": d, "threshold": threshold, "reference_n": len(ref),
                                "sample_n": len(chosen), "alert": alert}
        alerts.append(alert)
    stat_decision = True if any(alerts) else (False if not unavailable and alerts else None)
    combined = True if rule_alert or stat_decision is True else (False if stat_decision is False else None)
    return {"case_id": case_id, "decisions": {"rules": rule_alert, "statistical": stat_decision,
                                                "combined": combined},
            "rule_reasons": reasons, "quality": quality, "statistics": statistics,
            "statistical_unavailable": unavailable}
