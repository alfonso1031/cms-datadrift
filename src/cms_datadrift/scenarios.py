"""Create controlled, labelled copies of evaluation batches."""
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

SCENARIOS = (
    ("missing", 0.05), ("missing", 0.15),
    ("duplicate", 0.10), ("duplicate", 0.25),
    ("mass_shift", 0.20), ("mass_shift", 0.60),
)


def _sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def generate_altered_cases(batches, output_dir, seed=2027):
    """Generate two independent cases per scenario from twelve clean batches."""
    if len(batches) < 12:
        raise ValueError("At least 12 distinct evaluation batches are required")
    source_ids = [batch_id for batch_id, _ in batches[:12]]
    if len(set(source_ids)) != 12:
        raise ValueError("The 12 altered cases must use distinct evaluation source batches")
    root = Path(output_dir)
    root.mkdir(parents=True, exist_ok=True)
    manifest = []
    case_no = 0
    for scenario_type, intensity in SCENARIOS:
        for repetition in (1, 2):
            source_id, source = batches[case_no]
            case_seed = seed + case_no + 1
            rng = np.random.default_rng(case_seed)
            modified = source.copy(deep=True).reset_index(drop=True)
            selected = rng.choice(len(modified), size=max(1, round(len(modified) * intensity)), replace=False)
            if scenario_type == "missing":
                modified.loc[selected, "M"] = np.nan
                changed_rows = modified.loc[selected, "source_row"].astype(int).tolist() if "source_row" in modified else selected.tolist()
            elif scenario_type == "duplicate":
                additions = modified.iloc[selected].copy()
                changed_rows = additions.loc[:, "source_row"].astype(int).tolist() if "source_row" in additions else selected.tolist()
                modified = pd.concat([modified, additions], ignore_index=True)
            else:
                modified.loc[selected, "M"] = pd.to_numeric(modified.loc[selected, "M"], errors="raise") * 1.20
                changed_rows = modified.loc[selected, "source_row"].astype(int).tolist() if "source_row" in modified else selected.tolist()
            case_id = f"{scenario_type}-{int(intensity * 100):02d}-r{repetition}"
            filename = f"{case_id}.csv"
            destination = root / filename
            modified.to_csv(destination, index=False, na_rep="")
            manifest.append({
                "case_id": case_id, "source_batch_id": source_id, "type": scenario_type,
                "intensity": intensity, "repetition": repetition, "seed": case_seed,
                "original_rows": len(source), "output_rows": len(modified),
                "modified_count": len(selected), "modified_source_rows": changed_rows,
                "file": filename, "sha256": _sha256(destination), "is_altered": True,
            })
            case_no += 1
    (root / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest
