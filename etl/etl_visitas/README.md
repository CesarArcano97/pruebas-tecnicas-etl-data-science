# etl_visitas — implementación de referencia

Implementación funcional del diseño descrito en
[`../docs/GUIA_RAPIDA.md`](../docs/GUIA_RAPIDA.md), corrida contra los 3 archivos de
muestra reales (`report_7/8/9.txt`).

Para el orden de ejecución exacto (qué `.py` corre primero, qué llama a qué, y la
teoría detrás de cada paso), ver [`FLUJO_PIPELINE.md`](FLUJO_PIPELINE.md).

## Qué simula y qué no

- **Base de datos:** MySQL real (no SQLite), tal como pide el requerimiento.
- **Origen SFTP:** el `8.8.8.8` del enunciado es un placeholder (es la IP de DNS de
  Google) — no existe un servidor real al que conectarse. El extractor (`extractor.py`)
  define una interfaz `Extractor`; para esta demo se usa `ExtractorLocalDemo`, que trata
  `data/muestra/` como si fuera el listado remoto (incluyendo el borrado tras la carga
  exitosa). `ExtractorSFTP` (con `paramiko`) está implementado para producción pero no
  se ejerce aquí por falta de un servidor real.

## Instalación

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env   # ya apunta al usuario/BD del sandbox local
```

## Crear el esquema (una sola vez)

```bash
sudo mysql -e "
CREATE DATABASE IF NOT EXISTS etl_visitas CHARACTER SET utf8mb4;
CREATE USER IF NOT EXISTS 'etl_visitas'@'localhost' IDENTIFIED BY 'etl_visitas_dev_2026';
GRANT ALL PRIVILEGES ON etl_visitas.* TO 'etl_visitas'@'localhost';
FLUSH PRIVILEGES;
"
mysql -u etl_visitas -petl_visitas_dev_2026 etl_visitas < sql/ddl.sql
```

## Correr los tests unitarios

```bash
.venv/bin/pytest -q
```

## Correr la demo end-to-end

```bash
PYTHONPATH=src .venv/bin/python -m etl_visitas.main
```

Esto procesa los archivos en `data/muestra/`, los carga a MySQL, genera el backup en
`data/bckp/` y **borra los archivos de `data/muestra/`** (simulando el borrado en el
origen SFTP tras una carga exitosa) — para volver a correr la demo desde cero:

```bash
cp ../datos_origen/*.txt data/muestra/
mysql -u etl_visitas -petl_visitas_dev_2026 etl_visitas -e \
  "TRUNCATE visitante; TRUNCATE estadistica; TRUNCATE errores; TRUNCATE control_carga;"
rm -f data/landing/* data/rechazados/* data/bckp/*
```

## Ver el reporte mensual

```bash
PYTHONPATH=src .venv/bin/python -m etl_visitas.reportes
```

## Análisis y gráficas de negocio + salud del pipeline

Complemento a la propuesta (no pedido explícitamente por el requerimiento, pero
relevante para el rol de Científico de Datos): consulta MySQL directo y genera
gráficas de funnel de campaña, distribución de visitas, top navegadores, y salud
del pipeline (`control_carga`).

```bash
PYTHONPATH=src .venv/bin/python -m etl_visitas.analisis
```

Esto escribe en `data/reportes/`:
- `metricas.json` — fuente única de verdad de todas las métricas calculadas.
- `01_funnel.png` … `05_estado_pipeline.png` — gráficas estáticas (matplotlib), para
  reproducibilidad / incluir en un documento.
- `dashboard.html` — la misma información en un dashboard interactivo (tooltips,
  tema claro/oscuro, vista de tabla por gráfica), generado a partir de
  `plantillas/dashboard_template.html` sustituyendo el placeholder `METRICAS_JSON`
  por el contenido real de `metricas.json`. **No se edita a mano** — se regenera
  corriendo el script de nuevo.

## Resultado verificado contra los 3 archivos de muestra

| Archivo | Filas leídas | Válidas | Con error | Tasa de error |
|---|---|---|---|---|
| report_7.txt | 503 | 503 | 0 | 0% |
| report_8.txt | 503 | 503 | 0 | 0% |
| report_9.txt | 995 | 994 | 1 | 0.10% |

- **2000 filas** en `estadistica`, **378 visitantes únicos** con al menos un Open
  (`Opens > 0` y `Fecha open` no nula) — la visita se cuenta por Opens (respuesta de
  Vinkos p.1). Cross-check: `SUM(visitas_totales) = 470 = SUM(opens)` en `estadistica`.
- El único error real detectado: `report_9.txt` línea 993 trae `Fecha open` como
  cadena vacía (no `-`) — una inconsistencia genuina del dato de origen, correctamente
  capturada por la tabla `errores` en vez de romper el archivo completo.
- El caso real de email duplicado en el mismo archivo (`mjesusvelazquez@yahoo.com` en
  `report_7.txt`, una fila `Badmail=HARD` con `Opens=0` y otra con actividad real
  `Opens=3`) se verificó manualmente: ambas filas quedaron en `estadistica` (log
  histórico), y `visitante` solo reflejó la actividad real (`visitas_totales = 3`),
  tal como se diseñó en la Fase 4.

## Casos de robustez verificados manualmente

- **Reproceso del mismo archivo:** correrlo dos veces no duplica filas (detectado por
  nombre + hash de contenido).
- **Archivo con layout inválido:** se rechaza, se mueve a `data/rechazados/`, y **no**
  se borra del origen.
- **Reset de período por fecha de ejecución (respuesta Vinkos p.2):** el reinicio de
  `visitas_anio_actual`/`visitas_mes_actual` se decide una sola vez por corrida
  comparando `YEAR/MONTH(hoy)` contra `MAX(control_carga.fecha_inicio)`. La decisión
  (qué contador reiniciar según el cruce de mes/año) está cubierta por
  `tests/test_reset_periodo.py`; la acumulación de la función pura `aplicar_visita`, por
  `tests/test_reglas_negocio.py`. En la muestra (todos los eventos de feb-2013, primera
  corrida sin reset previo) `anio_actual = mes_actual = visitas_totales`, como es de esperar.
