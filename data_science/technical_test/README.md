# Prueba técnica Vinkos, EDA, Clusterización y Clasificación

Análisis de los archivos `info_01.csv` e `info_02.csv`, entregado como **notebooks
narrativos** que avanzan sección por sección (objetivo → código → resultados →
interpretación → decisión). Cubre las tres fases de la prueba: el **análisis exploratorio
(EDA)**, la **clusterización** y la **clasificación** de la variable binaria `c1`.

Los datos están **anonimizados y sin diccionario**, por lo que las interpretaciones se
mantienen en un plano **estructural y estadístico**, sin asignar significados de dominio no
justificados. (El notebook de EDA aísla una única conjetura de dominio en un apéndice,
marcada como no confirmada; los notebooks finales de clusterización y clasificación son
estrictamente anónimos.)

---

## Estructura del proyecto

```
technical_test/
├── data/
│   ├── info_01.csv               # variables v4, v5, v6 + identificadores
│   └── info_02.csv               # variables v1, v2, v3, c1 + identificadores
├── src/
│   ├── clustering/               # paquete reproducible de la fase de clustering
│   │   ├── config.py              # semilla, rutas, variables, parámetros de remuestreo
│   │   ├── data.py                # integración y consolidación del dataset
│   │   ├── models.py              # representaciones (cruda/Box-Cox), K-means, Ward
│   │   ├── evaluation.py          # selección de k, métricas, bootstrap de estabilidad
│   │   └── run.py                 # punto de entrada (python -m clustering.run)
│   └── classification/           # paquete reproducible de la fase de clasificación
│       ├── config.py              # semilla, rutas, variables, regímenes
│       ├── data.py                # integración y consolidación del dataset
│       ├── models.py              # Dummy, LogReg, Árbol, XGBoost, TorchMLP
│       ├── evaluation.py          # validación temporal, umbral por costo, interpretabilidad
│       └── run.py                 # punto de entrada (python -m classification.run)
├── outputs/
│   ├── figures/, tables/         # figuras y tablas del EDA
│   └── figures_final/, tables_final/   # figuras y tablas de clustering y clasificación (final)
├── eda_report.ipynb               # EDA completo (exploratorio)
├── clustering_report.ipynb        # Clustering completo (exploratorio, 4 algoritmos)
├── clustering_final.ipynb         # ← entregable de clustering (condensado)
├── classification_final.ipynb     # ← entregable de clasificación (condensado, importa src/classification)
└── README.md
```

---

## Entregables

| Notebook / paquete             | Rol                                        | Contenido                                                                                                                                                                                                                                                    |
| ------------------------------ | ------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `eda_report.ipynb`           | EDA                                        | 20 secciones + apéndice: integración, calidad, distribuciones, relaciones, estructura temporal y PCA                                                                                                                                                       |
| `clustering_report.ipynb`    | Clustering exploratorio                    | 14 secciones: comparación de**4 algoritmos** (K-means, Ward, GMM, HDBSCAN) × 2 representaciones, selección de *k*, sensibilidad de variables y transformación, estabilidad                                                                       |
| `clustering_final.ipynb`     | **Clustering, entrega**              | 10 secciones: solo las**dos soluciones finales** con su justificación y validación; estrictamente anónimo                                                                                                                                           |
| `src/clustering/`            | **Clustering, anexo de código**     | Paquete Python modular y reproducible: integración de datos, las dos soluciones finales (Ward + Box-Cox / K-means sin transformar), selección de*k*, métricas internas/externas y bootstrap de estabilidad. Se ejecuta con `python -m clustering.run` |
| `src/classification/`        | **Clasificación, anexo de código** | Paquete Python modular y reproducible: integración de datos, cinco modelos (piso, regresión logística, árbol, XGBoost, red neuronal en PyTorch), validación temporal e interpretabilidad. Se ejecuta con`python -m classification.run`                |
| `classification_final.ipynb` | **Clasificación, entrega**          | 11 secciones: importa`src/classification`, justifica cada decisión teórica y metodológica, compara los cinco modelos y selecciona e interpreta el modelo final                                                                                          |

`clustering_report.ipynb` documenta el proceso completo de exploración y descarte;
`clustering_final.ipynb` es su destilado limpio para entrega. Cada fase de modelado tiene
además su anexo de código citable y ejecutable de forma independiente: `src/clustering`
(reproduce exactamente las soluciones, métricas y bootstrap del notebook final) y
`src/classification` (que `classification_final.ipynb` importa directamente para
concentrarse en la justificación, los resultados y la interpretación).

---

## Datos

- **Origen:** dos archivos complementarios de **17,286 registros** cada uno que comparten
  los identificadores `id` / `id2`.
  - `info_01.csv`: `v4`, `v5`, `v6`
  - `info_02.csv`: `v1`, `c1`, `v2`, `v3`
- **Integración:** la unión ingenua produce un producto cartesiano (37,572 filas) por la
  duplicación de registros; se depuran duplicados exactos **antes** de unir (inner join
  por `id`, `id2`) y luego se **consolida a una observación por `id`**.
- **Resultado:** **8,143 observaciones únicas sin faltantes**.

### Variables (tras la integración)

| Columna        | Rol                | Notas                                                                     |
| -------------- | ------------------ | ------------------------------------------------------------------------- |
| `id`         | Identificador      | Codifica el orden secuencial de registro (correlación 1.0 con el tiempo) |
| `id2`        | Identificador      | Redundante:`id == id2` en el 100 % de las filas                         |
| `v3`         | Marca temporal     | Faltantes resueltos por la consolidación                                 |
| `v1`         | Numérica          | Cero-inflada (63 % ceros); casi determinista de`c1` (posible fuga)      |
| `v2`         | Numérica          | Discriminante moderado de`c1`                                           |
| `v4`         | Numérica          | Cola derecha pesada (skew 2.38); discriminante fuerte de`c1`            |
| `v5`, `v6` | Numéricas         | Par redundante (r ≈ 0.95 entre sí); débilmente ligadas a`c1`         |
| `c1`         | Binaria (objetivo) | Desbalanceada (~79/21); estado persistente en el tiempo                   |

---

## Clustering, solución final

Ambos notebooks convergen en un núcleo común: **método particional, variables `{v1, v2, v4}`,
`k = 2`** (estructura binaria: un grupo mayoritario y uno minoritario). Se entregan **dos
soluciones** que difieren solo en si se transforma `v4`:

|             | Configuración             | Silhouette | ARI vs`c1` | Acuerdo con`c1` | Se elige por                          |
| ----------- | -------------------------- | ---------- | ------------ | ----------------- | ------------------------------------- |
| **A** | Ward · Box-Cox(`v4`)    | 0.655      | 0.949        | 98.8 %            | coherencia externa (referencia`c1`) |
| **B** | K-means · sin transformar | 0.701      | 0.727        | 93.5 %            | cohesión interna (clustering puro)   |

- Se descartaron **GMM** (los datos no son mezclas gaussianas) y **HDBSCAN** (no hay
  regiones densas separadas por vacíos).
- Se excluye el **par redundante `{v5, v6}`**: eliminarlo mejora la cohesión interna, por lo
  que la decisión es no supervisada.
- **Robustez (bootstrap):** ambas soluciones son estables (reproducción de etiquetas con ARI
  0.93 / 0.98); el gap de silhouette entre A y B cae **dentro del ruido de muestreo** (IC95
  solapados), por lo que la elección A/B es de **criterio**, no de calidad.

---

## Clasificación, solución final

Se clasifica `c1` bajo **validación temporal** (`TimeSeriesSplit`, predicciones fuera de
muestra acumuladas), porque `c1` es un estado persistente en el tiempo (~41 bloques
contiguos): una partición aleatoria sobreestimaría el desempeño. El EDA (sección 12) señaló
que `v1` está asociada de forma casi determinista a `c1`, una posible fuga de información; por
eso cada modelo se evalúa en **dos regímenes**.

| Régimen | Variables              | PR-AUC (regresión logística) | Lectura                                                  |
| -------- | ---------------------- | ------------------------------ | -------------------------------------------------------- |
| A        | `v1, v2, v4, v5, v6` | 0.98                           | techo, condicionado a que`v1` sea una señal legítima |
| B        | `v2, v4, v5, v6`     | **0.82**                 | desempeño honesto, sin depender de`v1`                |

Se compararon cinco modelos (piso trivial, regresión logística, árbol de decisión, XGBoost y
una red neuronal en PyTorch). Se selecciona la **regresión logística balanceada**: empata en
desempeño con la red neuronal en el régimen honesto (0.820 contra 0.824), supera con claridad a
XGBoost (que sobreajusta bajo validación temporal, 0.697) y ofrece máxima interpretabilidad.

- La variable que sostiene el desempeño honesto es **`v4`**: coeficiente estable entre folds,
  la mayor importancia por permutación, y por sí sola alcanza un PR-AUC de 0.80 (el 98 % del
  modelo completo).
- El bloque `{v2, v5, v6}` es colineal (VIF hasta 413); sus coeficientes no se interpretan de
  forma individual.
- El umbral de decisión no se deja en 0.5: se recomienda fijarlo según el costo relativo de un
  falso negativo frente a un falso positivo (`evaluation.cost_optimal_threshold`).

---

## Reproducibilidad

- **Entorno:** conda `voyager` (Python 3, pandas, numpy, matplotlib, seaborn,
  scikit-learn, scipy, xgboost, torch, nbformat).
- **Semilla:** `RANDOM_STATE = 42` en todas las fases.
- Cada notebook es **autocontenido** (reconstruye el dataset desde los CSV) y regenera sus
  tablas y figuras en `outputs/`. `classification_final.ipynb` además importa el paquete
  `src/classification`. Ambos paquetes de `src/` son reproducibles de forma independiente;
  `src/clustering` reproduce dígito a dígito las tablas de `clustering_final.ipynb`.

```bash
conda activate voyager
cd technical_test

# Notebooks
jupyter nbconvert --to notebook --execute --inplace \
    --ExecutePreprocessor.kernel_name=python3 eda_report.ipynb
jupyter nbconvert --to notebook --execute --inplace \
    --ExecutePreprocessor.kernel_name=python3 clustering_final.ipynb
jupyter nbconvert --to notebook --execute --inplace \
    --ExecutePreprocessor.kernel_name=python3 classification_final.ipynb

# Paquetes de clustering y clasificación, de forma independiente a los notebooks
PYTHONPATH=src python -m clustering.run          # agregar --bootstrap para la estabilidad
PYTHONPATH=src python -m classification.run
```

Para leerlos de forma interactiva: `jupyter lab <notebook>.ipynb`.

---

## Salidas generadas

- **`outputs/tables/`, `outputs/figures/`**: CSV y PNG del EDA (descriptivos, distribución y
  separación de `c1`, outliers, correlaciones, PCA, serie temporal, etc.).
- **`outputs/tables_final/`, `outputs/figures_final/`**: salidas de los dos notebooks finales
  (clustering y clasificación), incluyendo selección de *k*, comparación de soluciones,
  curvas ROC y precisión-recall, matrices de confusión, interpretabilidad y punto de
  operación.

---

## Principales hallazgos

**EDA**

1. Dos archivos son **dos vistas de los mismos registros**; se integran y consolidan sin
   pérdida de información.
2. `id2` redundante y duplicación de registros (~2×) **resueltas**; faltantes (`v3`)
   resueltos por la consolidación.
3. Variables numéricas heterogéneas en escala, escalado imprescindible; `v1` cero-inflada,
   `v4` de cola pesada, `v5`–`v6` redundantes.
4. `v1`, `v4` y `v2` **discriminan fuertemente** `c1`; PCA resume el **88.7 %** de la
   varianza en 2 componentes.
5. `c1` tiene un **ciclo diurno** marcado y es **altamente persistente** en el tiempo
   (~41 bloques contiguos), lo que exige validación temporal en el modelado.

**Clustering**

6. La estructura es **binaria** (`k = 2`), gobernada por `v1` y `v4`.
7. El agrupamiento **no supervisado reconstruye `c1`** (hasta 98.8 % de acuerdo) sin usar la
   etiqueta, `c1` codifica un estado real y separable.

**Clasificación**

8. `c1` es altamente predecible, pero gran parte de ese desempeño depende de la posible fuga
   de `v1`: con `v1`, PR-AUC llega a 0.98; sin ella, se sostiene en 0.82, muy por encima del
   piso trivial (0.187).
9. La **parsimonia se sostiene** bajo validación temporal: ni XGBoost ni una red neuronal
   superan a la regresión logística en el régimen honesto. `v4` es la variable que sostiene
   casi todo el desempeño genuino.

---

## Contexto

Las tres fases de la prueba técnica de Data Science, **EDA**, **clusterización** y
**clasificación**, están completas. Los cuatro entregables descritos arriba (EDA, clustering
final, paquete de clasificación y clasificación final) cubren los puntos solicitados:
análisis exploratorio justificado, algoritmos de clusterización y clasificación con su
criterio de selección, evaluación de los modelos, interpretación de resultados y anexo de
código.
