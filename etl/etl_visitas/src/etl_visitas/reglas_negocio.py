"""
Regla de negocio de actualización de `visitante` — Fase 4 §4.

Función pura (sin I/O) para que sea trivialmente testeable: recibe el estado
previo (o None si el email es nuevo) y el evento de visita, y retorna el
nuevo estado. La persistencia (SELECT ... FOR UPDATE / INSERT / UPDATE) vive
en repositorio.py.

Regla de negocio (respuesta de Vinkos):
- visita = Opens (p.1); la fecha del evento es `Fecha open`. Se excluyen los
  virales (decisión B): nunca se le pasa `opens_virales` a esta función.
- El período "actual" se ancla a la fecha de EJECUCIÓN del proceso (p.2), no a
  la del evento. Por eso el reinicio de visitas_anio_actual/visitas_mes_actual
  NO vive aquí: es un reset global que la corrida aplica una sola vez al inicio
  (ver repositorio.resetear_contadores_periodo + main.ejecutar_etl_diario).
  Esta función/home/cesar/Documentos/VinkOs/Entregables/etl/Reporte_ETL.pdf, en consecuencia, SOLO acumula — sin condición de período ni de
  orden. Eso la vuelve independiente del orden de procesamiento de las filas.
"""
from datetime import date

from etl_visitas.modelos import EstadoVisitante


def aplicar_visita(
    estado_previo: EstadoVisitante | None,
    email: str,
    fecha_evento: date,
    opens: int,
) -> EstadoVisitante:
    """
    Calcula el nuevo estado de `visitante` tras un evento con Opens > 0.

    - visitas_totales/anio_actual/mes_actual acumulan `opens` (el reset de
      período ya se aplicó globalmente al inicio de la corrida).
    - fecha_primera_visita = MIN, fecha_ultima_visita = MAX sobre `Fecha open`,
      así el resultado es indiferente al orden de las filas.
    """
    if opens <= 0:
        raise ValueError("aplicar_visita solo debe llamarse con opens > 0")

    if estado_previo is None:
        return EstadoVisitante(
            email=email,
            fecha_primera_visita=fecha_evento,
            fecha_ultima_visita=fecha_evento,
            visitas_totales=opens,
            visitas_anio_actual=opens,
            visitas_mes_actual=opens,
        )

    return EstadoVisitante(
        email=email,
        fecha_primera_visita=min(estado_previo.fecha_primera_visita, fecha_evento),
        fecha_ultima_visita=max(estado_previo.fecha_ultima_visita, fecha_evento),
        visitas_totales=estado_previo.visitas_totales + opens,
        visitas_anio_actual=estado_previo.visitas_anio_actual + opens,
        visitas_mes_actual=estado_previo.visitas_mes_actual + opens,
    )
