"""Paquete de clasificacion de c1.

Modulos:
    config           rutas, semilla, definicion de variables y regimenes
    data             carga e integracion del dataset
    models           factories de modelos y preprocesamiento por familia
    evaluation       validacion temporal, umbral por costo, interpretabilidad
    run              punto de entrada (python -m classification.run)
"""

from . import config, data, evaluation, models

__all__ = ["config", "data", "evaluation", "models"]
