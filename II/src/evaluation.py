"""Метрики качества и сохранение результатов для итогового сравнения."""
import json

import numpy as np
import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    f1_score,
    mean_absolute_error,
    mean_squared_error,
    r2_score,
    roc_auc_score,
)

from .data import ROOT

RESULTS_PATH = ROOT / "results" / "metrics.json"


def clf_metrics(y_true, y_pred, y_proba=None, classes=None):
    """Accuracy, macro-F1 и macro ROC-AUC (one-vs-rest)."""
    res = {
        "accuracy": float(accuracy_score(y_true, y_pred)),
        "f1_macro": float(f1_score(y_true, y_pred, average="macro")),
    }
    if y_proba is not None:
        res["roc_auc_ovr"] = float(roc_auc_score(
            y_true, y_proba, multi_class="ovr", average="macro", labels=classes
        ))
    return res


def reg_metrics(y_true, y_pred):
    """MAE, RMSE и R^2."""
    return {
        "mae": float(mean_absolute_error(y_true, y_pred)),
        "rmse": float(np.sqrt(mean_squared_error(y_true, y_pred))),
        "r2": float(r2_score(y_true, y_pred)),
    }


def save_result(lab, algorithm, task, stage, metrics, path=RESULTS_PATH):
    """Добавляет (или перезаписывает) строку результатов в общий JSON-файл."""
    path.parent.mkdir(parents=True, exist_ok=True)
    rows = json.loads(path.read_text()) if path.exists() else []
    rows = [
        r for r in rows
        if (r["lab"], r["algorithm"], r["task"], r["stage"]) != (lab, algorithm, task, stage)
    ]
    rows.append({
        "lab": lab, "algorithm": algorithm, "task": task, "stage": stage,
        **{k: float(v) for k, v in metrics.items()},
    })
    path.write_text(json.dumps(rows, ensure_ascii=False, indent=2))


def load_results(path=RESULTS_PATH):
    return pd.DataFrame(json.loads(path.read_text()))
