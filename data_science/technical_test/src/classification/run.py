"""Punto de entrada del paquete.

Ejecuta el pipeline completo de clasificación: construye el dataset, entrena
y evalúa los cinco modelos (baseline, regresión logística, árbol, XGBoost y MLP)
en los dos regímenes (con v1 y sin v1) bajo validación temporal, e imprime
la tabla maestra de resultados.

Uso desde technical_test/:
    PYTHONPATH=src python -m classification.run
"""

import pandas as pd

from . import config, data, evaluation, models


def run_all():
    df_clean = data.build_dataset()
    y = df_clean[config.TARGET].values
    cv = evaluation.make_cv()
    scale_pos_weight = (y == 0).sum() / (y == 1).sum()

    results = []

    # Baseline: no depende de las variables, se evalúa una sola vez.
    X_full = df_clean[config.FEATURES_FULL]
    pooled, _, _ = evaluation.evaluate_cv(models.make_dummy(), X_full, y, cv)
    results.append({"modelo": "Dummy (mayoria)", "regimen": "-", **pooled})

    model_factories = {
        "LogReg (balanceada)": lambda feats: models.make_logreg(feats),
        "Arbol (prof. 3)": lambda feats: models.make_tree(max_depth=3),
        "XGBoost": lambda feats: models.make_xgb(scale_pos_weight),
        "MLP (32->16)": lambda feats: models.make_mlp(feats),
    }

    for regime_name, features in config.REGIMES.items():
        X = df_clean[features]
        for model_name, factory in model_factories.items():
            pooled, _, _ = evaluation.evaluate_cv(factory(features), X, y, cv)
            results.append({"modelo": model_name, "regimen": regime_name, **pooled})

    table = pd.DataFrame(results)
    return df_clean, table


def main():
    _, table = run_all()
    pd.set_option("display.float_format", lambda v: f"{v:.3f}")
    print(table.to_string(index=False))


if __name__ == "__main__":
    main()
