# Paquete `classification`

Este paquete reproduce la fase de clasificación de la prueba fuera del notebook.
`classification_final.ipynb` lo importa directamente y se concentra en la
justificación y la interpretación, mientras que aquí vive la lógica reproducible:
la construcción del dataset, los cinco modelos, la validación temporal y las
herramientas de interpretabilidad. Corre de principio a fin con un solo comando.

## Qué hace

Clasifico la variable binaria `c1` y comparo cinco modelos: un baseline trivial
(clase mayoritaria), regresión logística balanceada, árbol de decisión poco
profundo, XGBoost y una red neuronal pequeña en PyTorch.

Dos decisiones marcan todo el diseño y conviene tenerlas presentes al leer el
código:

- Evalúo con validación temporal (`TimeSeriesSplit`), no con particiones
  aleatorias, porque `c1` es un estado persistente en el tiempo. Una partición al
  azar dejaría minutos casi idénticos a ambos lados y sobreestimaría el desempeño.
- Corro cada modelo en dos regímenes. El régimen A usa todas las variables y el B
  excluye `v1`. El EDA mostró que `v1` está asociada a `c1` de forma casi
  determinista (posible fuga), así que el régimen sin `v1` es el que da la lectura
  honesta del desempeño.

## Cómo está organizado

Separé el paquete por responsabilidad:

- `config.py`: la semilla (`RANDOM_STATE = 42`), las rutas (calculadas desde la
  ubicación del archivo), la variable objetivo, los dos regímenes de variables, el
  número de particiones temporales y la transformación de `v4` elegida por ablación.
- `data.py`: `build_dataset()` integra los dos CSV con el mismo criterio del EDA
  (dedup antes de unir, una fila por `id`) y ordena cronológicamente por `v3`, que
  es lo que necesita la validación temporal. `get_X_y` extrae predictores y objetivo.
- `models.py`: las factorías de cada modelo (`make_dummy`, `make_logreg`,
  `make_tree`, `make_xgb`, `make_mlp`) y el preprocesamiento por familia. Los
  árboles usan las variables crudas porque son invariantes a transformaciones
  monótonas; la familia lineal y la red usan `v4` transformada y escalado, siempre
  dentro del pipeline para no filtrar información entre particiones. `TorchMLP`
  envuelve la red en la interfaz de scikit-learn.
- `evaluation.py`: el núcleo es `evaluate_cv`, que entrena en el pasado y predice el
  futuro acumulando las predicciones fuera de muestra en un solo vector (lectura
  agrupada, robusta a las particiones que quedan sin positivos). Incluye además el
  umbral óptimo por costo, la estabilidad de coeficientes, los factores de inflación
  de varianza y la importancia por permutación.
- `run.py`: el punto de entrada que arma la tabla maestra comparando los cinco
  modelos en los dos regímenes.

## Cómo se corre

Desde `technical_test/`, con el entorno que trae pandas, numpy, scikit-learn,
xgboost y torch:

```bash
PYTHONPATH=src python -m classification.run
```

Eso imprime la tabla maestra: cada modelo y régimen con su PR-AUC, ROC-AUC, F1,
balanced accuracy y accuracy sobre las predicciones fuera de muestra.

También se puede usar como librería:

```python
from classification import data, models, evaluation

df = data.build_dataset()
X, y = data.get_X_y(df, ["v2", "v4", "v5", "v6"])   # régimen sin v1
pooled, per_fold, oof = evaluation.evaluate_cv(models.make_logreg(X.columns), X, y)
print(pooled)
```

## Replicabilidad

- Fijo una sola semilla, `RANDOM_STATE = 42`, que se propaga a los modelos de
  scikit-learn, a XGBoost y a la red (que además fija su semilla de Torch y de numpy
  al entrenar). Con los mismos datos y la misma semilla, la tabla sale idéntica.
- El orden cronológico por `v3` es parte de la reproducibilidad: la validación
  temporal depende de él. Por eso `build_dataset()` ordena por `v3` al final, a
  diferencia del paquete de clustering, que conserva el orden por `id`.
- Todo el preprocesamiento (transformación de `v4`, escalado) vive dentro del
  pipeline y se ajusta solo con los datos de entrenamiento de cada partición, de
  modo que no hay fuga entre el pasado y el futuro.
- El paquete lee los CSV desde `technical_test/data/` y no escribe nada: imprime la
  tabla en consola y no toca los `outputs/` del notebook.

### Números de referencia

El modelo que selecciono es la regresión logística, por dar un desempeño
equivalente al mejor modelo honesto con más interpretabilidad y estabilidad. Sus
PR-AUC de referencia son:

| Régimen | Variables | PR-AUC (regresión logística) |
|---|---|---|
| A (con v1) | v1, v2, v4, v5, v6 | 0.98 |
| B (sin v1) | v2, v4, v5, v6 | 0.82 |

El régimen A marca el techo, condicionado a que `v1` sea una señal legítima. El
régimen B es la lectura honesta. Estos valores coinciden con los que reporta
`classification_final.ipynb`.
