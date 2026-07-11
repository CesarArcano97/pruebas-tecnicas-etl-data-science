"""
Validacion temporal, seleccion de umbral e interpretabilidad.

El nucleo es evaluate_cv: entrena en el pasado y predice el futuro con
TimeSeriesSplit, acumulando las predicciones out-of-fold en un unico vector
(lectura "pooled"). Esto es necesario porque, con c1 concentrada en pocos
dias laborales, algunos folds individuales quedan sin positivos y sus
metricas serian indefinidas; las metricas pooled no tienen ese problema.
"""

import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.inspection import permutation_importance
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    balanced_accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import TimeSeriesSplit

from .config import N_SPLITS, RANDOM_STATE


def make_cv(n_splits=N_SPLITS):
    return TimeSeriesSplit(n_splits=n_splits)


def evaluate_cv(estimator, X, y, cv=None, threshold=0.5):
    """
    Evalua un estimador bajo validacion temporal.

    Devuelve tres objetos:
      pooled: metricas sobre las predicciones out-of-fold acumuladas
              (lectura principal, robusta a folds sin ambas clases)
      per_fold: DataFrame con metricas por fold (NaN si el fold es de una
                sola clase), util como diagnostico de varianza
      oof: dict con y_true, proba y la mascara de observaciones evaluadas
    """
    cv = cv or make_cv()
    n = len(y)
    oof_proba = np.full(n, np.nan)
    oof_mask = np.zeros(n, dtype=bool)
    rows = []

    for fold, (train_idx, test_idx) in enumerate(cv.split(X), start=1):
        model = clone(estimator)
        model.fit(X.iloc[train_idx], y[train_idx])
        proba = model.predict_proba(X.iloc[test_idx])[:, 1]
        oof_proba[test_idx] = proba
        oof_mask[test_idx] = True

        y_test = y[test_idx]
        y_pred = (proba >= threshold).astype(int)
        both_classes = len(np.unique(y_test)) > 1
        rows.append(
            {
                "fold": fold,
                "n_test": len(test_idx),
                "pct_positivos": round(100 * y_test.mean(), 1),
                "roc_auc": roc_auc_score(y_test, proba) if both_classes else np.nan,
                "pr_auc": average_precision_score(y_test, proba) if both_classes else np.nan,
                "f1": f1_score(y_test, y_pred, zero_division=0) if both_classes else np.nan,
                "bal_acc": balanced_accuracy_score(y_test, y_pred) if both_classes else np.nan,
            }
        )

    mask = oof_mask
    y_true = y[mask]
    proba = oof_proba[mask]
    y_pred = (proba >= threshold).astype(int)

    pooled = {
        "pr_auc": average_precision_score(y_true, proba),
        "roc_auc": roc_auc_score(y_true, proba),
        "f1": f1_score(y_true, y_pred, zero_division=0),
        "bal_acc": balanced_accuracy_score(y_true, y_pred),
        "accuracy": accuracy_score(y_true, y_pred),
        "n_oof": int(mask.sum()),
    }
    per_fold = pd.DataFrame(rows)
    oof = {"y_true": y_true, "proba": proba, "mask": mask}
    return pooled, per_fold, oof


def cost_optimal_threshold(y_true, proba, cost_fn=1.0, cost_fp=1.0, grid=None):
    """Umbral que minimiza el costo esperado cost_fn * FN + cost_fp * FP."""
    grid = grid if grid is not None else np.linspace(0.01, 0.99, 197)
    costs = [
        cost_fn * ((proba < t) & (y_true == 1)).sum() + cost_fp * ((proba >= t) & (y_true == 0)).sum()
        for t in grid
    ]
    return float(grid[int(np.argmin(costs))])


def coefficient_stability(model_factory, X, y, cv, feature_order):
    """
    Coeficientes de un modelo lineal reentrenado en cada fold de train.

    Sirve para distinguir efectos estables (signo constante entre folds) de
    efectos fragiles, tipicos de variables colineales.
    """
    cv = cv or make_cv()
    rows = []
    for train_idx, _ in cv.split(X):
        model = clone(model_factory()).fit(X.iloc[train_idx], y[train_idx])
        coefs = model.named_steps["clf"].coef_[0]
        rows.append(pd.Series(coefs, index=feature_order))
    coef_folds = pd.DataFrame(rows)
    stability = pd.DataFrame(
        {
            "media": coef_folds.mean(),
            "std": coef_folds.std(),
            "min": coef_folds.min(),
            "max": coef_folds.max(),
        }
    )
    stability["signo_estable"] = np.sign(stability["min"]) == np.sign(stability["max"])
    return stability


def variance_inflation_factors(design_df):
    """VIF de cada columna de un DataFrame ya en la escala usada por el modelo."""
    corr = np.corrcoef(design_df.values.T)
    vif = np.diag(np.linalg.inv(corr))
    return pd.Series(vif, index=design_df.columns)


def permutation_importance_cv(model_factory, X, y, cv, scoring="average_precision", n_repeats=20):
    """Permutation importance promediada sobre los folds con ambas clases en test."""
    cv = cv or make_cv()
    importances = {f: [] for f in X.columns}
    for train_idx, test_idx in cv.split(X):
        if len(np.unique(y[test_idx])) < 2:
            continue
        model = clone(model_factory()).fit(X.iloc[train_idx], y[train_idx])
        result = permutation_importance(
            model, X.iloc[test_idx], y[test_idx],
            scoring=scoring, n_repeats=n_repeats, random_state=RANDOM_STATE,
        )
        for j, feature in enumerate(X.columns):
            importances[feature].append(result.importances_mean[j])
    return pd.DataFrame(
        {
            "media": {f: np.mean(v) for f, v in importances.items()},
            "std": {f: np.std(v) for f, v in importances.items()},
        }
    ).sort_values("media", ascending=False)
