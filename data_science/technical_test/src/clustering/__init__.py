"""Paquete de clustering de la prueba (fase 2).

Destila las dos soluciones finales de clustering_final.ipynb en un paquete
reproducible, espejo de src/classification.

Modulos:
    config           rutas, semilla, variables y parametros de remuestreo
    data             carga e integracion del dataset
    models           representaciones (cruda / Box-Cox) y algoritmos (K-means, Ward)
    evaluation       seleccion de k, metricas internas/externas, bootstrap
    run              punto de entrada (python -m clustering.run)
"""

from . import config, data, evaluation, models

__all__ = ["config", "data", "evaluation", "models"]
