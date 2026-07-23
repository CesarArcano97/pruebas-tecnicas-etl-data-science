"""
Verificación end-to-end de idempotencia (Fase 0 §1) contra MySQL real.

Complementa a tests/test_idempotencia_archivo.py, que prueba la DECISIÓN de
main.procesar_archivo en aislamiento (con stubs, sin MySQL). Este script
prueba el comportamiento real: toma de datos_origen/ los archivos que ya
tienen un registro COMPLETADO en control_carga con el mismo hash, los vuelve
a poner en el origen de la demo, corre ejecutar_etl_diario() una vez más, y
compara los conteos de las 4 tablas antes/después. Si el proceso es
idempotente, no deben cambiar.

Deliberadamente NO compara visitas_mes_actual/visitas_anio_actual: esos
contadores pueden cambiar por el reset de período (Fase 4 §4.2 Paso A), que
es un comportamiento distinto y esperado, no una violación de idempotencia.

No es un test de pytest a propósito: necesita MySQL con datos ya cargados, a
diferencia de `pytest -q` (24 pruebas, sin BD). Se corre manualmente cuando
se quiere volver a demostrar la propiedad, p. ej. antes de la entrevista:

    PYTHONPATH=src python -m etl_visitas.verificacion_idempotencia
"""
import shutil
import sys
from hashlib import sha256
from pathlib import Path

from etl_visitas.config import RAIZ_PROYECTO, cargar_config
from etl_visitas.main import ejecutar_etl_diario
from etl_visitas.repositorio import conectar


def _hash(ruta: Path) -> str:
    h = sha256()
    with open(ruta, "rb") as f:
        for bloque in iter(lambda: f.read(8192), b""):
            h.update(bloque)
    return h.hexdigest()


def _conteos(conn) -> dict:
    with conn.cursor() as cur:
        cur.execute(
            """SELECT
                   (SELECT COUNT(*) FROM estadistica) AS estadistica,
                   (SELECT COUNT(*) FROM visitante) AS visitante,
                   (SELECT COUNT(*) FROM control_carga) AS control_carga,
                   (SELECT COUNT(*) FROM errores) AS errores,
                   (SELECT COALESCE(SUM(visitas_totales), 0) FROM visitante) AS suma_visitas_totales,
                   (SELECT COALESCE(SUM(opens), 0) FROM estadistica) AS suma_opens"""
        )
        return cur.fetchone()


def _archivos_ya_cargados(conn, dir_origen: Path) -> list:
    """Filtra dir_origen a los archivos que ya tienen COMPLETADO + mismo hash
    en control_carga — condición necesaria para que sea una prueba válida de
    reproceso (no una carga nueva, que sí cambiaría los conteos)."""
    candidatos = []
    with conn.cursor() as cur:
        for ruta in sorted(dir_origen.glob("report_*.txt")):
            hash_local = _hash(ruta)
            cur.execute(
                "SELECT 1 FROM control_carga WHERE nombre_archivo = %s "
                "AND estado = 'COMPLETADO' AND hash_contenido = %s LIMIT 1",
                (ruta.name, hash_local),
            )
            if cur.fetchone():
                candidatos.append(ruta)
            else:
                print(f"  [omitido] {ruta.name}: sin registro COMPLETADO con este hash "
                      f"en control_carga (no es un caso válido de reproceso)")
    return candidatos


def verificar() -> bool:
    config = cargar_config()
    conn = conectar(config)
    try:
        dir_origen_pristino = RAIZ_PROYECTO.parent / "datos_origen"
        if not dir_origen_pristino.exists():
            print(f"No se encontró {dir_origen_pristino}; ajusta la ruta si tu layout difiere.")
            return False

        print(f"Buscando en {dir_origen_pristino} archivos ya cargados (COMPLETADO + mismo hash)...")
        archivos = _archivos_ya_cargados(conn, dir_origen_pristino)
        if not archivos:
            print("Ningún archivo candidato: corre la demo al menos una vez antes de esta verificación.")
            return False
        print(f"Archivos a reprocesar: {[a.name for a in archivos]}")

        antes = _conteos(conn)
        print(f"\nConteos ANTES:  {dict(antes)}")

        config.dir_origen_demo.mkdir(parents=True, exist_ok=True)
        for ruta in archivos:
            shutil.copyfile(ruta, config.dir_origen_demo / ruta.name)

        print("\nCorriendo ejecutar_etl_diario() por segunda vez sobre esos archivos...\n")
        ejecutar_etl_diario(config)

        despues = _conteos(conn)
        print(f"\nConteos DESPUÉS: {dict(despues)}")

        quedan = list(config.dir_origen_demo.glob("report_*.txt"))
        if quedan:
            print(f"\nADVERTENCIA: quedaron sin borrar en el origen: {[q.name for q in quedan]}")

        ok = (antes == despues) and not quedan
        print(f"\n{'PASA' if ok else 'FALLA'}: los conteos "
              f"{'no cambiaron' if antes == despues else 'CAMBIARON'} tras reprocesar "
              f"los mismos archivos{' y el origen quedó limpio' if not quedan else ''}.")
        return ok
    finally:
        conn.close()


def main() -> None:
    sys.exit(0 if verificar() else 1)


if __name__ == "__main__":
    main()
