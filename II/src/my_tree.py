"""Собственная реализация решающего дерева CART (из ЛР3) — базовая модель для случайного леса в ЛР4.

По сравнению с ЛР3 добавлены:
* ``max_features`` — в каждом узле разбиение ищется по случайному подмножеству признаков
  (метод случайных подпространств) с той же логикой учёта константных признаков, что в sklearn,
  ``random_state`` — генератор для этого выбора;
* ``sample_weight`` в ``fit`` для регрессии (в ЛР3 веса были только у классов) — так бутстрэп-выборка
  передаётся дереву весами «сколько раз объект попал в выборку», без копирования строк.
"""
import numpy as np
from sklearn.base import BaseEstimator, ClassifierMixin, RegressorMixin


def as_float32(X):
    # Признаки округляются до float32, как в sklearn: иначе пороги между соседними значениями отличаются
    return np.asarray(X, dtype=np.float32).astype(np.float64)


def n_features_to_use(max_features, d):
    """Число признаков, перебираемых в узле (семантика ``max_features`` из sklearn)."""
    if max_features is None:
        return d
    if max_features == "sqrt":
        return max(1, int(np.sqrt(d)))
    if max_features == "log2":
        return max(1, int(np.log2(d)))
    if isinstance(max_features, float):
        return max(1, int(max_features * d))
    return min(d, int(max_features))


class MyDecisionTreeBase(BaseEstimator):
    # Общая часть: жадное построение дерева (CART), обрезка, хранение узлов в массивах, предсказание
    def __init__(self, criterion=None, max_depth=None, min_samples_split=2, min_samples_leaf=1, ccp_alpha=0.0,
                 max_features=None, random_state=None):
        self.criterion = criterion
        self.max_depth = max_depth
        self.min_samples_split = min_samples_split
        self.min_samples_leaf = min_samples_leaf
        self.ccp_alpha = ccp_alpha
        self.max_features = max_features
        self.random_state = random_state

    def _build(self, X, T, w):
        # X — признаки, T — «статистики» объектов (one-hot классов с весами или [w·y, w·y²]), w — веса объектов.
        # Узлы обрабатываются из стека; дерево хранится в массивах: признак, порог, потомки, значение, неоднородность
        n, d = X.shape
        self._rng = np.random.default_rng(self.random_state)
        self._n_try = n_features_to_use(self.max_features, d)
        max_depth = np.inf if self.max_depth is None else self.max_depth
        feat, thr, left, right, value, imp = [], [], [], [], [], []
        stack = [(np.arange(n), 0, -1, False)]  # (объекты узла, глубина, родитель, левый ли потомок)
        while stack:
            idx, depth, parent, is_left = stack.pop()
            node = len(feat)
            if parent >= 0:
                (left if is_left else right)[parent] = node
            stats, weight = T[idx].sum(axis=0), w[idx].sum()
            feat.append(-1); thr.append(np.nan); left.append(-1); right.append(-1)
            value.append(self._leaf_value(stats, weight)); imp.append(self._impurity(stats, weight))
            m = len(idx)
            if depth >= max_depth or m < self.min_samples_split or m < 2 * self.min_samples_leaf or imp[-1] <= 1e-12:
                continue
            split = self._best_split(X[idx], T[idx], w[idx])
            if split is None:
                continue
            feat[node], thr[node] = split
            go_left = X[idx, split[0]] <= split[1]
            stack.append((idx[~go_left], depth + 1, node, False))
            stack.append((idx[go_left], depth + 1, node, True))
        self.feature_, self.threshold_ = np.array(feat), np.array(thr)
        self.left_, self.right_ = np.array(left), np.array(right)
        self.value_, self.impurity_ = np.array(value), np.array(imp)
        if self.ccp_alpha > 0:
            self._prune(w.sum())
        self.n_features_in_ = d
        internal = self.feature_ >= 0
        decrease = (self.impurity_ - self.impurity_[self.left_] - self.impurity_[self.right_])[internal]
        importances = np.bincount(self.feature_[internal], weights=decrease, minlength=d)
        self.feature_importances_ = importances / importances.sum() if importances.sum() > 0 else importances
        del self._rng

    def _best_split(self, X, T, w):
        # Выбор признаков как в sklearn: в случайном порядке берутся max_features признаков, константные
        # в узле тоже засчитываются; если все взятые константны, берём следующие до первого неконстантного
        d = X.shape[1]
        is_const = X.max(axis=0) <= X.min(axis=0)
        order = self._rng.permutation(d) if self._n_try < d else np.arange(d)
        nonconst_pos = np.flatnonzero(~is_const[order])
        if len(nonconst_pos) == 0:
            return None
        visited = order[:max(self._n_try, nonconst_pos[0] + 1)]
        cols = visited[~is_const[visited]]
        split = self._best_split_on(X[:, cols], T, w)
        if split is None:
            return None
        return cols[split[0]], split[1]

    def _best_split_on(self, X, T, w):
        # Все признаки и пороги сразу: сортируем каждый столбец и считаем накопленные статистики левой части
        m = X.shape[0]
        order = np.argsort(X, axis=0, kind="stable")
        Xs = np.take_along_axis(X, order, axis=0)
        cum_T = np.cumsum(T[order], axis=0)[:-1]  # (m-1, d, k): левая часть при разрезе после позиции i
        cum_w = np.cumsum(w[order], axis=0)[:-1]  # (m-1, d)
        imp = self._impurity(cum_T, cum_w) + self._impurity(T.sum(axis=0) - cum_T, w.sum() - cum_w)
        n_left = np.arange(1, m)[:, None]
        valid = (Xs[1:] > Xs[:-1]) & (n_left >= self.min_samples_leaf) & (m - n_left >= self.min_samples_leaf)
        if not valid.any():
            return None
        imp = np.where(valid, imp, np.inf)
        i, j = np.unravel_index(np.argmin(imp), imp.shape)
        return j, (Xs[i, j] + Xs[i + 1, j]) / 2

    def _prune(self, total_weight):
        # Минимальная обрезка по сложности (weakest link): пока у самой «слабой» ветви
        # g(t) = (R(t) - R(T_t)) / (|T_t| - 1) <= ccp_alpha, она заменяется листом.
        # R(t) — неоднородность узла, нормированная на вес всей выборки; R(T_t) — сумма по листьям поддерева
        n = len(self.feature_)
        R = self.impurity_ / total_weight
        internal = self.feature_ >= 0
        parent = np.full(n, -1)
        parent[self.left_[internal]] = parent[self.right_[internal]] = np.flatnonzero(internal)
        R_sub, leaves = R.copy(), np.ones(n)
        for t in range(n - 1, -1, -1):  # снизу вверх (потомки всегда идут после родителя)
            if internal[t]:
                R_sub[t] = R_sub[self.left_[t]] + R_sub[self.right_[t]]
                leaves[t] = leaves[self.left_[t]] + leaves[self.right_[t]]
        active = internal.copy()  # внутренние узлы текущего (обрезанного) дерева
        while active.any():
            g = np.full(n, np.inf)
            g[active] = (R[active] - R_sub[active]) / (leaves[active] - 1)
            t = int(np.argmin(g))
            if g[t] > self.ccp_alpha:
                break
            d_R, d_leaves = R[t] - R_sub[t], leaves[t] - 1
            sub = [t]  # всё поддерево t перестаёт быть внутренними узлами
            while sub:
                s = sub.pop()
                if active[s]:
                    active[s] = False
                    sub += [self.left_[s], self.right_[s]]
            R_sub[t], leaves[t] = R[t], 1
            a = parent[t]
            while a >= 0:  # у предков меняются R(T_a) и число листьев
                R_sub[a] += d_R
                leaves[a] -= d_leaves
                a = parent[a]
        self._compact(active)

    def _compact(self, keep_internal):
        # Перенумерация узлов, достижимых из корня (обход в ширину); обрезанные узлы становятся листьями
        old, new_id = [0], {0: 0}
        for o in old:  # список растёт по ходу обхода
            if keep_internal[o]:
                for c in (self.left_[o], self.right_[o]):
                    new_id[c] = len(old)
                    old.append(c)
        old = np.array(old)
        is_int = keep_internal[old]
        self.left_ = np.where(is_int, [new_id.get(c, -1) for c in self.left_[old]], -1)
        self.right_ = np.where(is_int, [new_id.get(c, -1) for c in self.right_[old]], -1)
        self.feature_ = np.where(is_int, self.feature_[old], -1)
        self.threshold_ = np.where(is_int, self.threshold_[old], np.nan)
        self.value_, self.impurity_ = self.value_[old], self.impurity_[old]

    def _apply(self, X):
        # Номер листа для каждого объекта: все объекты спускаются по дереву одновременно
        X = as_float32(X)
        node = np.zeros(len(X), dtype=np.int64)
        active = self.feature_[node] >= 0
        while active.any():
            nd = node[active]
            go_left = X[active, self.feature_[nd]] <= self.threshold_[nd]
            node[active] = np.where(go_left, self.left_[nd], self.right_[nd])
            active = self.feature_[node] >= 0
        return node

    def get_depth(self):
        depth = np.zeros(len(self.feature_), dtype=int)
        for node in range(len(self.feature_)):  # потомки всегда идут после родителя
            if self.feature_[node] >= 0:
                depth[self.left_[node]] = depth[self.right_[node]] = depth[node] + 1
        return int(depth.max())

    def get_n_leaves(self):
        return int((self.feature_ < 0).sum())


class MyDecisionTreeClassifier(ClassifierMixin, MyDecisionTreeBase):
    def __init__(self, criterion="gini", max_depth=None, min_samples_split=2, min_samples_leaf=1, ccp_alpha=0.0,
                 max_features=None, random_state=None, class_weight=None):
        super().__init__(criterion, max_depth, min_samples_split, min_samples_leaf, ccp_alpha, max_features, random_state)
        self.class_weight = class_weight

    def fit(self, X, y, sample_weight=None):
        X = as_float32(X)
        self.classes_, y_enc = np.unique(np.asarray(y), return_inverse=True)
        k = len(self.classes_)
        w = np.ones(len(y_enc)) if sample_weight is None else np.asarray(sample_weight, dtype=np.float64)
        if self.class_weight == "balanced":
            # Веса классов считаются по взвешенным частотам — для бутстрэп-выборки это вариант balanced_subsample
            w = w * (w.sum() / (k * np.bincount(y_enc, weights=w, minlength=k)))[y_enc]
        self._build(X, np.eye(k)[y_enc] * w[:, None], w)
        return self

    def _impurity(self, counts, total):
        # W·H: Джини W·(1 - Σp²) или энтропия -W·Σp·log2(p), где p = counts / W
        total = np.asarray(total)[..., None]
        with np.errstate(divide="ignore", invalid="ignore"):
            p = np.where(total > 0, counts / total, 0)
            if self.criterion == "gini":
                h = 1 - (p ** 2).sum(axis=-1)
            else:
                h = -np.where(p > 0, p * np.log2(p), 0).sum(axis=-1)
        return total[..., 0] * h

    def _leaf_value(self, counts, total):
        return counts / total

    def predict_proba(self, X):
        return self.value_[self._apply(X)]

    def predict(self, X):
        return self.classes_[np.argmax(self.predict_proba(X), axis=1)]


class MyDecisionTreeRegressor(RegressorMixin, MyDecisionTreeBase):
    def __init__(self, criterion="squared_error", max_depth=None, min_samples_split=2, min_samples_leaf=1, ccp_alpha=0.0,
                 max_features=None, random_state=None):
        super().__init__(criterion, max_depth, min_samples_split, min_samples_leaf, ccp_alpha, max_features, random_state)

    def fit(self, X, y, sample_weight=None):
        X = as_float32(X)
        y = np.asarray(y, dtype=np.float64)
        w = np.ones(len(y)) if sample_weight is None else np.asarray(sample_weight, dtype=np.float64)
        self._build(X, np.column_stack([w * y, w * y ** 2]), w)
        return self

    def _impurity(self, stats, n):
        # Взвешенная сумма квадратов отклонений от среднего: Σw·y² - (Σw·y)²/W
        n = np.asarray(n)
        with np.errstate(divide="ignore", invalid="ignore"):
            return np.where(n > 0, stats[..., 1] - stats[..., 0] ** 2 / n, 0)

    def _leaf_value(self, stats, n):
        return stats[0] / n

    def predict(self, X):
        return self.value_[self._apply(X)]
