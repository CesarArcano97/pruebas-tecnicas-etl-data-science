"""
Configuración externalizada (Fase 7: nunca hardcodear credenciales/umbrales).
"""
import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

RAIZ_PROYECTO = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Config:
    db_host: str
    db_port: int
    db_name: str
    db_user: str
    db_password: str
    umbral_tasa_error: float
    timeout_lock_horas: float
    dir_landing: Path
    dir_rechazados: Path
    dir_bckp: Path
    dir_origen_demo: Path


def cargar_config() -> Config:
    return Config(
        db_host=os.environ.get("DB_HOST", "localhost"),
        db_port=int(os.environ.get("DB_PORT", "3306")),
        db_name=os.environ.get("DB_NAME", "etl_visitas"),
        db_user=os.environ.get("DB_USER", "etl_visitas"),
        db_password=os.environ.get("DB_PASSWORD", ""),
        umbral_tasa_error=float(os.environ.get("UMBRAL_TASA_ERROR", "0.20")),
        timeout_lock_horas=float(os.environ.get("TIMEOUT_LOCK_HORAS", "2")),
        dir_landing=RAIZ_PROYECTO / os.environ.get("DIR_LANDING", "data/landing"),
        dir_rechazados=RAIZ_PROYECTO / os.environ.get("DIR_RECHAZADOS", "data/rechazados"),
        dir_bckp=RAIZ_PROYECTO / os.environ.get("DIR_BCKP", "data/bckp"),
        dir_origen_demo=RAIZ_PROYECTO / os.environ.get("DIR_ORIGEN_DEMO", "data/muestra"),
    )
