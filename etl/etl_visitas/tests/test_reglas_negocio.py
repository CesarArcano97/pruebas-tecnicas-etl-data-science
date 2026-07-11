from datetime import date

import pytest

from etl_visitas.modelos import EstadoVisitante
from etl_visitas.reglas_negocio import aplicar_visita

# Nota: aplicar_visita SOLO acumula (visita = Opens, respuesta Vinkos p.1). El reinicio
# de visitas_anio/mes_actual NO vive aquí: es un reset global por fecha de ejecución
# (respuesta Vinkos p.2), probado a nivel repositorio/end-to-end, no en esta función pura.


def test_visitante_nuevo():
    estado = aplicar_visita(None, "a@x.com", date(2013, 2, 8), opens=2)
    assert estado.fecha_primera_visita == date(2013, 2, 8)
    assert estado.fecha_ultima_visita == date(2013, 2, 8)
    assert estado.visitas_totales == 2
    assert estado.visitas_anio_actual == 2
    assert estado.visitas_mes_actual == 2


def test_segunda_visita_acumula():
    previo = EstadoVisitante("a@x.com", date(2013, 2, 8), date(2013, 2, 8), 2, 2, 2)
    nuevo = aplicar_visita(previo, "a@x.com", date(2013, 2, 20), opens=3)
    assert nuevo.visitas_totales == 5
    assert nuevo.visitas_anio_actual == 5
    assert nuevo.visitas_mes_actual == 5
    assert nuevo.fecha_ultima_visita == date(2013, 2, 20)
    assert nuevo.fecha_primera_visita == date(2013, 2, 8)  # no cambia (es la más antigua)


def test_evento_mas_nuevo_avanza_fecha_ultima():
    previo = EstadoVisitante("a@x.com", date(2013, 2, 8), date(2013, 2, 20), 5, 5, 5)
    nuevo = aplicar_visita(previo, "a@x.com", date(2013, 3, 1), opens=1)
    # el reset de mes/año NO ocurre aquí (se hace global al inicio de la corrida):
    # esta función solo acumula, por eso anio/mes suben aunque cambie el mes del evento.
    assert nuevo.visitas_totales == 6
    assert nuevo.visitas_anio_actual == 6
    assert nuevo.visitas_mes_actual == 6
    assert nuevo.fecha_ultima_visita == date(2013, 3, 1)


def test_evento_fuera_de_orden_retrocede_primera_no_ultima():
    # archivo atrasado: llega un evento de enero después de uno de marzo.
    previo = EstadoVisitante("a@x.com", date(2013, 2, 5), date(2013, 3, 10), 5, 5, 2)
    nuevo = aplicar_visita(previo, "a@x.com", date(2013, 1, 15), opens=3)

    assert nuevo.fecha_ultima_visita == date(2013, 3, 10)   # MAX: no retrocede
    assert nuevo.fecha_primera_visita == date(2013, 1, 15)  # MIN: sí retrocede (evento más antiguo)
    assert nuevo.visitas_totales == 8                       # siempre acumula
    assert nuevo.visitas_anio_actual == 8                   # acumula (reset es global, no aquí)
    assert nuevo.visitas_mes_actual == 5


def test_opens_cero_no_debe_llamarse():
    with pytest.raises(ValueError):
        aplicar_visita(None, "a@x.com", date(2013, 2, 8), opens=0)
