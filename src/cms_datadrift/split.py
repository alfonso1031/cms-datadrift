"""Deterministic event-group partitioning and batching."""
import numpy as np
import pandas as pd


def _event_groups(frame):
    required = {"Run", "Event"}
    if not required.issubset(frame.columns):
        raise ValueError("CSV must contain Run and Event columns")
    if frame[["Run", "Event"]].isna().any().any():
        raise ValueError("Cannot partition rows with missing Run or Event identifiers")
    if frame.empty:
        raise ValueError("Cannot partition an empty dataset")
    return [np.asarray(pos, dtype=int) for pos in frame.groupby(["Run", "Event"], sort=False, dropna=False).indices.values()]


def _take_groups(frame, groups):
    if not groups:
        return frame.iloc[0:0].copy().reset_index(drop=True)
    positions = np.sort(np.concatenate(groups))
    return frame.iloc[positions].copy().reset_index(drop=True)


def split_by_event(frame, sizes=None, seed=2027):
    """Split whole Run+Event groups into named partitions in a repeatable order.

    `sizes` maps partition names to positive fractions summing to 1. Groups
    remain intact, so resulting row counts can differ slightly from targets.
    """
    sizes = sizes or {"reference": 0.4, "calibration": 0.3, "evaluation": 0.3}
    names = list(sizes)
    fractions = [float(sizes[name]) for name in names]
    if not names or any(value <= 0 for value in fractions) or not np.isclose(sum(fractions), 1.0):
        raise ValueError("Split fractions must be positive and sum to 1")
    groups = _event_groups(frame)
    np.random.default_rng(seed).shuffle(groups)
    partitions = {}
    cursor = 0
    assigned = 0
    cumulative_fraction = 0.0
    for name, fraction in zip(names[:-1], fractions[:-1]):
        cumulative_fraction += fraction
        target = round(len(frame) * cumulative_fraction)
        chosen = []
        while cursor < len(groups) and assigned < target:
            group = groups[cursor]
            chosen.append(group)
            assigned += len(group)
            cursor += 1
        partitions[name] = _take_groups(frame, chosen)
    partitions[names[-1]] = _take_groups(frame, groups[cursor:])
    if any(part.empty for part in partitions.values()):
        raise ValueError("Split produced an empty partition; use more data or adjust fractions")
    return partitions


def make_batches(frame, batch_size, prefix):
    """Pack whole event groups into deterministic, approximately sized batches."""
    if int(batch_size) < 1:
        raise ValueError("batch_size must be a positive integer")
    groups = _event_groups(frame)
    batches = []
    current = []
    current_rows = 0
    for group in groups:
        current.append(group)
        current_rows += len(group)
        if current_rows >= int(batch_size):
            batches.append((f"{prefix}-{len(batches) + 1:03d}", _take_groups(frame, current)))
            current, current_rows = [], 0
    if current:
        batches.append((f"{prefix}-{len(batches) + 1:03d}", _take_groups(frame, current)))
    return batches
