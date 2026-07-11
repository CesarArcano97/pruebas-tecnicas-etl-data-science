"""
Configuración global del paquete: rutas, semilla y definición de variables.

Todas las rutas se calculan a partir de la ubicación de este archivo, de modo
que el paquete funciona igual sin importar desde donde se importe o ejecute.
"""

from pathlib import Path

RANDOM_STATE = 42

PACKAGE_DIR = Path(__file__).resolve().parent
SRC_DIR = PACKAGE_DIR.parent
PROJECT_DIR = SRC_DIR.parent

DATA_DIR = PROJECT_DIR / "data"

# Referencia externa para validar los clusters (nunca se usa para ajustarlos)
TARGET_REF = "c1"

# Variables de clustering: se excluye el par redundante {v5, v6} — decision no
# supervisada: quitarlo mejora la cohesion interna (ver clustering_final.ipynb).
FEATURES = ["v1", "v2", "v4"]

# Rango explorado en la seleccion de k (con K-means sobre la representacion cruda)
K_RANGE = range(2, 7)

# Submuestra para silhouette (costo O(n^2)) y parametros del bootstrap de estabilidad
SILHOUETTE_SAMPLE = 3000
N_BOOT = 100
BOOT_SAMPLE = 3000
