"""
Punto de entrada del paquete.

Reproduce el pipeline completo de la fase de clustering: integra el dataset,
recorre la seleccion de k, ajusta las dos soluciones finales (A: Ward +
Box-Cox, B: K-means sin transformar), imprime sus métricas y contingencias,
y opcionalmente corre el bootstrap de estabilidad.

Uso desde technical_test/:
    PYTHONPATH=src python -m clustering.run [--bootstrap]

(--bootstrap agrega ~100 re-ajustes por solución)
"""

import sys

import numpy as np
import pandas as pd
from sklearn.metrics import adjusted_rand_score

from . import config, data, evaluation, models


def run_all():
    df_clean = data.build_dataset()
    y_ref = df_clean[config.TARGET_REF].values

    x_probe = models.make_representation_raw(df_clean)
    k_table = evaluation.k_selection_table(x_probe)

    labels_a, x_a, lambda_bc = models.fit_solution_a(df_clean, y_ref)
    labels_b, x_b = models.fit_solution_b(df_clean, y_ref)

    comparison = pd.concat(
        [
            evaluation.evaluate_solution(labels_a, x_a, y_ref).rename("A: Ward + Box-Cox"),
            evaluation.evaluate_solution(labels_b, x_b, y_ref).rename("B: K-means sin transformar"),
        ],
        axis=1,
    )

    return {
        "df_clean": df_clean,
        "y_ref": y_ref,
        "k_table": k_table,
        "labels_a": labels_a,
        "labels_b": labels_b,
        "lambda_boxcox": lambda_bc,
        "comparison": comparison,
    }


def main():
    res = run_all()
    y_ref = res["y_ref"]
    labels_a, labels_b = res["labels_a"], res["labels_b"]

    print(f"Observaciones: {len(res['df_clean'])}")
    print(f"\nSeleccion de k (K-means, representacion cruda):\n{res['k_table'].to_string(index=False)}")
    print(f"\nlambda Box-Cox(v4) = {res['lambda_boxcox']:.3f}")
    print(f"Tamanos A: {np.bincount(labels_a).tolist()} | B: {np.bincount(labels_b).tolist()}")
    print(f"\n{res['comparison'].to_string()}")

    ari_ab = adjusted_rand_score(labels_a, labels_b)
    difieren = int((labels_a != labels_b).sum())
    print(f"\nAcuerdo entre A y B: ARI = {ari_ab:.3f} "
          f"(difieren en {difieren} de {len(labels_a)} puntos, {100 * difieren / len(labels_a):.1f}%)")

    print(f"\nContingencia A:\n{evaluation.contingency(labels_a, y_ref)}")
    print(f"\nContingencia B:\n{evaluation.contingency(labels_b, y_ref)}")

    if "--bootstrap" in sys.argv:
        boot = evaluation.bootstrap_stability(res["df_clean"], labels_a, labels_b)
        for sol in ["A", "B"]:
            sil, stab = boot[f"{sol}_sil"], boot[f"{sol}_stab"]
            lo, hi = evaluation.ic95(sil)
            print(f"\n{sol}: silhouette {sil.mean():.3f} IC95 [{lo:.3f}, {hi:.3f}] "
                  f"| estabilidad ARI {stab.mean():.3f}")


if __name__ == "__main__":
    main()
