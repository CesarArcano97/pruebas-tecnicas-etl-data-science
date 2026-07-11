"""
Selección de k, métricas internas/externas y estabilidad bootstrap.

Las métricas internas (silhouette, Calinski-Harabasz, Davies-Bouldin) no usan
c1. Las externas (ARI, AMI, V-measure, acuerdo) comparan contra c1 como
referencia, sin haberla usado para ajustar. El bootstrap re-ajusta cada
solución sobre submuestras para separar diferencias reales de ruido de
muestreo (IC95) y medir si las etiquetas se reproducen (ARI vs referencia).
"""

import numpy as np
import pandas as pd
from sklearn.metrics import (
    adjusted_mutual_info_score,
    adjusted_rand_score,
    calinski_harabasz_score,
    davies_bouldin_score,
    homogeneity_completeness_v_measure,
    silhouette_score,
)

from . import models
from .config import BOOT_SAMPLE, K_RANGE, N_BOOT, RANDOM_STATE, SILHOUETTE_SAMPLE


def k_selection_table(X, k_range=K_RANGE):
    """Métricas internas de K-means para cada k del rango (selección de k)."""
    rows = []
    for k in k_range:
        km = models.make_kmeans(k).fit(X)
        rows.append(
            {
                "k": k,
                "silhouette": silhouette_score(
                    X, km.labels_, sample_size=SILHOUETTE_SAMPLE, random_state=RANDOM_STATE
                ),
                "calinski_harabasz": calinski_harabasz_score(X, km.labels_),
                "davies_bouldin": davies_bouldin_score(X, km.labels_),
            }
        )
    return pd.DataFrame(rows).round(3)


def evaluate_solution(labels, X, y_ref):
    """Serie con las métricas internas y externas de una particion final."""
    _, _, v = homogeneity_completeness_v_measure(y_ref, labels)
    ct = pd.crosstab(labels, y_ref).values
    return pd.Series(
        {
            "silhouette (interna)": silhouette_score(
                X, labels, sample_size=SILHOUETTE_SAMPLE, random_state=RANDOM_STATE
            ),
            "ARI vs c1 (externa)": adjusted_rand_score(y_ref, labels),
            "AMI vs c1": adjusted_mutual_info_score(y_ref, labels),
            "V-measure": v,
            "acuerdo con c1": (ct[0, 0] + ct[1, 1]) / len(y_ref),
        }
    ).round(3)


def contingency(labels, y_ref):
    """Tabla de contingencia cluster x c1 (fila = cluster)."""
    return pd.crosstab(labels, y_ref, rownames=["cluster"], colnames=["c1"])


def bootstrap_stability(df, labels_a, labels_b, n_boot=N_BOOT, m=BOOT_SAMPLE,
                        random_state=RANDOM_STATE):
    """
    Bootstrap de silhouette y estabilidad de etiquetas para ambas soluciones.

    En cada replica se toma una submuestra sin reemplazo de tamano m, se
    re-ajusta cada solucion desde cero (Box-Cox y escalado incluidos) y se
    mide: silhouette de la particion re-ajustada, y ARI contra las etiquetas
    de referencia restringidas a la submuestra (1 = las reproduce). K-means
    usa una semilla distinta por replica (la propia b), deliberadamente, para
    que la estabilidad no dependa de una unica inicializacion.

    Devuelve un dict de arrays: A_sil, A_stab, B_sil, B_stab.
    """
    rng = np.random.default_rng(random_state)
    n = len(df)
    boot = {"A_sil": [], "A_stab": [], "B_sil": [], "B_stab": []}

    for b in range(n_boot):
        idx = rng.choice(n, size=m, replace=False)
        sub = df.iloc[idx]

        x_a, _ = models.make_representation_boxcox(sub)
        l_a = models.make_ward().fit_predict(x_a)
        boot["A_sil"].append(silhouette_score(x_a, l_a))
        boot["A_stab"].append(adjusted_rand_score(labels_a[idx], l_a))

        x_b = models.make_representation_raw(sub)
        l_b = models.make_kmeans(random_state=b).fit_predict(x_b)
        boot["B_sil"].append(silhouette_score(x_b, l_b))
        boot["B_stab"].append(adjusted_rand_score(labels_b[idx], l_b))

    return {k: np.array(v) for k, v in boot.items()}


def ic95(valores):
    """Intervalo percentil al 95% de un array bootstrap: (p2.5, p97.5)."""
    return float(np.percentile(valores, 2.5)), float(np.percentile(valores, 97.5))
