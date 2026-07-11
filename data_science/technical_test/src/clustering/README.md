# Paquete `clustering`

Este paquete reproduce, fuera del notebook, la fase de clustering de la prueba.
Lo escribí como el anexo de código citable de `clustering_final.ipynb`: el
notebook narra y grafica, y aquí vive la lógica que produce los números. Corre de
principio a fin con un solo comando y no depende de que se abra ninguna libreta.

## Qué hace

Agrupo los datos de forma no supervisada y entrego dos soluciones finales que
comparten el mismo núcleo (variables `{v1, v2, v4}`, `k = 2`, escalado robusto) y
difieren solo en si transformo `v4`:

- Solución A: Box-Cox sobre `v4`, luego RobustScaler y Ward. La elijo cuando uso
  `c1` como referencia externa, porque maximiza la coherencia con esa etiqueta.
- Solución B: RobustScaler sin transformar y K-means. Es la solución puramente no
  supervisada, la elijo por cohesión interna (silhouette) sin mirar `c1`.

La variable `c1` nunca entra al modelo. La reservo como referencia para validar los
grupos por fuera, no para ajustarlos.

## Cómo está organizado

Separé el paquete por responsabilidad, igual que `src/classification`:

- `config.py`: la semilla (`RANDOM_STATE = 42`), las rutas (se calculan desde la
  ubicación del archivo, así que funcionan sin importar desde dónde se ejecute),
  las variables de trabajo `{v1, v2, v4}` y los parámetros del remuestreo.
- `data.py`: `build_dataset()` integra los dos CSV. Deduplico antes de unir para
  evitar el producto cartesiano y consolido a una fila por `id`, tal como en el
  EDA. Devuelvo las 8143 observaciones únicas.
- `models.py`: las dos representaciones (`make_representation_raw` y
  `make_representation_boxcox`), los algoritmos (`make_kmeans`, `make_ward`), la
  convención de etiquetado `align_to_minority`, y los dos ensambladores de alto
  nivel `fit_solution_a` y `fit_solution_b`.
- `evaluation.py`: la selección de `k` (`k_selection_table`), las métricas de una
  partición (`evaluate_solution`, internas y externas), la tabla de contingencia
  contra `c1`, y el bootstrap de estabilidad (`bootstrap_stability`, con `ic95`).
- `run.py`: el punto de entrada que encadena todo lo anterior.

## Cómo se corre

Desde la carpeta `technical_test/`, con el entorno que trae pandas, numpy,
scikit-learn y scipy:

```bash
PYTHONPATH=src python -m clustering.run
```

Eso imprime la tabla de selección de `k`, el lambda de Box-Cox, los tamaños de los
grupos, la comparación de las dos soluciones y sus contingencias contra `c1`.

Para añadir la validación de robustez (unos 100 reajustes por solución, tarda unos
minutos):

```bash
PYTHONPATH=src python -m clustering.run --bootstrap
```

También se puede usar como librería, por ejemplo desde un notebook o una consola:

```python
from clustering import data, models, evaluation

df = data.build_dataset()
y_ref = df["c1"].values
labels_a, X_a, lam = models.fit_solution_a(df, y_ref)
print(evaluation.evaluate_solution(labels_a, X_a, y_ref))
```

## Replicabilidad

- Fijo una sola semilla, `RANDOM_STATE = 42`, y de ahí dependen K-means, el
  submuestreo del silhouette y el generador del bootstrap. Con la misma semilla y
  los mismos datos, la corrida da siempre los mismos números.
- No reordeno las filas por tiempo (a diferencia de `src/classification`). El orden
  que deja la consolidación por `id` es el que usan las submuestras con semilla
  fija, así que conservarlo es parte de la reproducibilidad: cambiar el orden
  cambiaría los valores publicados.
- El paquete lee los CSV desde `technical_test/data/` y no escribe nada. No genera
  figuras ni toca los `outputs/` del notebook, solo imprime en consola.
- El lambda de Box-Cox se estima por máxima verosimilitud sobre los datos que
  recibe cada llamada, de modo que el bootstrap lo vuelve a estimar en cada
  submuestra en lugar de reutilizar uno fijo.

### Números de referencia

Corriendo sobre las 8143 observaciones, los resultados que debe reproducir son:

| Solución | silhouette | ARI vs c1 | acuerdo con c1 |
|---|---|---|---|
| A (Ward + Box-Cox) | 0.655 | 0.949 | 98.8 % |
| B (K-means sin transformar) | 0.701 | 0.727 | 93.5 % |

En la selección de `k`, el óptimo es `k = 2` (silhouette 0.701). Con `--bootstrap`,
la estabilidad de etiquetas queda en ARI 0.93 (A) y 0.98 (B), y los intervalos al
95 % del silhouette se solapan entre ambas soluciones. Estos valores coinciden con
las tablas de `outputs/tables_final/` que produce el notebook.
