# Instrucciones para Claude (VSCode) — Revisión de código Ciencia de Datos

> Pega o referencia este documento en una sesión de Claude en VSCode con el
> repo de `data_science/technical_test/` abierto. Igual que en el documento
> del ETL: el objetivo es auditar y priorizar, no generar código nuevo.

## Contexto para Claude

Voy a explicar este código en una entrevista técnica en vivo, con ~23 minutos
asignados a esta parte (después de un EDA rápido de 5-6 min, quedan ~17 min
para clustering y clasificación). La audiencia ya leyó
`Reporte_DataScience.pdf`. Necesito priorizar qué mostrar en pantalla vs. qué
explicar solo de palabra, y estar preparado para defender las decisiones más
discutibles: la elección de régimen A/B en clasificación, la elección de
solución A/B en clustering, y por qué se descartaron los modelos de mayor
capacidad (XGBoost, red neuronal) pese a tener buen desempeño en régimen A.

## Tareas para Claude, en este orden

1. **Recorre la estructura completa**: `eda_report.ipynb`,
   `clustering_report.ipynb`, `clustering_final.ipynb`,
   `classification_final.ipynb`, y el paquete `src/classification/`
   (config, data, models, evaluation). Da un mapa de una línea por archivo.

2. **Para el EDA**: identifica las 3-4 celdas o secciones que mejor sustentan
   los "siete hallazgos" del reporte (sección 4.7 del PDF), en particular:
   - La cero-inflación de v1 y su relación con c1
   - La matriz de correlación con los dos bloques {v1,v2,v4} y {v5,v6}
   - El ciclo diurno y la matriz de transición de c1
   Da la celda exacta (número o encabezado) de cada una para no tener que
   buscarla en vivo.

3. **Para clustering**: verifica que `clustering_final.ipynb` reproduzca
   exactamente las cifras del PDF (silhouette 0.655/0.701, ARI 0.949/0.727,
   acuerdo 98.8%/93.5%). Si hay cualquier discrepancia entre lo que corre el
   notebook ahora y lo que dice el PDF, márcalo como prioridad alta a
   resolver antes de la entrevista.

4. **Para clasificación**: esto es lo más denso, dale más atención.
   - Confirma dónde vive exactamente la lógica de los dos regímenes (A: con
     v1, B: sin v1) en `src/classification/`, y en qué celda del notebook se
     invoca cada uno.
   - Localiza el bloque de código donde se comparan los 5 modelos y se
     calcula PR-AUC vs ROC-AUC.
   - Localiza la interpretación de coeficientes (VIF, estabilidad entre
     folds, importancia por permutación) — esta es la parte que más
     distingue el nivel de análisis, dale tiempo de pantalla aunque cueste
     minutos extra.
   - Localiza la sección de selección de umbral por costo FN:FP (cuadro 13
     del PDF).

5. **Marca qué NO mostrar en pantalla por ser repetitivo o de bajo valor
   narrativo**: por ejemplo, si hay celdas de limpieza de datos muy
   mecánicas, o gráficas redundantes con otras ya mostradas, señálalas para
   saltarlas en vivo (pero sin borrarlas del notebook).

6. **Prepara respuestas cortas (máx. 3-4 frases) ancladas a código real**
   para estas preguntas anticipadas:
   - ¿Por qué reportar dos regímenes en vez de decidir tú si v1 es válida?
   - ¿Por qué regresión logística y no la MLP, si el PR-AUC de la MLP fue
     ligeramente mayor (0.824 vs 0.820)?
   - ¿Por qué XGBoost, el modelo más potente, terminó descartado?
   - ¿Por qué elegiste la solución B de clustering (K-means sin transformar)
     en vez de la A (mejor acuerdo con c1)?
   - ¿Por qué PR-AUC como métrica principal y no ROC-AUC o accuracy?
   - Si tuvieras más tiempo, ¿qué es lo primero que harías distinto?
     (Ten lista una respuesta honesta y concreta — ej. conseguir el
     diccionario de datos para resolver el estatus de v1, o probar con una
     ventana temporal más larga.)

7. **Da una recomendación final de orden y tiempos** para los ~23 minutos de
   código en vivo, ajustada a `00_narrativa_maestra.md` (5-6 min EDA, 6-7 min
   clustering, 8-9 min clasificación, 2-3 min cierre con tabla de métricas).
   Si algo no cabe, indica qué recortar primero (sugerencia: recortar EDA
   antes que la interpretación de coeficientes de clasificación, que es más
   valiosa para mostrar criterio).

## Qué NO pedirle a Claude en esta sesión

- No pedir reentrenar modelos ni cambiar hiperparámetros — el entregable ya
  está fijado y evaluado.
- No pedir que genere las diapositivas — eso vive en
  `03_diapositivas_outline.md`.
- No pedir una opinión nueva sobre A vs B en clustering o régimen A vs B en
  clasificación — esas decisiones y su justificación ya están tomadas; lo que
  se necesita aquí es cómo defenderlas rápido, no reabrirlas.

## Output esperado de esta sesión

Un resumen corto con: el mapa de notebooks/módulos, las celdas/funciones
exactas para cada punto de la narrativa, y las respuestas cortas a las 6
preguntas anticipadas. Este resumen, junto con el del ETL, es lo que repasas
antes de la entrevista.
