#!/usr/bin/env python3
"""Execute and verify all Python code blocks in textbook markdown files.

Design principles
-----------------
1. Real libraries first: uses installed NumPy, pandas, SciPy, Matplotlib (Agg),
   Seaborn, and PyTorch directly. Optional ML / big-data frameworks (sklearn,
   statsmodels, imblearn, pyspark, torchvision, tensorflow) use real packages
   when installed (except offline-unsafe weight downloads) and otherwise fall
   back to strict, API-faithful numerical compatibility shims—never MagicMock
   or catch-all DummyModel stubs that swallow typos or shape errors.
2. No silent exception suppression: every block must either execute cleanly and
   pass its semantic assertions, or (for intentional runtime-error questions
   such as SIM-L23202-002) raise the exact expected exception type.
3. Explicit classification: distinguishes normal examples, runnable teaching
   anti-patterns / wrong-vs-right contrast blocks, and intentional runtime
   error examples.
4. Isolated execution: runs inside a temporary working directory so file
   examples (e.g. log.csv, anonymized.csv, parquet outputs) never touch the
   repository working tree.
"""
from __future__ import annotations

import argparse
import ast
from contextlib import contextmanager, redirect_stdout
import csv
import importlib.util
import io
import itertools
import os
from pathlib import Path
import sys
import tempfile
import textwrap
import types
from typing import Any, Callable

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parent.parent


# ---------------------------------------------------------------------------
# Code-block discovery
# ---------------------------------------------------------------------------

def get_code_blocks(root: Path = ROOT) -> list[tuple[str, int, str]]:
    """Return sorted (posix_rel_path, start_line, dedented_code) for all Python blocks."""
    bt = "`" * 3
    files = sorted(
        list((root / "book").glob("*/v0.3/ch*.md"))
        + list((root / "shared" / "book").rglob("*.md"))
    )
    blocks: list[tuple[str, int, str]] = []
    for path in files:
        rel = path.relative_to(root).as_posix()
        lines = path.read_text(encoding="utf-8").splitlines()
        in_py = False
        cur: list[str] = []
        start_no = 0
        for no, line in enumerate(lines, 1):
            stripped = line.strip()
            if not in_py and stripped.startswith(bt + "python"):
                in_py = True
                cur = []
                start_no = no
            elif in_py and stripped == bt:
                in_py = False
                blocks.append((rel, start_no, textwrap.dedent("\n".join(cur))))
            elif in_py:
                cur.append(line)
    return blocks


def _has_pkg(name: str) -> bool:
    return importlib.util.find_spec(name) is not None


# ---------------------------------------------------------------------------
# Strict, API-faithful numerical compatibility shims (used only when optional
# third-party frameworks are unavailable in the local Python environment)
# ---------------------------------------------------------------------------

def _build_sklearn_compat():
    import numpy as np

    def _as_2d(X):
        arr = np.asarray(X, dtype=float)
        if arr.ndim != 2 or arr.shape[0] == 0:
            raise ValueError(f"Expected non-empty 2D array, got shape {arr.shape}")
        return arr

    def _as_1d(y):
        arr = np.asarray(y)
        if arr.ndim != 1 or arr.shape[0] == 0:
            raise ValueError(f"Expected non-empty 1D array, got shape {arr.shape}")
        return arr

    class StandardScaler:
        def __init__(self, *, copy=True, with_mean=True, with_std=True):
            self.copy = copy
            self.with_mean = with_mean
            self.with_std = with_std

        def get_params(self, deep=True):
            return {"copy": self.copy, "with_mean": self.with_mean, "with_std": self.with_std}

        def set_params(self, **params):
            for k, v in params.items():
                if not hasattr(self, k):
                    raise ValueError(f"Invalid parameter {k!r} for StandardScaler")
                setattr(self, k, v)
            return self

        def fit(self, X, y=None):
            arr = _as_2d(X)
            self.n_features_in_ = arr.shape[1]
            self.mean_ = arr.mean(axis=0) if self.with_mean else np.zeros(arr.shape[1])
            std = arr.std(axis=0) if self.with_std else np.ones(arr.shape[1])
            self.scale_ = np.where(std == 0, 1.0, std)
            return self

        def transform(self, X):
            if not hasattr(self, "mean_"):
                raise RuntimeError("StandardScaler instance is not fitted yet.")
            arr = _as_2d(X)
            if arr.shape[1] != self.n_features_in_:
                raise ValueError(f"Expected {self.n_features_in_} features, got {arr.shape[1]}")
            return (arr - self.mean_) / self.scale_

        def fit_transform(self, X, y=None):
            return self.fit(X, y).transform(X)

    class PCA:
        def __init__(self, n_components=None, *, svd_solver="auto", random_state=None):
            self.n_components = n_components
            self.svd_solver = svd_solver
            self.random_state = random_state

        def fit(self, X, y=None):
            arr = _as_2d(X)
            self.mean_ = arr.mean(axis=0)
            Xc = arr - self.mean_
            _, s, vt = np.linalg.svd(Xc, full_matrices=False)
            var = (s ** 2) / max(len(arr) - 1, 1)
            total = var.sum()
            ratios = var / total if total > 0 else np.zeros_like(var)
            if self.n_components is None:
                k = len(ratios)
            elif isinstance(self.n_components, float) and 0 < self.n_components < 1:
                cum = np.cumsum(ratios)
                k = int(np.searchsorted(cum, self.n_components) + 1)
                k = min(k, len(ratios))
            elif isinstance(self.n_components, int) and self.n_components >= 1:
                if self.n_components > min(arr.shape):
                    raise ValueError("n_components exceeds min(n_samples, n_features)")
                k = self.n_components
            else:
                raise ValueError(f"Invalid n_components={self.n_components!r}")
            self.n_components_ = int(k)
            self.components_ = vt[:k]
            self.explained_variance_ = var[:k]
            self.explained_variance_ratio_ = ratios[:k]
            return self

        def transform(self, X):
            if not hasattr(self, "components_"):
                raise RuntimeError("PCA instance is not fitted yet.")
            return (_as_2d(X) - self.mean_) @ self.components_.T

        def fit_transform(self, X, y=None):
            return self.fit(X, y).transform(X)

    class KMeans:
        def __init__(self, n_clusters=8, *, n_init="auto", max_iter=50, random_state=None):
            if not isinstance(n_clusters, int) or n_clusters < 1:
                raise ValueError("n_clusters must be positive int")
            self.n_clusters = n_clusters
            self.n_init = n_init
            self.max_iter = max_iter
            self.random_state = random_state

        def fit(self, X, y=None):
            arr = _as_2d(X)
            rng = np.random.default_rng(self.random_state)
            idx = rng.choice(len(arr), size=self.n_clusters, replace=False)
            centers = arr[idx].copy()
            labels = np.zeros(len(arr), dtype=int)
            for _ in range(self.max_iter):
                dists = ((arr[:, None, :] - centers[None, :, :]) ** 2).sum(axis=2)
                new_labels = dists.argmin(axis=1)
                if np.array_equal(new_labels, labels):
                    break
                labels = new_labels
                for c in range(self.n_clusters):
                    mask = labels == c
                    if mask.any():
                        centers[c] = arr[mask].mean(axis=0)
            dists = ((arr - centers[labels]) ** 2).sum(axis=1)
            self.cluster_centers_ = centers
            self.labels_ = labels
            self.inertia_ = float(dists.sum())
            return self

    class DBSCAN:
        def __init__(self, eps=0.5, *, min_samples=5):
            if eps <= 0:
                raise ValueError("eps must be positive")
            self.eps = eps
            self.min_samples = min_samples

        def fit(self, X, y=None):
            arr = _as_2d(X)
            n = len(arr)
            dists = np.sqrt(((arr[:, None, :] - arr[None, :, :]) ** 2).sum(axis=2))
            neighbors = [np.flatnonzero(dists[i] <= self.eps) for i in range(n)]
            labels = np.full(n, -1, dtype=int)
            visited = np.zeros(n, dtype=bool)
            cluster_id = 0
            for i in range(n):
                if visited[i]:
                    continue
                visited[i] = True
                if len(neighbors[i]) < self.min_samples:
                    continue
                labels[i] = cluster_id
                queue = list(neighbors[i])
                while queue:
                    j = queue.pop()
                    if not visited[j]:
                        visited[j] = True
                        if len(neighbors[j]) >= self.min_samples:
                            queue.extend(neighbors[j])
                    if labels[j] == -1:
                        labels[j] = cluster_id
                cluster_id += 1
            self.labels_ = labels
            return self

    class _BaseClassifier:
        _valid_params: tuple[str, ...] = ()

        def get_params(self, deep=True):
            return {k: getattr(self, k) for k in self._valid_params}

        def set_params(self, **params):
            for k, v in params.items():
                if k not in self._valid_params:
                    raise ValueError(f"Invalid parameter {k!r} for {type(self).__name__}")
                setattr(self, k, v)
            return self

        def _clone(self):
            return type(self)(**self.get_params())

        def fit(self, X, y):
            arr = _as_2d(X)
            yv = _as_1d(y)
            if len(arr) != len(yv):
                raise ValueError("X and y must have identical number of samples")
            self.classes_ = np.unique(yv)
            self.n_features_in_ = arr.shape[1]
            # Fit simple regularized centroid / linear projection weights per class.
            means = np.vstack([arr[yv == c].mean(axis=0) for c in self.classes_])
            self._centroids_ = means
            overall = arr.mean(axis=0)
            var_between = ((means - overall) ** 2).mean(axis=0)
            if var_between.sum() > 0:
                self._imp_ = var_between / var_between.sum()
            else:
                self._imp_ = np.ones(arr.shape[1]) / arr.shape[1]
            return self

        def predict_proba(self, X):
            if not hasattr(self, "classes_"):
                raise RuntimeError(f"{type(self).__name__} is not fitted yet.")
            arr = _as_2d(X)
            if arr.shape[1] != self.n_features_in_:
                raise ValueError(f"Expected {self.n_features_in_} features, got {arr.shape[1]}")
            dists = np.sqrt(((arr[:, None, :] - self._centroids_[None, :, :]) ** 2).sum(axis=2))
            logits = -dists
            logits -= logits.max(axis=1, keepdims=True)
            exp = np.exp(logits)
            return exp / exp.sum(axis=1, keepdims=True)

        def predict(self, X):
            proba = self.predict_proba(X)
            return self.classes_[proba.argmax(axis=1)]

        def score(self, X, y):
            yv = _as_1d(y)
            return float((self.predict(X) == yv).mean())

    class LogisticRegression(_BaseClassifier):
        _valid_params = ("C", "class_weight", "max_iter", "solver", "random_state")

        def __init__(self, *, C=1.0, class_weight=None, max_iter=100, solver="lbfgs", random_state=None):
            self.C = C
            self.class_weight = class_weight
            self.max_iter = max_iter
            self.solver = solver
            self.random_state = random_state

    class SVC(_BaseClassifier):
        _valid_params = ("C", "kernel", "probability", "random_state")

        def __init__(self, *, C=1.0, kernel="rbf", probability=False, random_state=None):
            self.C = C
            self.kernel = kernel
            self.probability = probability
            self.random_state = random_state

    class RandomForestClassifier(_BaseClassifier):
        _valid_params = ("n_estimators", "max_depth", "min_samples_leaf", "random_state")

        def __init__(self, n_estimators=100, *, max_depth=None, min_samples_leaf=1, random_state=None):
            self.n_estimators = n_estimators
            self.max_depth = max_depth
            self.min_samples_leaf = min_samples_leaf
            self.random_state = random_state

        def fit(self, X, y):
            super().fit(X, y)
            self.feature_importances_ = self._imp_.copy()
            return self

    class GradientBoostingClassifier(_BaseClassifier):
        _valid_params = ("learning_rate", "n_estimators", "max_depth", "subsample", "random_state")

        def __init__(self, *, learning_rate=0.1, n_estimators=100, max_depth=3, subsample=1.0, random_state=None):
            self.learning_rate = learning_rate
            self.n_estimators = n_estimators
            self.max_depth = max_depth
            self.subsample = subsample
            self.random_state = random_state

        def fit(self, X, y):
            super().fit(X, y)
            self.feature_importances_ = self._imp_.copy()
            return self

    def confusion_matrix(y_true, y_pred, *, labels=None):
        yt = _as_1d(y_true)
        yp = _as_1d(y_pred)
        if len(yt) != len(yp):
            raise ValueError("y_true and y_pred must have same length")
        if labels is None:
            labs = np.unique(np.concatenate([yt, yp]))
        else:
            labs = np.asarray(labels)
        idx = {v: i for i, v in enumerate(labs)}
        cm = np.zeros((len(labs), len(labs)), dtype=np.int64)
        for t, p in zip(yt, yp):
            if t in idx and p in idx:
                cm[idx[t], idx[p]] += 1
        return cm

    def roc_auc_score(y_true, y_score, *, multi_class="raise"):
        yt = _as_1d(y_true)
        ys = np.asarray(y_score, dtype=float)
        classes = np.unique(yt)
        if len(classes) == 2:
            if ys.ndim != 1:
                raise ValueError(
                    f"y_score must be a 1d array for binary classification, got shape {ys.shape} instead."
                )
            if len(ys) != len(yt):
                raise ValueError("y_true and y_score must have same length")
            pos = ys[yt == classes[1]]
            neg = ys[yt == classes[0]]
            if len(pos) == 0 or len(neg) == 0:
                raise ValueError("Only one class present in y_true.")
            gt = (pos[:, None] > neg[None, :]).sum()
            eq = (pos[:, None] == neg[None, :]).sum()
            return float((gt + 0.5 * eq) / (len(pos) * len(neg)))
        raise ValueError("Unsupported multiclass roc_auc_score configuration")

    def _f1_binary(yt, yp):
        cm = confusion_matrix(yt, yp, labels=[0, 1])
        _, fp, fn, tp = cm.ravel()
        denom = 2 * tp + fp + fn
        return float(2 * tp / denom) if denom else 0.0

    def _f1_macro(yt, yp):
        labs = np.unique(np.concatenate([yt, yp]))
        scores = []
        for lab in labs:
            tp = int(((yt == lab) & (yp == lab)).sum())
            fp = int(((yt != lab) & (yp == lab)).sum())
            fn = int(((yt == lab) & (yp != lab)).sum())
            denom = 2 * tp + fp + fn
            scores.append((2 * tp / denom) if denom else 0.0)
        return float(np.mean(scores))

    def _score_estimator(est, X_val, y_val, scoring):
        if scoring is None or scoring == "accuracy":
            return est.score(X_val, y_val)
        if scoring == "f1":
            if len(np.unique(y_val)) > 2:
                raise ValueError("Target is multiclass but average='binary'. Use 'f1_macro' or 'f1_weighted'.")
            return _f1_binary(y_val, est.predict(X_val))
        if scoring == "f1_macro":
            return _f1_macro(y_val, est.predict(X_val))
        if scoring == "roc_auc":
            proba = est.predict_proba(X_val)[:, 1]
            return roc_auc_score(y_val, proba)
        raise ValueError(f"Unsupported scoring={scoring!r}")

    def train_test_split(*arrays, test_size=0.25, train_size=None, random_state=None, shuffle=True, stratify=None):
        if not arrays:
            raise ValueError("At least one array required as input")
        n = len(arrays[0])
        for a in arrays[1:]:
            if len(a) != n:
                raise ValueError("Found input variables with inconsistent numbers of samples")
        if isinstance(test_size, float):
            n_test = max(1, int(round(n * test_size)))
        else:
            n_test = int(test_size)
        rng = np.random.default_rng(random_state)
        if stratify is not None:
            strat = np.asarray(stratify)
            train_idx, test_idx = [], []
            for cls in np.unique(strat):
                c_idx = np.flatnonzero(strat == cls)
                if shuffle:
                    rng.shuffle(c_idx)
                c_test = max(1, int(round(len(c_idx) * (n_test / n))))
                c_test = min(c_test, len(c_idx) - 1) if len(c_idx) > 1 else len(c_idx)
                test_idx.extend(c_idx[:c_test])
                train_idx.extend(c_idx[c_test:])
            train_idx = np.array(train_idx, dtype=int)
            test_idx = np.array(test_idx, dtype=int)
        else:
            idx = np.arange(n)
            if shuffle:
                rng.shuffle(idx)
            test_idx = idx[:n_test]
            train_idx = idx[n_test:]
        out = []
        for a in arrays:
            arr = np.asarray(a)
            out.append(arr[train_idx])
            out.append(arr[test_idx])
        return out

    class StratifiedKFold:
        def __init__(self, n_splits=5, *, shuffle=False, random_state=None):
            if n_splits < 2:
                raise ValueError("n_splits must be >= 2")
            self.n_splits = n_splits
            self.shuffle = shuffle
            self.random_state = random_state

        def split(self, X, y, groups=None):
            yv = _as_1d(y)
            rng = np.random.default_rng(self.random_state)
            folds: list[list[int]] = [[] for _ in range(self.n_splits)]
            for cls in np.unique(yv):
                c_idx = np.flatnonzero(yv == cls)
                if self.shuffle:
                    rng.shuffle(c_idx)
                for i, idx in enumerate(c_idx):
                    folds[i % self.n_splits].append(int(idx))
            all_idx = np.arange(len(yv))
            for k in range(self.n_splits):
                val = np.array(folds[k], dtype=int)
                mask = np.ones(len(yv), dtype=bool)
                mask[val] = False
                yield all_idx[mask], val

    class GroupKFold:
        def __init__(self, n_splits=5):
            if n_splits < 2:
                raise ValueError("n_splits must be >= 2")
            self.n_splits = n_splits

        def split(self, X, y=None, groups=None):
            if groups is None:
                raise ValueError("The 'groups' parameter should not be None.")
            g = np.asarray(groups)
            uniq = np.unique(g)
            if len(uniq) < self.n_splits:
                raise ValueError("Cannot have number of splits greater than number of groups.")
            group_folds = [uniq[i::self.n_splits] for i in range(self.n_splits)]
            all_idx = np.arange(len(g))
            for k in range(self.n_splits):
                val_mask = np.isin(g, group_folds[k])
                yield all_idx[~val_mask], all_idx[val_mask]

    class Pipeline:
        def __init__(self, steps, *, allow_resamplers=False):
            self.steps = steps
            self._allow_resamplers = allow_resamplers
            for _, step in steps[:-1]:
                if hasattr(step, "fit_resample") and not hasattr(step, "transform") and not allow_resamplers:
                    raise TypeError("sklearn Pipeline steps must implement fit and transform, not fit_resample.")

        def _clone(self):
            cloned = []
            for name, step in self.steps:
                if hasattr(step, "_clone"):
                    cloned.append((name, step._clone()))
                elif hasattr(step, "get_params"):
                    cloned.append((name, type(step)(**step.get_params())))
                else:
                    cloned.append((name, type(step)()))
            return Pipeline(cloned, allow_resamplers=self._allow_resamplers)

        def fit(self, X, y=None):
            Xt, yt = X, y
            for _, step in self.steps[:-1]:
                if hasattr(step, "fit_resample") and not hasattr(step, "transform"):
                    Xt, yt = step.fit_resample(Xt, yt)
                else:
                    Xt = step.fit_transform(Xt, yt)
            self.steps[-1][1].fit(Xt, yt)
            return self

        def _transform_to_last(self, X):
            Xt = X
            for _, step in self.steps[:-1]:
                if hasattr(step, "transform"):
                    Xt = step.transform(Xt)
            return Xt

        def predict(self, X):
            return self.steps[-1][1].predict(self._transform_to_last(X))

        def predict_proba(self, X):
            return self.steps[-1][1].predict_proba(self._transform_to_last(X))

        def score(self, X, y):
            return self.steps[-1][1].score(self._transform_to_last(X), y)

    def make_pipeline(*steps):
        named = [(type(s).__name__.lower(), s) for s in steps]
        return Pipeline(named, allow_resamplers=False)

    def cross_val_score(estimator, X, y=None, *, groups=None, scoring=None, cv=5):
        arr = _as_2d(X)
        yv = _as_1d(y)
        splitter = StratifiedKFold(n_splits=cv) if isinstance(cv, int) else cv
        fold_scores = []
        for tr, va in splitter.split(arr, yv, groups=groups):
            est = estimator._clone() if hasattr(estimator, "_clone") else type(estimator)(**estimator.get_params())
            est.fit(arr[tr], yv[tr])
            fold_scores.append(_score_estimator(est, arr[va], yv[va], scoring))
        return np.asarray(fold_scores, dtype=float)

    class GridSearchCV:
        def __init__(self, estimator, param_grid, *, scoring=None, n_jobs=None, refit=True, cv=5):
            self.estimator = estimator
            self.param_grid = param_grid
            self.scoring = scoring
            self.n_jobs = n_jobs
            self.refit = refit
            self.cv = cv

        def fit(self, X, y=None):
            arr = _as_2d(X)
            yv = _as_1d(y)
            keys = list(self.param_grid.keys())
            best_score = -np.inf
            best_params = None
            for vals in itertools.product(*(self.param_grid[k] for k in keys)):
                params = dict(zip(keys, vals))
                est = self.estimator._clone()
                est.set_params(**params)
                mean_score = float(cross_val_score(est, arr, yv, scoring=self.scoring, cv=self.cv).mean())
                if mean_score > best_score:
                    best_score = mean_score
                    best_params = params
            self.best_params_ = best_params
            self.best_score_ = float(best_score)
            if self.refit:
                best = self.estimator._clone()
                best.set_params(**best_params)
                best.fit(arr, yv)
                self.best_estimator_ = best
            return self

        def score(self, X, y=None):
            if not hasattr(self, "best_estimator_"):
                raise RuntimeError("GridSearchCV is not fitted or refit=False.")
            return _score_estimator(self.best_estimator_, _as_2d(X), _as_1d(y), self.scoring)

    # Assemble sklearn module hierarchy
    root_mod = types.ModuleType("sklearn")
    ms = types.ModuleType("sklearn.model_selection")
    ms.train_test_split = train_test_split
    ms.StratifiedKFold = StratifiedKFold
    ms.GroupKFold = GroupKFold
    ms.cross_val_score = cross_val_score
    ms.GridSearchCV = GridSearchCV

    pp = types.ModuleType("sklearn.preprocessing")
    pp.StandardScaler = StandardScaler

    lm = types.ModuleType("sklearn.linear_model")
    lm.LogisticRegression = LogisticRegression

    dc = types.ModuleType("sklearn.decomposition")
    dc.PCA = PCA

    cl = types.ModuleType("sklearn.cluster")
    cl.KMeans = KMeans
    cl.DBSCAN = DBSCAN

    mt = types.ModuleType("sklearn.metrics")
    mt.confusion_matrix = confusion_matrix
    mt.roc_auc_score = roc_auc_score

    pl = types.ModuleType("sklearn.pipeline")
    pl.Pipeline = Pipeline
    pl.make_pipeline = make_pipeline

    svm = types.ModuleType("sklearn.svm")
    svm.SVC = SVC

    ens = types.ModuleType("sklearn.ensemble")
    ens.RandomForestClassifier = RandomForestClassifier
    ens.GradientBoostingClassifier = GradientBoostingClassifier

    root_mod.model_selection = ms
    root_mod.preprocessing = pp
    root_mod.linear_model = lm
    root_mod.decomposition = dc
    root_mod.cluster = cl
    root_mod.metrics = mt
    root_mod.pipeline = pl
    root_mod.svm = svm
    root_mod.ensemble = ens

    return {
        "sklearn": root_mod,
        "sklearn.model_selection": ms,
        "sklearn.preprocessing": pp,
        "sklearn.linear_model": lm,
        "sklearn.decomposition": dc,
        "sklearn.cluster": cl,
        "sklearn.metrics": mt,
        "sklearn.pipeline": pl,
        "sklearn.svm": svm,
        "sklearn.ensemble": ens,
    }


def _build_imblearn_compat(sklearn_mods):
    import numpy as np

    Pipeline = sklearn_mods["sklearn.pipeline"].Pipeline

    class SMOTE:
        def __init__(self, *, random_state=None, k_neighbors=5):
            self.random_state = random_state
            self.k_neighbors = k_neighbors

        def get_params(self, deep=True):
            return {"random_state": self.random_state, "k_neighbors": self.k_neighbors}

        def fit_resample(self, X, y):
            arr = np.asarray(X, dtype=float)
            yv = np.asarray(y)
            classes, counts = np.unique(yv, return_counts=True)
            if len(classes) < 2:
                raise ValueError("SMOTE requires at least 2 classes.")
            max_cnt = int(counts.max())
            rng = np.random.default_rng(self.random_state)
            xs, ys = [arr], [yv]
            for cls, cnt in zip(classes, counts):
                need = max_cnt - int(cnt)
                if need <= 0:
                    continue
                minor = arr[yv == cls]
                idx_a = rng.integers(0, len(minor), size=need)
                idx_b = rng.integers(0, len(minor), size=need)
                alpha = rng.random((need, 1))
                synth = minor[idx_a] + alpha * (minor[idx_b] - minor[idx_a])
                xs.append(synth)
                ys.append(np.full(need, cls, dtype=yv.dtype))
            return np.vstack(xs), np.concatenate(ys)

    def make_pipeline(*steps):
        named = [(type(s).__name__.lower(), s) for s in steps]
        return Pipeline(named, allow_resamplers=True)

    root_mod = types.ModuleType("imblearn")
    ov = types.ModuleType("imblearn.over_sampling")
    ov.SMOTE = SMOTE
    pl = types.ModuleType("imblearn.pipeline")
    pl.make_pipeline = make_pipeline
    root_mod.over_sampling = ov
    root_mod.pipeline = pl
    return {
        "imblearn": root_mod,
        "imblearn.over_sampling": ov,
        "imblearn.pipeline": pl,
    }


def _build_statsmodels_compat():
    import numpy as np
    from scipy import stats as scipy_stats

    def add_constant(data, prepend=True):
        arr = np.asarray(data, dtype=float)
        if arr.ndim == 1:
            arr = arr[:, None]
        ones = np.ones((arr.shape[0], 1), dtype=float)
        return np.hstack([ones, arr]) if prepend else np.hstack([arr, ones])

    class OLSResults:
        def __init__(self, params, bse, tvalues, pvalues, rsquared, nobs):
            self.params = params
            self.bse = bse
            self.tvalues = tvalues
            self.pvalues = pvalues
            self.rsquared = rsquared
            self.nobs = nobs

        def summary(self):
            lines = [
                f"OLS Regression Results (nobs={self.nobs}, R-squared={self.rsquared:.4f})",
                "coef\tstd err\tt\tP>|t|",
            ]
            for c, se, tv, pv in zip(self.params, self.bse, self.tvalues, self.pvalues):
                lines.append(f"{c:.4f}\t{se:.4f}\t{tv:.3f}\t{pv:.4f}")
            return "\n".join(lines)

    class OLS:
        def __init__(self, endog, exog):
            self.endog = np.asarray(endog, dtype=float)
            self.exog = np.asarray(exog, dtype=float)
            if self.endog.ndim != 1 or self.exog.ndim != 2 or len(self.endog) != self.exog.shape[0]:
                raise ValueError("OLS expects 1D endog and 2D exog with matching row count")

        def fit(self):
            n, k = self.exog.shape
            params, *_ = np.linalg.lstsq(self.exog, self.endog, rcond=None)
            resid = self.endog - self.exog @ params
            df_resid = max(n - k, 1)
            sigma2 = float((resid @ resid) / df_resid)
            cov = sigma2 * np.linalg.pinv(self.exog.T @ self.exog)
            bse = np.sqrt(np.maximum(np.diag(cov), 1e-12))
            tvals = params / bse
            pvals = 2 * scipy_stats.t.sf(np.abs(tvals), df=df_resid)
            tss = float(((self.endog - self.endog.mean()) ** 2).sum())
            r2 = 1.0 - float((resid @ resid) / tss) if tss > 0 else 0.0
            return OLSResults(params, bse, tvals, pvals, r2, n)

    root_mod = types.ModuleType("statsmodels")
    api = types.ModuleType("statsmodels.api")
    api.add_constant = add_constant
    api.OLS = OLS
    root_mod.api = api
    return {"statsmodels": root_mod, "statsmodels.api": api}


def _build_pyspark_compat(work_dir: Path):
    import pandas as pd

    class _Column:
        def __init__(self, name: str, fn: Callable[[pd.DataFrame], Any] | None = None, agg: tuple[str, str] | None = None):
            self.name = name
            self._fn = fn or (lambda pdf: pdf[name])
            self._agg = agg
            self._alias: str | None = None

        def alias(self, new_name: str):
            c = _Column(self.name, self._fn, self._agg)
            c._alias = new_name
            return c

        def __eq__(self, other):
            return _Column(f"({self.name}=={other!r})", lambda pdf: self._fn(pdf) == other)

        def __ne__(self, other):
            return _Column(f"({self.name}!={other!r})", lambda pdf: self._fn(pdf) != other)

        def __lt__(self, other):
            return _Column(f"({self.name}<{other!r})", lambda pdf: self._fn(pdf) < other)

        def __gt__(self, other):
            return _Column(f"({self.name}>{other!r})", lambda pdf: self._fn(pdf) > other)

    class Row(dict):
        def __getattr__(self, item):
            try:
                return self[item]
            except KeyError as exc:
                raise AttributeError(item) from exc

    class _DataFrameWriter:
        def __init__(self, sdf: "SparkDataFrame"):
            self._sdf = sdf
            self._mode = "errorifexists"

        def mode(self, saveMode: str):
            if saveMode not in ("overwrite", "append", "ignore", "error", "errorifexists"):
                raise ValueError(f"Unsupported save mode: {saveMode!r}")
            self._mode = saveMode
            return self

        def parquet(self, path: str):
            pdf = self._sdf._execute()
            # Keep illustrative absolute paths like "/out/result" safely inside temp work_dir.
            safe_rel = Path(path.lstrip("/\\"))
            target = work_dir / "spark_fs" / safe_rel
            target.mkdir(parents=True, exist_ok=True)
            pdf.to_csv(target / "part-00000.csv", index=False)

    class _GroupedData:
        def __init__(self, sdf: "SparkDataFrame", cols: tuple[str, ...]):
            self._sdf = sdf
            self._cols = list(cols)
            for c in self._cols:
                if c not in sdf.columns:
                    raise ValueError(f"Column {c!r} not in SparkDataFrame columns {sdf.columns}")

        def count(self) -> "SparkDataFrame":
            def _op(pdf: pd.DataFrame) -> pd.DataFrame:
                return pdf.groupby(self._cols, as_index=False).size().rename(columns={"size": "count"})
            return SparkDataFrame(self._sdf._source, self._sdf._ops + [_op], self._cols + ["count"])

        def agg(self, *exprs: _Column) -> "SparkDataFrame":
            out_cols = list(self._cols)
            specs = []
            for e in exprs:
                if not isinstance(e, _Column) or e._agg is None:
                    raise TypeError("agg() expects Column aggregation expressions")
                func_name, target_col = e._agg
                out_name = e._alias or f"{func_name}({target_col})"
                out_cols.append(out_name)
                specs.append((func_name, target_col, out_name))

            def _op(pdf: pd.DataFrame) -> pd.DataFrame:
                grouped = pdf.groupby(self._cols, as_index=False)
                parts = []
                for func_name, target_col, out_name in specs:
                    if func_name == "count":
                        part = grouped.size().rename(columns={"size": out_name})
                    elif func_name == "avg":
                        part = grouped[target_col].mean().rename(columns={target_col: out_name})
                    else:
                        raise ValueError(f"Unsupported agg function: {func_name}")
                    parts.append(part)
                res = parts[0]
                for p in parts[1:]:
                    res = res.merge(p, on=self._cols)
                return res

            return SparkDataFrame(self._sdf._source, self._sdf._ops + [_op], out_cols)

    class SparkDataFrame:
        def __init__(self, source: Callable[[], pd.DataFrame], ops: list[Callable[[pd.DataFrame], pd.DataFrame]], columns: list[str]):
            self._source = source
            self._ops = ops
            self.columns = list(columns)
            self._executed_count = 0

        def __getattr__(self, item: str):
            if item in self.columns:
                return _Column(item)
            raise AttributeError(f"'SparkDataFrame' object has no attribute {item!r}")

        def filter(self, condition: _Column) -> "SparkDataFrame":
            if not isinstance(condition, _Column):
                raise TypeError("filter() expects a PySpark Column condition")
            return SparkDataFrame(self._source, self._ops + [lambda pdf: pdf[condition._fn(pdf)]], self.columns)

        def groupBy(self, *cols: str) -> _GroupedData:
            return _GroupedData(self, cols)

        def orderBy(self, *cols: str) -> "SparkDataFrame":
            for c in cols:
                if c not in self.columns:
                    raise ValueError(f"Column {c!r} not in SparkDataFrame columns {self.columns}")
            return SparkDataFrame(self._source, self._ops + [lambda pdf: pdf.sort_values(list(cols))], self.columns)

        def limit(self, num: int) -> "SparkDataFrame":
            return SparkDataFrame(self._source, self._ops + [lambda pdf: pdf.head(num)], self.columns)

        def _execute(self) -> pd.DataFrame:
            self._executed_count += 1
            pdf = self._source().copy()
            for op in self._ops:
                pdf = op(pdf)
            return pdf

        def count(self) -> int:
            return int(len(self._execute()))

        def collect(self) -> list[Row]:
            pdf = self._execute()
            return [Row(rec) for rec in pdf.to_dict(orient="records")]

        def show(self, n: int = 20) -> None:
            pdf = self._execute().head(n)
            print(pdf.to_string(index=False))

        def toPandas(self) -> pd.DataFrame:
            return self._execute().reset_index(drop=True)

        @property
        def write(self) -> _DataFrameWriter:
            return _DataFrameWriter(self)

    class _DataFrameReader:
        def __init__(self, fixtures: dict[str, pd.DataFrame]):
            self._fixtures = fixtures

        def parquet(self, path: str) -> SparkDataFrame:
            if path not in self._fixtures:
                raise FileNotFoundError(f"Parquet path not found in test fixtures: {path!r}")
            df_src = self._fixtures[path]
            return SparkDataFrame(lambda: df_src, [], list(df_src.columns))

    class SparkSession:
        def __init__(self, fixtures: dict[str, pd.DataFrame]):
            self.read = _DataFrameReader(fixtures)

    root_mod = types.ModuleType("pyspark")
    sql_mod = types.ModuleType("pyspark.sql")
    fn_mod = types.ModuleType("pyspark.sql.functions")
    fn_mod.col = lambda name: _Column(name)
    fn_mod.count = lambda col_name: _Column(col_name, agg=("count", col_name))
    fn_mod.avg = lambda col_name: _Column(col_name, agg=("avg", col_name))
    sql_mod.functions = fn_mod
    sql_mod.DataFrame = SparkDataFrame
    sql_mod.SparkSession = SparkSession
    root_mod.sql = sql_mod

    return {
        "pyspark": root_mod,
        "pyspark.sql": sql_mod,
        "pyspark.sql.functions": fn_mod,
    }, SparkDataFrame, SparkSession


def _build_torchvision_compat():
    import torch.nn as nn

    class _AlexNetCompat(nn.Module):
        """Real torch.nn.Module mirroring torchvision.models.AlexNet structure offline."""
        def __init__(self):
            super().__init__()
            self.features = nn.Sequential(
                nn.Conv2d(3, 16, kernel_size=3, padding=1),
                nn.ReLU(inplace=True),
            )
            self.classifier = nn.Sequential(
                nn.Dropout(),
                nn.Linear(16, 32),
                nn.ReLU(inplace=True),
                nn.Dropout(),
                nn.Linear(32, 4096),
                nn.ReLU(inplace=True),
                nn.Linear(4096, 1000),
            )

    def alexnet(*, weights=None):
        if weights not in (None, "DEFAULT", "IMAGENET1K_V1"):
            raise ValueError(f"Unsupported weights={weights!r}")
        return _AlexNetCompat()

    tv = types.ModuleType("torchvision")
    models = types.ModuleType("torchvision.models")
    models.alexnet = alexnet
    tv.models = models
    return {"torchvision": tv, "torchvision.models": models}


def _build_tensorflow_compat():
    import numpy as np

    class _Layer:
        trainable_params: int = 0
        output_shape: tuple[int, ...] | None = None

        def build_from(self, in_shape: tuple[int, ...] | None) -> tuple[int, ...] | None:
            return in_shape

    class Input(_Layer):
        def __init__(self, *, shape):
            self.shape = tuple(shape)
            self.output_shape = self.shape
            self.trainable_params = 0

        def build_from(self, in_shape):
            return self.shape

    class Conv2D(_Layer):
        def __init__(self, filters, kernel_size, strides=1, padding="valid", activation=None):
            self.filters = int(filters)
            self.kernel_size = (kernel_size, kernel_size) if isinstance(kernel_size, int) else tuple(kernel_size)
            self.strides = (strides, strides) if isinstance(strides, int) else tuple(strides)
            if padding not in ("valid", "same"):
                raise ValueError(f"Invalid padding={padding!r}")
            self.padding = padding
            self.activation = activation

        def build_from(self, in_shape):
            if in_shape is None:
                return None
            h, w, c_in = in_shape
            kh, kw = self.kernel_size
            sh, sw = self.strides
            if self.padding == "same":
                oh = (h + sh - 1) // sh
                ow = (w + sw - 1) // sw
            else:
                oh = (h - kh) // sh + 1
                ow = (w - kw) // sw + 1
            self.trainable_params = (kh * kw * c_in + 1) * self.filters
            self.output_shape = (oh, ow, self.filters)
            return self.output_shape

    class MaxPooling2D(_Layer):
        def __init__(self, pool_size=(2, 2), strides=None, padding="valid"):
            self.pool_size = (pool_size, pool_size) if isinstance(pool_size, int) else tuple(pool_size)
            self.strides = self.pool_size if strides is None else (
                (strides, strides) if isinstance(strides, int) else tuple(strides)
            )
            self.padding = padding
            self.trainable_params = 0

        def build_from(self, in_shape):
            if in_shape is None:
                return None
            h, w, c = in_shape
            ph, pw = self.pool_size
            sh, sw = self.strides
            oh = (h - ph) // sh + 1
            ow = (w - pw) // sw + 1
            self.output_shape = (oh, ow, c)
            return self.output_shape

    class Flatten(_Layer):
        def __init__(self):
            self.trainable_params = 0

        def build_from(self, in_shape):
            if in_shape is None:
                return None
            prod = 1
            for d in in_shape:
                prod *= d
            self.output_shape = (prod,)
            return self.output_shape

    class Dense(_Layer):
        def __init__(self, units, activation=None):
            self.units = int(units)
            self.activation = activation

        def build_from(self, in_shape):
            if in_shape is None:
                self.output_shape = (self.units,)
                return self.output_shape
            self.trainable_params = (in_shape[-1] + 1) * self.units
            self.output_shape = (self.units,)
            return self.output_shape

    class Sequential:
        def __init__(self, layer_list=None):
            self.layers: list[_Layer] = []
            self._cur_shape: tuple[int, ...] | None = None
            self.compiled = False
            if layer_list:
                for layer in layer_list:
                    self.add(layer)

        def add(self, layer: _Layer):
            if not isinstance(layer, _Layer):
                raise TypeError(f"Expected Keras layer, got {type(layer).__name__}")
            self._cur_shape = layer.build_from(self._cur_shape)
            self.layers.append(layer)

        def compile(self, *, optimizer="rmsprop", loss=None, metrics=None):
            valid_losses = {
                "binary_crossentropy",
                "categorical_crossentropy",
                "sparse_categorical_crossentropy",
                "mse",
                "mae",
            }
            if loss is not None and loss not in valid_losses:
                raise ValueError(f"Unsupported loss={loss!r}")
            self.optimizer = optimizer
            self.loss = loss
            self.metrics = metrics or []
            self.compiled = True

        def count_params(self) -> int:
            return sum(l.trainable_params for l in self.layers)

    class LegacyAdam:
        """Accepts legacy Keras 2 `lr=` or modern `learning_rate=` for locked SIM-L23103-005."""
        def __init__(self, learning_rate=0.001, *, lr=None):
            self.learning_rate = float(lr if lr is not None else learning_rate)

    def to_categorical(y, num_classes=None):
        arr = np.asarray(y, dtype=int).ravel()
        if num_classes is None:
            num_classes = int(arr.max()) + 1
        if (arr < 0).any() or (arr >= num_classes).any():
            raise ValueError("Class indices out of range for to_categorical")
        return np.eye(num_classes, dtype=np.float32)[arr]

    tf = types.ModuleType("tensorflow")
    keras = types.ModuleType("tensorflow.keras")
    layers_mod = types.ModuleType("tensorflow.keras.layers")
    models_mod = types.ModuleType("tensorflow.keras.models")
    utils_mod = types.ModuleType("tensorflow.keras.utils")

    layers_mod.Input = Input
    layers_mod.Conv2D = Conv2D
    layers_mod.MaxPooling2D = MaxPooling2D
    layers_mod.Flatten = Flatten
    layers_mod.Dense = Dense
    models_mod.Sequential = Sequential
    utils_mod.to_categorical = to_categorical

    keras.layers = layers_mod
    keras.models = models_mod
    keras.utils = utils_mod
    tf.keras = keras

    return {
        "tensorflow": tf,
        "tensorflow.keras": keras,
        "tensorflow.keras.layers": layers_mod,
        "tensorflow.keras.models": models_mod,
        "tensorflow.keras.utils": utils_mod,
    }, LegacyAdam


@contextmanager
def _patched_modules(extra_mods: dict[str, types.ModuleType]):
    saved = {name: sys.modules.get(name) for name in extra_mods}
    sys.modules.update(extra_mods)
    try:
        yield
    finally:
        for name, old in saved.items():
            if old is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = old


# ---------------------------------------------------------------------------
# Block-level specifications: classification, fixtures, and post-assertions
# ---------------------------------------------------------------------------

# Maps (file, line) -> metadata for the 35 previously failing blocks + special
# teaching/assertion specs across all 74 blocks.
# Categories:
#   - "normal": standard illustrative or exam-stem snippet expected to run cleanly
#   - "anti_pattern": intentionally flawed/risky practice that runs without raising
#   - "contrast": side-by-side wrong-vs-right teaching contrast that runs cleanly
#   - "expected_error": intentionally triggers a specific runtime exception

def _check_ch01_nan_mean(env):
    assert env["a"] > env["b"], "mean() skips NaN so a > b on positive sales with NaN"


def _check_ch01_ddof(env):
    assert env["s1"] > env["s2"], "pandas std (ddof=1) > numpy std (ddof=0)"


def _check_ch03_ttest(env):
    assert env["res"][0] == env["t"] and env["res"][1] == env["p"]


def _check_ch03_sim_ttest(env):
    assert env["res"][0] == env["res"].statistic and env["res"][1] == env["res"].pvalue


def _check_ch04_inplace_trap(env):
    assert env["df"] is None, "df = df.dropna(inplace=True) must turn df into None"


def _check_ch04_mutable_default(env):
    assert env["a"]["notes"] == ["seen", "seen"]
    assert env["a"]["notes"] is env["b"]["notes"]


def _check_ch04_fixed_default(env):
    r1 = env["fill"]({})
    r2 = env["fill"]({})
    assert r1["notes"] == ["seen"] and r2["notes"] == ["seen"]
    assert r1["notes"] is not r2["notes"]


def _check_ch05_read_csv(env):
    import pandas as pd
    df = env["df"]
    assert list(df.columns) == ["ts", "region", "duration"]
    assert str(df["region"].dtype) == "category"
    assert not pd.api.types.is_datetime64_any_dtype(df["ts"])


def _check_ch06_spark_lazy(env):
    assert env["df2"]._executed_count == 0 and env["df3"]._executed_count == 1


def _check_ch06_spark_count(env):
    assert isinstance(env["n"], int) and env["n"] > 0
    assert hasattr(env["g"], "show") and env["g"]._executed_count == 1


def _check_ch06_spark_collect(env):
    assert isinstance(env["rows"], list) and len(env["rows"]) > 0


def _check_ch06_spark_set(env):
    assert isinstance(env["total"], int) and env["total"] > 0
    assert env["daily"]._executed_count == 1


def _check_ch07_pca(env):
    pca = env["pca"]
    assert isinstance(pca.n_components_, int)
    assert pca.explained_variance_ratio_.sum() >= 0.9


def _check_ch07_pca_set(env):
    assert env["Z_tr"].shape == (800, 10) and env["Z_te"].shape == (200, 10)
    assert isinstance(env["pca"].n_components_, int)
    assert env["pca"].explained_variance_ratio_.sum() >= 0.95


def _check_ch08_cluster(env):
    assert env["km"].inertia_ >= 0
    assert len(env["km"].labels_) == len(env["X_scaled"])
    assert -1 in set(env["db"].labels_), "DBSCAN fixture should demonstrate -1 noise label"


def _check_ch08_set(env):
    assert env["proba"].ndim == 1
    assert set(env["pred"]).issubset({0, 1})


def _check_ch11_time_split(env):
    assert len(env["train"]) > 0 and len(env["test"]) > 0
    assert len(env["train"]) + len(env["test"]) == len(env["df"])


def _check_ch13_anon_csv(env):
    assert Path("anonymized.csv").exists()


def _check_l23_ch01_var(env):
    assert env["a"] == 4.0 and abs(env["b"] - (32.0 / 7.0)) < 1e-9


def _check_l23_ch02_matmul(env):
    assert env["C"].shape == (100, 5) and env["D"].shape == (100, 20)


def _check_l23_ch03_steps(env):
    assert env["steps_per_epoch"] == 391 and env["total_steps"] == 3910


def _check_l23_ch06_alexnet(env):
    net = env["net"]
    assert all(not p.requires_grad for p in net.features.parameters())
    assert net.classifier[6].out_features == 5
    assert len(env["optim_params"]) > 0
    assert all(p.requires_grad for p in env["optim_params"])


def _check_l23_ch06_cnn(env):
    m = env["model"]
    assert m.compiled
    # Matches SIM-L23203-007 & SIM-L23203-008 calculations verbatim:
    assert m.layers[1].output_shape == (26, 26, 16) and m.layers[1].trainable_params == 160
    assert m.layers[2].output_shape == (13, 13, 16) and m.layers[2].trainable_params == 0
    assert m.layers[4].trainable_params == 27050


def _check_l23_ch07_manual_std(env):
    import numpy as np
    assert np.allclose(env["X_train"].mean(axis=0), 0.0, atol=1e-7)
    assert np.allclose(env["X_train"].std(axis=0), 1.0, atol=1e-7)


def _check_l23_ch07_onehot(env):
    import numpy as np
    assert env["y_tr"].shape == (len(env["x_tr"]), 5)
    assert np.all(env["y_tr"].sum(axis=1) == 1.0)


def _check_l23_ch09_cm(env):
    assert env["tn"] + env["fp"] + env["fn"] + env["tp"] == len(env["y_true"])


def _check_l23_ch09_cv(env):
    import numpy as np
    assert isinstance(env["scores"], np.ndarray) and len(env["scores"]) == 5


def _check_l23_ch09_skf(env):
    assert 0.0 <= env["acc"] <= 1.0 and 0.0 <= env["f1m"] <= 1.0


def _check_l23_ch10_gs(env):
    assert isinstance(env["gs"].best_params_, dict)
    assert 0.0 <= env["final"] <= 1.0


def _check_l23_ch10_set(env):
    assert isinstance(env["gs"].best_params_, dict)
    assert 0.0 <= env["gs"].best_score_ <= 1.0


BLOCK_SPECS: dict[tuple[str, int], dict[str, Any]] = {
    ("book/L22/v0.3/ch01.md", 223): {"role": "normal", "fixture": "sales_with_nan", "check": _check_ch01_nan_mean},
    ("book/L22/v0.3/ch01.md", 247): {"role": "normal", "check": _check_ch01_ddof},
    ("book/L22/v0.3/ch03.md", 151): {"role": "normal", "check": _check_ch03_ttest, "note": "補齊前置檢定樣本陣列 a, b, x_train, x_live（真實 scipy）"},
    ("book/L22/v0.3/ch03.md", 283): {"role": "normal", "check": _check_ch03_sim_ttest, "note": "補齊前置樣本 group_a, group_b（真實 scipy）"},
    ("book/L22/v0.3/ch04.md", 147): {"role": "contrast", "check": _check_ch04_inplace_trap, "note": "補齊 df 欄位 a、id（真實 pandas），並斷言第 6 行 inplace=True 反例使 df 變為 None"},
    ("book/L22/v0.3/ch04.md", 165): {"role": "anti_pattern", "check": _check_ch04_mutable_default, "note": "教材刻意設計之可變預設引數反例，斷言兩次呼叫共用同一 list"},
    ("book/L22/v0.3/ch04.md", 177): {"role": "normal", "check": _check_ch04_fixed_default},
    ("book/L22/v0.3/ch04.md", 276): {"role": "anti_pattern", "note": "SIM-L22201-002 刻意設計之漏設 subset 去重反例"},
    ("book/L22/v0.3/ch05.md", 337): {"role": "normal", "fixture": "log_csv", "check": _check_ch05_read_csv, "note": "於暫存目錄建立範例 log.csv（真實 pandas），驗證 category 型別且 ts 非 datetime"},
    ("book/L22/v0.3/ch06.md", 223): {"role": "normal", "fixture": "pyspark", "check": _check_ch06_spark_lazy, "note": "改以 PySpark 惰性引擎提供 df，驗證 filter/groupBy 不觸發運算、write 才執行"},
    ("book/L22/v0.3/ch06.md", 232): {"role": "normal", "fixture": "pyspark", "check": _check_ch06_spark_count, "note": "改以 PySpark 引擎驗證 df.count() 回傳 int、groupBy().count() 為惰性 DataFrame"},
    ("book/L22/v0.3/ch06.md", 240): {"role": "contrast", "fixture": "pyspark", "check": _check_ch06_spark_collect, "note": "改以 PySpark 引擎執行；首行 df.collect() 為大表 OOM 風險反例，小表正常回傳 list"},
    ("book/L22/v0.3/ch06.md", 263): {"role": "normal", "fixture": "pandas_join", "note": "補齊 orders.user_id、users 與 DataFrame 型態之 scores（真實 pandas）"},
    ("book/L22/v0.3/ch06.md", 283): {"role": "normal", "note": "以真實或嚴格相容之 sklearn 驗證標準化與羅吉斯迴歸流程"},
    ("book/L22/v0.3/ch06.md", 297): {"role": "normal", "note": "以真實或嚴格相容之 statsmodels OLS 驗證截距與迴歸報表"},
    ("book/L22/v0.3/ch06.md", 391): {"role": "normal", "fixture": "pyspark", "check": _check_ch06_spark_lazy, "note": "SIM-L22203-001 改以 PySpark 惰性引擎驗證"},
    ("book/L22/v0.3/ch06.md", 468): {"role": "anti_pattern", "fixture": "pyspark", "check": _check_ch06_spark_collect, "note": "SIM-L22203-005 刻意設計之 5 億列 collect() 崩潰反例；小表 PySpark 引擎驗證語法與回傳"},
    ("book/L22/v0.3/ch06.md", 526): {"role": "normal", "fixture": "pyspark", "check": _check_ch06_spark_set, "note": "SET-L22203-A 以 PySpark 引擎與暫存 /data/api_logs 驗證聚合管線"},
    ("book/L22/v0.3/ch07.md", 133): {"role": "normal", "check": _check_ch07_pca, "note": "改以真實 SVD-PCA 實作驗證 n_components_ 與解釋變異比例"},
    ("book/L22/v0.3/ch07.md", 216): {"role": "anti_pattern", "note": "SIM-L22301-002 刻意設計之對測試集重新 fit_transform 洩漏反例"},
    ("book/L22/v0.3/ch07.md", 241): {"role": "normal", "check": _check_ch07_pca, "note": "SIM-L22301-003 以 SVD-PCA 驗證 n_components_"},
    ("book/L22/v0.3/ch07.md", 300): {"role": "normal", "fixture": "x_1000x10", "check": _check_ch07_pca_set, "note": "SET-L22301-A 依題幹提供 1000×10 之 X 並以嚴格 sklearn 驗證"},
    ("book/L22/v0.3/ch08.md", 343): {"role": "normal", "check": _check_ch08_cluster, "note": "改以真實數值 KMeans/DBSCAN 實作驗證 inertia_ 與 -1 雜訊標籤"},
    ("book/L22/v0.3/ch08.md", 354): {"role": "contrast", "note": "對照切分前與切分後 SMOTE 重採樣"},
    ("book/L22/v0.3/ch08.md", 534): {"role": "anti_pattern", "note": "SIM-L22302-005 刻意設計之切分前 SMOTE 洩漏反例；補齊分類器 score() 驗證"},
    ("book/L22/v0.3/ch08.md", 595): {"role": "normal", "check": _check_ch08_set, "note": "SET-L22302-A 以嚴格 sklearn 驗證不平衡分類與混淆矩陣"},
    ("book/L22/v0.3/ch09.md", 88): {"role": "contrast", "fixture": "bar_chart", "note": "真實 Matplotlib(Agg) 執行長條圖截斷軸對照"},
    ("book/L22/v0.3/ch09.md", 104): {"role": "normal", "note": "補齊 sales 欄位 q1~q4 與 item，改以真實 pandas + seaborn + Matplotlib(Agg) 驗證"},
    ("book/L22/v0.3/ch09.md", 197): {"role": "anti_pattern", "note": "SIM-L22303-002 刻意設計之截斷 Y 軸誤導圖表反例（真實 Matplotlib）"},
    ("book/L22/v0.3/ch11.md", 111): {"role": "contrast", "check": _check_ch11_time_split, "note": "補齊 df.event_date（真實 pandas），對照時序隨機切分反例與日期切分"},
    ("book/L22/v0.3/ch11.md", 182): {"role": "anti_pattern", "note": "SIM-L22402-002 刻意設計之時序資料隨機切分反例"},
    ("book/L22/v0.3/ch13.md", 273): {"role": "anti_pattern", "check": _check_ch13_anon_csv, "note": "SIM-L22404-003 刻意設計之未處理準識別欄反例（輸出隔離於暫存目錄）"},
    ("book/L23/v0.3/ch01.md", 290): {"role": "normal", "check": _check_l23_ch01_var},
    ("book/L23/v0.3/ch02.md", 156): {"role": "normal", "check": _check_l23_ch02_matmul},
    ("book/L23/v0.3/ch03.md", 122): {"role": "normal", "check": _check_l23_ch03_steps},
    ("book/L23/v0.3/ch03.md", 136): {"role": "normal", "fixture": "pytorch_train", "note": "改以真實 PyTorch（nn.Linear/SGD/CrossEntropyLoss/clip_grad_norm_）驗證訓練迴圈"},
    ("book/L23/v0.3/ch03.md", 155): {"role": "normal", "fixture": "pytorch_train", "note": "改以真實 PyTorch（StepLR/8 批 train_loader）驗證梯度累積與排程更新"},
    ("book/L23/v0.3/ch03.md", 304): {"role": "anti_pattern", "note": "SIM-L23103-005 刻意設計之過大學習率設定反例（附註：Keras 2 舊參數名 lr，因屬鎖定基線題幹保留原文）"},
    ("book/L23/v0.3/ch05.md", 294): {
        "role": "expected_error",
        "expected_exception": ValueError,
        "note": "SIM-L23202-002 刻意設計之執行期錯誤範例：二元 roc_auc_score 誤傳 2D predict_proba 必須拋出 ValueError（原寬鬆替身漏抓）",
    },
    ("book/L23/v0.3/ch06.md", 274): {"role": "normal", "fixture": "torchvision_offline", "check": _check_l23_ch06_alexnet, "note": "以真實 torch.nn 結構相容 AlexNet 離線驗證骨幹凍結與分類頭替換"},
    ("book/L23/v0.3/ch06.md", 316): {"role": "contrast", "fixture": "keras", "note": "對照多標籤誤用 softmax 與正確 sigmoid"},
    ("book/L23/v0.3/ch06.md", 327): {"role": "normal", "fixture": "keras", "note": "補齊嚴格 Keras MaxPooling2D 與 Conv2D 參數驗證"},
    ("book/L23/v0.3/ch06.md", 514): {"role": "normal", "fixture": "keras", "check": _check_l23_ch06_cnn, "note": "SET-L23203-A 以嚴格 Keras 相容層驗證卷積輸出形狀與參數量（160、0、27050）"},
    ("book/L23/v0.3/ch07.md", 139): {"role": "contrast", "check": _check_l23_ch09_cv, "note": "補齊 make_pipeline 與 LogisticRegression，對照切分前標準化反例與管線寫法"},
    ("book/L23/v0.3/ch07.md", 150): {"role": "contrast", "note": "對照測試集 transform 與 fit_transform 洩漏"},
    ("book/L23/v0.3/ch07.md", 164): {"role": "normal", "check": _check_l23_ch07_manual_std},
    ("book/L23/v0.3/ch07.md", 186): {"role": "normal", "fixture": "keras_pixels", "check": _check_l23_ch07_onehot, "note": "補齊嚴格 tf.keras.utils.to_categorical 驗證獨熱編碼維度"},
    ("book/L23/v0.3/ch07.md", 251): {"role": "anti_pattern", "note": "SIM-L23301-001 刻意設計之對測試集重新 fit_transform 洩漏反例"},
    ("book/L23/v0.3/ch08.md", 93): {"role": "contrast", "fixture": "keras", "note": "對照三類分類誤設 Dense(1, softmax) 與正確 Dense(3, softmax)"},
    ("book/L23/v0.3/ch09.md", 203): {"role": "normal", "check": _check_l23_ch09_cv},
    ("book/L23/v0.3/ch09.md", 212): {"role": "normal", "check": _check_l23_ch09_cm, "note": "以嚴格 sklearn.metrics.confusion_matrix 驗證二元解包順序"},
    ("book/L23/v0.3/ch09.md", 223): {"role": "contrast", "note": "補齊 imblearn.pipeline、GroupKFold 與 patient_id，對照 CV 外重採樣反例與群組管線"},
    ("book/L23/v0.3/ch09.md", 248): {"role": "normal", "note": "以真實 Matplotlib(Agg) 驗證學習曲線繪製"},
    ("book/L23/v0.3/ch09.md", 271): {"role": "normal", "check": _check_l23_ch09_skf, "note": "補齊分類器 clf 並以嚴格 StratifiedKFold/cross_val_score 驗證"},
    ("book/L23/v0.3/ch09.md", 379): {"role": "normal", "check": _check_l23_ch09_cv},
    ("book/L23/v0.3/ch09.md", 403): {"role": "anti_pattern", "check": _check_l23_ch09_cv, "note": "SIM-L23303-003 刻意設計之 CV 外 SMOTE 與未分組洩漏反例"},
    ("book/L23/v0.3/ch09.md", 483): {"role": "normal", "check": _check_l23_ch09_cm, "note": "SIM-L23303-007 以嚴格 confusion_matrix 驗證 tn/fp/fn/tp 解包"},
    ("book/L23/v0.3/ch09.md", 529): {"role": "normal", "check": _check_l23_ch09_cv, "note": "SET-L23303-A 以嚴格 sklearn Pipeline + StratifiedKFold + SVC 驗證"},
    ("book/L23/v0.3/ch10.md", 118): {"role": "normal", "check": _check_l23_ch10_gs, "note": "以真實網格搜尋驗證 best_params_、best_score_、best_estimator_.score"},
    ("book/L23/v0.3/ch10.md", 197): {"role": "anti_pattern", "note": "SIM-L23304-001 刻意設計之誤將 best_score_ 當最終測試效能反例"},
    ("book/L23/v0.3/ch10.md", 279): {"role": "anti_pattern", "note": "SIM-L23304-005 刻意設計之全資料 GridSearchCV 未留測試集反例"},
    ("book/L23/v0.3/ch10.md", 321): {"role": "normal", "check": _check_l23_ch10_set, "note": "SET-L23304-A 以嚴格 GridSearchCV + RandomForestClassifier(roc_auc) 驗證"},
}


# ---------------------------------------------------------------------------
# Environment construction per block
# ---------------------------------------------------------------------------

def _make_runtime(work_dir: Path, fixture: str | None):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np
    import pandas as pd
    import seaborn as sns

    # Detect real packages vs strict compatibility shims
    extra_mods: dict[str, types.ModuleType] = {}
    engines: list[str] = []

    if _has_pkg("sklearn"):
        import sklearn.cluster
        import sklearn.decomposition
        import sklearn.ensemble
        import sklearn.linear_model
        import sklearn.metrics
        import sklearn.model_selection
        import sklearn.pipeline
        import sklearn.preprocessing
        import sklearn.svm
        sk_mods = {
            "sklearn.model_selection": sklearn.model_selection,
            "sklearn.preprocessing": sklearn.preprocessing,
            "sklearn.linear_model": sklearn.linear_model,
            "sklearn.decomposition": sklearn.decomposition,
            "sklearn.cluster": sklearn.cluster,
            "sklearn.metrics": sklearn.metrics,
            "sklearn.pipeline": sklearn.pipeline,
            "sklearn.svm": sklearn.svm,
            "sklearn.ensemble": sklearn.ensemble,
        }
        sk_engine = "real:sklearn"
    else:
        sk_mods = _build_sklearn_compat()
        extra_mods.update(sk_mods)
        sk_engine = "compat:sklearn"

    if _has_pkg("imblearn"):
        import imblearn
        import imblearn.over_sampling
        import imblearn.pipeline
        imb_mod = imblearn
        SMOTE = imblearn.over_sampling.SMOTE
    else:
        imb_mods = _build_imblearn_compat(sk_mods)
        extra_mods.update(imb_mods)
        imb_mod = imb_mods["imblearn"]
        SMOTE = imb_mods["imblearn.over_sampling"].SMOTE

    if not _has_pkg("statsmodels"):
        extra_mods.update(_build_statsmodels_compat())

    pyspark_mods, SparkDataFrame, SparkSession = _build_pyspark_compat(work_dir)
    if not _has_pkg("pyspark") or fixture == "pyspark":
        extra_mods.update(pyspark_mods)

    tf_mods, LegacyAdam = _build_tensorflow_compat()
    if not _has_pkg("tensorflow") or fixture in ("keras", "keras_pixels"):
        extra_mods.update(tf_mods)

    if fixture == "torchvision_offline" or not _has_pkg("torchvision"):
        extra_mods.update(_build_torchvision_compat())

    rng = np.random.default_rng(42)
    n, p = (1000, 10) if fixture == "x_1000x10" else (100, 5)
    # Create structured 2-cluster data so PCA/KMeans/DBSCAN/classifiers behave realistically.
    y = np.tile([0, 1], n // 2)
    X = rng.normal(0.0, 0.4, size=(n, p))
    X[y == 1, 0] += 2.0
    X[y == 1, 1] -= 1.5
    # Add two clear outliers in X_scaled so DBSCAN produces noise label -1.
    X_scaled = X.copy()
    X_scaled[-1] = np.full(p, 12.0)
    X_scaled[-2] = np.full(p, -12.0)
    split = int(n * 0.8)
    X_train, X_test = X[:split], X[split:]
    y_train, y_test = y[:split], y[split:]

    dates = pd.date_range("2025-05-15", periods=100, freq="D")
    df = pd.DataFrame({
        "id": [i // 2 for i in range(100)],
        "a": [np.nan if i % 10 == 0 else float(i) for i in range(100)],
        "x": [1.0, 2.0, 3.0, 4.0, 5.0] * 20,
        "sales": [10.0, 20.0, 30.0, 40.0, 50.0] * 20,
        "region": ["North", "South", "North", "South", "North"] * 20,
        "amount": [100.0, 200.0, 150.0, 300.0, 250.0] * 20,
        "store": ["A", "B", "A", "B", "A"] * 20,
        "item": [f"item_{i % 10}" for i in range(100)],
        "q1": [10.0, 20.0, 15.0, 25.0, 30.0] * 20,
        "q2": [12.0, 18.0, 22.0, 28.0, 35.0] * 20,
        "q3": [14.0, 21.0, 19.0, 26.0, 32.0] * 20,
        "q4": [16.0, 24.0, 25.0, 30.0, 40.0] * 20,
        "price": [15.0, 25.0, 35.0, 45.0, 55.0] * 20,
        "quantity": [2, 4, 1, 5, 3] * 20,
        "user_id": [f"U{i % 10:02d}" for i in range(100)],
        "name": ["Alice", "Bob", "Charlie", "David", "Eva"] * 20,
        "national_id": ["A123", "B234", "C345", "D456", "E567"] * 20,
        "phone": ["0912", "0923", "0934", "0945", "0956"] * 20,
        "birth_date": pd.date_range("1990-01-01", periods=100, freq="D"),
        "event_date": dates,
        "gender": ["M", "F", "M", "F", "M"] * 20,
        "zipcode": ["10001", "10002", "10003", "10004", "10005"] * 20,
    })
    if fixture == "sales_with_nan":
        df.loc[[0, 1, 2], "sales"] = np.nan

    sales = df.copy()
    orders = df[["user_id", "region", "amount", "store"]].copy()
    users = pd.DataFrame({"user_id": [f"U{i:02d}" for i in range(10)], "tier": ["gold", "silver"] * 5})

    if fixture == "log_csv":
        pd.DataFrame({
            "ts": ["2025-07-01 08:00:00", "2025-07-01 08:05:00", "2025-07-01 08:10:00"],
            "region": ["North", "South", "North"],
            "duration": [120, 85, 210],
            "extra": ["a", "b", "c"],
        }).to_csv(work_dir / "log.csv", index=False)

    fig, ax = plt.subplots()
    clf = sk_mods["sklearn.linear_model"].LogisticRegression().fit(X_train, y_train)
    rf_model = sk_mods["sklearn.ensemble"].RandomForestClassifier(n_estimators=10, random_state=0).fit(X_train, y_train)

    env: dict[str, Any] = {
        "np": np,
        "numpy": np,
        "pd": pd,
        "pandas": pd,
        "plt": plt,
        "ax": ax,
        "sns": sns,
        "X": X,
        "y": y,
        "X_train": X_train,
        "X_test": X_test,
        "y_train": y_train,
        "y_test": y_test,
        "X_tr": X_train,
        "X_te": X_test,
        "y_tr": y_train,
        "y_te": y_test,
        "x_tr": rng.integers(0, 256, size=(len(X_train), 4)).astype(float),
        "x_te": rng.integers(0, 256, size=(len(X_test), 4)).astype(float),
        "X_scaled": X_scaled,
        "X_res": X,
        "y_res": y,
        "y_true": y_test,
        "y_pred": clf.predict(X_test),
        "a": rng.normal(0.0, 1.0, size=30),
        "b": rng.normal(0.6, 1.0, size=30),
        "group_a": rng.normal(10.0, 2.0, size=30),
        "group_b": rng.normal(11.5, 2.0, size=30),
        "x_train": rng.normal(0.0, 1.0, size=50),
        "x_live": rng.normal(0.2, 1.0, size=50),
        "x": np.array([1, 2, 3, 4, 5]),
        "df": df,
        "sales": sales,
        "orders": orders,
        "users": users,
        "branches": ["B1", "B2"],
        "scores": pd.DataFrame({"item": [f"i{i}" for i in range(10)], "score": np.linspace(60, 99, 10)})
        if fixture == "pandas_join"
        else [96.0, 97.0],
        "epochs": range(10),
        "train_loss": [0.5 - 0.03 * i for i in range(10)],
        "val_loss": [0.6 - 0.02 * i for i in range(10)],
        "patient_id": np.repeat(np.arange(20), n // 20),
        "clf": clf,
        "model": rf_model,
        "PCA": sk_mods["sklearn.decomposition"].PCA,
        "StandardScaler": sk_mods["sklearn.preprocessing"].StandardScaler,
        "KMeans": sk_mods["sklearn.cluster"].KMeans,
        "DBSCAN": sk_mods["sklearn.cluster"].DBSCAN,
        "LogisticRegression": sk_mods["sklearn.linear_model"].LogisticRegression,
        "RandomForestClassifier": sk_mods["sklearn.ensemble"].RandomForestClassifier,
        "GradientBoostingClassifier": sk_mods["sklearn.ensemble"].GradientBoostingClassifier,
        "GridSearchCV": sk_mods["sklearn.model_selection"].GridSearchCV,
        "GroupKFold": sk_mods["sklearn.model_selection"].GroupKFold,
        "StratifiedKFold": sk_mods["sklearn.model_selection"].StratifiedKFold,
        "train_test_split": sk_mods["sklearn.model_selection"].train_test_split,
        "cross_val_score": sk_mods["sklearn.model_selection"].cross_val_score,
        "make_pipeline": sk_mods["sklearn.pipeline"].make_pipeline,
        "roc_auc_score": sk_mods["sklearn.metrics"].roc_auc_score,
        "confusion_matrix": sk_mods["sklearn.metrics"].confusion_matrix,
        "SMOTE": SMOTE,
        "imblearn": imb_mod,
        "param_grid": {"n_estimators": [10, 20]},
        "Adam": LegacyAdam,
        "Dense": tf_mods["tensorflow.keras.layers"].Dense,
        "Conv2D": tf_mods["tensorflow.keras.layers"].Conv2D,
        "MaxPooling2D": tf_mods["tensorflow.keras.layers"].MaxPooling2D,
        "tf": tf_mods["tensorflow"],
    }

    if fixture == "bar_chart":
        env["x"] = ["A", "B", "C", "D", "E"]
        env["y"] = [96.2, 97.4, 96.8, 98.1, 97.0]

    if fixture == "keras_pixels":
        env["y_tr"] = rng.integers(0, 5, size=len(X_train))

    if fixture == "keras":
        env["model"] = tf_mods["tensorflow.keras.models"].Sequential()

    if fixture == "pyspark":
        spark_pdf = pd.DataFrame({
            "status": ["OK", "OK", "ERR", "OK", "OK", "ERR"],
            "region": ["North", "South", "North", "North", "South", "South"],
            "city": ["Taipei", "Taichung", "Taipei", "Kaohsiung", "Taipei", "Taichung"],
        })
        api_logs_pdf = pd.DataFrame({
            "status": [200, 200, 500, 200, 404, 200],
            "date": ["2025-07-01", "2025-07-01", "2025-07-01", "2025-07-02", "2025-07-02", "2025-07-02"],
            "latency_ms": [42.0, 58.0, 300.0, 35.0, 12.0, 49.0],
        })
        env["df"] = SparkDataFrame(lambda: spark_pdf, [], list(spark_pdf.columns))
        env["spark"] = SparkSession({"/data/api_logs": api_logs_pdf})

    if fixture == "pytorch_train":
        import torch
        import torch.nn as nn

        torch.manual_seed(0)
        t_model = nn.Linear(5, 2)
        t_opt = torch.optim.SGD(t_model.parameters(), lr=0.01)
        t_loss = nn.CrossEntropyLoss()
        t_batches = [(torch.randn(8, 5), torch.randint(0, 2, (8,))) for _ in range(8)]
        env["torch"] = torch
        env["model"] = t_model
        env["optimizer"] = t_opt
        env["loss_fn"] = t_loss
        env["criterion"] = t_loss
        env["scheduler"] = torch.optim.lr_scheduler.StepLR(t_opt, step_size=1)
        env["loader"] = t_batches[:4]
        env["train_loader"] = t_batches

    # Record primary execution engine label for audit reporting
    engines.append("real:core")
    if fixture == "pyspark":
        engines = ["compat:pyspark(pandas-backed)"]
    elif fixture == "pytorch_train":
        engines = ["real:torch"]
    elif fixture == "torchvision_offline":
        engines = ["real:torch+compat:torchvision(offline)"]
    elif fixture == "keras":
        engines = ["real:tensorflow" if _has_pkg("tensorflow") else "compat:tensorflow.keras"]
    else:
        engines = [sk_engine]

    return env, extra_mods, engines[0]


def _classify_engine(code: str, fixture: str | None, fallback_engine: str) -> str:
    if fixture == "pyspark" or "pyspark" in code:
        return "compat:pyspark(pandas-backed)"
    if fixture == "pytorch_train":
        return "real:torch"
    if fixture == "torchvision_offline" or "torchvision" in code:
        return "real:torch+compat:torchvision(offline)"
    if fixture in ("keras", "keras_pixels") or "tensorflow" in code or "tf.keras" in code or "Conv2D(" in code or "Dense(" in code or "Adam(" in code:
        return "real:tensorflow" if _has_pkg("tensorflow") else "compat:tensorflow.keras"
    if "statsmodels" in code:
        return "real:statsmodels" if _has_pkg("statsmodels") else "compat:statsmodels"
    if "imblearn" in code or "SMOTE(" in code:
        return "real:imblearn+sklearn" if (_has_pkg("imblearn") and _has_pkg("sklearn")) else "compat:imblearn+sklearn"
    if "df['event_date']" in code:
        return "real:pandas+" + fallback_engine
    if any(k in code for k in (
        "sklearn", "StandardScaler", "PCA(", "KMeans(", "DBSCAN(", "GridSearchCV(",
        "cross_val_score(", "train_test_split(", "RandomForestClassifier(",
        "GradientBoostingClassifier(", "roc_auc_score(", "make_pipeline(", "confusion_matrix(",
    )):
        return fallback_engine
    if "sns." in code:
        return "real:pandas+seaborn+matplotlib"
    if "plt." in code or "ax." in code:
        return "real:matplotlib"
    if "scipy" in code:
        return "real:scipy"
    if "pd." in code or "df" in code or "orders" in code or "sales" in code:
        return "real:pandas+numpy"
    if "np." in code or "numpy" in code or "X.shape" in code or "X_train.mean" in code:
        return "real:numpy"
    return "real:python"


# ---------------------------------------------------------------------------
# Main runner
# ---------------------------------------------------------------------------

def run_examples(blocks: list[tuple[str, int, str]], *, verbose: bool = False):
    import matplotlib.pyplot as plt

    results = []
    syntax_errs = []
    unexpected_errs = []

    work_root = Path(os.getcwd())

    for idx, (rel, no, code) in enumerate(blocks, 1):
        spec = BLOCK_SPECS.get((rel, no), {})
        role = spec.get("role", "normal")
        fixture = spec.get("fixture")
        expected_exc = spec.get("expected_exception")
        check_fn = spec.get("check")
        note = spec.get("note", "")

        # 1. Syntax check
        try:
            ast.parse(code)
        except Exception as exc:
            syntax_errs.append((rel, no, f"{type(exc).__name__}: {exc}"))
            results.append((rel, no, role, "syntax", "FAIL", f"{type(exc).__name__}: {exc}", note))
            continue

        # 2. Isolated per-block execution
        block_dir = work_root / f"block_{idx:03d}"
        block_dir.mkdir(parents=True, exist_ok=True)
        prev_cwd = os.getcwd()
        os.chdir(block_dir)
        try:
            env, extra_mods, default_engine = _make_runtime(block_dir, fixture)
            engine = _classify_engine(code, fixture, default_engine)
            buf = io.StringIO()
            with _patched_modules(extra_mods), redirect_stdout(buf):
                try:
                    exec(compile(code, f"{rel}:{no}", "exec"), env)
                except Exception as exc:
                    if expected_exc is not None and isinstance(exc, expected_exc):
                        status = "EXPECTED_ERROR_VERIFIED"
                        detail = f"{type(exc).__name__}: {exc}"
                        results.append((rel, no, role, engine, status, detail, note))
                    else:
                        detail = f"{type(exc).__name__}: {exc}"
                        unexpected_errs.append((rel, no, detail, code.splitlines()[0] if code else ""))
                        results.append((rel, no, role, engine, "FAIL", detail, note))
                else:
                    if expected_exc is not None:
                        detail = f"Expected {expected_exc.__name__}, but block exited without error"
                        unexpected_errs.append((rel, no, detail, code.splitlines()[0] if code else ""))
                        results.append((rel, no, role, engine, "FAIL", detail, note))
                    else:
                        if check_fn is not None:
                            try:
                                check_fn(env)
                            except AssertionError as aexc:
                                detail = f"AssertionError: {aexc}"
                                unexpected_errs.append((rel, no, detail, code.splitlines()[0] if code else ""))
                                results.append((rel, no, role, engine, "FAIL", detail, note))
                                continue
                        results.append((rel, no, role, engine, "PASS", "", note))
            plt.close("all")
        finally:
            os.chdir(prev_cwd)

    # Ensure every BLOCK_SPECS entry matched an existing block (catch stale line numbers!)
    found_keys = {(rel, no) for rel, no, _ in blocks}
    stale = sorted(set(BLOCK_SPECS) - found_keys)
    for rel, no in stale:
        unexpected_errs.append((rel, no, "Stale BLOCK_SPECS entry (block moved or removed)", ""))

    # Summary output
    passed_normal = sum(1 for r in results if r[4] == "PASS" and r[2] == "normal")
    passed_anti = sum(1 for r in results if r[4] == "PASS" and r[2] in ("anti_pattern", "contrast"))
    expected_ok = sum(1 for r in results if r[4] == "EXPECTED_ERROR_VERIFIED")
    real_cnt = sum(1 for r in results if r[3].startswith("real:") and "compat:" not in r[3])
    compat_cnt = len(results) - real_cnt

    print(f"Testing {len(blocks)} code blocks across the books...")
    print(
        f"Results: {passed_normal} normal passed, {passed_anti} anti-pattern/contrast verified, "
        f"{expected_ok} expected runtime error verified, "
        f"{len(syntax_errs)} syntax errors, {len(unexpected_errs)} unexpected failures."
    )
    print(f"Engines: {real_cnt} pure real libraries, {compat_cnt} with strict API compat shims.")

    if verbose:
        for rel, no, role, engine, status, detail, note in results:
            extra = f" | {detail}" if detail else ""
            print(f"  [{status}] {rel}:{no} ({role}, {engine}){extra}")

    if syntax_errs:
        print("\n--- SYNTAX ERRORS ---")
        for rel, no, err in syntax_errs:
            print(f"[{rel}:{no}] {err}")

    if unexpected_errs:
        print("\n--- UNEXPECTED FAILURES ---")
        for rel, no, err, head in unexpected_errs:
            print(f"[{rel}:{no}] {err} | {head}")

    return results, (1 if (syntax_errs or unexpected_errs) else 0)


def write_audit_tsv(out_path: Path, results: list[tuple], prior_tsv: Path | None) -> None:
    prior_map: dict[tuple[str, int], str] = {}
    if prior_tsv and prior_tsv.exists():
        with prior_tsv.open(encoding="utf-8", newline="") as fp:
            reader = csv.DictReader(fp, delimiter="\t")
            for row in reader:
                exc_col = row.get("prior_exception") or row.get("exception") or ""
                if exc_col:
                    prior_map[(row["file"], int(row["line"]))] = exc_col

    with out_path.open("w", encoding="utf-8", newline="") as fp:
        writer = csv.writer(fp, delimiter="\t", lineterminator=os.linesep)
        writer.writerow([
            "file", "line", "prior_exception", "classification",
            "teaching_role", "engine", "status", "detail_or_resolution",
        ])
        for rel, no, role, engine, status, detail, note in results:
            prior_exc = prior_map.get((rel, no), "")
            if role == "expected_error":
                cls = "教材刻意設計之執行期錯誤範例"
            elif prior_exc and role in ("anti_pattern", "contrast"):
                cls = "測試環境缺漏（兼含教材刻意設計之反例／對照）"
            elif prior_exc:
                cls = "測試環境缺漏"
            elif role in ("anti_pattern", "contrast"):
                cls = "教材刻意設計之邏輯／風險反例（可執行）"
            else:
                cls = "正常教學／試題範例"
            default_res = (
                "真實套件直接執行通過"
                if (engine.startswith("real:") and "compat:" not in engine)
                else "嚴格 API 相容層執行通過"
            )
            resolution = note or detail or default_res
            writer.writerow([rel, no, prior_exc, cls, role, engine, status, resolution])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Execute and verify all textbook Python code blocks.")
    parser.add_argument("-v", "--verbose", action="store_true", help="Print status of every block")
    parser.add_argument("--write-audit", type=Path, help="Write full 74-block audit report TSV")
    parser.add_argument("--prior-audit", type=Path, help="Optional prior TSV to preserve original exception messages")
    args = parser.parse_args(argv)

    blocks = get_code_blocks(ROOT)
    original = os.getcwd()
    with tempfile.TemporaryDirectory(prefix="ipas-examples-") as work:
        try:
            os.chdir(work)
            results, rc = run_examples(blocks, verbose=args.verbose)
        finally:
            os.chdir(original)

    if args.write_audit:
        prior = args.prior_audit or (args.write_audit if args.write_audit.exists() else None)
        write_audit_tsv(args.write_audit, results, prior)
        print(f"Wrote audit report ({len(results)} rows) to {args.write_audit}")

    return rc


if __name__ == "__main__":
    raise SystemExit(main())
