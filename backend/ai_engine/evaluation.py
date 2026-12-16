"""Model evaluation, temperature calibration, and performance reporting (pure NumPy metrics)."""

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

import numpy as np
from scipy.optimize import minimize_scalar


def sigmoid(x: np.ndarray) -> np.ndarray:
    x_clip = np.clip(x, -40.0, 40.0)
    return 1.0 / (1.0 + np.exp(-x_clip))


def _compute_roc_auc(y_true: np.ndarray, y_scores: np.ndarray) -> float:
    """Exact ROC-AUC via Mann-Whitney / trapezoidal integration."""
    pos = y_scores[y_true == 1]
    neg = y_scores[y_true == 0]
    if len(pos) == 0 or len(neg) == 0:
        return 0.0
    # Pairwise comparison handles ties accurately (0.5 weight)
    diff = pos[:, None] - neg[None, :]
    auc = (np.sum(diff > 0) + 0.5 * np.sum(diff == 0)) / float(len(pos) * len(neg))
    return float(auc)


def fit_temperature(val_logits: np.ndarray, val_labels: np.ndarray) -> float:
    """Optimize scalar temperature T > 0 on validation logits by minimizing binary NLL."""
    logits = np.asarray(val_logits, dtype=np.float64)
    labels = np.asarray(val_labels, dtype=np.float64)
    if len(logits) < 4 or len(np.unique(labels)) < 2:
        return 1.0

    def nll(temp: float) -> float:
        probs = np.clip(sigmoid(logits / temp), 1e-7, 1.0 - 1e-7)
        return float(-np.mean(labels * np.log(probs) + (1.0 - labels) * np.log(1.0 - probs)))

    res = minimize_scalar(nll, bounds=(0.25, 5.0), method="bounded")
    return round(float(res.x), 4) if res.success else 1.0


def evaluate_predictions(
    logits: np.ndarray,
    labels: np.ndarray,
    *,
    temperature: float = 1.0,
    inconclusive_low: float = 0.38,
    inconclusive_high: float = 0.62,
) -> Dict[str, Any]:
    """Compute binary classification metrics plus inconclusive-band statistics."""
    probs = sigmoid(np.asarray(logits, dtype=np.float64) / max(temperature, 1e-4))
    y_true = np.asarray(labels, dtype=np.int32)
    y_pred = (probs >= 0.5).astype(np.int32)

    tn = int(np.sum((y_true == 0) & (y_pred == 0)))
    fp = int(np.sum((y_true == 0) & (y_pred == 1)))
    fn = int(np.sum((y_true == 1) & (y_pred == 0)))
    tp = int(np.sum((y_true == 1) & (y_pred == 1)))

    total = max(len(y_true), 1)
    acc = float((tp + tn) / total)
    prec = float(tp / (tp + fp)) if (tp + fp) > 0 else 0.0
    rec = float(tp / (tp + fn)) if (tp + fn) > 0 else 0.0
    f1 = float(2.0 * prec * rec / (prec + rec)) if (prec + rec) > 0 else 0.0
    auc = _compute_roc_auc(y_true, probs)

    inconclusive_mask = (probs >= inconclusive_low) & (probs <= inconclusive_high)
    decided_mask = ~inconclusive_mask
    decided_acc = (
        float(np.mean(y_true[decided_mask] == y_pred[decided_mask]))
        if np.any(decided_mask)
        else 0.0
    )

    return {
        "sample_count": int(len(y_true)),
        "accuracy": round(acc, 4),
        "precision": round(prec, 4),
        "recall": round(rec, 4),
        "f1_score": round(f1, 4),
        "roc_auc": round(auc, 4),
        "confusion_matrix": {
            "labels": ["GENUINE (0)", "SYNTHETIC (1)"],
            "matrix": [[tn, fp], [fn, tp]],
            "tn": tn,
            "fp": fp,
            "fn": fn,
            "tp": tp,
        },
        "inconclusive_rate": round(float(np.mean(inconclusive_mask)), 4),
        "decided_accuracy": round(decided_acc, 4),
        "calibration_temperature": float(temperature),
    }


def write_evaluation_report(
    output_path: Path,
    *,
    version: str,
    architecture: str,
    dataset_description: str,
    is_validated_production: bool,
    split_counts: Dict[str, int],
    val_metrics: Dict[str, Any],
    test_metrics: Dict[str, Any],
    generalization_notes: List[str],
) -> Dict[str, Any]:
    report = {
        "model_version": version,
        "architecture": architecture,
        "dataset_description": dataset_description,
        "is_validated_production": is_validated_production,
        "evaluated_at_utc": datetime.now(timezone.utc).isoformat(),
        "split_counts": split_counts,
        "validation_metrics": val_metrics,
        "test_metrics": test_metrics,
        "generalization_notes": generalization_notes,
        "disclaimer": (
            "Experimental baseline metrics reflect controlled benchmark conditions only. "
            "Validate on speaker-disjoint ASVspoof 2019/2021 LA and WaveFake before production deployment."
            if not is_validated_production
            else "Evaluated on external benchmark splits."
        ),
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report
