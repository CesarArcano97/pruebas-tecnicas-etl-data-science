"""
Validación de layout (nivel archivo) y de fila (nivel dato) — Fase 4 §1-3.
"""
import re
from datetime import datetime
from typing import List, Optional, Tuple

from etl_visitas.modelos import FilaEstadistica, ResultadoValidacionFila, ResultadoValidacionLayout, TipoError

# None = comodín: la columna 2 varía de nombre entre archivos reales (jk/jyv/fgh),
# se acepta cualquier valor no vacío (Fase 4, decisión 1).
COLUMNAS_ESPERADAS = [
    "email", None, "Badmail", "Baja", "Fecha envio", "Fecha open",
    "Opens", "Opens virales", "Fecha click", "Clicks", "Clicks virales",
    "Links", "IPs", "Navegadores", "Plataformas",
]

REGEX_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
FORMATO_FECHA = "%d/%m/%Y %H:%M"


def validar_layout(header: List[str]) -> ResultadoValidacionLayout:
    if len(header) != len(COLUMNAS_ESPERADAS):
        return ResultadoValidacionLayout(
            False, f"se esperaban {len(COLUMNAS_ESPERADAS)} columnas, se encontraron {len(header)}"
        )
    for i, esperado in enumerate(COLUMNAS_ESPERADAS):
        if esperado is None:
            if not header[i].strip():
                return ResultadoValidacionLayout(False, f"columna {i + 1} no puede estar vacía en el header")
            continue
        if header[i] != esperado:
            return ResultadoValidacionLayout(
                False, f"columna {i + 1}: se esperaba '{esperado}', se encontró '{header[i]}'"
            )
    return ResultadoValidacionLayout(True)


def _parsear_fecha_opcional(valor: str, nombre_campo: str) -> Tuple[Optional[datetime], Optional[str]]:
    """Retorna (fecha, error). '-' es un valor válido que representa NULL, no un error."""
    if valor == "-":
        return None, None
    try:
        return datetime.strptime(valor, FORMATO_FECHA), None
    except ValueError:
        return None, f"{nombre_campo}='{valor}' no cumple el formato dd/mm/yyyy HH:mm"


def _entero_no_negativo(valor: str, nombre_campo: str) -> Tuple[Optional[int], Optional[str]]:
    try:
        n = int(valor)
    except ValueError:
        return None, f"{nombre_campo}='{valor}' no es un entero"
    if n < 0:
        return None, f"{nombre_campo}='{valor}' no puede ser negativo"
    return n, None


def validar_fila(campos: List[str]) -> ResultadoValidacionFila:
    if len(campos) != 15:
        return ResultadoValidacionFila(
            False, tipo_error=TipoError.COLUMNAS_INSUFICIENTES,
            detalle=f"{len(campos)} campos en vez de 15",
        )

    (email, campo_jyv, badmail, baja, f_envio, f_open, opens, opens_v,
     f_click, clicks, clicks_v, links, ips, nav, plat) = campos

    if not email or not REGEX_EMAIL.match(email):
        return ResultadoValidacionFila(
            False, tipo_error=TipoError.EMAIL_INVALIDO, detalle=f"'{email}' no cumple formato de email"
        )

    fecha_envio, err = _parsear_fecha_opcional(f_envio, "Fecha envio")
    if err:
        return ResultadoValidacionFila(False, tipo_error=TipoError.FECHA_INVALIDA, detalle=err)
    if fecha_envio is None:
        return ResultadoValidacionFila(
            False, tipo_error=TipoError.FECHA_INVALIDA, detalle="Fecha envio no puede ser '-'"
        )

    fecha_open, err = _parsear_fecha_opcional(f_open, "Fecha open")
    if err:
        return ResultadoValidacionFila(False, tipo_error=TipoError.FECHA_INVALIDA, detalle=err)

    fecha_click, err = _parsear_fecha_opcional(f_click, "Fecha click")
    if err:
        return ResultadoValidacionFila(False, tipo_error=TipoError.FECHA_INVALIDA, detalle=err)

    valores_numericos = {}
    for nombre, valor in [("Opens", opens), ("Opens virales", opens_v),
                           ("Clicks", clicks), ("Clicks virales", clicks_v)]:
        n, err = _entero_no_negativo(valor, nombre)
        if err:
            return ResultadoValidacionFila(False, tipo_error=TipoError.CAMPO_NUMERICO_INVALIDO, detalle=err)
        valores_numericos[nombre] = n

    fila = FilaEstadistica(
        email=email,
        campo_jyv=campo_jyv or None,
        badmail=badmail or None,
        baja=baja or None,
        fecha_envio=fecha_envio,
        fecha_open=fecha_open,
        opens=valores_numericos["Opens"],
        opens_virales=valores_numericos["Opens virales"],
        fecha_click=fecha_click,
        clicks=valores_numericos["Clicks"],
        clicks_virales=valores_numericos["Clicks virales"],
        links=links or None,
        ips=ips or None,
        navegadores=nav or None,
        plataformas=plat or None,
    )
    return ResultadoValidacionFila(True, fila=fila)
