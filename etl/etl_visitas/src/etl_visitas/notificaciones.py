"""
Notificador abstracto (Fase 2 §4). El canal real (correo/Slack) es un detalle
de infraestructura de Vinkos; aquí solo se define la interfaz y una implementación
de consola/log suficiente para la demo.
"""
import logging
from abc import ABC, abstractmethod

logger = logging.getLogger("etl_visitas.notificaciones")


class Notificador(ABC):
    @abstractmethod
    def info(self, mensaje: str) -> None: ...

    @abstractmethod
    def alerta(self, mensaje: str) -> None: ...

    @abstractmethod
    def escalar(self, mensaje: str) -> None: ...


class NotificadorConsola(Notificador):
    def info(self, mensaje: str) -> None:
        logger.info(mensaje)

    def alerta(self, mensaje: str) -> None:
        logger.warning(f"[ALERTA] {mensaje}")

    def escalar(self, mensaje: str) -> None:
        logger.error(f"[ESCALAMIENTO A ON-CALL] {mensaje}")
