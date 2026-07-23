"""
Prueba de idempotencia por reproceso de archivo (Fase 2, decisión 3 / Fase 0 §1).

Cubre un hueco de cobertura detectado en el repaso pre-entrevista: existían
tests de la DECISIÓN de reset de período (test_reset_periodo.py) y de la
función pura de acumulación (test_reglas_negocio.py), pero ninguno ejercitaba
la lógica de detección de "archivo ya cargado" de main.procesar_archivo
(líneas 83-99: nombre + hash SHA-256 de contenido). Se prueba aquí con un
repositorio y un extractor stub, sin MySQL, siguiendo el mismo patrón de
test_reset_periodo.py. La ejecución del SQL real ya está validada
end-to-end contra la base (ver README, "Casos de robustez verificados
manualmente").
"""
import hashlib
from datetime import datetime
from pathlib import Path

from etl_visitas.config import Config
from etl_visitas.main import procesar_archivo
from etl_visitas.modelos import ArchivoRemoto, EstadoControl


def _config(tmp_path: Path) -> Config:
    return Config(
        db_host="", db_port=0, db_name="", db_user="", db_password="",
        umbral_tasa_error=0.20, timeout_lock_horas=2.0,
        dir_landing=tmp_path / "landing",
        dir_rechazados=tmp_path / "rechazados",
        dir_bckp=tmp_path / "bckp",
        dir_origen_demo=tmp_path / "origen",
    )


def _archivo(nombre: str, contenido: bytes) -> ArchivoRemoto:
    return ArchivoRemoto(
        nombre=nombre, tamano=len(contenido),
        fecha_modificacion=datetime(2013, 2, 8), referencia="origen-stub",
    )


class ExtractorStub:
    """Simula la descarga escribiendo `contenido` tal cual en landing/."""

    def __init__(self, contenido: bytes):
        self.contenido = contenido
        self.borrado = False

    def descargar(self, archivo, destino_dir):
        destino_dir.mkdir(parents=True, exist_ok=True)
        destino = destino_dir / archivo.nombre
        destino.write_bytes(self.contenido)
        return destino

    def borrar(self, archivo):
        self.borrado = True


class RepoStub:
    """Repositorio en memoria: basta con lo que procesar_archivo llama antes
    de decidir que el archivo es un duplicado (no llega a abrir transacción)."""

    def __init__(self, completado_previo=None, lock_activo=None):
        self._completado_previo = completado_previo
        self._lock_activo = lock_activo
        self.registrar_control_carga_llamado = False
        self.iniciar_transaccion_llamado = False

    def buscar_lock_activo(self, nombre_archivo, timeout_horas):
        return self._lock_activo

    def buscar_control_carga_completado(self, nombre_archivo):
        return self._completado_previo

    def registrar_control_carga(self, *args, **kwargs):
        self.registrar_control_carga_llamado = True
        return 1

    def iniciar_transaccion(self):
        self.iniciar_transaccion_llamado = True


class NotifStub:
    def __init__(self):
        self.infos = []
        self.alertas = []

    def info(self, mensaje):
        self.infos.append(mensaje)

    def alerta(self, mensaje):
        self.alertas.append(mensaje)

    def escalar(self, mensaje):
        pass


def test_reproceso_mismo_archivo_mismo_hash_se_omite_y_borra_origen(tmp_path):
    """Correr el pipeline dos veces sobre el mismo archivo no debe recargarlo:
    se detecta por nombre + hash y solo se limpia el origen (idempotencia)."""
    contenido = b"email,jk,Badmail,Baja,Fecha envio,Fecha open\ncontenido identico\n"
    hash_esperado = hashlib.sha256(contenido).hexdigest()

    extractor = ExtractorStub(contenido)
    repo = RepoStub(completado_previo={"hash_contenido": hash_esperado})
    notif = NotifStub()

    resultado = procesar_archivo(
        _archivo("report_7.txt", contenido), extractor, repo, _config(tmp_path), notif
    )

    assert resultado.estado == EstadoControl.COMPLETADO
    assert resultado.mensaje == "duplicado, omitido"
    assert extractor.borrado is True
    assert repo.registrar_control_carga_llamado is False
    assert repo.iniciar_transaccion_llamado is False
    assert notif.alertas == []


def test_mismo_nombre_contenido_distinto_es_anomalia_no_se_borra(tmp_path):
    """Un archivo con el mismo nombre pero contenido distinto no es un
    reproceso normal: se alerta y se preserva el origen para investigación
    manual, en vez de tratarlo como duplicado silencioso."""
    contenido_actual = b"email,jk,Badmail,Baja,Fecha envio,Fecha open\ncontenido NUEVO\n"
    hash_previo_distinto = hashlib.sha256(b"contenido viejo, ya cargado antes").hexdigest()

    extractor = ExtractorStub(contenido_actual)
    repo = RepoStub(completado_previo={"hash_contenido": hash_previo_distinto})
    notif = NotifStub()

    resultado = procesar_archivo(
        _archivo("report_7.txt", contenido_actual), extractor, repo, _config(tmp_path), notif
    )

    assert resultado.estado == EstadoControl.COMPLETADO
    assert resultado.mensaje == "duplicado, omitido"
    assert extractor.borrado is False
    assert len(notif.alertas) == 1
    assert repo.iniciar_transaccion_llamado is False
