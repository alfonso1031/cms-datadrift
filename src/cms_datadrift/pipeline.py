"""End-to-end, seeded experiment runner."""
import hashlib
import importlib.metadata
import json
import platform
from pathlib import Path

import pandas as pd
import numpy as np

from .detectors import analyze_batch, calibrate_detectors
from .evaluation import compute_metrics
from .plots import create_figures
from .scenarios import generate_altered_cases
from .split import make_batches, split_by_event
from .validator import inspect_csv


def _hash_file(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _write_json(path, value):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")


def reference_statistics(reference, source_sha256):
    """Summarize the unaltered reference before calibrating any detector."""
    row_count = len(reference)
    if not row_count:
        raise ValueError("Cannot summarize an empty reference")
    duplicates = int(reference.duplicated(["Run", "Event"], keep="first").sum())
    columns = {}
    for name in ("M", "pt1", "pt2"):
        raw = reference[name]
        missing = int(raw.isna().sum())
        numeric = pd.to_numeric(raw, errors="coerce")
        invalid = int((raw.notna() & numeric.isna()).sum())
        values = numeric.to_numpy(dtype=float)
        finite = values[np.isfinite(values)]
        columns[name] = {
            "missing_count": missing, "missing_rate": missing / row_count,
            "invalid_numeric_count": invalid,
            "nonfinite_count": int((~np.isfinite(values) & ~np.isnan(values)).sum()),
            "finite_count": len(finite),
            "mean": float(np.mean(finite)) if len(finite) else None,
            "median": float(np.median(finite)) if len(finite) else None,
            "minimum": float(np.min(finite)) if len(finite) else None,
            "maximum": float(np.max(finite)) if len(finite) else None,
            "q25": float(np.quantile(finite, 0.25)) if len(finite) else None,
            "q75": float(np.quantile(finite, 0.75)) if len(finite) else None,
        }
    return {"source_sha256": source_sha256, "row_count": row_count,
            "duplicate_run_event_rows": duplicates, "duplicate_rate": duplicates / row_count,
            "columns": columns}


def run_experiment(csv_path, output_dir="results/current", data_dir="data", config=None):
    """Run inspection, event-safe splits, scenarios, clean calibration and evaluation."""
    config = config or {}
    csv_path = Path(csv_path)
    output_dir = Path(output_dir)
    data_dir = Path(data_dir)
    seed = int(config.get("seed", 2027))
    fractions = config.get("split_fractions", {"reference": 0.4, "calibration": 0.3, "evaluation": 0.3})
    batch_size = int(config.get("batch_size", 2000))
    sample_size = int(config.get("sample_size", 1600))
    variables = tuple(config.get("variables", ["M", "pt1"]))
    before = _hash_file(csv_path)
    inspection = inspect_csv(csv_path)
    frame = pd.read_csv(csv_path)
    if len(frame) != inspection["row_count"]:
        raise ValueError("CSV row count differs between validator and dataframe reader")
    if "source_row" not in frame:
        frame.insert(0, "source_row", range(2, len(frame) + 2))
    for name in ("Run", "Event"):
        converted = pd.to_numeric(frame[name], errors="coerce")
        if converted.isna().any() or not np.isfinite(converted.to_numpy(dtype=float)).all():
            raise ValueError(f"Cannot split data: {name} contains missing, non-numeric or non-finite identifiers")
        frame[name] = converted
    parts = split_by_event(frame, fractions, seed)
    event_keys = {name: set(map(tuple, part[["Run", "Event"]].drop_duplicates().to_numpy()))
                  for name, part in parts.items()}
    partition_names = list(parts)
    for left_index, left in enumerate(partition_names):
        for right in partition_names[left_index + 1:]:
            if not event_keys[left].isdisjoint(event_keys[right]):
                raise RuntimeError(f"Event identifiers overlap between {left} and {right}")
    reference = parts["reference"]
    calibration_batches = make_batches(parts["calibration"], batch_size, "cal")
    evaluation_batches = make_batches(parts["evaluation"], batch_size, "eval")
    if len(evaluation_batches) < 12:
        raise ValueError("Evaluation partition must produce at least 12 batches for altered cases")
    if len(calibration_batches) < 5:
        raise ValueError("Calibration partition must produce at least five clean batches")
    if not reference["source_row"].is_unique:
        raise ValueError("Source rows unexpectedly repeat in the reference partition")
    root_map = {"reference": data_dir / "reference", "calibration": data_dir / "calibration",
                "evaluation": data_dir / "evaluation", "altered": data_dir / "altered"}
    for path in root_map.values():
        path.mkdir(parents=True, exist_ok=True)
    reference.to_csv(root_map["reference"] / "reference.csv", index=False)
    calibration_ids = []
    for batch_id, batch in calibration_batches:
        batch.to_csv(root_map["calibration"] / f"{batch_id}.csv", index=False)
        calibration_ids.append({"batch_id": batch_id, "source_rows": batch.source_row.astype(int).tolist(), "rows": len(batch)})
    clean_cases = []
    for batch_id, batch in evaluation_batches:
        filename = f"{batch_id}.csv"
        destination = root_map["evaluation"] / filename
        batch.to_csv(destination, index=False)
        clean_cases.append({"case_id": f"clean-{batch_id}", "source_batch_id": batch_id, "type": "clean",
                            "intensity": 0.0, "repetition": 0, "seed": seed, "original_rows": len(batch),
                            "output_rows": len(batch), "modified_count": 0, "file": filename,
                            "sha256": _hash_file(destination), "is_altered": False})
    split_evidence = {
        "seed": seed, "source_sha256": before,
        "partitions": {"reference": reference.source_row.astype(int).tolist(),
                       "calibration": [int(row) for batch in calibration_ids for row in batch["source_rows"]],
                       "evaluation": [int(row) for _, batch in evaluation_batches for row in batch.source_row]},
        "partition_rows": {name: len(part) for name, part in parts.items()},
        "calibration_batches": calibration_ids,
        "evaluation_batches": [{"batch_id": batch_id, "source_rows": batch.source_row.astype(int).tolist(), "rows": len(batch)}
                               for batch_id, batch in evaluation_batches],
    }
    split_path = output_dir / "splits.json"
    _write_json(split_path, split_evidence)
    _write_json(output_dir / "reference_statistics.json", reference_statistics(reference, before))
    thresholds = calibrate_detectors(reference, [batch for _, batch in calibration_batches], seed,
                                     variables, sample_size)
    thresholds["source_sha256"] = before
    thresholds["calibration_batch_ids"] = [batch_id for batch_id, _ in calibration_batches]
    thresholds_path = output_dir / "thresholds.json"
    _write_json(thresholds_path, thresholds)
    altered_manifest = generate_altered_cases(evaluation_batches[:12], root_map["altered"], seed)
    all_specs = [(case, root_map["evaluation"] / case["file"]) for case in clean_cases]
    all_specs.extend((case, root_map["altered"] / case["file"]) for case in altered_manifest)
    results = []
    for case, path in all_specs:
        case_frame = pd.read_csv(path)
        analysis = analyze_batch(case_frame, reference, thresholds, case["case_id"], seed, variables, sample_size)
        results.append({**case, "decisions": analysis["decisions"], "rule_reasons": analysis["rule_reasons"],
                        "quality": analysis["quality"], "statistics": analysis["statistics"],
                        "statistical_unavailable": analysis.get("statistical_unavailable", [])})
    if _hash_file(csv_path) != before:
        raise RuntimeError("Original input hash changed during processing")
    metrics = compute_metrics(results)
    output_dir.mkdir(parents=True, exist_ok=True)
    _write_json(output_dir / "cases.json", results)
    _write_json(output_dir / "metrics.json", metrics)
    rows = []
    for result in results:
        row = {key: result[key] for key in ("case_id", "source_batch_id", "type", "intensity", "repetition", "seed",
                                             "original_rows", "output_rows", "modified_count", "is_altered", "sha256")}
        for method, decision in result["decisions"].items():
            row[f"{method}_alert"] = decision
        row["rule_reasons"] = ";".join(result["rule_reasons"])
        row["statistics"] = json.dumps(result["statistics"], sort_keys=True)
        rows.append(row)
    pd.DataFrame(rows).to_csv(output_dir / "case_results.csv", index=False)
    _write_json(output_dir / "altered_manifest.json", altered_manifest)
    create_figures(reference, evaluation_batches, altered_manifest, root_map["altered"], metrics,
                   output_dir / "figures")
    package_versions = {name: importlib.metadata.version(name) for name in ("numpy", "pandas", "scipy", "matplotlib")}
    summary = {"seed": seed, "python": platform.python_version(), "packages": package_versions,
               "source_sha256": before,
               "source_rows": len(frame), "partition_rows": split_evidence["partition_rows"],
               "calibration_batches": len(calibration_batches), "evaluation_batches": len(evaluation_batches),
               "clean_cases": len(clean_cases), "altered_cases": len(altered_manifest),
               "results": {"case_results": "case_results.csv", "metrics": "metrics.json",
                           "thresholds": "thresholds.json", "splits": "splits.json",
                           "reference_statistics": "reference_statistics.json",
                           "figures": ["figures/distributions.png", "figures/detection_metrics.png"]}}
    _write_json(output_dir / "run_summary.json", summary)
    return summary
