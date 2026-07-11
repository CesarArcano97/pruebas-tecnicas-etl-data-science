"""
Acceso a MySQL para las 4 tablas del diseño (Fase 3).

Encapsula SQL en un solo lugar; el resto del código no conoce sentencias SQL.
Las operaciones de `control_carga` (registrar/actualizar lock) se comprometen
de inmediato (autocommit) porque deben ser visibles fuera de la transacción
de carga de datos de un archivo. La carga de `estadistica`/`errores`/`visitante`
para un archivo se maneja en una única transacción explícita (Fase 2, decisión 1).
"""
from datetime import datetime, timedelta
from typing import Optional

import pymysql
import pymysql.cursors

from etl_visitas.config import Config
from etl_visitas.modelos import EstadoControl, EstadoVisitante, FilaEstadistica, TipoError


def conectar(config: Config) -> pymysql.connections.Connection:
    return pymysql.connect(
        host=config.db_host,
        port=config.db_port,
        user=config.db_user,
        password=config.db_password,
        database=config.db_name,
        charset="utf8mb4",
        cursorclass=pymysql.cursors.DictCursor,
        autocommit=False,
    )


class Repositorio:
    def __init__(self, conn: pymysql.connections.Connection):
        self.conn = conn

    # --- control_carga -----------------------------------------------------

    def buscar_control_carga_completado(self, nombre_archivo: str) -> Optional[dict]:
        with self.conn.cursor() as cur:
            cur.execute(
                "SELECT * FROM control_carga WHERE nombre_archivo = %s AND estado = %s "
                "ORDER BY fecha_inicio DESC LIMIT 1",
                (nombre_archivo, EstadoControl.COMPLETADO.value),
            )
            fila = cur.fetchone()
        self.conn.commit()
        return fila

    def buscar_lock_activo(self, nombre_archivo: str, timeout_horas: float) -> Optional[dict]:
        with self.conn.cursor() as cur:
            cur.execute(
                "SELECT * FROM control_carga WHERE nombre_archivo = %s AND estado = %s "
                "ORDER BY fecha_inicio DESC LIMIT 1",
                (nombre_archivo, EstadoControl.EN_PROCESO.value),
            )
            fila = cur.fetchone()
        self.conn.commit()
        if fila is None:
            return None
        limite = fila["fecha_inicio"] + timedelta(hours=timeout_horas)
        if datetime.now() < limite:
            return fila  # lock vigente
        return None  # lock abandonado (venció el timeout), se puede reintentar

    def registrar_control_carga(self, nombre_archivo: str, hash_contenido: Optional[str],
                                 estado: EstadoControl) -> int:
        with self.conn.cursor() as cur:
            cur.execute(
                "INSERT INTO control_carga (nombre_archivo, hash_contenido, estado) VALUES (%s, %s, %s)",
                (nombre_archivo, hash_contenido, estado.value),
            )
            id_control = cur.lastrowid
        self.conn.commit()
        return id_control

    def actualizar_control_carga(self, id_control: int, estado: EstadoControl,
                                  filas_leidas: Optional[int] = None,
                                  filas_validas: Optional[int] = None,
                                  filas_error: Optional[int] = None,
                                  tasa_error: Optional[float] = None,
                                  mensaje: Optional[str] = None) -> None:
        with self.conn.cursor() as cur:
            cur.execute(
                """UPDATE control_carga
                   SET estado = %s, fecha_fin = NOW(), filas_leidas = %s, filas_validas = %s,
                       filas_error = %s, tasa_error = %s, mensaje = %s
                   WHERE id = %s""",
                (estado.value, filas_leidas, filas_validas, filas_error, tasa_error, mensaje, id_control),
            )
        self.conn.commit()

    def obtener_ultima_fecha_ejecucion(self) -> Optional[datetime]:
        """MAX(fecha_inicio) de control_carga = inicio de la última corrida registrada.

        Sirve para decidir el reset de período (Fase 4 §4.2 Paso A). Debe llamarse
        ANTES de registrar cualquier control_carga de la corrida en curso, para que
        el MAX aún refleje la corrida anterior y no la actual.
        """
        with self.conn.cursor() as cur:
            cur.execute("SELECT MAX(fecha_inicio) AS ultima FROM control_carga")
            fila = cur.fetchone()
        self.conn.commit()
        return fila["ultima"] if fila else None

    def resetear_contadores_periodo(self, reset_anio: bool, reset_mes: bool) -> None:
        """Reset global de visitas_anio_actual/visitas_mes_actual (respuesta Vinkos p.2).

        El período 'actual' se ancla a la fecha de ejecución: cuando la corrida cruza
        a un mes/año nuevo respecto de la anterior, se ponen en 0 los contadores del
        período cerrado, para TODA la tabla, antes de acumular los eventos del día.
        """
        sets = []
        if reset_anio:
            sets.append("visitas_anio_actual = 0")
        if reset_mes:
            sets.append("visitas_mes_actual = 0")
        if not sets:
            return
        with self.conn.cursor() as cur:
            cur.execute(f"UPDATE visitante SET {', '.join(sets)}")
        self.conn.commit()

    # --- visitante -----------------------------------------------------------

    def obtener_visitante_for_update(self, email: str) -> Optional[EstadoVisitante]:
        """Debe llamarse dentro de una transacción activa (bloquea la fila hasta el commit)."""
        with self.conn.cursor() as cur:
            cur.execute("SELECT * FROM visitante WHERE email = %s FOR UPDATE", (email,))
            fila = cur.fetchone()
        if fila is None:
            return None
        return EstadoVisitante(
            email=fila["email"],
            fecha_primera_visita=fila["fecha_primera_visita"],
            fecha_ultima_visita=fila["fecha_ultima_visita"],
            visitas_totales=fila["visitas_totales"],
            visitas_anio_actual=fila["visitas_anio_actual"],
            visitas_mes_actual=fila["visitas_mes_actual"],
        )

    def upsert_visitante(self, estado: EstadoVisitante) -> None:
        with self.conn.cursor() as cur:
            cur.execute(
                """INSERT INTO visitante
                       (email, fecha_primera_visita, fecha_ultima_visita,
                        visitas_totales, visitas_anio_actual, visitas_mes_actual)
                   VALUES (%s, %s, %s, %s, %s, %s)
                   ON DUPLICATE KEY UPDATE
                       fecha_ultima_visita = VALUES(fecha_ultima_visita),
                       visitas_totales = VALUES(visitas_totales),
                       visitas_anio_actual = VALUES(visitas_anio_actual),
                       visitas_mes_actual = VALUES(visitas_mes_actual)""",
                (estado.email, estado.fecha_primera_visita, estado.fecha_ultima_visita,
                 estado.visitas_totales, estado.visitas_anio_actual, estado.visitas_mes_actual),
            )

    # --- estadistica / errores -------------------------------------------------

    def insertar_estadistica(self, archivo_origen: str, num_linea: int, fila: FilaEstadistica) -> None:
        with self.conn.cursor() as cur:
            cur.execute(
                """INSERT INTO estadistica
                       (archivo_origen, num_linea, email, campo_jyv, badmail, baja,
                        fecha_envio, fecha_open, opens, opens_virales,
                        fecha_click, clicks, clicks_virales, links, ips, navegadores, plataformas)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
                (archivo_origen, num_linea, fila.email, fila.campo_jyv, fila.badmail, fila.baja,
                 fila.fecha_envio, fila.fecha_open, fila.opens, fila.opens_virales,
                 fila.fecha_click, fila.clicks, fila.clicks_virales,
                 fila.links, fila.ips, fila.navegadores, fila.plataformas),
            )

    def insertar_error(self, archivo_origen: str, num_linea: int, contenido_crudo: str,
                        tipo_error: TipoError, detalle: str) -> None:
        with self.conn.cursor() as cur:
            cur.execute(
                """INSERT INTO errores (archivo_origen, num_linea, contenido_crudo, tipo_error, detalle_error)
                   VALUES (%s, %s, %s, %s, %s)""",
                (archivo_origen, num_linea, contenido_crudo, tipo_error.value, detalle),
            )

    # --- transacción de carga --------------------------------------------------

    def iniciar_transaccion(self) -> None:
        self.conn.begin()

    def commit(self) -> None:
        self.conn.commit()

    def rollback(self) -> None:
        self.conn.rollback()
