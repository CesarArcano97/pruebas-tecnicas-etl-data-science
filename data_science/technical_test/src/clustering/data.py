"""
Carga e integracion de los datos.
"""

import pandas as pd

from .config import DATA_DIR


def load_raw():
    """Carga los dos archivos crudos tal cual (v3 se mantiene como texto)."""
    info_01 = pd.read_csv(DATA_DIR / "info_01.csv")
    info_02 = pd.read_csv(DATA_DIR / "info_02.csv")
    return info_01, info_02


def build_dataset():
    """
    Integra y consolida los datos a una fila por id.

    Devuelve df_clean con 8143 filas, id unico y sin faltantes en las
    variables numericas.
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

    assert df_clean["id"].is_unique
    assert df_clean[["v1", "v2", "v4", "v5", "v6"]].notna().all().all()

    return df_clean
