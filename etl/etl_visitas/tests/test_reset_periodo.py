"""
Prueba de la decisión de reset global de período (Fase 4 §4.2 Paso A).

El período 'actual' se ancla a la fecha de ejecución (respuesta Vinkos p.2). Esta lógica
vive en main._resetear_periodo_si_corresponde y se apoya en dos métodos del repositorio.
Aquí se prueba la DECISIÓN (qué contadores se reinician) con un repo-stub, sin MySQL,
para que sea reproducible y sin efectos de lado. La ejecución del UPDATE en sí es SQL
trivial y se valida end-to-end contra la BD real.
"""
from datetime import datetime
from unittest.mock import patch

from etl_visitas.main import _resetear_periodo_si_corresponde


class RepoStub:
    def __init__(self, ultima_ejecucion):
        self._ultima = ultima_ejecucion
        self.reset_llamado_con = None

    def obtener_ultima_fecha_ejecucion(self):
        return self._ultima

    def resetear_contadores_periodo(self, reset_anio, reset_mes):
        self.reset_llamado_con = (reset_anio, reset_mes)


class NotifStub:
    def info(self, *a, **k):
        pass


def _correr(ultima, hoy):
    repo = RepoStub(ultima)
    with patch("etl_visitas.main.datetime") as dt:
        dt.now.return_value = hoy
        _resetear_periodo_si_corresponde(repo, NotifStub())
    return repo.reset_llamado_con


def test_primera_corrida_no_resetea():
    # sin ejecución previa registrada -> no hay período que cerrar
    assert _correr(None, datetime(2026, 7, 7)) is None


def test_mismo_mes_no_resetea():
    assert _correr(datetime(2026, 7, 1), datetime(2026, 7, 7)) is None


def test_cambio_de_mes_resetea_solo_mes():
    assert _correr(datetime(2026, 6, 30), datetime(2026, 7, 1)) == (False, True)


def test_cambio_de_anio_resetea_mes_y_anio():
    assert _correr(datetime(2025, 12, 31), datetime(2026, 1, 1)) == (True, True)


def test_mismo_mes_distinto_dia_no_resetea():
    assert _correr(datetime(2026, 7, 7, 8, 0), datetime(2026, 7, 7, 20, 0)) is None
