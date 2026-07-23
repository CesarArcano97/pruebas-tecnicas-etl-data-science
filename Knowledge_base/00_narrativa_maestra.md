# Narrativa maestra — Entrevista técnica Vinkos (90 min)

> Este documento es el guion hablado, casi textual. Sirve para memorizar el hilo
> y como apoyo si te quedas en blanco. Los otros tres documentos (`01_etl...`,
> `02_ds...`, `03_diapositivas...`) alimentan el contenido técnico de cada bloque;
> este archivo es el que cose todo en una sola historia.

**Regla de narrador-mapa:** en cada transición, decir explícitamente dónde
estábamos y hacia dónde vamos. El entrevistador no debe preguntarse nunca
"¿por qué estamos viendo esto ahora?".

---

## Reparto de tiempo (90 min totales)

| Bloque | Min | Acumulado |
|---|---|---|
| 1. Intro general | 4 | 4 |
| 2. ETL — mapa (diapositivas) | 4 | 8 |
| 3. ETL — código en vivo | 14 | 22 |
| 4. Transición ETL → DS | 1 | 23 |
| 5. DS — mapa (diapositivas) | 5 | 28 |
| 6. DS — código en vivo | 23 | 51 |
| 7. Cierre / conclusiones | 4 | 55 |
| 8. Colchón de preguntas | ~35 | 90 |

No fuerces el colchón — si las preguntas llegan antes (interrupciones durante
el código), está bien. El total de 55 min de exposición es el techo, no la meta.

---

## 1. Intro general (4 min)

**Objetivo:** dar el mapa mental completo en 4 minutos, antes de tocar código o
diapositivas. Esto ancla todo lo que sigue.

Guion:

> "Voy a mostrarles las dos pruebas: primero el ETL, después la parte de
> ciencia de datos. Para cada una voy a hacer lo mismo: dos o tres minutos de
> contexto con diapositivas, y el resto del tiempo directamente sobre el
> código, para que veamos las decisiones concretas y no solo la teoría.
>
> Antes de entrar a cada prueba en particular, quiero nombrar algo que las
> atraviesa a las dos, porque fue mi principio de trabajo en ambas: en ningún
> punto usé el enfoque más complejo disponible por default. En el ETL, antes
> de diseñar nada, identifiqué las ambigüedades genuinas del requerimiento y
> las consulté con ustedes por correo, en vez de suponer. En ciencia de datos,
> comparé sistemáticamente contra alternativas más simples — un modelo lineal
> contra XGBoost y una red neuronal, K-means contra Ward, GMM y HDBSCAN — y
> solo me quedé con más complejidad cuando la evidencia la justificó. Ese
> mismo patrón se repite las dos veces, y no es casualidad: es cómo abordo un
> problema nuevo."

**Nota:** esta intro es la única parte "genérica" — todo lo demás debe anclarse
a archivos y números concretos, nunca quedarse en abstracciones.

---

## 2. ETL — mapa con diapositivas (4 min)

Ver `03_diapositivas_outline.md`, sección ETL, para el contenido exacto de cada
slide. Guion de transición entre ellas:

**Slide 1 (título + objetivo):**
> "El objetivo era construir un proceso ETL diario que tomara archivos planos
> de una plataforma de email marketing, vía SFTP, y los integrara en MySQL en
> tres tablas: visitante, estadística y errores."

**Slide 2 (la ambigüedad central — qué es una 'visita'):**
> "Lo primero que encontré, antes de diseñar nada, fue que el enunciado pide
> tratar esto como 'visitas', pero los datos son de email marketing — no hay
> un evento literal de visita a un sitio. Esto no lo resolví con un supuesto:
> se lo consulté a Vinkos. La respuesta fijó la regla de negocio de la que
> depende todo el proceso: visita = Open, y el período 'actual' se ancla a la
> fecha de ejecución del proceso, no a la fecha del evento."

**Slide 3 (arquitectura end-to-end):**
> "El flujo completo tiene cuatro principios detrás: idempotencia, capas
> landing/staging/target, atomicidad de la carga, y nunca borrar en origen
> antes de confirmar destino. Se los muestro en el código en un momento."

**Slide 4 (resultado):**
> "Esto se implementó y se corrió de punta a punta: 2,001 filas leídas, 2,000
> cargadas, 22 pruebas unitarias en verde, contra una base MySQL real."

---

## 3. ETL — código en vivo (14 min)

Seguir el orden y foco definidos en `01_etl_instrucciones_claude.md`. Resumen
de la secuencia (no repetir aquí el detalle técnico, solo el hilo narrativo):

1. **Estructura de carpetas** (30 seg) — "así organicé el paquete: `src/`,
   `sql/`, `tests/`, `notebooks/`."
2. **`sql/ddl.sql`** (1-2 min) — mostrar las 4 tablas, explicar por qué
   `control_carga` no es tabla de negocio sino infraestructura del propio ETL.
3. **`reglas_negocio.py`** (4-5 min) — el corazón semántico: cómo se decide
   qué alimenta `visitante`, el reset de período anclado a la fecha de
   ejecución, por qué las funciones son puras (sin acceso a BD).
4. **Máquina de estados / `control_carga`** (3 min) — mostrar el flujo de
   estados, qué pasa si el proceso muere a medio archivo.
5. **Tests en vivo** (3-4 min) — correr `pytest -q` en la terminal, mostrar
   los 22 en verde, y abrir uno o dos tests concretos (reproceso de archivo,
   reset de período) para mostrar qué validan exactamente.

**Frase puente de cierre del bloque:**
> "Con esto termino el ETL. ¿Alguna pregunta antes de pasar a la parte de
> ciencia de datos, o seguimos?"

---

## 4. Transición ETL → DS (1 min)

> "La segunda prueba usa dos archivos CSV que se integran en un solo dataset
> de 8,143 observaciones, y se piden tres entregables sobre el mismo dataset:
> un EDA, una clusterización y una clasificación de una variable binaria, c1.
> Como en el ETL, la estructura va a ser: contexto rápido con diapositivas, y
> luego código."

---

## 5. DS — mapa con diapositivas (5 min)

Ver `03_diapositivas_outline.md`, sección DS. Guion de transición:

**Slide 1 (dataset y objetivo):**
> "Dos archivos que comparten identificador, con duplicados exactos que
> producían un producto cartesiano al unirlos — eso lo detecté y corregí
> antes de cualquier análisis. El dataset final: 8,143 observaciones únicas,
> sin nulos."

**Slide 2 (los hallazgos del EDA que condicionan todo):**
> "Tres hallazgos del EDA determinan el resto del trabajo: primero, v1 está
> casi perfectamente asociada a c1 — mediana de 0 quando c1 es 0, mediana de
> 454 cuando c1 es 1 — lo cual huele a fuga de información, no a señal
> legítima. Segundo, c1 tiene un ciclo diurno marcado y una persistencia
> temporal extrema: solo 41 segmentos contiguos en toda la serie. Tercero,
> hay dos bloques de variables — {v1, v2, v4} ligado a c1, y {v5, v6}
> redundante entre sí."

**Slide 3 (las tres fases, una misma estructura):**
> "El clustering, sin ver nunca c1, recupera la misma estructura con hasta
> 98.8% de acuerdo. La clasificación la confirma bajo validación temporal
> rigurosa. Las tres fases cuentan la misma historia desde tres ángulos
> distintos — esa convergencia es la conclusión más importante del reporte."

**Slide 4 (resultado final):**
> "El modelo entregado es una regresión logística balanceada: PR-AUC de 0.82
> sin depender de v1, o 0.98 si se incluye — y por qué elegí reportar ambos
> números en vez de uno solo se los explico con el código."

---

## 6. DS — código en vivo (23 min)

Seguir el orden y foco de `02_ds_instrucciones_claude.md`. Hilo narrativo:

1. **EDA rápido** (5-6 min) — `eda_report.ipynb`: distribuciones, la variable
   v1 cero-inflada, matriz de correlación con los dos bloques, PCA (88.7% de
   varianza en 2 componentes).
2. **Clustering** (6-7 min) — `clustering_final.ipynb`: por qué se excluyó
   {v5, v6}, por qué K-means/Ward y no GMM/HDBSCAN, la tensión entre criterio
   interno (silhouette) y externo (acuerdo con c1), y la elección final de
   la solución B como la más honesta para un escenario sin etiqueta.
3. **Clasificación** (8-9 min) — `classification_final.ipynb` +
   `src/classification/`: los dos regímenes (A/B), por qué PR-AUC y no
   ROC-AUC, la comparación de los 5 modelos, por qué se descartó XGBoost
   (sobreajuste bajo validación temporal: cae de 0.995 a 0.697), la
   interpretación de coeficientes de la regresión logística ganadora, y la
   selección de umbral según costo de error.
4. **Cierre técnico** (2-3 min) — mostrar la tabla de métricas finales y el
   diagrama de "misma estructura, vista tres veces".

**Frase puente de cierre del bloque:**
> "Eso es lo esencial de las tres fases. Con gusto profundizo en cualquiera
> de los modelos si quieren, o seguimos a las conclusiones generales."

---

## 7. Cierre / conclusiones generales (4 min)

> "Para cerrar, quiero nombrar algo transversal a las dos pruebas: en ningún
> punto el modelo o la arquitectura más compleja disponible resultó ser la
> mejor bajo validación honesta. En clustering, el algoritmo más simple de
> los cuatro comparados tuvo la mejor cohesión interna. En clasificación,
> XGBoost fue el que peor generalizó. Y en el ETL, la solución que elegí para
> el reto de Big Data no cambia la regla de negocio ni la validación en dos
> niveles — solo cambia cómo se calcula el acumulado de visitante, de upsert
> incremental a agregación por lotes.
>
> Lo que me llevo de esta prueba es que la parte más difícil no fue entrenar
> modelos o escribir el pipeline — fue decidir qué hacer con la ambigüedad:
> la fuga de v1 que no podía resolver sin diccionario de datos, o qué
> significa 'visita' en datos de email marketing. En ambos casos, preferí
> hacer visible la ambigüedad y ofrecer las dos lecturas, en vez de esconder
> una decisión silenciosa detrás del resultado."

**Después de esto, quedarte en silencio y dejar que abran preguntas.** No
llenes el espacio con más contenido — el cierre debe sentirse como un punto
final, no un fade-out.

---

## Notas de manejo de tiempo en vivo

- Si vas atrasado al llegar al minuto 25 y sigues en ETL: corta el recorrido
  de tests a solo correr `pytest -q` sin abrir tests individuales, y sigue.
- Si vas adelantado: profundiza más en la interpretación de coeficientes de
  la regresión logística (VIF, importancia por permutación) — es la parte
  que más distingue tu nivel de análisis.
- Si te preguntan algo que ya tienes resuelto en tu documento de preparación
  de preguntas difíciles (v1, solución A vs B, procesamiento en serie),
  respóndelo en 30-45 segundos y no reabras todo el argumento — ya lo
  mostraste en el código.
