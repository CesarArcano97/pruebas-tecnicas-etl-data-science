"""
Parseo de filas del archivo origen (Fase 4 §2).

Usa el módulo `csv` estándar de Python porque ya resuelve correctamente los
campos con comillas y comas embebidas (ej. IPs = "65.49.14.78,65.49.14.93"),
que romperían un split ingenuo por coma.
"""
import csv
from typing import Iterator, List, Tuple


def leer_filas_crudas(ruta: str) -> Iterator[Tuple[int, List[str], str]]:
    """Produce (numero_de_linea, campos_parseados, linea_cruda) para cada línea del archivo.

    numero_de_linea empieza en 1 (el header). El llamador decide si procesar
    desde la línea 2 en adelante.
    """
    with open(ruta, newline="", encoding="utf-8") as f:
        lineas_crudas = f.readlines()

    reader = csv.reader(iter(lineas_crudas))
    for num_linea, (linea_cruda, campos) in enumerate(zip(lineas_crudas, reader), start=1):
        yield num_linea, campos, linea_cruda.rstrip("\r\n")
