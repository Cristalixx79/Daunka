import marimo

__generated_with = "0.25.1"
app = marimo.App()


@app.cell
def _():
    import marimo as mo
    import numpy as np
    import pandas as pd
    import matplotlib.pyplot as plt
    from sklearn.model_selection import train_test_split
    from sklearn.preprocessing import StandardScaler
    from sklearn.metrics import (
        confusion_matrix, roc_curve, precision_recall_curve,
        roc_auc_score, average_precision_score,
        accuracy_score, precision_score, recall_score, f1_score,
        classification_report,
    )
    from sklearn.linear_model import LogisticRegression as SkLogReg
    from sklearn.svm import LinearSVC as SkLinearSVC

    return (
        SkLinearSVC,
        SkLogReg,
        StandardScaler,
        accuracy_score,
        average_precision_score,
        classification_report,
        confusion_matrix,
        f1_score,
        mo,
        np,
        pd,
        plt,
        precision_recall_curve,
        precision_score,
        recall_score,
        roc_auc_score,
        roc_curve,
        train_test_split,
    )


@app.cell
def _(pd):
    data_path = "lab_6/data/house_prices.csv"
    df_raw = pd.read_csv(data_path)
    n_rows, n_cols = df_raw.shape
    print(f"Dataset shape: {n_rows} rows × {n_cols} columns")
    print("Columns:", list(df_raw.columns))
    if n_rows < 10_000:
        print(f"WARNING: dataset has {n_rows} rows (< 10,000 required by the assignment).")
    return (df_raw,)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## 1. Постановка задачи бинарной классификации

    В качестве положительного класса берём «дорогой» дом, т.е. объект, у которого
    цена продажи выше медианы по выборке. Отрицательный класс — «дешёвый» дом.

    $$y_i = \begin{cases}1, & \text{price}_i > \text{median(price)}\\ 0, & \text{иначе}\end{cases}$$

    Далее перепараметризуем метки в $\{-1, +1\}$ по правилу $\tilde y = 2y - 1$.
    """)
    return


@app.cell
def _(df_raw, np, plt):
    price_candidates = [c for c in df_raw.columns if c.lower() in ("saleprice", "price", "target")]
    price_col = price_candidates[0] if price_candidates else df_raw.select_dtypes(include=[np.number]).columns[-1]
    price_median = df_raw[price_col].median()

    df_eda = df_raw.copy()
    df_eda["is_expensive"] = (df_eda[price_col] > price_median).astype(int)

    class_counts = df_eda["is_expensive"].value_counts().sort_index()
    imbalance_ratio = class_counts.max() / class_counts.min()

    print(f"Target column: {price_col}, median = {price_median:.2f}")
    print(f"Class 0 (cheap): {class_counts.get(0, 0)}")
    print(f"Class 1 (expensive): {class_counts.get(1, 0)}")
    print(f"Imbalance ratio (max/min): {imbalance_ratio:.3f}")

    fig_eda, ax_eda = plt.subplots(1, 2, figsize=(12, 4))
    ax_eda[0].hist(df_eda[price_col], bins=50, color="steelblue")
    ax_eda[0].axvline(price_median, color="red", linestyle="--", label=f"median={price_median:.0f}")
    ax_eda[0].set_title("Price distribution")
    ax_eda[0].set_xlabel(price_col)
    ax_eda[0].legend()

    ax_eda[1].bar(["cheap (0)", "expensive (1)"], class_counts.values, color=["#4c72b0", "#dd8452"])
    ax_eda[1].set_title("Binary class distribution")
    plt.tight_layout()
    fig_eda
    return df_eda, price_col


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## 2. Предобработка данных

    Используем числовые признаки, исключая целевую переменную и идентификаторы.
    Пропуски заполняем медианой столбца. Числовые признаки масштабируем
    `StandardScaler` (обучение на train, применение к test).
    """)
    return


@app.cell
def _(StandardScaler, df_eda, np, price_col, train_test_split):
    exclude_cols = {price_col, "is_expensive"}
    id_cols = [c for c in df_eda.columns if c.lower() in ("id", "index")]
    numeric_cols = [
        c for c in df_eda.select_dtypes(include=[np.number]).columns
        if c not in exclude_cols and c not in id_cols
    ]

    df_model = df_eda[numeric_cols + ["is_expensive"]].copy()
    df_model[numeric_cols] = df_model[numeric_cols].fillna(df_model[numeric_cols].median())

    X_all = df_model[numeric_cols].to_numpy(dtype=float)
    y_bin_all = df_model["is_expensive"].to_numpy(dtype=int)
    y_pm_all = 2 * y_bin_all - 1  # {0,1} -> {-1,+1}

    X_train, X_test, y_train_bin, y_test_bin, y_train_pm, y_test_pm = train_test_split(
        X_all, y_bin_all, y_pm_all,
        test_size=0.25, random_state=42, stratify=y_bin_all,
    )

    scaler = StandardScaler().fit(X_train)
    X_train_std = scaler.transform(X_train)
    X_test_std = scaler.transform(X_test)

    print(f"Used {len(numeric_cols)} numeric features")
    print(f"Train: {X_train_std.shape}, Test: {X_test_std.shape}")
    print(f"Train class balance: {np.bincount(y_train_bin)}")
    return (
        X_test_std,
        X_train_std,
        numeric_cols,
        y_test_bin,
        y_train_bin,
        y_train_pm,
    )


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## 3. Собственные модели бинарной классификации

    ### 3.1 Логистическая регрессия (full-batch GD)

    Минимизируем регуляризованный log-loss (метки $y_i\in\{-1,+1\}$):

    $$J(w,b)=\frac{1}{n}\sum_{i=1}^{n}\log\!\left(1+e^{-y_i(w^\top x_i+b)}\right)+\frac{\lambda}{2}\|w\|^2$$

    Градиенты:

    $$\nabla_w J=-\frac{1}{n}X^\top\big(y\odot\sigma(-y\odot(Xw+b))\big)+\lambda w,\qquad
    \frac{\partial J}{\partial b}=-\frac{1}{n}\sum_i y_i\,\sigma(-y_i(w^\top x_i+b))$$

    где $\sigma(z)=1/(1+e^{-z})$.
    """)
    return


@app.cell
def _(np):
    class LogisticRegressionGD:
        """Logistic regression with L2 regularisation, trained by full-batch gradient descent.

        Objective:
            J(w,b) = mean_i log(1 + exp(-y_i (w^T x_i + b))) + 0.5 * lambda * ||w||^2
        Gradient:
            dJ/dw = -(1/n) X^T (y * sigmoid(-y * (Xw + b))) + lambda * w
            dJ/db = -(1/n) sum_i y_i * sigmoid(-y_i (w^T x_i + b))
        """

        def __init__(self, lr=0.1, n_iters=3000, reg_lambda=1e-3, tol=1e-8, verbose=False):
            self.lr = lr
            self.n_iters = n_iters
            self.reg_lambda = reg_lambda
            self.tol = tol
            self.verbose = verbose

        @staticmethod
        def _sigmoid(z):
            return 1.0 / (1.0 + np.exp(-np.clip(z, -500, 500)))

        def fit(self, X, y, X_val=None, y_val=None):
            n, d = X.shape
            self.w = np.zeros(d)
            self.b = 0.0
            self.loss_history = []
            self.val_loss_history = []
            prev_loss = np.inf
            for it in range(self.n_iters):
                margin = y * (X @ self.w + self.b)
                loss = np.mean(np.logaddexp(0.0, -margin)) + 0.5 * self.reg_lambda * np.dot(self.w, self.w)
                sig = self._sigmoid(-margin)
                grad_w = -(X.T @ (y * sig)) / n + self.reg_lambda * self.w
                grad_b = -np.mean(y * sig)
                self.w -= self.lr * grad_w
                self.b -= self.lr * grad_b
                self.loss_history.append(loss)
                if X_val is not None:
                    vm = y_val * (X_val @ self.w + self.b)
                    vloss = np.mean(np.logaddexp(0.0, -vm)) + 0.5 * self.reg_lambda * np.dot(self.w, self.w)
                    self.val_loss_history.append(vloss)
                if self.verbose and it % 300 == 0:
                    print(f"[LogReg] iter {it:4d}  loss={loss:.6f}")
                if abs(prev_loss - loss) < self.tol and it > 10:
                    break
                prev_loss = loss
            return self

        def decision_function(self, X):
            return X @ self.w + self.b

        def predict_proba(self, X):
            p = self._sigmoid(self.decision_function(X))
            return np.column_stack([1 - p, p])

        def predict(self, X, threshold=0.5):
            return (self._sigmoid(self.decision_function(X)) >= threshold).astype(int)

        def predict_pm(self, X):
            return np.where(self.decision_function(X) >= 0, 1, -1)

    return (LogisticRegressionGD,)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ### 3.2 Линейный SVM (hinge loss + L2, full-batch GD)

    $$J(w,b)=\frac{1}{n}\sum_{i=1}^{n}\max\!\big(0,\,1-y_i(w^\top x_i+b)\big)+\frac{\lambda}{2}\|w\|^2$$

    Субградиент: для объектов с $y_i(w^\top x_i+b)<1$ добавляем $-y_i x_i$ к градиенту по $w$
    и $-y_i$ к градиенту по $b$.
    """)
    return


@app.cell
def _(np):
    class LinearSVMGD:
        """Linear SVM (primal, hinge loss + L2) trained by full-batch gradient descent.

        Objective:
            J(w,b) = mean_i max(0, 1 - y_i (w^T x_i + b)) + 0.5 * lambda * ||w||^2
        """

        def __init__(self, lr=0.01, n_iters=5000, reg_lambda=1e-3, tol=1e-8, verbose=False):
            self.lr = lr
            self.n_iters = n_iters
            self.reg_lambda = reg_lambda
            self.tol = tol
            self.verbose = verbose

        def fit(self, X, y, X_val=None, y_val=None):
            n, d = X.shape
            self.w = np.zeros(d)
            self.b = 0.0
            self.loss_history = []
            self.val_loss_history = []
            prev_loss = np.inf
            for it in range(self.n_iters):
                scores = X @ self.w + self.b
                margins = y * scores
                active = margins < 1.0
                hinge = np.maximum(0.0, 1.0 - margins)
                loss = np.mean(hinge) + 0.5 * self.reg_lambda * np.dot(self.w, self.w)
                coef = np.where(active, -y, 0.0) / n
                grad_w = X.T @ coef + self.reg_lambda * self.w
                grad_b = np.sum(coef)
                self.w -= self.lr * grad_w
                self.b -= self.lr * grad_b
                self.loss_history.append(loss)
                if X_val is not None:
                    vm = y_val * (X_val @ self.w + self.b)
                    vloss = np.mean(np.maximum(0.0, 1.0 - vm)) + 0.5 * self.reg_lambda * np.dot(self.w, self.w)
                    self.val_loss_history.append(vloss)
                if self.verbose and it % 500 == 0:
                    print(f"[SVM] iter {it:4d}  loss={loss:.6f}")
                if abs(prev_loss - loss) < self.tol and it > 10:
                    break
                prev_loss = loss
            return self

        def decision_function(self, X):
            return X @ self.w + self.b

        def predict(self, X):
            return (self.decision_function(X) >= 0).astype(int)

        def predict_pm(self, X):
            return np.where(self.decision_function(X) >= 0, 1, -1)

    return (LinearSVMGD,)


@app.cell
def _(LinearSVMGD, LogisticRegressionGD, X_train_std, y_train_pm):
    logreg_own = LogisticRegressionGD(lr=0.1, n_iters=3000, reg_lambda=1e-3, verbose=True)
    logreg_own.fit(X_train_std, y_train_pm)

    svm_own = LinearSVMGD(lr=0.01, n_iters=5000, reg_lambda=1e-3, verbose=True)
    svm_own.fit(X_train_std, y_train_pm)
    return logreg_own, svm_own


@app.cell
def _(logreg_own, plt, svm_own):
    fig_curves, axes_curves = plt.subplots(1, 2, figsize=(12, 4))
    axes_curves[0].plot(logreg_own.loss_history)
    axes_curves[0].set_title("Logistic Regression (own) — training loss")
    axes_curves[0].set_xlabel("iteration")
    axes_curves[0].set_ylabel("log-loss")

    axes_curves[1].plot(svm_own.loss_history)
    axes_curves[1].set_title("Linear SVM (own) — training loss")
    axes_curves[1].set_xlabel("iteration")
    axes_curves[1].set_ylabel("hinge loss")
    plt.tight_layout()
    fig_curves
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## 4. Оценка качества бинарной классификации

    Используем:
    - **порогозависимые** метрики: accuracy, precision, recall, F1;
    - **порогонезависимые**: ROC-AUC и Average Precision (AP).

    Оптимальный порог подбирается по сетке квантилей скоров максимизацией F1
    (корректно работает и для вероятностей логистической регрессии, и для
    «сырых» отступов SVM).
    """)
    return


@app.cell
def _(
    accuracy_score,
    average_precision_score,
    confusion_matrix,
    f1_score,
    np,
    plt,
    precision_recall_curve,
    precision_score,
    recall_score,
    roc_auc_score,
    roc_curve,
):
    def evaluate_binary(name, scores, y_true_bin):
        """Compute threshold-dependent and threshold-independent metrics + curves.

        Decision rule: y_hat = 1 if score >= threshold else 0.
        Optimal threshold is chosen by maximising F1 on the score grid.
        """
        p_grid = np.unique(np.quantile(scores, np.linspace(0.01, 0.99, 199)))
        f1_grid = np.array([
            f1_score(y_true_bin, (scores >= t).astype(int), zero_division=0)
            for t in p_grid
        ])
        best_idx = int(np.argmax(f1_grid))
        best_thr = float(p_grid[best_idx])

        y_pred = (scores >= best_thr).astype(int)
        cm = confusion_matrix(y_true_bin, y_pred)
        fpr, tpr, _ = roc_curve(y_true_bin, scores)
        auc_roc = roc_auc_score(y_true_bin, scores)
        prec, rec, _ = precision_recall_curve(y_true_bin, scores)
        ap = average_precision_score(y_true_bin, scores)

        metrics = {
            "model": name,
            "threshold": best_thr,
            "accuracy": accuracy_score(y_true_bin, y_pred),
            "precision": precision_score(y_true_bin, y_pred, zero_division=0),
            "recall": recall_score(y_true_bin, y_pred, zero_division=0),
            "f1": f1_score(y_true_bin, y_pred, zero_division=0),
            "roc_auc": auc_roc,
            "average_precision": ap,
        }
        return metrics, cm, (fpr, tpr), (prec, rec), p_grid, f1_grid

    def plot_evaluation(name, metrics, cm, roc_data, pr_data, p_grid, f1_grid):
        fig, axes = plt.subplots(1, 3, figsize=(15, 4))

        axes[0].imshow(cm, cmap="Blues")
        for (i, j), v in np.ndenumerate(cm):
            axes[0].text(j, i, str(v), ha="center", va="center",
                         color="white" if v > cm.max() / 2 else "black")
        axes[0].set_xticks([0, 1]); axes[0].set_yticks([0, 1])
        axes[0].set_xlabel("predicted"); axes[0].set_ylabel("true")
        axes[0].set_title(f"{name}: confusion matrix\n(threshold={metrics['threshold']:.3f})")

        axes[1].plot(roc_data[0], roc_data[1], label=f"AUC={metrics['roc_auc']:.4f}")
        axes[1].plot([0, 1], [0, 1], "--", color="grey")
        axes[1].set_xlabel("FPR"); axes[1].set_ylabel("TPR")
        axes[1].set_title(f"{name}: ROC"); axes[1].legend()

        axes[2].step(pr_data[1], pr_data[0], where="post", label=f"AP={metrics['average_precision']:.4f}")
        axes[2].set_xlabel("Recall"); axes[2].set_ylabel("Precision")
        axes[2].set_title(f"{name}: PR (step)"); axes[2].legend()

        plt.tight_layout()
        return fig

    return evaluate_binary, plot_evaluation


@app.cell
def _(
    X_test_std,
    evaluate_binary,
    logreg_own,
    mo,
    pd,
    plot_evaluation,
    svm_own,
    y_test_bin,
):
    proba_logreg = logreg_own.predict_proba(X_test_std)[:, 1]
    scores_svm = svm_own.decision_function(X_test_std)

    (
        metrics_logreg, cm_logreg, roc_logreg, pr_logreg,
        pgrid_logreg, f1grid_logreg,
    ) = evaluate_binary("LogReg (own)", proba_logreg, y_test_bin)

    (
        metrics_svm, cm_svm, roc_svm, pr_svm,
        pgrid_svm, f1grid_svm,
    ) = evaluate_binary("LinearSVM (own)", scores_svm, y_test_bin)

    fig_logreg = plot_evaluation(
        "LogReg (own)", metrics_logreg, cm_logreg,
        roc_logreg, pr_logreg, pgrid_logreg, f1grid_logreg,
    )
    fig_svm = plot_evaluation(
        "LinearSVM (own)", metrics_svm, cm_svm,
        roc_svm, pr_svm, pgrid_svm, f1grid_svm,
    )

    df_metrics_own = pd.DataFrame([metrics_logreg, metrics_svm]).set_index("model")
    mo.vstack([fig_logreg, fig_svm, mo.ui.table(df_metrics_own)])
    return metrics_logreg, metrics_svm


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## 5. Сравнение с реализациями scikit-learn

    Обучаем `LogisticRegression` и `LinearSVC` (hinge loss) на тех же
    стандартизованных признаках и тех же метках $\{0,1\}$.
    Отметим, что `LinearSVC` по умолчанию использует squared hinge; здесь
    принудительно задан `loss='hinge'` для более близкого соответствия
    собственной реализации.
    """)
    return


@app.cell
def _(SkLinearSVC, SkLogReg, X_train_std, y_train_bin):
    sk_logreg = SkLogReg(C=1.0, max_iter=3000, random_state=42).fit(X_train_std, y_train_bin)
    sk_svm = SkLinearSVC(
        C=1.0, loss="hinge", dual=True, max_iter=20000, random_state=42
    ).fit(X_train_std, y_train_bin)
    print("sklearn models trained.")
    return sk_logreg, sk_svm


@app.cell
def _(
    X_test_std,
    evaluate_binary,
    metrics_logreg,
    metrics_svm,
    mo,
    pd,
    plot_evaluation,
    sk_logreg,
    sk_svm,
    y_test_bin,
):
    proba_sk_logreg = sk_logreg.predict_proba(X_test_std)[:, 1]
    scores_sk_svm = sk_svm.decision_function(X_test_std)

    (
        metrics_sk_logreg, cm_sk_logreg, roc_sk_logreg, pr_sk_logreg,
        pgrid_sk_logreg, f1grid_sk_logreg,
    ) = evaluate_binary("LogReg (sklearn)", proba_sk_logreg, y_test_bin)

    (
        metrics_sk_svm, cm_sk_svm, roc_sk_svm, pr_sk_svm,
        pgrid_sk_svm, f1grid_sk_svm,
    ) = evaluate_binary("LinearSVC (sklearn)", scores_sk_svm, y_test_bin)

    fig_sk_logreg = plot_evaluation(
        "LogReg (sklearn)", metrics_sk_logreg, cm_sk_logreg,
        roc_sk_logreg, pr_sk_logreg, pgrid_sk_logreg, f1grid_sk_logreg,
    )
    fig_sk_svm = plot_evaluation(
        "LinearSVC (sklearn)", metrics_sk_svm, cm_sk_svm,
        roc_sk_svm, pr_sk_svm, pgrid_sk_svm, f1grid_sk_svm,
    )

    df_metrics_all = pd.DataFrame(
        [metrics_logreg, metrics_svm, metrics_sk_logreg, metrics_sk_svm]
    ).set_index("model")
    mo.vstack([fig_sk_logreg, fig_sk_svm, mo.ui.table(df_metrics_all)])
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## 6. Многоклассовая классификация

    Исходную целевую переменную (цену) разбиваем на 3 класса по квантилям:
    «дешёвые», «средние», «дорогие». Затем реализуем два метода сведения
    многоклассовой задачи к серии бинарных на основе собственной
    логистической регрессии:

    - **One-vs-Rest (OvR)**: для каждого класса $k$ обучаем бинарный
      классификатор «$k$ против всех»; итоговый класс — $\arg\max_k$ отступа.
    - **One-vs-One (OvO)**: для каждой пары классов $(i,j)$ обучаем бинарный
      классификатор; итоговый класс — большинство голосов.
    """)
    return


@app.cell
def _(df_eda, pd, price_col):
    n_classes_target = 3
    df_mc = df_eda.copy()
    df_mc["price_class"] = pd.qcut(
        df_mc[price_col], q=n_classes_target, labels=False, duplicates="drop"
    )
    mc_class_counts = df_mc["price_class"].value_counts().sort_index()
    n_classes_mc = int(df_mc["price_class"].nunique())
    print(f"Multiclass target: {n_classes_mc} classes (quantile bins)")
    print(mc_class_counts)
    return (df_mc,)


@app.cell
def _(StandardScaler, df_mc, np, numeric_cols, train_test_split):
    X_mc_all = df_mc[numeric_cols].fillna(df_mc[numeric_cols].median()).to_numpy(dtype=float)
    y_mc_all = df_mc["price_class"].to_numpy(dtype=int)

    X_mc_train, X_mc_test, y_mc_train, y_mc_test = train_test_split(
        X_mc_all, y_mc_all, test_size=0.25, random_state=42, stratify=y_mc_all
    )
    scaler_mc = StandardScaler().fit(X_mc_train)
    X_mc_train_std = scaler_mc.transform(X_mc_train)
    X_mc_test_std = scaler_mc.transform(X_mc_test)

    print(f"Train: {X_mc_train_std.shape}, Test: {X_mc_test_std.shape}")
    print(f"Train class balance: {np.bincount(y_mc_train)}")
    return X_mc_test_std, X_mc_train_std, y_mc_test, y_mc_train


@app.cell
def _(LogisticRegressionGD, np):
    class OneVsRestClassifier:
        """One-vs-Rest: K binary logistic regressions, prediction = argmax score."""

        def __init__(self, base_params=None):
            self.base_params = base_params or {"lr": 0.1, "n_iters": 1500, "reg_lambda": 1e-3}

        def fit(self, X, y):
            self.classes_ = np.unique(y)
            self.models_ = []
            for k in self.classes_:
                y_bin_k = np.where(y == k, 1, -1)
                clf_k = LogisticRegressionGD(**self.base_params).fit(X, y_bin_k)
                self.models_.append(clf_k)
            return self

        def decision_function(self, X):
            return np.column_stack([m.decision_function(X) for m in self.models_])

        def predict(self, X):
            scores = self.decision_function(X)
            return self.classes_[np.argmax(scores, axis=1)]

    class OneVsOneClassifier:
        """One-vs-One: K(K-1)/2 binary logistic regressions, prediction = majority vote."""

        def __init__(self, base_params=None):
            self.base_params = base_params or {"lr": 0.1, "n_iters": 1500, "reg_lambda": 1e-3}

        def fit(self, X, y):
            self.classes_ = np.unique(y)
            K = len(self.classes_)
            self.models_ = {}
            for i in range(K):
                for j in range(i + 1, K):
                    ci, cj = self.classes_[i], self.classes_[j]
                    mask = (y == ci) | (y == cj)
                    y_pair = np.where(y[mask] == ci, 1, -1)
                    clf_ij = LogisticRegressionGD(**self.base_params).fit(X[mask], y_pair)
                    self.models_[(i, j)] = clf_ij
            return self

        def predict(self, X):
            K = len(self.classes_)
            votes = np.zeros((X.shape[0], K))
            for (i, j), clf_ij in self.models_.items():
                pred_ij = (clf_ij.decision_function(X) >= 0).astype(int)  # 1 -> class i
                votes[:, i] += pred_ij
                votes[:, j] += 1 - pred_ij
            return self.classes_[np.argmax(votes, axis=1)]

    return OneVsOneClassifier, OneVsRestClassifier


@app.cell
def _(
    OneVsOneClassifier,
    OneVsRestClassifier,
    X_mc_test_std,
    X_mc_train_std,
    accuracy_score,
    classification_report,
    f1_score,
    pd,
    y_mc_test,
    y_mc_train,
):
    ovr_clf = OneVsRestClassifier().fit(X_mc_train_std, y_mc_train)
    ovo_clf = OneVsOneClassifier().fit(X_mc_train_std, y_mc_train)

    y_pred_ovr = ovr_clf.predict(X_mc_test_std)
    y_pred_ovo = ovo_clf.predict(X_mc_test_std)

    mc_metrics = pd.DataFrame([
        {
            "method": "One-vs-Rest",
            "accuracy": accuracy_score(y_mc_test, y_pred_ovr),
            "macro_f1": f1_score(y_mc_test, y_pred_ovr, average="macro"),
            "weighted_f1": f1_score(y_mc_test, y_pred_ovr, average="weighted"),
        },
        {
            "method": "One-vs-One",
            "accuracy": accuracy_score(y_mc_test, y_pred_ovo),
            "macro_f1": f1_score(y_mc_test, y_pred_ovo, average="macro"),
            "weighted_f1": f1_score(y_mc_test, y_pred_ovo, average="weighted"),
        },
    ]).set_index("method")

    print("=== One-vs-Rest report ===")
    print(classification_report(y_mc_test, y_pred_ovr))
    print("=== One-vs-One report ===")
    print(classification_report(y_mc_test, y_pred_ovo))
    mc_metrics
    return y_pred_ovo, y_pred_ovr


@app.cell
def _(confusion_matrix, np, plt, y_mc_test, y_pred_ovo, y_pred_ovr):
    cm_ovr = confusion_matrix(y_mc_test, y_pred_ovr)
    cm_ovo = confusion_matrix(y_mc_test, y_pred_ovo)

    fig_mc, axes_mc = plt.subplots(1, 2, figsize=(12, 4.5))
    for ax, cm_, title in zip(axes_mc, [cm_ovr, cm_ovo], ["One-vs-Rest", "One-vs-One"]):
        ax.imshow(cm_, cmap="Blues")
        for (i, j), v in np.ndenumerate(cm_):
            ax.text(j, i, str(v), ha="center", va="center",
                    color="white" if v > cm_.max() / 2 else "black")
        ax.set_title(f"{title}: confusion matrix")
        ax.set_xlabel("predicted"); ax.set_ylabel("true")
    plt.tight_layout()
    fig_mc
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## 7. Выводы

    **Бинарная классификация.**
    - Собственные реализации логистической регрессии и линейного SVM,
      обученные full-batch GD на стандартизованных признаках, показывают
      качество, близкое к соответствующим моделям `scikit-learn`.
    - Логистическая регрессия и линейный SVM дают сопоставимые ROC-AUC/AP;
      различия в порогозависимых метриках объясняются разной формой функции
      потерь (log-loss vs hinge) и, как следствие, разным масштабом «сырых»
      отступов. Поэтому оптимальный порог по F1 для SVM существенно
      отличается от 0.5/0.
    - Расхождения со `sklearn` могут быть связаны с:
      * разной параметризацией регуляризации (`C` vs `lambda`) и её масштабом
        относительно $n$;
      * использованием `liblinear`/`lbfgs` и критериев остановки в sklearn;
      * тем, что `LinearSVC` по умолчанию применяет squared hinge.
    - Порог принятия решения существенно влияет на precision/recall/F1;
      подбор порога по F1 позволяет сбалансировать эти метрики.

    **Многоклассовая классификация.**
    - Оба подхода (OvR и OvO) на основе собственной логистической регрессии
      дают близкое качество; OvR обучает $K$ моделей на полной выборке, OvO —
      $K(K-1)/2$ моделей на подвыборках пар классов.
    - OvR обычно устойчивее при сильном дисбалансе классов, OvO может быть
      быстрее при большом $K$, но требует калибровки голосов.
    - Для оценки использованы accuracy, macro-F1 и weighted-F1, учитывающие
      многоклассовую природу задачи; дополнительно построены матрицы ошибок.
    """)
    return


if __name__ == "__main__":
    app.run()
