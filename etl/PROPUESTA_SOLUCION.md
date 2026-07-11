---
title: "Propuesta de solución: ETL de visitas para VinkOS"
subtitle: "Prueba técnica: Científico de Datos"
author: "César Aguirre"
date: "2026-07-07"
---
# Propuesta de solución: ETL de visitas de sitio web

## Resumen ejecutivo

Este documento propone la solución completa al requerimiento de ETL de VinkOS: un
proceso que integra archivos planos de una plataforma de email marketing
(`report_<consecutivo>.txt`, recibidos por SFTP) en tres tablas MySQL (`visitante`,
`estadistica`, `errores`), con puntos de control, validaciones, manejo de errores,
administración de archivos (backup y borrado en origen), y una bitácora para el
reporte mensual.

El enfoque que seguí fue: (1) identificar y documentar explícitamente las
ambigüedades del requerimiento antes de diseñar, resolviéndolas con supuestos de
trabajo razonados (§2), (2) fundamentar cada decisión de arquitectura en principios
de ingeniería de datos en producción, no solo en "lo que pide el enunciado" (§3),
(3) diseñar el flujo, el modelo de datos, las validaciones y el pseudocódigo de
forma incremental y trazable (§4-7), (4) describir la extensión a tecnologías Big
Data que pide el enunciado (§8), (5) cubrir explícitamente paso a producción y
operación (§9-10), y (6) implementar y correr la solución de punta a punta
contra los 3 archivos de muestra reales, sobre una base de datos MySQL real, con
pruebas unitarias, no solo pseudocódigo (§11), complementado con un análisis de
negocio y salud del pipeline (§12).

Validé el diseño empíricamente contra los datos reales (22 tests en verde, corridas
end-to-end contra MySQL): la regla de "visita = Open con período anclado a la fecha de
ejecución" (respuesta de Vinkos) simplificó el código respecto de la versión alterna
basada en Clicks, eliminando por diseño un caso límite delicado (eventos fuera de orden,
§11), evidencia de que se validó contra comportamiento real, no solo sobre el papel.

## Cómo leer este documento

Cada sección corresponde a una "Fase" de trabajo (así se referencia en las notas
cruzadas, ej. *"Fase 0 §4"*). Las ambigüedades del requerimiento se consultaron por
correo con Vinkos y fueron respondidas (ver el intercambio completo en el Anexo A). Las decisiones de negocio de este documento aplican esas respuestas. En particular, la
definición de "visita" (= Open) y el ancla temporal de los contadores (= fecha de
ejecución) provienen directamente de la respuesta de Vinkos.

## Índice

1. Contexto y objetivo
2. Ambigüedades identificadas y supuestos de trabajo
3. Fundamentos teóricos aplicados *(Fase 0)*
4. Arquitectura y flujo end-to-end *(Fase 2)*
5. Modelo de datos *(Fase 3)*
6. Validaciones y reglas de negocio *(Fase 4)*
7. Pseudocódigo unificado del proceso *(Fase 5)*
8. Extensión Big Data: Hive/Impala sobre Hadoop *(Fase 6)*
9. Checklist de paso a producción *(Fase 7)*
10. Plan de operación *(Fase 8)*
11. Implementación de referencia *(Fase 9)*
12. Análisis y visualizaciones
13. Próximos pasos
14. Anexo A: Correo de dudas y respuesta de Vinkos

---

## 1. Contexto y objetivo

VinkOS requiere un proceso ETL diario que:

- Se conecte por SFTP a un servidor remoto y busque archivos `report_<consecutivo>.txt`
  (cantidad variable por día) en `/home/vinkOS/archivosVisitas`.
- Valide el layout de cada archivo y la información a cargar (email, formato de fecha).
- Cargue la información en 3 tablas MySQL: `visitante` (una fila por email, acumulado
  histórico), `estadistica` (replicando el layout de origen), y `errores` (registros
  que no se pudieron cargar).
- Administre los archivos de origen: backup en zip local y borrado del origen tras la
  carga exitosa.
- Lleve una bitácora de control para reportar mensualmente archivos y registros
  procesados.
- No cargue el mismo archivo más de una vez.
- Incluya una descripción de cómo cambiaría el flujo si el destino fueran tablas
  Hive/Impala en un clúster Hadoop.

El objetivo explícito del ejercicio es detallar el flujo de construcción: puntos de
control, validaciones, manejo/notificación de errores, orden de llenado de tablas,
reglas de negocio, elementos para pasar a producción, y elementos para que el equipo
operativo (que no desarrolla el proceso) tenga visibilidad de su ejecución.

Los archivos de muestra (`report_7.txt`, `report_8.txt`, `report_9.txt`) los inspeccioné directamente antes de diseñar, varias decisiones de este documento
están ancladas a hallazgos concretos en esos datos (por ejemplo: el layout no
corresponde literalmente a "visitas a un sitio web" sino a datos de una plataforma
de email marketing, hay comillas con comas embebidas en el campo `IPs`, existe al
menos un caso real de email duplicado dentro del mismo archivo con datos
contradictorios).

---

## 2. Ambigüedades identificadas y supuestos de trabajo

Antes de diseñar, identifiqué los puntos genuinamente ambiguos del requerimiento.
Los más críticos los consulté por correo a `landy.reyes@vinkos.com` y
`gerardo@vinkos.com` (ver el intercambio completo en el Anexo A): puntos 1, 2, 3, 6 y
7 de la tabla. Vinkos respondió esos cinco, y su respuesta está marcada como *(Vinkos p.N)*
en la columna de la derecha. El resto (4, 5, 8, 9) se resolvió con el supuesto más
razonable, documentado y aplicado consistentemente. Las respuestas 1 y 2 son las que
fijaron la regla de negocio central de `visitante`:

| # | Ambigüedad                                                                                              | Supuesto de trabajo adoptado                                                                                                                                                                                                      |
| - | -------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1 | Los datos son de email marketing, no de "visitas a un sitio web" literales. ¿Qué cuenta como "visita"? | Opens,*"Considera la columna Fecha Open como la fecha de visita"* (respuesta Vinkos p.1). La visita se cuenta por `Opens`. Los `Opens virales` se excluyen (no son acción del destinatario original).                      |
| 2 | ¿"Año/mes actual" es respecto a la fecha del evento o a la fecha de procesamiento?                     | Respecto a la fecha de ejecución del proceso (respuesta Vinkos p.2). Los contadores`visitas_anio/mes_actual` se reinician por corrida (chequeo global contra `MAX(control_carga.fecha_inicio)`), no por la fecha del evento. |
| 3 | La 2ª columna del layout cambia de nombre entre archivos (`jk`/`jyv`/`fgh`), siempre vacía.      | Validar por posición y tipo de dato, no por nombre de columna (respuesta Vinkos p.3). Se carga tal cual sin validar el nombre.                                                                                                   |
| 4 | Un mismo email puede aparecer dos veces en un archivo con datos contradictorios (caso real encontrado).  | Ambas filas se cargan tal cual en`estadistica` (log histórico). Cada una contribuye su propio valor de `Opens` a `visitante`, no hay conflicto que resolver explícitamente.                                               |
| 5 | ¿`estadistica` es un histórico o una fila única por email?                                          | Histórico (log): reversible si se necesita lo contrario. Preserva la fuente completa.                                                                                                                                            |
| 6 | Nivel de detalle esperado para la sección Big Data.                                                     | Descripción conceptual es suficiente (respuesta Vinkos p.4). Se incluye DDL/HQL ilustrativo sin levantar infraestructura real (ver §8).                                                                                         |
| 7 | ¿La unicidad de "archivo ya cargado" es por nombre o por contenido?                                     | Por nombre y por contenido (respuesta Vinkos p.5):`nombre_archivo` + hash SHA-256 del contenido. El mismo nombre con contenido distinto se detecta como anomalía.                                                              |
| 8 | ¿`fechaUltimaVisita` en "formato yyyymmdd" implica almacenamiento como texto?                         | Tipo`DATE` nativo de MySQL (ordenable/comparable). El formato `yyyymmdd` se aplica solo al presentar/reportar.                                                                                                                |
| 9 | Los emails son datos personales (PII), ¿aplica algún marco de cumplimiento?                            | Se incluyen recomendaciones de buena práctica (cifrado en reposo, no loguear en texto plano) sin asumir un marco regulatorio específico.                                                                                        |

---

## 3. Fundamentos teóricos aplicados

Los principios de esta sección sustentan cada decisión de arquitectura de las
secciones siguientes, cada referencia cruzada de la forma *"Fase 0 §N"* apunta a un
punto de esta lista.

### §1: Idempotencia

Ejecutar el proceso dos veces sobre el mismo archivo debe producir el mismo
resultado que ejecutarlo una vez. El requerimiento lo pide explícitamente ("no se
debe cargar un archivo más de una vez"), pero la idempotencia real es más sutil que
"no releer el mismo nombre de archivo": si el proceso falla a la mitad de cargar un
archivo (ej. 500 de 996 filas, luego se cae la conexión a MySQL), un reintento sin
cuidado duplicaría esas 500 filas y contaría visitas dos veces. Se logra con dos
mecanismos combinados: (a) una tabla de control que registra el archivo como "en
proceso" antes de tocar destino y como "completado" solo al final, dentro de la
misma transacción que el commit de datos, y (b) que el archivo, mientras no esté
marcado "completado", pueda reprocesarse sin efectos secundarios.

### §2: Capas del pipeline: landing → staging → target

Un ETL productivo casi nunca escribe directo del archivo crudo a la tabla final:
landing/raw (copia exacta del archivo, sin tocar, fuente de verdad para
reprocesar), staging (datos parseados, antes de reglas de negocio o upserts,
aquí se separan filas válidas de inválidas), y target (las tablas finales). Si
el parseo CSV falla a mitad de archivo, sin una capa de staging no hay forma de
saber qué se alcanzó a cargar sin releer el archivo completo comparando contra el
destino.

### §3: Validación en dos niveles

Es un error común mezclar estos niveles en una sola pasada: validación de
layout/esquema (archivo completo, antes de procesar una sola fila, si falla, el
archivo entero se rechaza) y validación de datos/negocio (fila por fila, una
fila inválida no debe tumbar el archivo completo). El requerimiento pide ambas como
pasos separados ("validar el layout" y "validar la información a cargar"), no es
casualidad, es exactamente esta separación.

### §4: Manejo de errores como "dead-letter"

Un ETL productivo nunca detiene el procesamiento completo de un lote por una fila
mala. El patrón estándar es una cola de mensajes muertos aplicada a filas: la fila
con error se escribe en `errores` con contexto suficiente para diagnosticar (archivo
origen, número de línea, contenido crudo, tipo de error, timestamp), y el proceso
continúa. Un error de fila (email mal formado), un error de archivo (layout
roto) y un error de infraestructura (SFTP/MySQL caído) tienen respuestas
distintas: el primero va a `errores` y continúa. El segundo rechaza el archivo
completo, notifica y no borra el origen. El tercero detiene el proceso, se reintenta
en la siguiente corrida, y si persiste se alerta a operación.

### §5: Atomicidad de la carga

Actualizar `visitante` e insertar en `estadistica` a partir del mismo archivo deben
ocurrir en una única transacción. Si falla a la mitad, rollback completo, nunca un
estado donde `estadistica` tiene todas las filas pero `visitante` solo se actualizó
parcialmente.

### §6: Gestión segura de archivos: mover antes de borrar

Nunca borrar el archivo en el origen hasta confirmar que: se descargó completo, se
cargó y comprometió exitosamente en destino, y el backup ya existe. Orden correcto:
descargar → validar integridad → cargar a destino (commit) → backup zip → solo
entonces borrar del origen.

### §7: Logging y observabilidad ("bitácora")

No es un `print` a un archivo de texto: una tabla estructurada con nombre de
archivo, fecha/hora de inicio y fin, filas leídas/válidas/con error, estado final,
y duración, es lo que permite el reporte mensual sin parsear logs de texto.

### §8: Orquestación y programación

Un scheduler (cron, Airflow, systemd timer) dispara el proceso, pero el proceso debe
controlar su propia ejecución con un lock que impida que dos corridas se solapen si
la de ayer no ha terminado.

### §9: Checklist de paso a producción (detalle en §9 de este documento)

Manejo de credenciales fuera del código, configuración por ambiente, pruebas con
datos reales antes del primer corrido en prod, plan de rollback, y sign-off
explícito.

### §10: Separar "quien construye" de "quien opera"

El requerimiento lo dice explícitamente. El diseño debe exponer métricas y señales
legibles por alguien que no conoce el código: archivos procesados/día, tasa de
error, última ejecución exitosa, alertas automáticas, no "revisar el log a mano".

### Resumen: mapa teoría → decisiones de diseño

| Principio                    | Dónde se aplica                                                  |
| ---------------------------- | ----------------------------------------------------------------- |
| Idempotencia                 | Tabla de control de carga, staging antes de upsert                |
| Capas landing/staging/target | Estructura de carpetas y tablas intermedias                       |
| Validación en 2 niveles     | Paso "validar layout" (archivo) vs "validar datos" (fila)         |
| Dead-letter                  | Tabla`errores` con contexto completo                            |
| Atomicidad                   | Transacción por archivo al cargar`visitante` + `estadistica` |
| Mover antes de borrar        | Orden: cargar → backup → borrar origen                          |
| Bitácora estructurada       | Tabla`control_carga` para el reporte mensual                    |
| Orquestación con lock       | Diseño del scheduler + lock en tabla de control                  |
| Checklist productivo         | §9                                                               |
| Operación con visibilidad   | §10                                                              |

---

## 4. Arquitectura y flujo end-to-end

### Decisiones de arquitectura

| #  | Decisión                                                                                                               |
| -- | ----------------------------------------------------------------------------------------------------------------------- |
| 1  | Cada archivo se procesa y comete de forma independiente (aislamiento de fallos)                                         |
| 2  | Los archivos de un mismo día se procesan secuencialmente (evita race condition en upsert de`visitante`)              |
| 3  | Control de "ya cargado" por nombre de archivo + hash de contenido como alerta de anomalía                              |
| 4  | Carpetas locales:`landing/`, `rechazados/`, `bckp/`                                                               |
| 5  | Orden de 13 etapas por archivo (detalle abajo)                                                                          |
| 6a | Umbral de alerta por tasa de error de filas:20%                                                                         |
| 6b | Ante error de infraestructura: detener y reintentar en la siguiente corrida programada (no backoff en la misma corrida) |

### Arquitectura de alto nivel

```
                         ┌───────────────────────────────┐
                         │   SFTP remoto (8.8.8.8)       │
                         │ /home/vinkOS/archivosVisitas  │
                         └────────────┬──────────────────┘
                                      │ (1) listar + (2) descargar
                                      ▼
                         ┌──────────────────────────┐
                         │    landing/ (local)      │◄─── crudo, temporal
                         └────────────┬─────────────┘
                                      │ (3) verificar integridad
                                      │ (4) chequear tabla de control
                                      ▼
                    ┌────────────────────────────────────┐
                    │  Tabla control_carga (lock/estado) │
                    └─────────────────┬──────────────────┘
                                      │ (5) registrar EN_PROCESO
                                      ▼
                         ┌──────────────────────────┐
              ┌──────────┤ (6) Validar LAYOUT       │
              │ inválido └────────────┬─────────────┘
              ▼                      │ válido
      ┌───────────────┐              ▼
      │ rechazados/   │   ┌───────────────────────────┐
      │ + notificar   │   │ (7) Parsear + validar     │───.
      └───────────────┘   │     filas → staging       │   │
                          └─────────────┬─────────────┘   │
                                        │ filas válidas   │ filas inválidas
                                        ▼                 ▼
                          ┌────────────────────────┐  ┌───────────┐
                          │ (8)(9) TRANSACCIÓN:    │  │  errores  │
                          │ upsert visitante +     │◄─┤  (tabla)  │
                          │ insert estadistica +   │  └───────────┘
                          │ insert errores, COMMIT │
                          └────────────┬───────────┘
                                       │
                                       ▼
                         ┌────────────────────────────┐
                         │ (10) zip → bckp/           │
                         │ (11) borrar en SFTP        │
                         │ (12) marcar COMPLETADO     │
                         └─────────────┬──────────────┘
                                       │
                                       ▼
                         (13) siguiente archivo (secuencial)
```

### Máquina de estados de un archivo (tabla `control_carga`)

Esta tabla es el corazón de la idempotencia (§3.1). Cada archivo pasa por estados
explícitos, nunca implícitos:

```
PENDIENTE ──► EN_PROCESO ──► COMPLETADO
                  │
                  ├──► RECHAZADO_LAYOUT   (no se borra el origen, va a rechazados/)
                  ├──► ERROR_INFRA        (se reintenta en la siguiente corrida)
                  └──► ALERTA_TASA_ERROR  (se completa igual, pero se notifica)
```

Si el proceso muere mientras un archivo está en `EN_PROCESO` (crash, corte de luz),
al reiniciar el ETL encuentra ese estado, lo trata como abortado, y reinicia el
procesamiento de ese archivo desde el paso 3 (nunca se asume que quedó a medias en
destino, porque el commit sólo ocurre al final de la transacción del paso 9). Esto
es lo que hace segura la recuperación ante fallas.

### Detalle de las 13 etapas

| #  | Etapa                                           | Punto de control                        | Qué pasa si falla                                                                                                  |
| -- | ----------------------------------------------- | --------------------------------------- | ------------------------------------------------------------------------------------------------------------------- |
| 1  | Listar archivos en SFTP (`report_*.txt`)      | Conexión SFTP exitosa                  | Error de infraestructura → alerta, reintento en próxima corrida                                                   |
| 2  | Descargar a`landing/`                         | Descarga completa                       | Igual que 1                                                                                                         |
| 3  | Verificar integridad (tamaño/checksum)         | Tamaño descargado == tamaño listado   | Si no coincide, descarga corrupta → se reintenta una vez. Si persiste, error de infraestructura                    |
| 4  | Consultar`control_carga` por nombre           | ¿Ya existe con estado`COMPLETADO`?   | Mismo hash → se omite (log). Hash distinto → alerta de anomalía, se omite                                        |
| 5  | Registrar`EN_PROCESO` (lock)                  | Insert atómico en`control_carga`     | Lock activo de otra corrida sin timeout vencido → se omite este archivo en esta corrida                            |
| 6  | Validar layout (header, # columnas)             | Header coincide con el esperado         | Falla →`RECHAZADO_LAYOUT`, mover a `rechazados/`, notificar, no se borra el origen, sigue el siguiente archivo |
| 7  | Parsear + validar filas (email, fecha)          | Parser CSV con soporte de comillas      | Fila inválida → a staging de errores, no detiene el archivo                                                       |
| 8  | Aplicar reglas de negocio + upsert/insert       | n/a                                     | Error → rollback completo de la transacción, se marca`ERROR_INFRA`, se notifica                                 |
| 9  | Commit                                          | Tasa de error de filas calculada        | Tasa > 20% → se completa igual pero se marca`ALERTA_TASA_ERROR` y notifica                                       |
| 10 | Zip a`bckp/`                                  | Zip creado y verificado                 | Si falla, el archivo no se borra del origen (§3.6)                                                                 |
| 11 | Borrar del SFTP origen                          | Sólo tras 9 y 10 exitosos              | n/a                                                                                                                 |
| 12 | Marcar`COMPLETADO` con métricas              | Filas leídas/válidas/error, duración | Alimenta la bitácora para el reporte mensual                                                                       |
| 13 | Continuar con el siguiente archivo (secuencial) | n/a                                     | n/a                                                                                                                 |

### Matriz de notificaciones

| Evento                                | ¿Se notifica?    | Cuándo                                             | A quién                                          |
| ------------------------------------- | ----------------- | --------------------------------------------------- | ------------------------------------------------- |
| Fila individual con error             | No en tiempo real | Se acumula en`errores`, visible en resumen diario | Equipo operativo (revisión periódica)           |
| Archivo rechazado por layout          | Sí, inmediato    | Al momento del rechazo (paso 6)                     | Equipo operativo                                  |
| Tasa de error de archivo > 20%        | Sí, inmediato    | Al terminar el archivo (paso 9)                     | Equipo operativo                                  |
| Error de infraestructura (SFTP/MySQL) | Sí, inmediato    | Al fallar la conexión                              | Equipo operativo (posible escalamiento a on-call) |
| Resumen de la corrida                 | Sí, siempre      | Al terminar de procesar todos los archivos del día | Equipo operativo / reporte mensual                |

El canal específico (correo, Slack, etc.) se deja como parámetro de configuración,
el diseño no depende de la herramienta, sólo requiere un "notificador" abstracto que
reciba (nivel, mensaje, contexto).

### Por qué secuencial y no paralelo

El upsert de `visitante` lee el registro por email, calcula el nuevo valor de los
contadores, y escribe. Si dos procesos hicieran esto en paralelo para el mismo email
(dos archivos distintos del mismo día con el mismo destinatario), podría perderse un
incremento (*lost update*). Procesar los archivos del día secuencialmente elimina
esta clase de bug sin necesitar locking a nivel de fila. El costo es tiempo total de
la corrida, aceptable dado el volumen (archivos de cientos/miles de filas, no
millones).

---

## 5. Modelo de datos

Son 4 tablas: las 3 que pide el requerimiento (`visitante`, `estadistica`,
`errores`) más `control_carga`, que es infraestructura operativa del ETL
(bitácora/lock), no una tabla de negocio.

### `visitante`

Exactamente los 6 campos que pide el requerimiento, no se agregan columnas de
control adicionales.

```sql
CREATE TABLE visitante (
    email                 VARCHAR(254)    NOT NULL,
    fecha_primera_visita  DATE            NOT NULL,
    fecha_ultima_visita   DATE            NOT NULL,
    visitas_totales       INT UNSIGNED    NOT NULL DEFAULT 0,
    visitas_anio_actual   INT UNSIGNED    NOT NULL DEFAULT 0,
    visitas_mes_actual    INT UNSIGNED    NOT NULL DEFAULT 0,
    PRIMARY KEY (email)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
```

Decisión de diseño clave, reset de contadores sin columnas extra.
`visitas_anio_actual`/`visitas_mes_actual` deben reiniciarse al cambiar el año/mes,
pero el requerimiento no da una columna para "recordar" a qué período corresponde el
contador. La solución: `fecha_ultima_visita`, antes de actualizarla, ya nos dice a
qué año/mes pertenecía el contador anterior, no hace falta ninguna columna nueva.
El pseudocódigo exacto de esta regla está en §6.

### `estadistica`

Histórico (log): mismo layout que el archivo origen, con metadata de trazabilidad.
Sin restricción de unicidad por email, los duplicados de origen se preservan tal cual.

```sql
CREATE TABLE estadistica (
    id                  BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    archivo_origen      VARCHAR(100)    NOT NULL,
    num_linea           INT UNSIGNED    NOT NULL,
    email               VARCHAR(254)    NOT NULL,
    campo_jyv           VARCHAR(50)     NULL,       -- 2a columna del layout, nombre inconsistente entre archivos
    badmail             VARCHAR(10)     NULL,       -- valores observados: '', 'HARD'
    baja                VARCHAR(10)     NULL,       -- valores observados: '', 'SI'
    fecha_envio         DATETIME        NOT NULL,
    fecha_open          DATETIME        NULL,       -- NULL si el origen trae '-'
    opens               INT UNSIGNED    NOT NULL DEFAULT 0,
    opens_virales       INT UNSIGNED    NOT NULL DEFAULT 0,
    fecha_click         DATETIME        NULL,
    clicks              INT UNSIGNED    NOT NULL DEFAULT 0,
    clicks_virales      INT UNSIGNED    NOT NULL DEFAULT 0,
    links               TEXT            NULL,       -- puede traer varios valores separados por coma
    ips                 TEXT            NULL,       -- ídem
    navegadores         VARCHAR(255)    NULL,
    plataformas         VARCHAR(255)    NULL,
    fecha_carga         TIMESTAMP       NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_email (email),
    INDEX idx_archivo_origen (archivo_origen)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
```

### `errores`

Diseño dead-letter (§3.4): contexto suficiente para diagnosticar y reprocesar
manualmente.

```sql
CREATE TABLE errores (
    id                  BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    archivo_origen      VARCHAR(100)    NOT NULL,
    num_linea           INT UNSIGNED    NOT NULL,
    contenido_crudo     TEXT            NOT NULL,
    tipo_error          ENUM('EMAIL_INVALIDO','FECHA_INVALIDA','CAMPO_NUMERICO_INVALIDO','COLUMNAS_INSUFICIENTES','OTRO') NOT NULL,
    detalle_error       VARCHAR(500)    NOT NULL,
    fecha_proceso       TIMESTAMP       NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_archivo_origen (archivo_origen),
    INDEX idx_tipo_error (tipo_error)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
```

### `control_carga` (bitácora + lock: tabla operativa, no de negocio)

```sql
CREATE TABLE control_carga (
    id                  BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    nombre_archivo      VARCHAR(100)    NOT NULL,
    hash_contenido      CHAR(64)        NOT NULL,   -- SHA-256 hex
    estado              ENUM('EN_PROCESO','COMPLETADO','RECHAZADO_LAYOUT','ERROR_INFRA','ALERTA_TASA_ERROR') NOT NULL,
    fecha_inicio        TIMESTAMP       NOT NULL DEFAULT CURRENT_TIMESTAMP,
    fecha_fin           TIMESTAMP       NULL,
    filas_leidas        INT UNSIGNED    NULL,
    filas_validas       INT UNSIGNED    NULL,
    filas_error         INT UNSIGNED    NULL,
    tasa_error          DECIMAL(5,2)    NULL,
    mensaje             VARCHAR(500)    NULL,
    INDEX idx_nombre_archivo (nombre_archivo),
    INDEX idx_estado (estado)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
```

Nota sobre unicidad de `nombre_archivo`. Deliberadamente no se pone `UNIQUE` a
nivel de esquema, porque un archivo puede tener varios intentos legítimos a lo largo
del tiempo (ej. rechazado un día, corregido y reenviado después con el mismo
nombre). La regla real es de negocio, *"no debe existir más de un registro en
estado `COMPLETADO` para el mismo `nombre_archivo`"*, y se aplica en el paso 4 del
flujo, no como constraint de esquema.

### Resumen de decisiones aplicadas

| Decisión                                   | Aplicada como                                                                                                                              |
| ------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------ |
| Visita = Opens (Vinkos p.1)                 | Los contadores de`visitante` incrementan con Opens, no con Clicks. La fecha del evento es `Fecha open`                                 |
| Virales excluidos                           | Sólo`opens` (no `opens_virales`) alimenta los contadores                                                                              |
| Período = fecha de ejecución (Vinkos p.2) | `visitas_anio/mes_actual` se reinician por corrida (reset global contra `MAX(control_carga.fecha_inicio)`), no por la fecha del evento |
| Estadística es log                         | Sin`UNIQUE` por email en `estadistica`, PK propia (`id`)                                                                             |
| Fechas nativas                              | Todas las columnas de fecha son`DATE`/`DATETIME`, no texto                                                                             |

---

## 6. Validaciones y reglas de negocio

### Validación de layout (nivel archivo)

Se valida antes de tocar una sola fila. Si falla, el archivo completo se rechaza.

| Chequeo                                 | Regla                                                              |
| --------------------------------------- | ------------------------------------------------------------------ |
| Cantidad de columnas                    | Exactamente 15                                                     |
| Nombres de columna (posiciones 1, 3-15) | Coinciden exactamente con el layout esperado                       |
| Nombre de columna 2                     | Se acepta cualquier valor no vacío (varía entre archivos reales) |
| Archivo no vacío                       | Al menos header + 1 fila                                           |
| Codificación                           | ASCII/UTF-8 sin caracteres de control inesperados                  |

### Parseo de filas

Se usa un parser CSV real (no `split(',')`), porque el campo `IPs` (y a veces
`Links`/`Navegadores`/`Plataformas`) puede traer múltiples valores separados por
coma dentro de comillas, un split ingenuo produciría un número de campos
incorrecto y rompería la fila.

### Validación de fila (nivel dato)

Alcance limitado a lo que pide el enunciado explícitamente, no se valida el
contenido de `Badmail`/`Baja` contra catálogos.

| Campo                                                        | Regla                                                 | `tipo_error` si falla     |
| ------------------------------------------------------------ | ----------------------------------------------------- | --------------------------- |
| `email`                                                    | No vacío y cumple`^[^@\s]+@[^@\s]+\.[^@\s]+$`      | `EMAIL_INVALIDO`          |
| `Fecha envio`                                              | Formato`dd/mm/yyyy HH:mm`, fecha calendario válida | `FECHA_INVALIDA`          |
| `Fecha open`                                               | Igual formato, o literal`-` (NULL, no error)        | `FECHA_INVALIDA`          |
| `Fecha click`                                              | Igual que`Fecha open`                               | `FECHA_INVALIDA`          |
| `Opens`, `Opens virales`, `Clicks`, `Clicks virales` | Enteros no negativos                                  | `CAMPO_NUMERICO_INVALIDO` |
| Cantidad de campos tras parseo                               | Exactamente 15                                        | `COLUMNAS_INSUFICIENTES`  |

Cualquier fila que falle un chequeo no se carga a `estadistica` ni afecta a
`visitante`, se inserta en `errores` con el contenido crudo completo, y continúa el
procesamiento del resto del archivo.

### Regla de negocio: actualización de `visitante`

Para cada fila válida de un archivo: el valor numérico del campo `Opens` (no
`Clicks`, no `Opens virales`) es lo que se suma a los contadores, y la fecha del
evento es `Fecha open` (respuesta Vinkos p.1). Si `Opens == 0` o `Fecha open` es
NULL, la fila no genera actualización de contador (pero sí se carga a `estadistica`).

Como el período "actual" se ancla a la fecha de ejecución (respuesta Vinkos p.2),
el reinicio de `visitas_anio/mes_actual` no se decide fila por fila, sino una sola
vez por corrida, y el upsert por fila solo acumula.

Paso A, reset global al inicio de la corrida (antes de procesar archivos):

```
funcion resetear_periodo_si_corresponde():
    ultima_ejecucion = SELECT MAX(fecha_inicio) FROM control_carga   # última corrida registrada
    ahora = fecha_de_ejecucion_actual()
    si ultima_ejecucion es NULL: retornar          # primera corrida: no hay período que cerrar
    si YEAR(ahora) != YEAR(ultima_ejecucion):
        UPDATE visitante SET visitas_anio_actual = 0, visitas_mes_actual = 0
    sino si MONTH(ahora) != MONTH(ultima_ejecucion):
        UPDATE visitante SET visitas_mes_actual = 0
    # DEBE correr antes de registrar cualquier control_carga de esta corrida,
    # para que MAX(fecha_inicio) siga reflejando la corrida anterior.
```

Paso B, upsert por fila válida (con `Opens > 0` y `Fecha open` no NULL):

```
funcion actualizar_visitante(email, fecha_open, opens):
    registro = SELECT * FROM visitante WHERE email = :email FOR UPDATE

    si registro no existe:
        INSERT INTO visitante (
            email, fecha_primera_visita, fecha_ultima_visita,
            visitas_totales, visitas_anio_actual, visitas_mes_actual
        ) VALUES (email, fecha_open, fecha_open, opens, opens, opens)
        retornar

    # registro existe: solo acumular (el reset ya se aplicó globalmente en el Paso A).
    UPDATE visitante SET
        fecha_primera_visita = LEAST(fecha_primera_visita, fecha_open),   # retrocede si es más viejo
        fecha_ultima_visita  = GREATEST(fecha_ultima_visita, fecha_open), # avanza si es más nuevo
        visitas_totales      = registro.visitas_totales     + opens,
        visitas_anio_actual  = registro.visitas_anio_actual + opens,
        visitas_mes_actual   = registro.visitas_mes_actual  + opens
    WHERE email = :email
```

Por qué el reset es global y no por-evento: al anclar el período al reloj de
ejecución, todo Open procesado en la corrida pertenece por definición al período
vigente, eso elimina la comparación evento-a-evento y, con ella, el caso especial de
"archivo atrasado". El único momento en que hay que cerrar un período es cuando la
corrida cruza a un mes/año nuevo (Paso A).

Filas duplicadas del mismo email en el mismo archivo no requieren tratamiento
especial: cada fila se procesa con la misma función. Si una tiene `Opens = 0` (ej. un
rebote `Badmail=HARD`, correo nunca abierto), simplemente no aporta nada a los contadores.

Orden de procesamiento: no se requiere ordenar. Como los contadores acumulan y las
fechas usan `LEAST`/`GREATEST`, el resultado es idéntico en cualquier orden.

### Mapeo validación → tabla destino

```
Fila del archivo
   │
   ├─ falla layout (nivel archivo) ──► archivo completo a rechazados/
   │
   ├─ falla validación de fila ──► tabla `errores` (tipo_error correspondiente)
   │
   └─ pasa validación ──► tabla `estadistica` (siempre)
                              │
                              └─ si Opens > 0 y Fecha open ≠ NULL ──► también actualiza `visitante`
```

---

## 7. Pseudocódigo unificado del proceso

### Proceso principal (disparado por el scheduler, diariamente)

```
FUNCIÓN ejecutar_etl_diario():

    si NOT adquirir_lock_ejecucion():
        log_info("una corrida anterior sigue en curso, se omite este disparo")
        retornar

    id_corrida = registrar_inicio_corrida()

    intentar:
        archivos_remotos = sftp_listar_archivos(host="8.8.8.8", ruta="/home/vinkOS/archivosVisitas",
                                                  patron="report_*.txt")
    capturar error_conexion:
        notificar_infraestructura("no se pudo listar archivos en SFTP", error_conexion)
        liberar_lock_ejecucion()
        retornar   # se reintentará en la siguiente corrida programada

    archivos_remotos.ordenar_por(fecha_modificacion_sftp, ascendente)

    resetear_periodo_si_corresponde()   # §6 Paso A: reset global de contadores según la
                                        # fecha de ejecución, antes de registrar control_carga

    contadores_corrida = {archivos_ok: 0, archivos_rechazados: 0, archivos_error: 0}

    para cada archivo_remoto en archivos_remotos:
        resultado = procesar_archivo(archivo_remoto)      # aislado: un fallo no detiene el ciclo
        contadores_corrida[resultado] += 1

    resumen = calcular_resumen_corrida(id_corrida, contadores_corrida)
    notificar_resumen_corrida(resumen)
    liberar_lock_ejecucion()
```

### Procesamiento de un archivo (aislado, transaccional)

```
FUNCIÓN procesar_archivo(archivo_remoto) -> {OK, RECHAZADO, ERROR}:

    lock_previo = consultar_control_carga(nombre=archivo_remoto.nombre, estado=EN_PROCESO)
    si lock_previo existe Y (ahora - lock_previo.fecha_inicio) < 2 horas:
        log_info("archivo con lock activo de otra corrida, se omite")
        retornar ERROR

    completado_previo = consultar_control_carga(nombre=archivo_remoto.nombre, estado=COMPLETADO)

    intentar:
        ruta_local = sftp_descargar(archivo_remoto, destino="landing/")
        verificar_integridad(ruta_local, tamano_esperado=archivo_remoto.tamano)
    capturar error_descarga:
        registrar_control_carga(archivo_remoto.nombre, hash=None, estado=ERROR_INFRA,
                                 mensaje=str(error_descarga))
        notificar_infraestructura("fallo al descargar/verificar", archivo_remoto.nombre, error_descarga)
        retornar ERROR

    hash_actual = sha256(ruta_local)

    si completado_previo existe:
        si completado_previo.hash_contenido == hash_actual:
            log_info(f"{archivo_remoto.nombre} ya cargado previamente, se omite")
            sftp_borrar_archivo(archivo_remoto)   # reintenta el borrado si sigue en el origen
        sino:
            notificar_alerta(f"'{archivo_remoto.nombre}' ya se cargó antes con contenido DISTINTO "
                              f"(hash previo={completado_previo.hash_contenido}, actual={hash_actual})")
            # aquí NO se borra del origen: se preserva para investigación manual.
        borrar_archivo_local(ruta_local)
        retornar OK

    id_control = registrar_control_carga(archivo_remoto.nombre, hash=hash_actual, estado=EN_PROCESO)

    layout_ok, motivo = validar_layout(ruta_local)
    si NOT layout_ok:
        mover_archivo(ruta_local, destino="rechazados/")
        actualizar_control_carga(id_control, estado=RECHAZADO_LAYOUT, mensaje=motivo)
        notificar_rechazo_layout(archivo_remoto.nombre, motivo)
        retornar RECHAZADO

    filas_validas = []
    filas_con_error = []

    para cada (num_linea, fila_cruda) en leer_csv_con_comillas(ruta_local, desde_linea=2):
        resultado = validar_fila(fila_cruda)
        si resultado.es_valida:
            filas_validas.append(resultado.fila_parseada)
        sino:
            filas_con_error.append((num_linea, fila_cruda, resultado.tipo_error, resultado.detalle))

    # (sin ordenamiento previo: los contadores acumulan y las fechas usan LEAST/GREATEST)

    intentar transacción:
        para cada fila en filas_validas:
            insertar_estadistica(archivo_remoto.nombre, fila)
            si fila.opens > 0 Y fila.fecha_open != NULL:
                actualizar_visitante(fila.email, fila.fecha_open, fila.opens)   # §6 Paso B

        para cada (num_linea, cruda, tipo, detalle) en filas_con_error:
            insertar_errores(archivo_remoto.nombre, num_linea, cruda, tipo, detalle)

        commit
    capturar error_transaccion:
        rollback
        actualizar_control_carga(id_control, estado=ERROR_INFRA, mensaje=str(error_transaccion))
        notificar_infraestructura("fallo durante la carga transaccional", archivo_remoto.nombre, error_transaccion)
        retornar ERROR

    crear_zip(ruta_local, destino="bckp/")
    sftp_borrar_archivo(archivo_remoto)
    borrar_archivo_local(ruta_local)

    total_filas = len(filas_validas) + len(filas_con_error)
    tasa_error = len(filas_con_error) / total_filas si total_filas > 0 sino 0

    estado_final = ALERTA_TASA_ERROR si tasa_error > 0.20 sino COMPLETADO

    actualizar_control_carga(id_control, estado=estado_final,
                              filas_leidas=total_filas,
                              filas_validas=len(filas_validas),
                              filas_error=len(filas_con_error),
                              tasa_error=tasa_error)

    si estado_final == ALERTA_TASA_ERROR:
        notificar_alerta(f"'{archivo_remoto.nombre}' tuvo {tasa_error:.0%} de filas con error")

    retornar OK
```

### Subrutina: `validar_layout`

```
FUNCIÓN validar_layout(ruta_local) -> (bool, motivo):
    header = leer_primera_linea_csv(ruta_local)

    columnas_esperadas = ["email", None, "Badmail", "Baja", "Fecha envio", "Fecha open",
                           "Opens", "Opens virales", "Fecha click", "Clicks", "Clicks virales",
                           "Links", "IPs", "Navegadores", "Plataformas"]
    # None en la posición 2 = comodín, se acepta cualquier nombre no vacío

    si len(header) != 15:
        retornar (False, f"se esperaban 15 columnas, se encontraron {len(header)}")

    para i, nombre_esperado en columnas_esperadas.enumerar():
        si nombre_esperado is None:
            si header[i].strip() == "":
                retornar (False, f"columna {i+1} no puede estar vacía en el header")
            continuar
        si header[i] != nombre_esperado:
            retornar (False, f"columna {i+1}: se esperaba '{nombre_esperado}', se encontró '{header[i]}'")

    retornar (True, None)
```

### Subrutina: `validar_fila`

```
FUNCIÓN validar_fila(fila_cruda) -> resultado:
    campos = parsear_csv_con_comillas(fila_cruda)

    si len(campos) != 15:
        retornar invalida(tipo="COLUMNAS_INSUFICIENTES", detalle=f"{len(campos)} campos en vez de 15")

    email, col2, badmail, baja, f_envio, f_open, opens, opens_v, f_click, clicks, clicks_v, links, ips, nav, plat = campos

    si NOT regex_match(email, r'^[^@\s]+@[^@\s]+\.[^@\s]+$'):
        retornar invalida(tipo="EMAIL_INVALIDO", detalle=f"'{email}' no cumple formato")

    para cada (nombre_campo, valor) en [("Fecha envio", f_envio), ("Fecha open", f_open), ("Fecha click", f_click)]:
        si valor != "-" Y NOT es_fecha_valida(valor, formato="dd/mm/yyyy HH:mm"):
            retornar invalida(tipo="FECHA_INVALIDA", detalle=f"{nombre_campo}='{valor}' no cumple dd/mm/yyyy HH:mm")

    para cada (nombre_campo, valor) en [("Opens", opens), ("Opens virales", opens_v),
                                          ("Clicks", clicks), ("Clicks virales", clicks_v)]:
        si NOT es_entero_no_negativo(valor):
            retornar invalida(tipo="CAMPO_NUMERICO_INVALIDO", detalle=f"{nombre_campo}='{valor}' no es entero >= 0")

    retornar valida(fila_parseada={
        email: email, fecha_envio: parsear_fecha(f_envio),
        fecha_open: parsear_fecha(f_open) si f_open != "-" sino None,
        opens: int(opens), opens_virales: int(opens_v),
        fecha_click: parsear_fecha(f_click) si f_click != "-" sino None,
        clicks: int(clicks), clicks_virales: int(clicks_v),
        links: links, ips: ips, navegadores: nav, plataformas: plat, campo_jyv: col2
    })
```

---

## 8. Extensión Big Data: Hive/Impala sobre un clúster Hadoop

Responde al punto del requerimiento: *"describir cómo cambiaría el flujo del
proceso si el destino fueran tablas en Impala o Hive en un clúster Hadoop"*. Es una
propuesta de diseño, no se implementa ni se levanta un clúster real: el propio
enunciado pide "describir", y a diferencia de MySQL (instalación local simple), un
clúster Hadoop funcional es infraestructura desproporcionada solo para ilustrar un
cambio de arquitectura.

### Por qué importa esta pregunta (y cuándo aplicaría)

El diseño de las secciones 4-7 asume un volumen "de un servidor": archivos de
cientos o miles de filas al día, una sola instancia MySQL, procesamiento
secuencial. Ese diseño deja de tener sentido si el volumen crece en órdenes de
magnitud (millones de visitas diarias, historial de años, múltiples fuentes), ahí
es donde entra Big Data, como respuesta a una restricción real de escala, no como
moda tecnológica. Si el volumen de este requerimiento se queda como está, migrar a
Hadoop sería sobre-ingeniería.

### Qué componentes cambian

| Componente (diseño original)                       | Equivalente Big Data                                                     | Por qué cambia                                                                                                                              |
| --------------------------------------------------- | ------------------------------------------------------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------- |
| `landing/` (disco local)                          | Zona*raw* en HDFS, particionada por fecha de ingesta                   | HDFS es el almacenamiento distribuido y replicado nativo del ecosistema                                                                      |
| Parser CSV en Python + validadores                  | Job Spark (PySpark) que lee el texto crudo, valida y escribe Parquet/ORC | Ni Hive ni Impala son buenos ejecutando validación fila por fila. Spark sí, y escribe directo a tablas administradas por el Hive Metastore |
| MySQL (`visitante`, `estadistica`, `errores`) | Tablas Hive (o Impala sobre el mismo storage), en Parquet/ORC            | Almacenamiento columnar distribuido, apto para el volumen que justifica el cambio                                                            |
| `control_carga` (lock + bitácora relacional)     | Partición por archivo/fecha + archivo marcador`_SUCCESS` en HDFS      | El patrón de idempotencia de Hadoop es "la partición existe y está marcada completa", no`SELECT ... FOR UPDATE`                         |
| Backup zip en`bckp/`                              | La propia zona*raw* en HDFS (replicada x3 por defecto)                 | HDFS ya es tolerante a fallos por diseño                                                                                                    |
| Scheduler + lock simple                             | Orquestador tipo Airflow, con sensores de llegada de archivo             | Se necesitan reintentos, backfills y dependencias entre tareas                                                                               |

### Arquitectura de alto nivel

```
  SFTP remoto                Spark job                    Hive Metastore
(o el origen que          (extract+validate+          (catálogo compartido)
 escale a esto)             transform)                         │
     │                          │                              │
     ▼                          ▼                              ▼
┌──────────────┐        ┌──────────────────┐         ┌────────────────────────┐
│ Zona RAW     │──────▶ │ Validación +     │────────▶│ Zona CURADA (HDFS)     │
│ HDFS         │        │ Parseo (Spark)   │         │ Parquet/ORC            │
│ /raw/visitas/│        │                  │         │ particionada           │
│ fecha=.../   │        └──────────────────┘         └────────────┬───────────┘
│ archivo=.../ │                                                  │
└──────────────┘                                     ┌────────────┴────────────┐
                                                     ▼                          ▼
                                            Tablas Hive (escritura      Tablas Impala
                                            batch, MERGE/INSERT         (consulta rápida
                                            OVERWRITE)                  interactiva,
                                                                        mismo storage)
```

En el ecosistema real, Hive y Spark suelen ser quienes escriben, e Impala
suele ser quien consulta (lectura interactiva de baja latencia), ambos comparten
el mismo Hive Metastore como catálogo y los mismos archivos Parquet/ORC en HDFS. Por
eso el enunciado los menciona juntos ("Impala o Hive"): en la práctica se usan en
conjunto según el rol. Impala cachea metadatos, así que tras una escritura por
Hive/Spark hace falta `INVALIDATE METADATA` o `REFRESH` para que Impala vea los
datos nuevos.

### El reto real: `visitante` necesita upsert, y este ecosistema no está optimizado para eso

Hive/Impala están pensados para escritura por lotes, append-friendly, no para
actualizar una fila individual por cada visita. Impala en particular no soporta
`UPDATE`/`MERGE` sobre la mayoría de formatos.

Recomendada, `visitante` como tabla derivada, recalculada por agregación. En
vez de mantener contadores que se actualizan evento por evento, `estadistica` (el
log histórico) es la única fuente de verdad, y `visitante` se recalcula completo en
cada corrida:

```sql
INSERT OVERWRITE TABLE visitante
SELECT
    email,
    MIN(fecha_open)                                            AS fecha_primera_visita,
    MAX(fecha_open)                                             AS fecha_ultima_visita,
    SUM(opens)                                                 AS visitas_totales,
    SUM(CASE WHEN YEAR(fecha_carga) = YEAR(CURRENT_DATE())
             THEN opens ELSE 0 END)                            AS visitas_anio_actual,
    SUM(CASE WHEN YEAR(fecha_carga) = YEAR(CURRENT_DATE())
              AND MONTH(fecha_carga) = MONTH(CURRENT_DATE())
             THEN opens ELSE 0 END)                            AS visitas_mes_actual
FROM estadistica
WHERE opens > 0
GROUP BY email;
```

El filtro de `visitas_anio/mes_actual` usa `fecha_carga` (marca de carga), no `fecha_open`,
porque Vinkos ancló el período a la fecha de ejecución (p.2): así este recompute batch
calcula lo mismo que el contador incremental de la versión MySQL. Esto elimina de raíz el
problema de condiciones de carrera del diseño original, ya no hay upsert concurrente que
proteger, porque no hay upsert. Para historiales muy grandes, se puede acotar con
particiones incrementales (recalcular solo emails afectados por los archivos del día).

Alternativa, Hive ACID (`MERGE INTO`), sólo si se usa Hive administrado: Hive
3+ soporta tablas transaccionales ORC con `MERGE INTO`, pero exige tablas
*administradas* (no external) y no funciona desde Impala, ata el diseño a un
solo motor de escritura.

### Idempotencia sin `control_carga` relacional

Cada archivo procesado escribe a su propia partición
(`/curado/estadistica/fecha_proceso=.../archivo=.../`). Al terminar exitosamente se
deja un marcador `_SUCCESS` (convención estándar Hadoop/Spark). Antes de procesar,
el job verifica si la partición ya tiene `_SUCCESS`. La bitácora para el reporte
mensual pasa de ser una tabla relacional a una consulta sobre los metadatos de
particiones (o una tabla Hive ligera equivalente).

### Validación, errores y orquestación

Se mantiene la misma separación de dos niveles (layout vs. dato), ejecutada como
transformaciones Spark. La orquestación pasa de un scheduler con lock casero a un
DAG de Airflow (o Oozie), con sensores de llegada de archivo, reintentos y
backfills, y las mismas alertas de la sección 10 implementadas como
sensors/callbacks de Airflow.

### Qué NO cambia

Confirma que el diseño original no era MySQL-específico por accidente: la
separación landing → staging → target, la validación en dos niveles, el dead-letter
de filas inválidas, los umbrales y la matriz de notificaciones, y la regla de
negocio de qué cuenta como "visita" (Opens, sin virales, período anclado a la fecha
de ejecución), cambia *cómo* se calcula (agregación batch vs. upsert incremental),
no *qué* se calcula.

---

## 9. Checklist de paso a producción

Organizado por categoría. Cada punto es una condición que debe cumplirse antes del
primer corrido en producción. Se asume un esquema pragmático (producción + sandbox
de pruebas), no un despliegue enterprise dev/qa/prod completo.

### Ambientes y despliegue

- [ ] Sandbox de pruebas disponible (MySQL local/esquema separado + carpeta SFTP
  simulada o de prueba) cargado con los 3 archivos de muestra reales.
- [ ] El proceso corrió de punta a punta en el sandbox al menos una vez sin
  intervención manual, y los resultados se verificaron contra un cálculo
  manual/independiente de control (ver §11).
- [ ] Se probó explícitamente el caso de reintento: matar el proceso a medio
  archivo y confirmar que la siguiente corrida lo recupera sin duplicar datos.
- [ ] Se probó explícitamente el caso de archivo repetido: correr dos veces el
  mismo archivo y confirmar que la segunda vez se omite sin duplicar.
- [ ] Control de versiones: el código vive en un repositorio git.
- [ ] Existe un plan de rollback: identificar y revertir el daño acotado a un
  `archivo_origen` específico, sin restaurar toda la base de datos.

### Configuración y credenciales

- [ ] Credenciales de SFTP y MySQL fuera del código fuente (variables de entorno o
  vault).
- [ ] Configuración por ambiente externalizada, cambiar de sandbox a producción no
  requiere tocar código.
- [ ] Conexión a MySQL usa TLS si el servidor lo soporta.
- [ ] El usuario de MySQL tiene únicamente los permisos necesarios (INSERT/UPDATE/
  SELECT sobre las 4 tablas).
- [ ] El usuario/llave de SFTP tiene permiso de lectura y borrado únicamente sobre
  el directorio de origen.

### Base de datos

- [ ] Las 4 tablas existen en producción con los índices definidos antes del primer
  corrido.
- [ ] Se validó el volumen esperado dentro de la ventana operativa disponible.
- [ ] Existe un procedimiento de backup de la propia base de datos MySQL,
  independiente del backup de archivos del ETL.

### Seguridad y privacidad de datos (PII)

- [ ] Los emails no se imprimen completos en logs de texto plano.
- [ ] Se evalúa cifrado en reposo para la BD y los zips en `bckp/`, pendiente de
  confirmar con Vinkos si aplica un marco de cumplimiento formal (ambigüedad #9,
  Anexo A).
- [ ] Acceso a `bckp/` y a las tablas restringido a cuentas de servicio y personal
  autorizado.

### Monitoreo y espacio en disco

- [ ] Alertas de espacio en disco sobre `landing/` y `bckp/` (los backups se
  conservan indefinidamente por defecto, ver §10).
- [ ] Dashboard/reporte operativo desplegado y accesible antes del primer corrido
  en productivo.

### Aprobación (sign-off)

- [ ] El resultado del corrido en sandbox fue revisado y aprobado explícitamente.
- [ ] Fecha y responsable de la liberación a producción quedan documentados.

---

## 10. Plan de operación

Qué herramientas, métricas y elementos se le entregan al equipo operativo (que no
desarrolló el proceso) para tener visibilidad de su ejecución y saber qué hacer ante
un incidente.

### Métricas expuestas (todas derivables de `control_carga`, sin tocar código)

| Métrica                                  | Fuente                                       | Para qué sirve                                              |
| ----------------------------------------- | -------------------------------------------- | ------------------------------------------------------------ |
| Última corrida exitosa                   | `MAX(fecha_fin) WHERE estado = COMPLETADO` | Detectar si el proceso lleva días sin correr con éxito     |
| Archivos procesados hoy / este mes        | `COUNT(*) GROUP BY DATE(fecha_inicio)`     | Reporte mensual                                              |
| Filas cargadas / con error                | `SUM(filas_validas)`, `SUM(filas_error)` | Reporte mensual + calidad de datos                           |
| Tasa de error por archivo (histórica)    | `tasa_error` por fila                      | Ver tendencia, no sólo el umbral puntual                    |
| Duración de la última corrida           | `fecha_fin - fecha_inicio`                 | Detectar degradación de desempeño                          |
| Archivos`RECHAZADO_LAYOUT` sin resolver | `COUNT(*) WHERE estado = RECHAZADO_LAYOUT` | Cola de intervención manual pendiente                       |
| Espacio en disco en`landing/`/`bckp/` | Monitoreo de infraestructura                 | Señal de alerta temprana (backups no se purgan por defecto) |

### SLA de ejecución (paramétrico)

El proceso debe completarse dentro de N horas desde su disparo programado (`N`
configurable, a definir con Vinkos, un valor ilustrativo razonable para este
volumen sería 2 horas). Si se excede sin liberar el lock, se considera una corrida
"colgada" y dispara alerta de nivel 1.

### Matriz de incidentes → runbook

| Incidente                                    | Cómo se detecta                                     | Acción del equipo operativo                                                                                                    |
| -------------------------------------------- | ---------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------- |
| Archivo rechazado por layout                 | Notificación inmediata + estado`RECHAZADO_LAYOUT` | Revisar el archivo en`rechazados/`, comparar contra el layout esperado. No se reintenta solo, requiere intervención.         |
| Tasa de error de archivo > 20%               | Notificación inmediata +`ALERTA_TASA_ERROR`       | Revisar una muestra de`errores`. Patrón nuevo → posible cambio en el origen. Ruido normal → documentar en reporte mensual. |
| Error de infraestructura (SFTP)              | Notificación inmediata +`ERROR_INFRA`             | Verificar conectividad/credenciales. Se reintenta solo en la siguiente corrida.                                                 |
| Error de infraestructura (MySQL)             | Notificación inmediata +`ERROR_INFRA`             | Verificar disponibilidad de la BD. Se reintenta solo.                                                                           |
| Mismo incidente persiste 2 corridas seguidas | 2 registros consecutivos en`ERROR_INFRA`           | Escala a un responsable/on-call.                                                                                                |
| Lock`EN_PROCESO` abandonado (> 2h)         | El propio proceso lo detecta y reintenta             | Ninguna acción manual necesaria. Si es frecuente, investigar causa raíz.                                                      |
| Disco lleno o por llenarse                   | Alerta de infraestructura                            | Ampliar almacenamiento o definir política de purga con Vinkos.                                                                 |

### Escalamiento

- Nivel 1 (inmediato): archivo rechazado, alerta de tasa de error, o error de
  infraestructura puntual → notificación al canal operativo de Vinkos.
- Nivel 2 (on-call): el mismo error de infraestructura persiste en 2 corridas
  consecutivas fallidas → se escala a un responsable designado.

### Reporte mensual

Se genera directamente de `control_carga`: cantidad de archivos procesados, filas
cargadas exitosamente, filas con error, y archivos rechazados en el periodo.

---

## 11. Implementación de referencia

A diferencia de un ejercicio puramente teórico, implementé y corrí esta propuesta de punta a punta contra los 3 archivos de muestra reales, sobre una base
de datos MySQL real (no simulada), con pruebas unitarias automatizadas. El código
completo vive en `etl_visitas/` (hermano de este documento).

### Qué simula y qué no

- Base de datos: MySQL real, tal como pide el requerimiento.
- Origen SFTP: el `8.8.8.8` del enunciado es un placeholder (es la IP de DNS de
  Google), no existe un servidor real al que conectarse. El extractor define una
  interfaz (`Extractor`). Para esta demo se usa una implementación local que trata
  la carpeta de muestra como si fuera el listado remoto (incluyendo el borrado tras
  la carga exitosa). La implementación real por SFTP (`paramiko`) está escrita para
  producción pero no se ejerce aquí por falta de un servidor real.

### Estructura del código

| Archivo               | Responsabilidad                                                | Tiene I/O                     |
| --------------------- | -------------------------------------------------------------- | ----------------------------- |
| `main.py`           | Orquestador: entrypoint, une todo lo demás                    | Sí                           |
| `config.py`         | Lee`.env`, arma la configuración                            | Sí                           |
| `extractor.py`      | Abstrae el origen de archivos (SFTP real / carpeta local demo) | Sí                           |
| `parser_csv.py`     | Parseo de líneas (CSV con comillas)                           | Sí                           |
| `validadores.py`    | Validación de layout y de fila                                | No, funciones puras           |
| `reglas_negocio.py` | Cálculo del nuevo estado de`visitante`                      | No, función pura             |
| `repositorio.py`    | Todo el SQL: control_carga, visitante, estadistica, errores    | Sí (MySQL)                   |
| `notificaciones.py` | Interfaz de alertas                                            | Sí (logging)                 |
| `reportes.py`       | Consulta`control_carga` para el resumen mensual              | Sí, entrypoint independiente |
| `analisis.py`       | Genera métricas y gráficas de negocio/pipeline (ver §12)    | Sí, entrypoint independiente |
| `modelos.py`        | Dataclasses/enums compartidos                                  | No                            |

`validadores.py` y `reglas_negocio.py` son funciones puras a propósito, permitió
testearlas sin necesitar una base de datos real, y fue lo que expuso un bug real
antes de que llegara a producción (ver más abajo).

### Orden de ejecución (`main.py: ejecutar_etl_diario()`)

1. Carga configuración (`.env`) y adquiere el lock de ejecución.
2. Lista archivos del origen (carpeta simulada), ordenados por fecha de
   modificación.
3. Por cada archivo, de forma secuencial: verifica lock/duplicado por hash →
   descarga → valida layout → parsea y valida filas → transacción (inserta
   `estadistica`, actualiza `visitante` vía `reglas_negocio.aplicar_visita()`,
   inserta `errores`) → backup zip → borra origen → marca `control_carga`.
4. Notifica resumen de la corrida y libera el lock.

### Resultado verificado contra los 3 archivos de muestra

| Archivo      | Filas leídas | Válidas | Con error | Tasa de error |
| ------------ | ------------- | -------- | --------- | ------------- |
| report_7.txt | 503           | 503      | 0         | 0%            |
| report_8.txt | 503           | 503      | 0         | 0%            |
| report_9.txt | 995           | 994      | 1         | 0.10%         |

- 2000 filas en `estadistica`, 378 visitantes únicos con al menos un Open
  (`Opens > 0` y `Fecha open` no nula). Cross-check: `SUM(visitas_totales) = 470 = SUM(opens)` en `estadistica`, cada Open se acumuló exactamente una vez.
- El único error real detectado: `report_9.txt` línea 993 trae `Fecha open` como
  cadena vacía (no `-`), una inconsistencia genuina del dato de origen,
  correctamente capturada por la tabla `errores` en vez de romper el archivo
  completo.
- El caso real de email duplicado en el mismo archivo
  (`mjesusvelazquez@yahoo.com` en `report_7.txt`: una fila `Badmail=HARD` con
  `Opens=0` y otra con `Opens=3`) se verificó manualmente: ambas filas quedaron en
  `estadistica`, y `visitante` sólo reflejó la actividad real (`visitas_totales = 3`).
- Como todos los eventos de la muestra son de feb-2013 y es la primera corrida (sin
  reset previo), `visitas_anio_actual = visitas_mes_actual = visitas_totales`, como
  es de esperar bajo la regla de período por fecha de ejecución.

### Casos de robustez verificados

- Reproceso del mismo archivo: correrlo dos veces no duplica filas (detectado
  por nombre + hash de contenido).
- Archivo con layout inválido: se rechaza, se mueve a `rechazados/`, y no se
  borra del origen.
- Reset de período por fecha de ejecución: la decisión de qué contador reiniciar
  al cruzar mes/año está cubierta por `tests/test_reset_periodo.py` (5 casos), y la
  acumulación de la función pura por `tests/test_reglas_negocio.py`, 22 tests en verde.

### Nota de diseño: por qué esta versión no tiene el caso límite de "eventos fuera de orden"

La solución hermana basada en Clicks (`solucion_clicks/`) resolvía el reset comparando
cada evento contra `fecha_ultima_visita`, lo que introducía un caso límite delicado: un
archivo atrasado podía contaminar el contador del período vigente (un bug real que allá
se detectó con un test unitario y se corrigió). Al cambiar la regla a Opens con período
anclado a la fecha de ejecución (respuesta de Vinkos), ese caso límite desaparece por
diseño: el reset es un paso global único por corrida (§6 Paso A) y el upsert por fila solo
acumula, así que el orden de los eventos es irrelevante. Es un buen ejemplo de cómo una
aclaración del negocio simplificó el código además de corregir su semántica.

Un bug real sí se conservó y verificó en esta versión: la limpieza de archivos duplicados
detectados por hash, al detectar un archivo ya cargado (mismo nombre y hash), el código
reintenta el borrado en el origen (y lo preserva si el hash difiere, para investigar la
anomalía), en vez de dejarlo disparando la misma verificación en cada corrida.

---

## 12. Análisis y visualizaciones

Complemento a la propuesta, no pedido explícitamente por el requerimiento, pero
relevante dado el rol de Científico de Datos: un script (`analisis.py`) consulta
MySQL directo y genera tanto gráficas estáticas (PNG, para reproducibilidad) como un
dashboard HTML interactivo, ambos derivados de la misma fuente única de verdad
(`data/reportes/metricas.json`).

### Qué cubre

- Negocio: funnel de campaña (enviados → abrieron → dieron clic), distribución
  de visitas por visitante, top navegadores.
- Salud del pipeline: filas válidas vs. con error por archivo, estado de los
  archivos procesados (`control_carga`).

### Resultados sobre los datos de la demo

- Funnel: 2,000 enviados → 381 abrieron (19%) → 44 dieron clic (2%).
- Tasa de badmail: 12.0% · Tasa de baja: 0.8% · CTR (clicks/opens): 11.55%.
- 378 visitantes únicos (con al menos un Open). La mayoría (323) con una sola visita
  registrada, y una cola corta de hasta 9 visitas para el más activo.
- Navegador más frecuente entre quienes abrieron: Chrome Generic (74), seguido de
  IE 9.0 (46), reflejo de la antigüedad de los datos de muestra (2013).
-
