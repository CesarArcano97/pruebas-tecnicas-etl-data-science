# Instrucciones para Claude (VSCode) — Revisión de código ETL

> Pega o referencia este documento en una sesión de Claude en VSCode con el
> repo del ETL abierto (`etl/etl_visitas/`). El objetivo de esta sesión NO es
> generar código nuevo — es que Claude audite lo que ya existe y ayude a
> decidir qué mostrar en 14 minutos de entrevista en vivo, qué explicar de
> forma verbal sin abrir el archivo, y qué evitar por completo.

## Contexto para Claude

Voy a explicar este código en una entrevista técnica en vivo, con 14 minutos
de tiempo asignado para esta parte. La audiencia ya leyó mi reporte PDF
(`Reporte_ETL.pdf`), así que no necesito re-explicar la teoría — necesito
mostrar que el código refleja fielmente las decisiones que ya justifiqué por
escrito, y estar listo para responder preguntas de seguimiento sobre
cualquier archivo.

Las decisiones de negocio ya están fijadas y no se van a re-litigar: visita =
Open, período anclado a la fecha de ejecución, validación en dos niveles
(archivo y fila), tres tipos de error con tres respuestas distintas.

## Tareas para Claude, en este orden

1. **Recorre `etl_visitas/src/` completo** y arma un mapa de qué hace cada
   módulo en una sola línea (extractor, parser, validadores, reglas_negocio,
   repositorio, main, config, modelos, notificador).

2. **Identifica el archivo o función que mejor demuestra cada uno de estos
   cuatro principios de diseño**, citando ruta y nombre de función exacta:
   - Idempotencia
   - Separación landing → staging → target
   - Atomicidad de la carga (transacción)
   - Mover antes de borrar (no se borra el origen hasta confirmar destino)

3. **Marca las partes del código que son "boilerplate" o triviales** (manejo
   de conexión, imports, logging genérico) — esas NO deben mostrarse en vivo,
   solo mencionarse de pasada si preguntan.

4. **Señala cualquier inconsistencia entre lo que dice el PDF y lo que hace
   el código actual.** Si algo cambió después de escribir el reporte, o si
   hay un caso borde que el PDF no menciona pero el código sí maneja (o
   viceversa), listarlo explícitamente. Esto es lo más importante de esta
   sesión: no quiero que me pregunten algo en vivo y que el código contradiga
   lo que dije en el PDF.

5. **Revisa `tests/`** y elige 2 tests concretos (no más) que mejor
   demuestren robustez para correr o abrir en vivo:
   - Uno que pruebe reproceso de archivo (idempotencia)
   - Uno que pruebe el reset de período por fecha de ejecución
   Da la ruta exacta y el nombre de la función de test de cada uno.

6. **Prepara respuestas cortas (máx. 3 frases) para estas preguntas
   anticipadas**, ancladas a líneas de código específicas, no genéricas:
   - ¿Por qué el procesamiento es secuencial y no paralelo entre archivos?
   - ¿Qué pasa si el proceso muere a la mitad de una transacción?
   - ¿Por qué `control_carga.nombre_archivo` no tiene restricción UNIQUE?
   - ¿Cómo se decide a qué tabla va cada fila?
   - ¿Qué falta para pasar esto a producción de verdad? (usar el checklist
     del reporte, sección 7.4, pero verificar contra el estado real del repo)

7. **Da una recomendación final de orden de recorrido para los 14 minutos**,
   ajustada a los tiempos de `00_narrativa_maestra.md` (30s estructura, 1-2
   min DDL, 4-5 min reglas_negocio.py, 3 min máquina de estados, 3-4 min
   tests). Si algún archivo tarda más de lo presupuestado en explicarse bien,
   dilo explícitamente para recortar en otro lado.

## Qué NO pedirle a Claude en esta sesión

- No pedir que reescriba o "mejore" el código antes de la entrevista, salvo
  que encuentres un bug real que contradiga el reporte (punto 4 arriba). El
  código ya fue evaluado como entregable; cambiarlo ahora genera riesgo de
  que el repo no coincida con lo que ya se entregó.
- No pedir que genere las diapositivas aquí — eso vive en
  `03_diapositivas_outline.md`.
- No pedir opiniones sobre si la solución es "suficientemente buena" — eso
  ya se resolvió en la conversación previa a este documento.

## Output esperado de esta sesión

Un resumen corto (media página) con: el mapa de módulos, los 4 principios con
su archivo/función exacta, los 2 tests elegidos, y las respuestas cortas a
las 5 preguntas anticipadas. Ese resumen es lo que repasas la noche antes de
la entrevista — no el código completo de nuevo.
