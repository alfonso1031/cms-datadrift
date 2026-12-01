"""Confusion matrices and classification metrics from labelled results."""


def _scores(records, method):
    tp = fp = tn = fn = unavailable = 0
    for row in records:
        prediction = row["decisions"].get(method)
        if prediction is None:
            unavailable += 1
            continue
        truth = bool(row["is_altered"])
        prediction = bool(prediction)
        if truth and prediction:
            tp += 1
        elif not truth and prediction:
            fp += 1
        elif not truth and not prediction:
            tn += 1
        else:
            fn += 1
    return {"TP": tp, "FP": fp, "TN": tn, "FN": fn,
            "precision": tp / (tp + fp) if tp + fp else None,
            "sensitivity": tp / (tp + fn) if tp + fn else None,
            "false_alarm_rate": fp / (fp + tn) if fp + tn else None,
            "evaluated": tp + fp + tn + fn, "unavailable": unavailable}


def compute_metrics(records):
    """Compute overall metrics and per-alteration scenario breakdowns."""
    methods = ("rules", "statistical", "combined")
    result = {"overall": {method: _scores(records, method) for method in methods}, "by_scenario": {}}
    keys = sorted({(row["type"], float(row.get("intensity", 0))) for row in records if row["type"] != "clean"})
    for kind, intensity in keys:
        subset = [row for row in records if row["type"] == kind and float(row.get("intensity", 0)) == intensity]
        result["by_scenario"][f"{kind}_{intensity:g}"] = {
            "case_count": len(subset), "methods": {method: _scores(subset, method) for method in methods}}
    return result
