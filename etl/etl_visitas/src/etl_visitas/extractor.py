"""
Abstracción del origen de archivos (Fase 9, decisión de extractor).

El resto del pipeline (validación, carga, control) no sabe ni le importa si
los archivos vinieron de un SFTP real o de una carpeta local — solo conoce
la interfaz `Extractor`. Esto permite correr la demo sin un servidor SFTP
real (el `8.8.8.8` del enunciado es un placeholder) y enchufar `ExtractorSFTP`
en producción sin tocar el resto del código.
"""
import shutil
from abc import ABC, abstractmethod
from datetime import datetime
from pathlib import Path
from typing import List

from etl_visitas.modelos import ArchivoRemoto


class Extractor(ABC):
    @abstractmethod
    def listar_archivos(self) -> List[ArchivoRemoto]:
        ...

    @abstractmethod
    def descargar(self, archivo: ArchivoRemoto, destino_dir: Path) -> Path:
        ...

    @abstractmethod
    def borrar(self, archivo: ArchivoRemoto) -> None:
        ...


class ExtractorLocalDemo(Extractor):
    """Simula el origen SFTP leyendo de una carpeta local (para la demo funcional).

    Trata los archivos ya presentes en `origen_dir` como si fueran el listado
    remoto: los "descarga" (copia) a landing/ y los "borra" del origen al
    terminar, replicando fielmente la restricción de administración de
    archivos del requerimiento.
    """

    def __init__(self, origen_dir: Path, patron: str = "report_*.txt"):
        self.origen_dir = origen_dir
        self.patron = patron

    def listar_archivos(self) -> List[ArchivoRemoto]:
        archivos = []
        for ruta in sorted(self.origen_dir.glob(self.patron)):
            stat = ruta.stat()
            archivos.append(
                ArchivoRemoto(
                    nombre=ruta.name,
                    tamano=stat.st_size,
                    fecha_modificacion=datetime.fromtimestamp(stat.st_mtime),
                    referencia=str(ruta),
                )
            )
        return archivos

    def descargar(self, archivo: ArchivoRemoto, destino_dir: Path) -> Path:
        destino_dir.mkdir(parents=True, exist_ok=True)
        destino = destino_dir / archivo.nombre
        shutil.copyfile(archivo.referencia, destino)
        return destino

    def borrar(self, archivo: ArchivoRemoto) -> None:
        Path(archivo.referencia).unlink(missing_ok=True)


class ExtractorSFTP(Extractor):
    """Implementación real para producción (Fase 2: SFTP a 8.8.8.8).

    Requiere `paramiko` (no incluido en requirements.txt de la demo porque no
    hay un servidor SFTP real disponible para probarlo en este entorno).
    Se deja documentada la forma de uso esperada para cuando se conecte al
    servidor real de Vinkos.
    """

    def __init__(self, host: str, puerto: int, usuario: str, password: str, ruta_remota: str,
                 patron: str = "report_*.txt"):
        self.host = host
        self.puerto = puerto
        self.usuario = usuario
        self.password = password
        self.ruta_remota = ruta_remota
        self.patron = patron

    def _conectar(self):
        import paramiko  # import diferido: solo se necesita en producción real

        transporte = paramiko.Transport((self.host, self.puerto))
        transporte.connect(username=self.usuario, password=self.password)
        return paramiko.SFTPClient.from_transport(transporte)

    def listar_archivos(self) -> List[ArchivoRemoto]:
        import fnmatch

        sftp = self._conectar()
        try:
            archivos = []
            for nombre in sftp.listdir(self.ruta_remota):
                if not fnmatch.fnmatch(nombre, self.patron):
                    continue
                attr = sftp.stat(f"{self.ruta_remota}/{nombre}")
                archivos.append(
                    ArchivoRemoto(
                        nombre=nombre,
                        tamano=attr.st_size,
                        fecha_modificacion=datetime.fromtimestamp(attr.st_mtime),
                        referencia=f"{self.ruta_remota}/{nombre}",
                    )
                )
            return archivos
        finally:
            sftp.close()

    def descargar(self, archivo: ArchivoRemoto, destino_dir: Path) -> Path:
        destino_dir.mkdir(parents=True, exist_ok=True)
        destino = destino_dir / archivo.nombre
        sftp = self._conectar()
        try:
            sftp.get(archivo.referencia, str(destino))
        finally:
            sftp.close()
        return destino

    def borrar(self, archivo: ArchivoRemoto) -> None:
        sftp = self._conectar()
        try:
            sftp.remove(archivo.referencia)
        finally:
            sftp.close()
