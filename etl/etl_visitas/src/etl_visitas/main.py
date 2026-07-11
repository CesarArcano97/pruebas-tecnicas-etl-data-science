"""
Orquestador del ETL (Fase 5): ejecutar_etl_diario() + procesar_archivo().

Une extractor, validadores, reglas de negocio y repositorio siguiendo el
pseudocódigo unificado de docs/05-pseudocodigo.md.
"""
import hashlib
import logging
import shutil
import zipfile
from datetime import datetime
from pathlib import Path
from typing import List

from etl_visitas.config import Config, cargar_config
from etl_visitas.extractor import Extractor, ExtractorLocalDemo
from etl_visitas.modelos import ArchivoRemoto, EstadoControl, ResultadoProcesarArchivo
from etl_visitas.notificaciones import Notificador, NotificadorConsola
from etl_visitas.parser_csv import leer_filas_crudas
from etl_visitas.reglas_negocio import aplicar_visita
from etl_visitas.repositorio import Repositorio, conectar
from etl_visitas.validadores import validar_fila, validar_layout

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("etl_visitas.main")


def _calcular_hash(ruta: Path) -> str:
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for bloque in iter(lambda: f.read(8192), b""):
            h.update(bloque)
    return h.hexdigest()


def _crear_zip_backup(ruta_local: Path, dir_bckp: Path) -> Path:
    dir_bckp.mkdir(parents=True, exist_ok=True)
    ruta_zip = dir_bckp / f"{ruta_local.stem}.zip"
    with zipfile.ZipFile(ruta_zip, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.write(ruta_local, arcname=ruta_local.name)
    return ruta_zip


def _mover_a_rechazados(ruta_local: Path, dir_rechazados: Path) -> Path:
    dir_rechazados.mkdir(parents=True, exist_ok=True)
    destino = dir_rechazados / ruta_local.name
    shutil.move(str(ruta_local), str(destino))
    return destino


def adquirir_lock_ejecucion(ruta_lock: Path) -> bool:
    try:
        ruta_lock.touch(exist_ok=False)
        return True
    except FileExistsError:
        return False


def liberar_lock_ejecucion(ruta_lock: Path) -> None:
    ruta_lock.unlink(missing_ok=True)


def procesar_archivo(archivo: ArchivoRemoto, extractor: Extractor, repo: Repositorio,
                      config: Config, notificador: Notificador) -> ResultadoProcesarArchivo:
    # --- paso 5 (Fase 2): lock EN_PROCESO vigente de otra corrida ---
    lock_activo = repo.buscar_lock_activo(archivo.nombre, config.timeout_lock_horas)
    if lock_activo is not None:
        notificador.info(f"{archivo.nombre}: lock activo de otra corrida, se omite en esta corrida")
        return ResultadoProcesarArchivo(archivo.nombre, EstadoControl.ERROR_INFRA, mensaje="lock activo")

    completado_previo = repo.buscar_control_carga_completado(archivo.nombre)

    # --- pasos 1-3 (Fase 2): descarga e integridad ---
    try:
        ruta_local = extractor.descargar(archivo, config.dir_landing)
        if ruta_local.stat().st_size != archivo.tamano:
            raise IOError(f"tamaño descargado no coincide con el listado ({ruta_local.stat().st_size} != {archivo.tamano})")
    except Exception as e:
        repo.registrar_control_carga(archivo.nombre, None, EstadoControl.ERROR_INFRA)
        notificador.alerta(f"fallo al descargar/verificar {archivo.nombre}: {e}")
        return ResultadoProcesarArchivo(archivo.nombre, EstadoControl.ERROR_INFRA, mensaje=str(e))

    hash_actual = _calcular_hash(ruta_local)

    # --- paso 4 (Fase 2): idempotencia por nombre + hash ---
    if completado_previo is not None:
        if completado_previo["hash_contenido"] == hash_actual:
            notificador.info(f"{archivo.nombre} ya cargado previamente (mismo contenido), se omite")
            # el archivo no debería seguir en el origen (ya se borró tras la carga original);
            # si sigue apareciendo, se reintenta el borrado para no revisarlo en cada corrida.
            extractor.borrar(archivo)
        else:
            notificador.alerta(
                f"'{archivo.nombre}' ya se cargó antes con contenido DISTINTO "
                f"(hash previo={completado_previo['hash_contenido']}, actual={hash_actual})"
            )
            # aquí NO se borra del origen: se preserva para investigación manual de la anomalía.
        ruta_local.unlink(missing_ok=True)
        return ResultadoProcesarArchivo(archivo.nombre, EstadoControl.COMPLETADO, mensaje="duplicado, omitido")

    # --- paso 5 (Fase 2): registrar lock ---
    id_control = repo.registrar_control_carga(archivo.nombre, hash_actual, EstadoControl.EN_PROCESO)

    # --- paso 6 (Fase 2) + Fase 4 §1: validación de layout ---
    filas_iter = leer_filas_crudas(ruta_local)
    _, header, _ = next(filas_iter)
    resultado_layout = validar_layout(header)
    if not resultado_layout.es_valido:
        _mover_a_rechazados(ruta_local, config.dir_rechazados)
        repo.actualizar_control_carga(id_control, EstadoControl.RECHAZADO_LAYOUT, mensaje=resultado_layout.motivo)
        notificador.alerta(f"{archivo.nombre} rechazado por layout: {resultado_layout.motivo}")
        return ResultadoProcesarArchivo(archivo.nombre, EstadoControl.RECHAZADO_LAYOUT, mensaje=resultado_layout.motivo)

    # --- paso 7 (Fase 2) + Fase 4 §2-3: parseo y validación de filas ---
    filas_validas = []
    filas_con_error = []
    for num_linea, campos, cruda in filas_iter:
        resultado = validar_fila(campos)
        if resultado.es_valida:
            filas_validas.append((num_linea, resultado.fila))
        else:
            filas_con_error.append((num_linea, cruda, resultado.tipo_error, resultado.detalle))

    # Fase 4 §4.4: no se requiere ordenar — aplicar_visita acumula y usa MIN/MAX de
    # fecha, así que el resultado es independiente del orden de las filas.

    # --- pasos 8-9 (Fase 2): carga transaccional ---
    try:
        repo.iniciar_transaccion()
        for num_linea, fila in filas_validas:
            repo.insertar_estadistica(archivo.nombre, num_linea, fila)
            if fila.opens > 0 and fila.fecha_open is not None:
                estado_previo = repo.obtener_visitante_for_update(fila.email)
                nuevo_estado = aplicar_visita(estado_previo, fila.email, fila.fecha_open.date(), fila.opens)
                repo.upsert_visitante(nuevo_estado)
        for num_linea, cruda, tipo, detalle in filas_con_error:
            repo.insertar_error(archivo.nombre, num_linea, cruda, tipo, detalle)
        repo.commit()
    except Exception as e:
        repo.rollback()
        repo.actualizar_control_carga(id_control, EstadoControl.ERROR_INFRA, mensaje=str(e))
        notificador.alerta(f"fallo durante la carga transaccional de {archivo.nombre}: {e}")
        return ResultadoProcesarArchivo(archivo.nombre, EstadoControl.ERROR_INFRA, mensaje=str(e))

    total_filas = len(filas_validas) + len(filas_con_error)
    tasa_error = (len(filas_con_error) / total_filas) if total_filas else 0.0

    # --- pasos 10-11 (Fase 2): backup y borrado en origen, solo tras commit exitoso ---
    _crear_zip_backup(ruta_local, config.dir_bckp)
    extractor.borrar(archivo)
    ruta_local.unlink(missing_ok=True)

    # --- paso 12 (Fase 2): cerrar control con métricas ---
    estado_final = (
        EstadoControl.ALERTA_TASA_ERROR if tasa_error > config.umbral_tasa_error else EstadoControl.COMPLETADO
    )
    repo.actualizar_control_carga(
        id_control, estado_final,
        filas_leidas=total_filas, filas_validas=len(filas_validas),
        filas_error=len(filas_con_error), tasa_error=round(tasa_error * 100, 2),
    )

    if estado_final == EstadoControl.ALERTA_TASA_ERROR:
        notificador.alerta(f"{archivo.nombre} tuvo {tasa_error:.0%} de filas con error (umbral {config.umbral_tasa_error:.0%})")

    return ResultadoProcesarArchivo(
        archivo.nombre, estado_final, filas_leidas=total_filas,
        filas_validas=len(filas_validas), filas_error=len(filas_con_error), tasa_error=tasa_error,
    )


def _resetear_periodo_si_corresponde(repo: Repositorio, notificador: Notificador) -> None:
    """Fase 4 §4.2 Paso A: reinicia visitas_anio/mes_actual si la corrida cruzó de
    mes/año respecto de la última corrida registrada (período anclado a la fecha de
    ejecución — respuesta Vinkos p.2)."""
    ultima = repo.obtener_ultima_fecha_ejecucion()
    if ultima is None:
        return  # primera corrida: no hay período previo que cerrar
    ahora = datetime.now()
    reset_anio = ahora.year != ultima.year
    reset_mes = reset_anio or (ahora.month != ultima.month)
    if reset_anio or reset_mes:
        repo.resetear_contadores_periodo(reset_anio, reset_mes)
        notificador.info(
            f"reset de período: última ejecución {ultima:%Y-%m} vs. hoy {ahora:%Y-%m} "
            f"(anio={'sí' if reset_anio else 'no'}, mes={'sí' if reset_mes else 'no'})"
        )


def _notificar_resumen(resultados: List[ResultadoProcesarArchivo], notificador: Notificador) -> None:
    completados = sum(1 for r in resultados if r.estado == EstadoControl.COMPLETADO)
    rechazados = sum(1 for r in resultados if r.estado == EstadoControl.RECHAZADO_LAYOUT)
    con_error = sum(1 for r in resultados if r.estado == EstadoControl.ERROR_INFRA)
    alertas = sum(1 for r in resultados if r.estado == EstadoControl.ALERTA_TASA_ERROR)
    notificador.info(
        f"Resumen de la corrida: {len(resultados)} archivo(s) — "
        f"{completados} completados, {alertas} con alerta de tasa de error, "
        f"{rechazados} rechazados por layout, {con_error} con error de infraestructura"
    )


def ejecutar_etl_diario(config: Config = None) -> List[ResultadoProcesarArchivo]:
    config = config or cargar_config()
    notificador = NotificadorConsola()
    ruta_lock = config.dir_landing.parent / ".etl_ejecucion.lock"

    if not adquirir_lock_ejecucion(ruta_lock):
        notificador.info("una corrida anterior sigue en curso, se omite este disparo")
        return []

    resultados: List[ResultadoProcesarArchivo] = []
    conn = None
    try:
        extractor = ExtractorLocalDemo(config.dir_origen_demo)
        conn = conectar(config)
        repo = Repositorio(conn)

        try:
            archivos = extractor.listar_archivos()
        except Exception as e:
            notificador.alerta(f"no se pudo listar archivos en el origen: {e}")
            return []

        archivos.sort(key=lambda a: a.fecha_modificacion)  # Fase 5, decisión 1

        # Fase 4 §4.2 Paso A: reset global de contadores de período según la fecha de
        # ejecución (respuesta Vinkos p.2). Debe correr ANTES de procesar archivos, para
        # que MAX(control_carga.fecha_inicio) refleje la corrida anterior, no la actual.
        _resetear_periodo_si_corresponde(repo, notificador)

        for archivo in archivos:
            resultados.append(procesar_archivo(archivo, extractor, repo, config, notificador))

        _notificar_resumen(resultados, notificador)
    finally:
        if conn is not None:
            conn.close()
        liberar_lock_ejecucion(ruta_lock)

    return resultados


if __name__ == "__main__":
    ejecutar_etl_diario()
