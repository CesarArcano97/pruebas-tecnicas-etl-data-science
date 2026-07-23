# Resumen de repaso — auditoría de código para la entrevista

> Generado a partir de una revisión estática (sin ejecutar pytest ni notebooks)
> del código en `etl/etl_visitas/` y `data_science/technical_test/`, contrastado
> contra `Reporte_ETL.pdf` y `Reporte_DataScience.pdf`. Sigue el encargo de
> `01_etl_instrucciones_claude.md` y `02_ds_instrucciones_claude.md`. Esto es lo
> que repasas la noche antes — no el código completo de nuevo.
>
> **Actualización posterior**: la idempotencia del ETL y las cifras de DS
> (clustering y clasificación) ya se re-verificaron en vivo, no solo por
> revisión estática — ver hallazgo #1 y la sección "Clustering: verificación
> de cifras" / "Clasificación: verificación de cifras" más abajo.

---

## ⚠️ Los hallazgos que debes tener presentes

1. **✅ RESUELTO — cobertura unitaria agregada Y verificación end-to-end
   contra MySQL real repetida y confirmada.** Los 4 archivos originales de
   `tests/` (22 pruebas) cubrían `reglas_negocio.py`, `validadores.py`,
   `parser_csv.py` y la *decisión* de reset de período, pero ninguno
   ejercitaba la lógica de "archivo ya cargado" de `main.procesar_archivo`
   (líneas 83-99: nombre + hash SHA-256). Se agregó
   `tests/test_idempotencia_archivo.py` con 2 casos nuevos (mismo patrón de
   stubs que `test_reset_periodo.py`, sin MySQL):
   - `test_reproceso_mismo_archivo_mismo_hash_se_omite_y_borra_origen`
   - `test_mismo_nombre_contenido_distinto_es_anomalia_no_se_borra`

   La suite ahora tiene **24 pruebas, 24/24 en verde**.

   Además, se repitió la corrida end-to-end contra la base MySQL real del
   sandbox (la misma que respalda las cifras del PDF), confirmando primero
   por hash que `datos_origen/report_7/8/9.txt` son bit a bit los mismos
   archivos ya cargados (`sha256sum` coincide exacto con
   `control_carga.hash_contenido`), y luego corriendo
   `python -m etl_visitas.main` una segunda vez sobre ellos:

   | | Antes (2a corrida) | Después (2a corrida) |
   |---|---|---|
   | `estadistica` | 2000 | **2000** |
   | `visitante` | 378 | **378** |
   | `control_carga` | 3 filas | **3 filas** (sin duplicados) |
   | `errores` | 1 | **1** |
   | `SUM(visitas_totales) = SUM(opens)` | 470 = 470 | **470 = 470** |

   Los 3 archivos se detectaron por nombre+hash, se omitieron sin re-cargar
   nada, y se volvieron a borrar de `data/muestra/` (limpieza del origen
   incluso en el camino de "ya cargado"). `data/muestra/` se restauró después
   a su estado trackeado en git (`git checkout --`); `.env` está en
   `.gitignore`, no ensucia el repo.

   Esa verificación quedó además como código reutilizable:
   **`src/etl_visitas/verificacion_idempotencia.py`**, un entrypoint
   independiente (mismo patrón que `reportes.py`/`analisis.py`, corre con
   `PYTHONPATH=src python -m etl_visitas.verificacion_idempotencia`). Compara
   automáticamente hashes contra `control_carga`, corre
   `ejecutar_etl_diario()` una segunda vez y verifica que los conteos de las
   4 tablas no cambien (exit code 0 = pasa, 1 = falla). **No es parte de
   `pytest -q`** a propósito — necesita MySQL con datos ya cargados, así que
   no se mezcla con las 24 pruebas que corren sin base de datos. Confirmado:
   corrí `pytest -q` después de crearlo y sigue en 24/24.

   **Ahora sí puedes responder sin matices** si preguntan "¿está probada la
   idempotencia?": sí, con test unitario de la decisión Y con una corrida
   real repetida contra MySQL confirmando cero duplicados. Es el mejor test
   para mostrar en vivo si preguntan por idempotencia — más directo que
   `test_reglas_negocio.py`, porque prueba la detección de duplicado, no solo
   la acumulación. Si quieres, puedes incluso ofrecer repetir la demo dos
   veces en vivo como evidencia adicional (ver comandos en el README, sección
   "Correr la demo end-to-end").

   **Pendiente de tu decisión, no lo toqué solo**: el conteo "22 pruebas"
   sigue apareciendo sin actualizar en `README.md` (raíz, línea 32) y en
   `etl/PROPUESTA_SOLUCION.md` (líneas 30 y 1095) — ambos parte de lo ya
   entregado. No los edité porque eso sí sería tocar el entregable evaluado,
   más allá de "agregar un test". Si preguntan por el número en vivo, di 24 y
   explica que se completó la cobertura la noche antes; si prefieres, puedo
   actualizar esos dos archivos a "24" (es un cambio de texto, no de lógica).

2. **`clustering_report.ipynb` no existe en el repositorio.** Tanto
   `Reporte_DataScience.pdf` (Anexo, Cuadro 14) como
   `data_science/technical_test/README.md` lo citan como el notebook
   exploratorio de 14 secciones que compara los 4 algoritmos (K-means, Ward,
   GMM, HDBSCAN). Confirmé con `find` en todo el repo y `git log --all` (un
   solo commit, "Entrega inicial") que el archivo nunca existió en el repo
   entregado. Solo están `eda_report.ipynb`, `clustering_final.ipynb` y
   `classification_final.ipynb`. **Prioridad alta**: si te preguntan por la
   comparación de los 4 algoritmos, la respuesta vive en el PDF (sección 5.3,
   "Modelos comparados y selección de k") y en `src/clustering/evaluation.py`
   (`k_selection_table`), no en un notebook — sé explícito sobre eso en vez de
   intentar abrir un archivo que no está.

3. **Matiz sobre el "sin locking a nivel de fila" del PDF ETL.** El Cuadro 4
   del reporte (sección 4.4) justifica el procesamiento secuencial diciendo que
   evita el *lost update* "sin necesitar bloqueos a nivel de fila". Pero el
   código sí usa un bloqueo de fila: `repositorio.py:126-140`
   (`obtener_visitante_for_update`, `SELECT ... FOR UPDATE`). No es un bug —es
   defensa en profundidad dentro de la transacción—, pero si alguien lo nota
   en vivo, la respuesta correcta es: "el `FOR UPDATE` es cinturón y tirantes;
   con procesamiento secuencial nunca hay contención real, pero lo dejamos
   porque protege ante una futura paralelización sin tener que rediseñar el
   repositorio".

---

## PARTE 1 — ETL (14 minutos)

### Mapa de módulos (`etl_visitas/src/etl_visitas/`)

| Archivo | Qué hace |
|---|---|
| `main.py` | Orquestador: `ejecutar_etl_diario()` + `procesar_archivo()`, une todo |
| `config.py` | Lee `.env`, arma `Config` (credenciales, umbrales, rutas) |
| `extractor.py` | Interfaz `Extractor` + `ExtractorLocalDemo` (demo) + `ExtractorSFTP` (producción, no ejercida) |
| `parser_csv.py` | `leer_filas_crudas()`: usa `csv.reader` real, no split ingenuo |
| `validadores.py` | `validar_layout()` (archivo) + `validar_fila()` (dato) — funciones puras |
| `reglas_negocio.py` | `aplicar_visita()` — función pura, acumula visitas por email |
| `repositorio.py` | Todo el SQL: `control_carga`, `visitante`, `estadistica`, `errores`, transacción |
| `notificaciones.py` | Interfaz `Notificador` + `NotificadorConsola` |
| `reportes.py` | `reporte_mensual()` — entrypoint independiente, solo lee `control_carga` |
| `modelos.py` | Dataclasses/enums compartidos (`EstadoControl`, `TipoError`, `EstadoVisitante`...) |
| `analisis.py` | Extra no pedido por el enunciado: dashboard/gráficas de negocio |

### Los 4 principios de diseño, con archivo y función exactos

| Principio | Dónde vive |
|---|---|
| **Idempotencia** | `repositorio.py::buscar_control_carga_completado` + `main.py::procesar_archivo` líneas 86-99 (comparación de hash SHA-256 antes de recargar) |
| **Landing → staging → target** | `extractor.py::ExtractorLocalDemo.descargar` (→landing) → `validadores.py::validar_fila`/`validar_layout` (staging en memoria) → `repositorio.py::insertar_estadistica`/`upsert_visitante`/`insertar_error` (target) |
| **Atomicidad** | `repositorio.py::iniciar_transaccion`/`commit`/`rollback` (líneas 185-192), invocados desde el `try/except` de `main.py::procesar_archivo` líneas 128-143 |
| **Mover antes de borrar** | `main.py::_crear_zip_backup` (línea 149) se llama **antes** de `extractor.borrar()` (línea 150) |

### Qué es boilerplate (no mostrar en vivo, solo mencionar si preguntan)

- `config.py` completo (lectura de `.env`, dataclass `Config`)
- `conectar()` en `repositorio.py` (líneas 20-30, conexión pymysql estándar)
- `notificaciones.py` completo (interfaz + logging)
- `modelos.py` (dataclasses/enums, sin lógica)
- `ExtractorSFTP` en `extractor.py` (código de producción no ejercido — mencionar que existe, no leerlo línea por línea)
- El `logging.basicConfig` al inicio de `main.py`

### Los 2 tests para mostrar en vivo

Con el hallazgo #1 ya resuelto, la selección actualizada es:

1. **`tests/test_idempotencia_archivo.py::test_reproceso_mismo_archivo_mismo_hash_se_omite_y_borra_origen`** —
   prueba justo lo que pide el enunciado ("reproceso de archivo"): detección
   por nombre + hash, sin re-cargar ni volver a registrar el lock, con un
   `ExtractorStub`/`RepoStub` sin MySQL. Es el más nuevo, así que domínalo
   bien antes de mostrarlo — explica primero qué hace `main.procesar_archivo`
   líneas 83-99 y luego el test, no al revés.
2. **`tests/test_reset_periodo.py::test_cambio_de_mes_resetea_solo_mes`** (o
   `test_cambio_de_anio_resetea_mes_y_anio` si quieres el caso más dramático) —
   prueba la *decisión* de qué contador reiniciar, con un `RepoStub` sin MySQL.

Si sobra tiempo, `tests/test_reglas_negocio.py::test_segunda_visita_acumula`
es un tercer candidato (función pura de acumulación), pero con solo 2 huecos
en el presupuesto de 14 minutos, prioriza los dos de arriba.

### Respuestas cortas a las 5 preguntas anticipadas

**¿Por qué el procesamiento es secuencial y no paralelo entre archivos?**
El upsert de `visitante` lee, suma y reescribe el contador de un email
(`repositorio.py::obtener_visitante_for_update` + `upsert_visitante`); si dos
archivos con el mismo destinatario corrieran en paralelo se perdería un
incremento (*lost update*). Procesarlos en serie (`main.py:224`,
`archivos.sort(...)` + loop) elimina esa clase de error sin bloqueos
adicionales, a un costo de tiempo aceptable para el volumen (cientos/miles de
filas, no millones).

**¿Qué pasa si el proceso muere a la mitad de una transacción?**
Si Python captura la excepción, el `except` de `procesar_archivo`
(`main.py:139-143`) hace `rollback()` y marca `ERROR_INFRA` sin borrar el
origen. Si el proceso muere de forma abrupta (kill -9, corte de luz), InnoDB
revierte automáticamente la transacción no comprometida y `control_carga`
queda en `EN_PROCESO`; la siguiente corrida lo trata como lock activo hasta
que vence el timeout (2h, `buscar_lock_activo`), y entonces lo reprocesa desde
cero.

**¿Por qué `control_carga.nombre_archivo` no tiene restricción UNIQUE?**
Porque un archivo puede tener varios intentos legítimos en el tiempo
(rechazado un día, corregido y reenviado con el mismo nombre). La regla real
—no debe existir más de un registro `COMPLETADO` por nombre— se aplica en el
flujo (`buscar_control_carga_completado`), no como constraint de esquema
(`sql/ddl.sql:49-63`).

**¿Cómo se decide a qué tabla va cada fila?**
Layout inválido → `rechazados/`, nada se carga (`validadores.py::validar_layout`).
Fila inválida → `errores`, con su `tipo_error` (`validar_fila`). Fila válida →
siempre a `estadistica`, y además actualiza `visitante` si `opens > 0` y
`fecha_open` no es NULL (`main.py:130-135`).

**¿Qué falta para pasar esto a producción de verdad?**
Cuatro cosas (Reporte_ETL.pdf, sección 7.4/10.3): conectar y probar
`ExtractorSFTP` contra el servidor real (hoy solo está implementado, no
ejercido); cerrar los parámetros operativos abiertos (SLA de horas por
corrida, política de retención de `bckp/`, canal de notificación concreto);
correr el checklist de producción completo incluyendo la prueba explícita de
recuperación a media falla; y resolver con Vinkos el marco de cumplimiento
para PII (emails) — hoy solo hay recomendaciones de buena práctica, no una
decisión.

### Orden recomendado para los 14 minutos

| Bloque | Tiempo | Qué mostrar |
|---|---|---|
| Estructura (verbal, sin abrir archivo) | 30s | El mapa de módulos de arriba, en una frase |
| `sql/ddl.sql` | 1-2 min | Las 4 tablas; señalar que `visitante` tiene exactamente los 6 campos del requerimiento y que `nombre_archivo` no lleva UNIQUE a propósito |
| `reglas_negocio.py` (`aplicar_visita`) | 4-5 min | Función completa (58 líneas, cabe entera en pantalla); explicar MIN/MAX y por qué es independiente del orden de filas |
| "Máquina de estados" vía `main.py` (solo fragmentos) | 3 min | **No abrir el archivo completo** (244 líneas rompe el presupuesto) — mostrar solo líneas 63-99 (chequeo de hash/lock) y 128-151 (transacción + backup-antes-de-borrar) |
| Tests | 3-4 min | Correr `pytest -q` en vivo (24/24), luego abrir los 2 tests elegidos arriba |

Si algo se atrasa, recorta primero el bloque de `main.py` (queda cubierto
verbalmente con el diagrama del PDF, Figura 1) antes que `reglas_negocio.py`
o los tests.

---

## PARTE 2 — Ciencia de Datos (~23 minutos: 5-6 EDA + 6-7 clustering + 8-9 clasificación + 2-3 cierre)

### Mapa de notebooks/paquetes

| Archivo | Rol |
|---|---|
| `eda_report.ipynb` | EDA completo, 20 secciones + apéndice (única hipótesis de dominio, marcada como conjetura) |
| `clustering_final.ipynb` | Entrega de clustering, 10 secciones, estrictamente anónimo |
| `classification_final.ipynb` | Entrega de clasificación, 11 secciones, importa `src/classification` |
| `clustering_report.ipynb` | **No existe en el repo** — ver hallazgo #2 |
| `src/clustering/` | `config.py`, `data.py` (`build_dataset`), `models.py` (`fit_solution_a/b`), `evaluation.py` (`k_selection_table`, `evaluate_solution`, `bootstrap_stability`), `run.py` |
| `src/classification/` | `config.py` (regímenes A/B), `data.py`, `models.py` (5 factorías + `TorchMLP`), `evaluation.py` (`evaluate_cv`, `cost_optimal_threshold`, `coefficient_stability`, `variance_inflation_factors`, `permutation_importance_cv`), `run.py` |

### EDA: dónde vive cada hallazgo (por encabezado de sección — confirma el número de celda exacto abriendo el notebook, esto es por header de markdown, no por conteo de celda)

- **Cero-inflación de v1 y su relación con c1**: sección "09. Estadística
  descriptiva de variables numéricas" (Cuadro 1, 63.4% ceros) +
  "12. Comparación de variables numéricas respecto a c1" (mediana 0→454,
  rank-biserial 0.98 — el hallazgo más citable).
- **Matriz de correlación con los dos bloques**: sección "14. Análisis de
  correlación" (Figura 4 Pearson/Spearman + Cuadro 5).
- **Ciclo diurno y matriz de transición de c1**: repartido entre "10.
  Distribución de la variable binaria c1" (desbalance) y "16. Persistencia
  temporal de c1" (matriz de transición, Cuadro 3, y muy probablemente la
  figura de proporción por hora). **Confírmalo abriendo el notebook una vez
  antes de la entrevista** — el TOC por headers no me da el número de celda
  exacto dentro de esa sección.

### Clustering: verificación de cifras — ✅ CONFIRMADO EN VIVO

Corrí `PYTHONPATH=src python -m clustering.run --bootstrap` con el entorno
conda `voyager` (el que especifica el README). **Coincide dígito a dígito con
el Cuadro 8 del PDF**: silhouette 0.655 (A) / 0.701 (B), ARI 0.949/0.727,
acuerdo con `c1` 98.8%/93.5%. La selección de `k` también coincide: `k=2`
óptimo con silhouette 0.701 y Davies-Bouldin 0.580. El bootstrap de
estabilidad también coincide: ARI 0.93 (A) / 0.98 (B), con los IC95 de
silhouette solapados entre A [0.597, 0.719] y B [0.681, 0.720] — exactamente
lo que dice la sección 5.5 del PDF sobre que el gap A/B "cae dentro del ruido
de muestreo".

No toqué ningún notebook `.ipynb` (nada de `--inplace`) — corrí solo el
paquete `src/clustering/`, que es justamente el anexo de código
independiente, así que no hay riesgo de haber modificado el entregable.

### Clasificación: verificación de cifras — ✅ CONFIRMADO EN VIVO

Corrí `PYTHONPATH=src python -m classification.run` (mismo entorno). La
tabla maestra de los 9 modelos×régimen coincide **celda por celda** con el
Cuadro 10 del PDF: piso trivial (PR-AUC 0.187), los 4 modelos en régimen A
(LogReg 0.980, Árbol 0.761, XGBoost 0.995, MLP 0.966) y los 4 en régimen B
(LogReg 0.820, Árbol 0.607, XGBoost 0.697, MLP 0.824), con ROC-AUC, F1, bal.
acc y accuracy también exactos. Cero discrepancias. Igual que en clustering,
no se tocó ningún notebook.

### Clasificación: mapa denso

- **Régimen A/B**: `src/classification/config.py:23-29`
  (`FEATURES_FULL`, `FEATURES_NOV1`, dict `REGIMES`), invocado en
  `run.py:37` (`for regime_name, features in config.REGIMES.items()`). En el
  notebook: sección "4. Planteamiento del problema" → "La fuga de información
  de v1, encontrada en el EDA".
- **Comparación de 5 modelos + PR-AUC vs ROC-AUC**: `run.py:30-41`
  (diccionario `model_factories`) + `evaluation.py::evaluate_cv` (líneas
  34-88, predicciones OOF acumuladas — "pooled"). En el notebook: sección "7.
  Comparación de modelos" (7.1 baseline+LogReg+árbol+XGBoost, 7.2 MLP, 7.3
  tabla maestra).
- **Interpretación de coeficientes**: `evaluation.py::coefficient_stability`
  (líneas 101-124), `variance_inflation_factors` (127-131),
  `permutation_importance_cv` (134-153). En el notebook: sección "9.
  Interpretabilidad de la regresión logística" → "Por que v4 domina". Esta es
  la parte que más distingue nivel de análisis — dale tiempo aunque cueste
  minutos extra, tal como pide el doc de instrucciones.
- **Umbral por costo FN:FP**: `evaluation.py::cost_optimal_threshold` (líneas
  91-98). En el notebook: sección "10. Selección del punto de operación" →
  "Por que 0.5 no es un buen punto de partida aquí" (Cuadro 13 del PDF).

### Qué NO mostrar en pantalla

- Las celdas de integración/dedup de datos en `eda_report.ipynb` (secciones
  03-06) — mecánicas, ya resumidas en el mapa de arriba.
- Las gráficas de distribución univariada individuales de `v5`/`v6` en EDA
  (sección 11) — redundantes con la matriz de correlación (sección 14), que
  ya cuenta la misma historia mejor.
- La arquitectura completa de `TorchMLP` en `models.py` (líneas 77-192) — es
  código de infraestructura de PyTorch, no una decisión de negocio; basta con
  mencionar "2 capas, 32→16, LeakyReLU, early stopping por corte temporal" de
  palabra.

### Respuestas cortas a las 6 preguntas anticipadas

**¿Por qué reportar dos regímenes en vez de decidir tú si v1 es válida?**
Sin diccionario de datos no puede determinarse si `v1` es un predictor
legítimo o una fuga encubierta (EDA sección 4.4/12). En vez de asumir una
respuesta, se entregan ambas lecturas — con y sin `v1` — y se deja la
decisión de negocio a quien sí tiene el contexto del sistema de origen.

**¿Por qué regresión logística y no la MLP, si su PR-AUC fue ligeramente
mayor (0.824 vs 0.820)?**
La diferencia (0.004) es del orden del ruido entre folds temporales y no
viene acompañada de ventaja consistente en las demás métricas (Cuadro 10 del
PDF). A cambio, la regresión logística da coeficientes directamente
interpretables, estabilidad entre folds, y no requiere calibrar arquitectura
ni criterio de parada.

**¿Por qué XGBoost, el modelo más potente, terminó descartado?**
Porque bajo validación temporal cae de PR-AUC 0.995 (régimen A, con `v1`) a
0.697 (régimen B, sin `v1`) — la caída más pronunciada de los cuatro modelos
no triviales. Es la señal más clara de que buena parte de su ajuste dependía
de la fuga de `v1`, no de señal genuina (sobreajuste).

**¿Por qué elegiste la solución B de clustering (K-means sin transformar) en
vez de la A?**
B es la solución puramente no supervisada (mejor silhouette, 0.701, sin usar
`c1` en ningún paso). Se prefiere porque en un escenario real de clustering
normalmente no se cuenta con una etiqueta de referencia como `c1` — aunque
ambas soluciones son estadísticamente equivalentes (el gap de silhouette cae
dentro del ruido de muestreo, IC95 solapados, PDF sección 5.5).

**¿Por qué PR-AUC como métrica principal y no ROC-AUC o accuracy?**
`c1` está desbalanceada (~79/21). ROC-AUC puede verse alta aunque la
precisión práctica sea baja, porque la tasa de falsos positivos se mide sobre
una clase negativa numerosa. PR-AUC evalúa precisión y cobertura directamente
sobre la clase positiva, con línea base la prevalencia real (0.187 en los
tramos de validación), no 0.5.

**Si tuvieras más tiempo, ¿qué es lo primero que harías distinto?**
Dos cosas concretas, en orden de impacto: primero, conseguir el diccionario
de datos para resolver el estatus de `v1` — es la decisión pendiente de mayor
impacto, determina si el desempeño a comunicar es 0.82 u 0.98. Segundo,
ampliar la ventana temporal de recolección (hoy son solo 5.7 días) para
confirmar que el ciclo diurno y la persistencia de `c1` no son un artefacto
de esa ventana corta, antes de llevar cualquiera de los dos modelos a
producción.

### Orden recomendado y tiempos

| Bloque | Tiempo | Qué mostrar |
|---|---|---|
| EDA | 5-6 min | Los 3 hallazgos de arriba (cero-inflación/fuga de v1, bloques de correlación, ciclo diurno+persistencia) — no recorrer las 20 secciones |
| Clustering | 6-7 min | `src/clustering/models.py` (las 2 soluciones) + Cuadro 8 de resultados; mencionar de palabra que la exploración de 4 algoritmos vive solo en el PDF (sección 5.3), no en un notebook (ver hallazgo #2) |
| Clasificación | 8-9 min | Régimen A/B → comparación de 5 modelos → interpretación de coeficientes (dale el tiempo extra aquí) → umbral por costo |
| Cierre | 2-3 min | Tabla de métricas final + la síntesis "misma estructura, vista tres veces" (PDF sección 7.1) |

Si algo se atrasa, recorta primero el EDA (ya lo leyó la audiencia en el PDF)
antes que la interpretación de coeficientes de clasificación, que es la parte
que más muestra criterio.
