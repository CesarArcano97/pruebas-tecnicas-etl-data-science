"""
Configuracion global del paquete: rutas, semilla y definicion de variables.

Todas las rutas se calculan a partir de la ubicacion de este archivo, de modo
que el paquete funciona igual sin importar desde donde se importe o ejecute.
"""

from pathlib import Path

RANDOM_STATE = 42

PACKAGE_DIR = Path(__file__).resolve().parent
SRC_DIR = PACKAGE_DIR.parent
PROJECT_DIR = SRC_DIR.parent

DATA_DIR = PROJECT_DIR / "data"

# Variable objetivo y exclusiones (id, id2 e v3 codifican el orden temporal)
TARGET = "c1"
EXCLUDE = ["id", "id2", "v3"]

# Los dos regimenes de la fuga de v1 (ver EDA, seccion 12)
FEATURES_FULL = ["v1", "v2", "v4", "v5", "v6"]
FEATURES_NOV1 = ["v2", "v4", "v5", "v6"]

REGIMES = {
    "A_con_v1": FEATURES_FULL,
    "B_sin_v1": FEATURES_NOV1,
}

# Validacion temporal
N_SPLITS = 5

# Transformacion de v4 para la familia lineal / red neuronal, decidida por
# ablacion empirica (log frente a Box-Cox, ver classification_final.ipynb, seccion 6).
V4_TRANSFORM = "log"
