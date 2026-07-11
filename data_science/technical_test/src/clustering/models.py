"""
Representaciones y algoritmos de las dos soluciones finales.

Ambas soluciones comparten el nucleo (variables {v1, v2, v4}, k = 2,
RobustScaler por las colas pesadas) y difieren solo en si se transforma v4:

    Solucion A: Box-Cox(v4) + RobustScaler + Ward      (coherencia externa)
    Solucion B: RobustScaler sin transformar + K-means (cohesion interna)
"""

from scipy import stats
from sklearn.cluster import AgglomerativeClustering, KMeans
from sklearn.preprocessing import RobustScaler

from .config import FEATURES, RANDOM_STATE


def make_representation_raw(df, features=None):
    """RobustScaler sobre las variables crudas (solucion B y seleccion de k)."""
    features = features if features is not None else FEATURES
    return RobustScaler().fit_transform(df[features])


def make_representation_boxcox(df, features=None):
    """
    Box-Cox sobre v4 + RobustScaler (solucion A).

    Devuelve (X, lambda_boxcox); lambda se ajusta por maxima verosimilitud
    sobre los datos recibidos.
    """
    features = features if features is not None else FEATURES
    X_df = df[features].copy()
    X_df["v4"], lambda_bc = stats.boxcox(X_df["v4"].values)
    return RobustScaler().fit_transform(X_df), lambda_bc


def make_kmeans(n_clusters=2, random_state=RANDOM_STATE):
    return KMeans(n_clusters, random_state=random_state, n_init=10)


def make_ward(n_clusters=2):
    return AgglomerativeClustering(n_clusters, linkage="ward")


def align_to_minority(labels, y_ref):
    """
    Convencion de etiquetado: deja como cluster 1 al grupo con mayor tasa
    de y_ref = 1 (el grupo minoritario), para poder comparar soluciones y
    tablas de contingencia sin ambiguedad de numeracion.
    """
    if y_ref[labels == 0].mean() > y_ref[labels == 1].mean():
        return 1 - labels
    return labels


def fit_solution_a(df, y_ref):
    """Solucion A completa: devuelve (labels alineadas, X_A, lambda_boxcox)."""
    X_a, lambda_bc = make_representation_boxcox(df)
    labels = align_to_minority(make_ward().fit_predict(X_a), y_ref)
    return labels, X_a, lambda_bc


def fit_solution_b(df, y_ref):
    """Solucion B completa: devuelve (labels alineadas, X_B)."""
    X_b = make_representation_raw(df)
    labels = align_to_minority(make_kmeans().fit_predict(X_b), y_ref)
    return labels, X_b
