# Flujo del pipeline: qué archivo corre primero y por qué

Este documento traza la ejecución real del código módulo por módulo, y conecta cada
paso con el principio de teoría (Fase 0) o la decisión de diseño (Fases 2-5) que lo
sustenta. Para el "qué hace cada tabla/regla" ya documentado, ver
[`../docs/GUIA_RAPIDA.md`](../docs/GUIA_RAPIDA.md). Esto es el mapa de ejecución, no
de diseño.

## 1. Mapa de módulos (qué archivo hace qué)

| Archivo | Responsabilidad | Tiene I/O (BD/disco/red) |
|---|---|---|
| `main.py` | Orquestador: entrypoint, une todo lo demás | Sí (disco, vía otros módulos) |
| `config.py` | Lee `.env`, arma la configuración | Sí (variables de entorno) |
| `extractor.py` | Abstrae el origen de archivos (SFTP real / carpeta local demo) | Sí (disco o red) |
| `parser_csv.py` | Parseo de líneas del archivo (CSV con comillas) | Sí (lee el archivo) |
| `validadores.py` | Validación de layout y de fila | No — funciones puras |
| `reglas_negocio.py` | Cálculo del nuevo estado de `visitante` | No — función pura |
| `repositorio.py` | Todo el SQL: control_carga, visitante, estadistica, errores | Sí (MySQL) |
| `notificaciones.py` | Interfaz de alertas (consola en la demo) | Sí (logging) |
| `reportes.py` | Consulta `control_carga` para el resumen mensual | Sí (MySQL) — **entrypoint independiente** |
| `modelos.py` | Dataclasses/enums compartidos | No |

La columna "tiene I/O" importa por una razón de diseño explícita: **`validadores.py`
y `reglas_negocio.py` son funciones puras a propósito** (Fase 9) — no tocan disco ni
base de datos. Es lo que permitió testearlas directamente en `tests/` sin necesitar
una BD real, y es lo que expuso el bug real de `aplicar_visita` (ver README) antes de
que llegara a producción: una función pura con inputs/outputs explícitos es trivial
de poner bajo la lupa de un test; una función que mezcla reglas de negocio con SQL no lo es.

## 2. Punto de entrada de la corrida diaria: `python -m etl_visitas.main`

Esto ejecuta `main.py` → `ejecutar_etl_diario()`, que es el "proceso principal" del
pseudocódigo de `docs/GUIA_RAPIDA.md`. Orden real de llamadas:

```
main.py: ejecutar_etl_diario()
│
├─ config.py: cargar_config()
│     └─ credenciales y umbrales vienen de .env, nunca hardcodeados (Fase 7, checklist §2)
│
├─ main.py: adquirir_lock_ejecucion(ruta_lock)
│     └─ evita que dos corridas se solapen (Fase 0 §8: orquestación con lock)
│     └─ si ya hay una corrida en curso → log y retorna sin hacer nada
│
├─ extractor.py: ExtractorLocalDemo(config.dir_origen_demo)
│     └─ decisión de Fase 9: el "8.8.8.8" del enunciado es un placeholder;
│        esta clase simula el SFTP leyendo data/muestra/. ExtractorSFTP (con
│        paramiko) es la implementación real, misma interfaz, para producción.
│
├─ repositorio.py: conectar(config)  →  repositorio.py: Repositorio(conn)
│
├─ extractor.py: listar_archivos()
│     └─ Fase 2, paso 1 ("ir al directorio a buscar los archivos")
│
├─ (ordenar archivos por fecha_modificacion, ascendente)
│     └─ Fase 5, decisión 1: el consecutivo del nombre no garantiza orden cronológico
│
├─ repositorio.py: resetear_periodo_si_corresponde()
│     └─ Fase 4 §4.2 Paso A: compara YEAR/MONTH(hoy) contra
│        MAX(control_carga.fecha_inicio); si cambió el mes/año, UPDATE global de
│        visitas_mes_actual/visitas_anio_actual a 0. Corre ANTES del loop para que
│        MAX(fecha_inicio) aún refleje la corrida anterior (respuesta Vinkos p.2).
│
└─ para cada archivo (SECUENCIAL, no en paralelo — Fase 2, decisión 2):
      │
      └─ main.py: procesar_archivo(archivo, extractor, repo, config, notificador)
            │
            ├─ repositorio.py: buscar_lock_activo(nombre, timeout_horas)
            │     └─ Fase 2 paso 5 + Fase 5 decisión 2: un lock EN_PROCESO de una
            │        corrida anterior sin terminar bloquea el reproceso, salvo que
            │        pasaron > 2 horas (se considera abandonado)
            │
            ├─ repositorio.py: buscar_control_carga_completado(nombre)
            │     └─ candidato a "ya cargado" (se confirma con el hash más abajo)
            │
            ├─ extractor.py: descargar(archivo, dir_landing)
            │     └─ Fase 2, pasos 1-2. Se verifica tamaño descargado == tamaño listado
            │        (paso 3: integridad)
            │
            ├─ main.py: _calcular_hash(ruta_local)   [SHA-256]
            │     └─ Fase 2, decisión 3: nombre + hash para detectar archivo repetido
            │        con contenido distinto (anomalía) sin bloquear el caso normal
            │
            ├─ (si ya completado antes)
            │     ├─ mismo hash  → extractor.py: borrar(archivo)  [limpieza del origen]
            │     └─ hash distinto → notificar alerta, NO se borra (se preserva evidencia)
            │     └─ retorna aquí, no sigue con el resto del archivo
            │
            ├─ repositorio.py: registrar_control_carga(nombre, hash, EN_PROCESO)
            │     └─ Fase 2, paso 5: éste es el "lock" — se compromete de inmediato
            │        (autocommit), no espera al resto de la transacción de datos
            │
            ├─ parser_csv.py: leer_filas_crudas(ruta_local)  → primera línea = header
            ├─ validadores.py: validar_layout(header)
            │     └─ Fase 2 paso 6 + Fase 4 §1: valida ESTRUCTURA (15 columnas,
            │        nombres fijos salvo la columna 2, que varía entre archivos reales)
            │     └─ si inválido: main.py: _mover_a_rechazados() + repositorio.py:
            │        actualizar_control_carga(RECHAZADO_LAYOUT) — el origen NO se borra
            │
            ├─ para cada línea restante:
            │     parser_csv.py: (ya venía iterando) → validadores.py: validar_fila(campos)
            │     └─ Fase 4 §2-3: usa el módulo csv estándar (resuelve comillas/comas
            │        embebidas, ej. IPs="65.49.14.78,65.49.14.93"); separa filas válidas
            │        de inválidas (email, fecha, numéricos)
            │
            ├─ (sin ordenamiento previo de filas_validas)
            │     └─ Fase 4 §4.4: no hace falta — los contadores acumulan y las fechas
            │        usan LEAST/GREATEST, así que el resultado es igual en cualquier orden
            │
            ├─ repositorio.py: iniciar_transaccion()
            │     └─ Fase 0 §5: atomicidad — todo el archivo se compromete junto
            │     │
            │     ├─ por cada fila válida:
            │     │     ├─ repositorio.py: insertar_estadistica(archivo, num_linea, fila)
            │     │     └─ si fila.opens > 0 y fila.fecha_open != NULL:
            │     │           ├─ repositorio.py: obtener_visitante_for_update(email)  [SELECT ... FOR UPDATE]
            │     │           ├─ reglas_negocio.py: aplicar_visita(previo, email, fecha_open, opens)
            │     │           │     └─ Fase 4 §4.2 Paso B: acumula visitas y avanza/retrocede
            │     │           │        fecha_ultima/primera (MAX/MIN); el reset de período ya
            │     │           │        se hizo global al inicio (virales excluidos: nunca se pasan)
            │     │           └─ repositorio.py: upsert_visitante(nuevo_estado)
            │     │
            │     ├─ por cada fila inválida:
            │     │     └─ repositorio.py: insertar_error(archivo, num_linea, cruda, tipo, detalle)
            │     │           └─ Fase 0 §4: dead-letter, con contexto completo para diagnosticar
            │     │
            │     └─ repositorio.py: commit()  (o rollback() si algo falló)
            │           └─ si falla: actualizar_control_carga(ERROR_INFRA), NO se borra
            │              el origen, se reintenta en la siguiente corrida (Fase 2, decisión 6b)
            │
            ├─ main.py: _crear_zip_backup(ruta_local, dir_bckp)
            ├─ extractor.py: borrar(archivo)
            │     └─ Fase 0 §6: backup ANTES de borrar el origen, nunca al revés
            │
            └─ repositorio.py: actualizar_control_carga(COMPLETADO o ALERTA_TASA_ERROR, métricas)
                  └─ Fase 2, paso 12 + decisión 6a (umbral 20%)

(al terminar el ciclo de archivos)
├─ main.py: _notificar_resumen(resultados)
└─ main.py: liberar_lock_ejecucion(ruta_lock)
```

## 3. Puntos de entrada independientes (no forman parte de la corrida diaria)

- **`python -m etl_visitas.reportes`** — corre `reportes.py` por separado, en cualquier
  momento. Sólo lee `control_carga` (nunca escribe), por eso no necesita ni lock ni
  coordinarse con `main.py`. Es el "reporte mensual" que pide el requerimiento
  (Fase 8 §5) y las métricas del dashboard operativo son estas mismas consultas.
- **`pytest`** — corre los archivos `tests/test_*.py`, que importan directamente
  `validadores.py`, `parser_csv.py` y `reglas_negocio.py` **sin pasar por `main.py`
  ni por una base de datos**. Esto es posible precisamente porque esos tres módulos
  son puros (tabla de la sección 1) — la teoría de "separar la lógica de negocio del
  I/O" no es un capricho académico, es lo que hace que estos tests corran en
  milisegundos y sin infraestructura.

## 4. Dependencias entre módulos (quién importa a quién)

```
main.py
 ├── config.py
 ├── extractor.py         (interfaz Extractor + ExtractorLocalDemo/ExtractorSFTP)
 ├── parser_csv.py
 ├── validadores.py  ──┐
 ├── reglas_negocio.py │  (no dependen de nada del proyecto — solo modelos.py)
 ├── repositorio.py     │
 ├── notificaciones.py  │
 └── modelos.py  ◄──────┘  (dataclasses/enums que todos importan)

reportes.py
 ├── config.py
 └── repositorio.py  (usa la conexión directamente, no pasa por Repositorio)
```

`modelos.py` está en la base de la pirámide de dependencias a propósito: todos los
módulos lo importan, él no importa a ninguno — es la definición común de "qué es una
fila de estadística", "qué es un archivo remoto", etc., y evita que cada módulo
invente su propia representación de los mismos datos.

## 5. Teoría (Fase 0) → dónde vive en el código

| Principio de Fase 0 | Módulo / función donde se aplica |
|---|---|
| §1 Idempotencia | `repositorio.py` (`control_carga`) + `main.py` (chequeo hash antes de procesar) |
| §2 Capas landing/staging/target | `extractor.py` (descarga a landing) → `validadores.py` (staging lógico en memoria) → `repositorio.py` (target) |
| §3 Validación en dos niveles | `validadores.py`: `validar_layout()` (archivo) vs `validar_fila()` (dato) |
| §4 Dead-letter | `repositorio.py`: `insertar_error()` |
| §5 Atomicidad | `repositorio.py`: `iniciar_transaccion()` / `commit()` / `rollback()` en `main.py` |
| §6 Mover antes de borrar | `main.py`: `_crear_zip_backup()` se llama **antes** de `extractor.borrar()` |
| §7 Bitácora estructurada | `repositorio.py` (`control_carga`) + `reportes.py` |
| §8 Orquestación con lock | `main.py`: `adquirir_lock_ejecucion()` / `liberar_lock_ejecucion()` |
| §10 Operación con visibilidad | `reportes.py` (independiente del código del ETL, consultable por cualquiera) |
