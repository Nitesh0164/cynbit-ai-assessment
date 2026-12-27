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
