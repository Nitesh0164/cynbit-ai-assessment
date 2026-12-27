"""Binary classification metrics with bootstrap confidence intervals. Standard library only."""

from __future__ import annotations

import random


def binary_metrics(labels: list[int], preds: list[int]) -> dict:
    tp = sum(1 for y, p in zip(labels, preds, strict=True) if y == 1 and p == 1)
    fp = sum(1 for y, p in zip(labels, preds, strict=True) if y == 0 and p == 1)
    fn = sum(1 for y, p in zip(labels, preds, strict=True) if y == 1 and p == 0)
    tn = len(labels) - tp - fp - fn
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {
        "n": len(labels),
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "tn": tn,
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
        "accuracy": round((tp + tn) / len(labels), 4) if labels else 0.0,
    }


def bootstrap_ci(labels: list[int], preds: list[int], metric: str, resamples: int = 1000, seed: int = 7) -> list[float]:
    """95% percentile interval from resampling items with replacement."""
    rng = random.Random(seed)
    n = len(labels)
    if n == 0:
        return [0.0, 0.0]
    values = []
    for _ in range(resamples):
        idx = [rng.randrange(n) for _ in range(n)]
        values.append(binary_metrics([labels[i] for i in idx], [preds[i] for i in idx])[metric])
    values.sort()
    return [round(values[int(0.025 * resamples)], 4), round(values[int(0.975 * resamples) - 1], 4)]


def _resample_groups(groups: list[str], rng: random.Random) -> list[int]:
    """Indices from resampling whole groups with replacement."""
    members: dict[str, list[int]] = {}
    for i, g in enumerate(groups):
        members.setdefault(g, []).append(i)
    keys = list(members)
    out: list[int] = []
    for _ in keys:
        out.extend(members[keys[rng.randrange(len(keys))]])
    return out


def cluster_bootstrap_ci(
    labels: list[int], preds: list[int], groups: list[str], metric: str, resamples: int = 1000, seed: int = 7
) -> list[float]:
    """95% interval that resamples groups, not items.

    Use it when several items share a source (here: several responses to the same question), because
    such items are not independent and an item-level bootstrap gives intervals that are too narrow.
    """
    rng = random.Random(seed)
    values = []
    for _ in range(resamples):
        idx = _resample_groups(groups, rng)
        values.append(binary_metrics([labels[i] for i in idx], [preds[i] for i in idx])[metric])
    values.sort()
    return [round(values[int(0.025 * resamples)], 4), round(values[int(0.975 * resamples) - 1], 4)]


def paired_difference_ci(
    labels: list[int],
    preds_a: list[int],
    preds_b: list[int],
    groups: list[str],
    metric: str = "f1",
    resamples: int = 1000,
    seed: int = 7,
) -> dict:
    """Difference in a metric (A minus B) on the same items, with a clustered 95% interval."""
    rng = random.Random(seed)
    values = []
    for _ in range(resamples):
        idx = _resample_groups(groups, rng)
        y = [labels[i] for i in idx]
        a = binary_metrics(y, [preds_a[i] for i in idx])[metric]
        b = binary_metrics(y, [preds_b[i] for i in idx])[metric]
        values.append(a - b)
    values.sort()
    point = binary_metrics(labels, preds_a)[metric] - binary_metrics(labels, preds_b)[metric]
    low, high = values[int(0.025 * resamples)], values[int(0.975 * resamples) - 1]
    return {
        "difference": round(point, 4),
        "ci95": [round(low, 4), round(high, 4)],
        "interval_excludes_zero": bool(low > 0 or high < 0),
    }
