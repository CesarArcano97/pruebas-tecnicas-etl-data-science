# Guía rápida del diseño del ETL

Este documento condensa las fases de diseño que documentamos durante la prueba
(teoría, arquitectura, modelo de datos, validaciones, pseudocódigo, big data,
checklist de producción y plan de operación). No sustituye el detalle completo,
que está en [PROPUESTA_SOLUCION.md](../PROPUESTA_SOLUCION.md), sino que sirve
como referencia rápida para consultar una decisión sin abrir el documento
entero. Dejamos fuera el correo de dudas con Vinkos porque ya vive, junto con
las respuestas y su aplicación, en el Anexo A de la propuesta.

## Principios de teoría de producción

Diez ideas que sustentan cada decisión de arquitectura del resto del diseño.

- Idempotencia: correr el proceso dos veces sobre el mismo archivo da el mismo
  resultado que correrlo una vez. Lo logramos con una tabla de control que
  marca cada archivo como en proceso o completado, y con transacciones que no
  dejan estados a medias.
- Capas landing, staging y target: nunca escribimos directo del archivo crudo
  a la tabla final. Landing conserva el archivo tal cual llegó, staging separa
  filas válidas de inválidas, target son las tablas de negocio.
- Validación en dos niveles: layout (a nivel archivo, antes de tocar una fila)
  y datos (a nivel fila, sin tumbar el archivo completo por una fila mala).
- Manejo de errores como cola de mensajes muertos: una fila con error se
  registra con contexto suficiente para diagnosticar, y el proceso continúa.
  Distinguimos error de fila, de archivo (layout) y de infraestructura, cada
  uno con su propia respuesta.
- Atomicidad: actualizar `visitante` e insertar en `estadistica` ocurre en una
  sola transacción por archivo. Si falla a la mitad, revertimos todo.
- Gestión segura de archivos: nunca borramos el origen hasta confirmar descarga,
  carga exitosa y backup. El orden es descargar, validar, cargar, respaldar y
  solo entonces borrar.
- Logging estructurado: la bitácora es una tabla, no un archivo de texto, con
  nombre de archivo, tiempos, conteos de filas y estado final.
- Orquestación con lock: un scheduler dispara el proceso, pero el proceso
  controla su propia ejecución para que dos corridas no se solapen.
- Checklist de paso a producción: credenciales fuera del código, configuración
  por ambiente, pruebas con datos reales, plan de rollback y aprobación
  explícita antes del primer corrido.
- Separación entre quien construye y quien opera: el diseño expone métricas
  legibles por alguien que no conoce el código, no solo logs para depurar.

## Arquitectura y flujo

Procesamos cada archivo de forma aislada y los archivos de un mismo día de
forma secuencial, para evitar condiciones de carrera en el upsert de
`visitante`. Detectamos archivos ya cargados por nombre y por hash de
contenido, y usamos tres carpetas locales: `landing`, `rechazados` y `bckp`.
El umbral de alerta por tasa de error de filas es 20 por ciento. Ante un error
de infraestructura, detenemos y reintentamos en la siguiente corrida
programada, sin backoff dentro de la misma corrida.

El flujo por archivo tiene 13 etapas: listar en el origen, descargar,
verificar integridad, consultar si ya se cargó, registrar el archivo como en
proceso, validar el layout, parsear y validar las filas, cargar en una sola
transacción (estadística, visitante y errores), respaldar en zip, borrar del
origen, marcar como completado con sus métricas, y continuar con el siguiente
archivo. Cada archivo pasa por estados explícitos en la tabla `control_carga`
(pendiente, en proceso, completado, rechazado por layout, error de
infraestructura o alerta por tasa de error), lo que hace segura la
recuperación si el proceso muere a medio camino.

Notificamos de forma inmediata un archivo rechazado por layout, una tasa de
error mayor al umbral, y cualquier error de infraestructura. Las filas
individuales con error no generan notificación en tiempo real, quedan
visibles en el resumen diario.

## Modelo de datos

Son cuatro tablas: las tres que pide el requerimiento (`visitante`,
`estadistica`, `errores`) más `control_carga`, que es infraestructura
operativa del ETL, no una tabla de negocio.

- `visitante`: exactamente los seis campos que pide el requerimiento. La
  decisión clave es que `visitas_anio_actual` y `visitas_mes_actual` se
  reinician una sola vez por corrida (no por fila), comparando la fecha de
  ejecución contra la última corrida registrada. El upsert por fila solo
  acumula, y las fechas de primera y última visita usan mínimo y máximo, así
  que el resultado no depende del orden de las filas.
- `estadistica`: histórico completo, mismo layout que el archivo de origen,
  sin restricción de unicidad por email, porque los duplicados del origen se
  preservan tal cual.
- `errores`: diseño de cola de mensajes muertos, con archivo de origen,
  número de línea, contenido crudo, tipo de error y detalle.
- `control_carga`: bitácora y lock. No ponemos una restricción de unicidad
  sobre el nombre de archivo a nivel de esquema, porque un archivo puede tener
  varios intentos legítimos con el mismo nombre. La regla real, que no debe
  existir más de un registro completado para el mismo archivo, se aplica en
  el flujo, no como constraint.

## Validaciones y reglas de negocio

La validación de layout revisa, antes de tocar una fila, que el archivo tenga
exactamente 15 columnas con los nombres esperados. Aceptamos cualquier valor
no vacío en la segunda columna, porque su nombre varía entre archivos reales.

Para parsear las filas usamos un parser CSV real, no un split ingenuo, porque
campos como IPs pueden traer varios valores separados por coma dentro de
comillas.

La validación de fila revisa que el email tenga formato válido, que las
fechas cumplan el formato esperado o sean el literal que representa nulo, y
que los campos numéricos sean enteros no negativos. Una fila que falla se
registra en `errores` con el contenido crudo, y el resto del archivo sigue su
curso.

La regla de negocio central: contamos una visita por cada `Opens`, no por
`Clicks`, y excluimos los virales. La fecha del evento es `Fecha open`. Como
el período actual se ancla a la fecha de ejecución y no a la fecha del
evento, el reinicio de los contadores anuales y mensuales es un paso global
al inicio de la corrida, y el upsert por fila solo suma. Esto simplifica el
diseño frente a la variante basada en clics, que sí necesitaba comparar cada
evento contra el estado previo. Las filas duplicadas del mismo email en el
mismo archivo no requieren tratamiento especial, cada una se procesa igual, y
no hace falta ordenar las filas antes de procesar.

## Extensión a big data

Si el volumen creciera en órdenes de magnitud (millones de visitas diarias,
historial de años, múltiples fuentes), migraríamos a un ecosistema Hadoop.
Con el volumen actual, hacerlo sería sobreingeniería, así que esta sección es
solo diseño conceptual, sin infraestructura real.

Los cambios principales: landing pasa a ser una zona raw en HDFS particionada
por fecha, el parser y los validadores se convierten en un job de Spark que
escribe en Parquet u ORC, y las tablas MySQL pasan a tablas Hive o Impala
sobre el mismo almacenamiento. El reto real es que Hive e Impala no están
pensados para actualizar una fila por evento como hace `visitante`. La
solución recomendada es tratar `visitante` como una tabla derivada que se
recalcula completa por agregación sobre el histórico de `estadistica` en cada
corrida, en vez de mantener contadores que se actualizan uno por uno. La
idempotencia deja de depender de una tabla relacional y pasa a un archivo
marcador por partición, y la orquestación pasa de un lock casero a un
orquestador como Airflow. Lo que no cambia es la separación en capas, la
validación en dos niveles, el manejo de errores como cola de mensajes muertos
y la regla de negocio de qué cuenta como visita, solo cambia cómo se calcula.

## Checklist de paso a producción

Antes del primer corrido en producción confirmamos que el proceso corrió de
punta a punta en un sandbox con los archivos de muestra reales, que probamos
explícitamente el reintento tras una falla a medio archivo y el caso de
archivo repetido, y que existe un plan de rollback acotado a un archivo de
origen específico. Las credenciales viven fuera del código y la configuración
se externaliza por ambiente. Las cuatro tablas existen con sus índices antes
del primer corrido, y hay un respaldo de la base de datos independiente del
que hace el propio ETL. Los emails no se imprimen completos en logs de texto
plano, y dejamos pendiente con Vinkos si aplica un marco de cumplimiento
formal para datos personales. Por último, alguien debe revisar y aprobar
explícitamente el resultado del sandbox, dejando constancia de quién aprobó y
cuándo.

## Plan de operación

Todas las métricas operativas se derivan de `control_carga`, sin tocar
código: última corrida exitosa, archivos procesados por día o mes, filas
cargadas y con error, tasa de error histórica, duración de la última corrida,
y archivos rechazados por layout que siguen sin resolver. El proceso debe
completarse dentro de una ventana de horas configurable, y si se excede sin
liberar el lock, se considera una corrida colgada.

Ante un archivo rechazado por layout, el equipo operativo revisa el archivo
en `rechazados` y compara contra el layout esperado, sin reintento
automático. Ante una tasa de error alta, revisa una muestra de `errores` para
ese archivo. Ante un error de infraestructura puntual (SFTP o MySQL), el
proceso reintenta solo en la siguiente corrida. Si el mismo tipo de error de
infraestructura persiste durante dos corridas seguidas, escalamos a un
responsable. El reporte mensual se genera directamente de `control_carga`,
sin necesitar una tabla nueva.
