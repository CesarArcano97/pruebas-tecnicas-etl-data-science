"""
Dataclasses y enums compartidos entre módulos (Fase 3 / Fase 4 del diseño).
"""
from dataclasses import dataclass
from datetime import date, datetime
from enum import Enum
from typing import Optional


class EstadoControl(str, Enum):
    EN_PROCESO = "EN_PROCESO"
    COMPLETADO = "COMPLETADO"
    RECHAZADO_LAYOUT = "RECHAZADO_LAYOUT"
    ERROR_INFRA = "ERROR_INFRA"
    ALERTA_TASA_ERROR = "ALERTA_TASA_ERROR"


class TipoError(str, Enum):
    EMAIL_INVALIDO = "EMAIL_INVALIDO"
    FECHA_INVALIDA = "FECHA_INVALIDA"
    CAMPO_NUMERICO_INVALIDO = "CAMPO_NUMERICO_INVALIDO"
    COLUMNAS_INSUFICIENTES = "COLUMNAS_INSUFICIENTES"
    OTRO = "OTRO"


@dataclass
class FilaEstadistica:
    email: str
    campo_jyv: Optional[str]
    badmail: Optional[str]
    baja: Optional[str]
    fecha_envio: datetime
    fecha_open: Optional[datetime]
    opens: int
    opens_virales: int
    fecha_click: Optional[datetime]
    clicks: int
    clicks_virales: int
    links: Optional[str]
    ips: Optional[str]
    navegadores: Optional[str]
    plataformas: Optional[str]


@dataclass
class ResultadoValidacionFila:
    es_valida: bool
    fila: Optional[FilaEstadistica] = None
    tipo_error: Optional[TipoError] = None
    detalle: Optional[str] = None


@dataclass
class ResultadoValidacionLayout:
    es_valido: bool
    motivo: Optional[str] = None


@dataclass
class EstadoVisitante:
    """Estado de un renglón de la tabla `visitante` (Fase 3)."""
    email: str
    fecha_primera_visita: date
    fecha_ultima_visita: date
    visitas_totales: int
    visitas_anio_actual: int
    visitas_mes_actual: int


@dataclass
class ArchivoRemoto:
    """Representa un archivo listado en el origen (SFTP real o carpeta simulada)."""
    nombre: str
    tamano: int
    fecha_modificacion: datetime
    referencia: str  # ruta local (demo) o ruta remota (SFTP real) — opaca para el resto del pipeline


@dataclass
class ResultadoProcesarArchivo:
    nombre_archivo: str
    estado: EstadoControl
    filas_leidas: int = 0
    filas_validas: int = 0
    filas_error: int = 0
    tasa_error: float = 0.0
    mensaje: Optional[str] = None
