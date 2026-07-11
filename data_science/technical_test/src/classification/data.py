"""
Carga e integracion de los datos.

Reproduce exactamente el pipeline de integracion usado en el EDA y en la
fase de clustering: dedup exacto antes de unir (evita el producto
cartesiano), consolidacion a una fila por id, y orden cronologico final.
"""

import pandas as pd

from .config import DATA_DIR, TARGET


def load_raw():
    """Carga los dos archivos crudos y convierte v3 a datetime."""
    info_01 = pd.read_csv(DATA_DIR / "info_01.csv")
    info_02 = pd.read_csv(DATA_DIR / "info_02.csv")
    info_02["v3"] = pd.to_datetime(info_02["v3"], errors="coerce")
    return info_01, info_02


def build_dataset():
    """
    Integra, deduplica y consolida los datos a una fila por id.

    Devuelve df_clean ordenado cronologicamente por v3, con 8143 filas
    y sin valores faltantes.
    """
    info_01, info_02 = load_raw()

    df = (
        info_02.drop_duplicates()
        .merge(info_01.drop_duplicates(), on=["id", "id2"], how="inner")
    )

    df_clean = (
        df.sort_values(["id", "v3"], na_position="last")
        .drop_duplicates(subset=["id"], keep="first")
        .reset_index(drop=True)
    )
    df_clean = df_clean.sort_values("v3").reset_index(drop=True)

    assert df_clean["id"].is_unique
    assert df_clean.isna().sum().sum() == 0
    assert (df_clean["id"] == df_clean["id2"]).all()

    return df_clean


def get_X_y(df_clean, features):
    """Extrae la matriz de predictores y el vector objetivo."""
    X = df_clean[features].copy()
    y = df_clean[TARGET].values
    return X, y
