"""
Factories de modelos y preprocesamiento por familia.

Los modelos de árbol (árbol de decision, XGBoost) son invariantes a
transformaciones monóonas y se entrenan sobre variables crudas. La familia
lineal y la red neuronal usan v4 transformada (log, por defecto) y escalado
estándar, ajustados siempre dentro del pipeline para no filtrar información
entre folds.
"""

import numpy as np
import torch
import torch.nn as nn
from sklearn.base import BaseEstimator, ClassifierMixin
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer, StandardScaler
from sklearn.tree import DecisionTreeClassifier
from xgboost import XGBClassifier

from .config import RANDOM_STATE, V4_TRANSFORM


def make_scaled_preprocessor(features, v4_transform=V4_TRANSFORM):
    """
    ColumnTransformer que transforma v4 y deja pasar el resto de columnas.
    """
    if "v4" not in features:
        return "passthrough"
    others = [f for f in features if f != "v4"]
    v4_step = {
        "raw": "passthrough",
        "log": FunctionTransformer(np.log1p, feature_names_out="one-to-one"),
    }[v4_transform]
    return ColumnTransformer([("v4", v4_step, ["v4"]), ("rest", "passthrough", others)])


def make_dummy():
    """Baseline: predice siempre la clase mayoritaria."""
    return DummyClassifier(strategy="most_frequent")


def make_logreg(features, v4_transform=V4_TRANSFORM):
    """Regresión logística balanceada, con escalado y transformación de v4."""
    pre = make_scaled_preprocessor(features, v4_transform)
    steps = []
    if pre != "passthrough":
        steps.append(("pre", pre))
    steps += [
        ("sc", StandardScaler()),
        ("clf", LogisticRegression(class_weight="balanced", max_iter=2000, random_state=RANDOM_STATE)),
    ]
    return Pipeline(steps)


def make_tree(max_depth=3):
    """árbol de decision poco profundo, balanceado, sobre variables crudas."""
    return DecisionTreeClassifier(max_depth=max_depth, class_weight="balanced", random_state=RANDOM_STATE)


def make_xgb(scale_pos_weight):
    """XGBoost sencillo, con penalizacion de clase via scale_pos_weight."""
    return XGBClassifier(
        n_estimators=200,
        max_depth=3,
        learning_rate=0.1,
        scale_pos_weight=scale_pos_weight,
        random_state=RANDOM_STATE,
        eval_metric="logloss",
        tree_method="hist",
        n_jobs=4,
    )


class TorchMLP(ClassifierMixin, BaseEstimator):
    """
    Red neuronal pequena (32 a 16 unidades).

    La capa de salida entrega un logit crudo (sin sigmoide). El entrenamiento
    usa BCEWithLogitsLoss con pos_weight, que aplica la sigmoide de forma
    numericamente estable y penaliza la clase minoritaria en la propia
    función de perdida. La sigmoide se aplica solo al predecir probabilidades.

    El ajuste usa early stopping sobre un corte temporal (no aleatorio): el
    ultimo tramo del conjunto de entrenamiento de cada fold se aparta como
    validación interna, respetando el orden cronológico.
    """

    def __init__(
        self,
        hidden=(32, 16),
        lr=1e-3,
        weight_decay=1e-4,
        max_epochs=300,
        patience=25,
        batch_size=256,
        val_fraction=0.2,
        negative_slope=0.01,
        random_state=RANDOM_STATE,
    ):
        self.hidden = hidden
        self.lr = lr
        self.weight_decay = weight_decay
        self.max_epochs = max_epochs
        self.patience = patience
        self.batch_size = batch_size
        self.val_fraction = val_fraction
        self.negative_slope = negative_slope
        self.random_state = random_state

    def _build(self, n_features):
        layers = []
        prev = n_features
        for h in self.hidden:
            layers += [nn.Linear(prev, h), nn.LeakyReLU(self.negative_slope)]
            prev = h
        layers += [nn.Linear(prev, 1)]
        return nn.Sequential(*layers)

    def fit(self, X, y):
        torch.manual_seed(self.random_state)
        np.random.seed(self.random_state)

        X = np.asarray(X, dtype=np.float32)
        y = np.asarray(y, dtype=np.float32)
        self.classes_ = np.array([0, 1])

        n = len(X)
        n_val = max(1, int(self.val_fraction * n))
        X_train, y_train = X[:-n_val], y[:-n_val]
        X_val, y_val = X[-n_val:], y[-n_val:]

        self.model_ = self._build(X.shape[1])

        n_pos = max(y_train.sum(), 1.0)
        n_neg = len(y_train) - y_train.sum()
        pos_weight = torch.tensor([n_neg / n_pos], dtype=torch.float32)
        criterion = nn.BCEWithLogitsLoss(pos_weight=pos_weight)
        optimizer = torch.optim.Adam(self.model_.parameters(), lr=self.lr, weight_decay=self.weight_decay)

        X_train_t = torch.tensor(X_train)
        y_train_t = torch.tensor(y_train).unsqueeze(1)
        X_val_t = torch.tensor(X_val)
        y_val_t = torch.tensor(y_val).unsqueeze(1)

        best_loss = np.inf
        best_state = None
        epochs_without_improvement = 0
        idx = np.arange(len(X_train))
        self.n_epochs_trained_ = 0

        for epoch in range(self.max_epochs):
            self.model_.train()
            rng = np.random.default_rng(self.random_state + epoch)
            rng.shuffle(idx)
            for start in range(0, len(idx), self.batch_size):
                batch = idx[start : start + self.batch_size]
                optimizer.zero_grad()
                loss = criterion(self.model_(X_train_t[batch]), y_train_t[batch])
                loss.backward()
                optimizer.step()

            self.model_.eval()
            with torch.no_grad():
                val_loss = criterion(self.model_(X_val_t), y_val_t).item()

            if val_loss < best_loss - 1e-5:
                best_loss = val_loss
                best_state = {k: v.clone() for k, v in self.model_.state_dict().items()}
                epochs_without_improvement = 0
                self.n_epochs_trained_ = epoch + 1
            else:
                epochs_without_improvement += 1
                if epochs_without_improvement >= self.patience:
                    break

        if best_state is not None:
            self.model_.load_state_dict(best_state)
        return self

    def predict_proba(self, X):
        X = np.asarray(X, dtype=np.float32)
        self.model_.eval()
        with torch.no_grad():
            logits = self.model_(torch.tensor(X))
            proba_positive = torch.sigmoid(logits).numpy().ravel()
        return np.column_stack([1 - proba_positive, proba_positive])

    def predict(self, X):
        return (self.predict_proba(X)[:, 1] >= 0.5).astype(int)


def make_mlp(features, v4_transform=V4_TRANSFORM, **mlp_kwargs):
    """Pipeline de la familia lineal (transformación de v4 y escalado) con TorchMLP."""
    pre = make_scaled_preprocessor(features, v4_transform)
    steps = []
    if pre != "passthrough":
        steps.append(("pre", pre))
    steps += [("sc", StandardScaler()), ("clf", TorchMLP(**mlp_kwargs))]
    return Pipeline(steps)
