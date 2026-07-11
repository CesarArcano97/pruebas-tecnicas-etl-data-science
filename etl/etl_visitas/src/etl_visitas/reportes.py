"""Reporte de bitácora (Fase 8 §5): se deriva de `control_carga`, sin tabla nueva."""
from etl_visitas.config import cargar_config
from etl_visitas.repositorio import conectar


def reporte_mensual(anio: int, mes: int) -> dict:
    config = cargar_config()
    conn = conectar(config)
    try:
        with conn.cursor() as cur:
            cur.execute(
                """SELECT
                       COUNT(*) AS archivos_procesados,
                       SUM(CASE WHEN estado = 'COMPLETADO' THEN 1 ELSE 0 END) AS archivos_completados,
                       SUM(CASE WHEN estado = 'RECHAZADO_LAYOUT' THEN 1 ELSE 0 END) AS archivos_rechazados,
                       SUM(CASE WHEN estado = 'ALERTA_TASA_ERROR' THEN 1 ELSE 0 END) AS archivos_con_alerta,
                       SUM(CASE WHEN estado = 'ERROR_INFRA' THEN 1 ELSE 0 END) AS archivos_con_error_infra,
                       COALESCE(SUM(filas_leidas), 0) AS filas_leidas,
                       COALESCE(SUM(filas_validas), 0) AS filas_validas,
                       COALESCE(SUM(filas_error), 0) AS filas_error
                   FROM control_carga
                   WHERE YEAR(fecha_inicio) = %s AND MONTH(fecha_inicio) = %s""",
                (anio, mes),
            )
            return cur.fetchone()
    finally:
        conn.close()


def imprimir_reporte_mensual(anio: int, mes: int) -> None:
    r = reporte_mensual(anio, mes)
    print(f"Reporte {anio}-{mes:02d}")
    print(f"  Archivos procesados:        {r['archivos_procesados']}")
    print(f"    - completados:            {r['archivos_completados']}")
    print(f"    - con alerta tasa error:  {r['archivos_con_alerta']}")
    print(f"    - rechazados por layout:  {r['archivos_rechazados']}")
    print(f"    - con error de infra:     {r['archivos_con_error_infra']}")
    print(f"  Filas leídas:               {r['filas_leidas']}")
    print(f"  Filas válidas:              {r['filas_validas']}")
    print(f"  Filas con error:            {r['filas_error']}")


if __name__ == "__main__":
    from datetime import date

    hoy = date.today()
    imprimir_reporte_mensual(hoy.year, hoy.month)
