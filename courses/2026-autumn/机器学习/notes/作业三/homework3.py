"""作业三实验。运行：python homework3.py；结果写入本文件旁的 results/ 和 figures/。"""
from pathlib import Path
import csv
import json
import platform
import warnings

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import sklearn
from sklearn.datasets import load_iris, make_moons
from sklearn.metrics import accuracy_score, precision_recall_fscore_support
from sklearn.model_selection import train_test_split
from sklearn.neural_network import MLPClassifier
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC
from sklearn.tree import DecisionTreeClassifier

ROOT = Path(__file__).resolve().parent
FIG = ROOT / "figures"
RES = ROOT / "results"
SEED = 42


# BEGIN_NUMPY_NETWORK
class NeuralNetwork:
    """单隐藏层网络：只用 NumPy 计算前向、交叉熵、梯度和更新。"""
    def __init__(self, hidden=8, seed=SEED):
        rng = np.random.default_rng(seed)
        a1, a2 = np.sqrt(6 / (4 + hidden)), np.sqrt(6 / (hidden + 3))
        self.W1 = rng.uniform(-a1, a1, (4, hidden))
        self.b1 = np.zeros((1, hidden))
        self.W2 = rng.uniform(-a2, a2, (hidden, 3))
        self.b2 = np.zeros((1, 3))

    def forward(self, X):
        z1 = X @ self.W1 + self.b1
        h = np.maximum(0, z1)
        z2 = h @ self.W2 + self.b2
        shifted = z2 - z2.max(axis=1, keepdims=True)
        logp = shifted - np.log(np.exp(shifted).sum(axis=1, keepdims=True))
        return z1, h, logp, np.exp(logp)

    def loss_grad(self, X, Y):
        z1, h, logp, p = self.forward(X)
        loss = -np.sum(Y * logp) / len(X)
        d2 = (p - Y) / len(X)
        gW2, gb2 = h.T @ d2, d2.sum(axis=0, keepdims=True)
        d1 = (d2 @ self.W2.T) * (z1 > 0)
        gW1, gb1 = X.T @ d1, d1.sum(axis=0, keepdims=True)
        return loss, (gW1, gb1, gW2, gb2)

    def measure(self, X, Y):
        _, _, logp, p = self.forward(X)
        assert np.isfinite(logp).all() and np.allclose(p.sum(axis=1), 1)
        return float(-np.sum(Y * logp) / len(X)), float(
            np.mean(p.argmax(axis=1) == Y.argmax(axis=1)))

    def fit(self, X, Y, lr=0.1, epochs=200, batch_size=16):
        # 每次实验使用独立的相同洗牌种子，排除批次顺序差异。
        rng = np.random.default_rng(SEED + 1)
        history = []
        for epoch in range(1, epochs + 1):
            order = rng.permutation(len(X))
            for start in range(0, len(X), batch_size):
                ix = order[start:start + batch_size]
                _, grads = self.loss_grad(X[ix], Y[ix])
                for param, grad in zip((self.W1, self.b1, self.W2, self.b2), grads):
                    param -= lr * grad
            loss, acc = self.measure(X, Y)
            history.append((epoch, loss, acc))
        return np.asarray(history)
# END_NUMPY_NETWORK


def save_csv(name, rows):
    with (RES / name).open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def save_figure(fig, name):
    fig.tight_layout()
    fig.savefig(FIG / f"{name}.pdf", bbox_inches="tight")
    fig.savefig(FIG / f"{name}.png", dpi=180, bbox_inches="tight")
    plt.close(fig)


# BEGIN_IRIS_EXPERIMENT
def iris_experiment():
    X, y = load_iris(return_X_y=True)
    train, test = train_test_split(np.arange(len(y)), test_size=0.2,
                                  stratify=y, random_state=SEED)
    scaler = StandardScaler().fit(X[train])
    Xtr, Xte = scaler.transform(X[train]), scaler.transform(X[test])
    Ytr, Yte = np.eye(3)[y[train]], np.eye(3)[y[test]]
    # 基础设置 (8, 0.1) 只运行一次，两组比较共五个不同配置。
    settings = [(4, 0.1), (8, 0.1), (16, 0.1), (8, 0.01), (8, 1.0)]
    rows, histories = [], {}
    for hidden, lr in settings:
        net = NeuralNetwork(hidden, SEED)
        history = net.fit(Xtr, Ytr, lr=lr, epochs=200, batch_size=16)
        train_loss, train_acc = net.measure(Xtr, Ytr)
        test_loss, test_acc = net.measure(Xte, Yte)
        row = dict(hidden=hidden, lr=lr, parameters=hidden * 8 + 3,
                   train_loss=train_loss, train_accuracy=train_acc,
                   test_loss=test_loss, test_accuracy=test_acc)
        rows.append(row)
        histories[(hidden, lr)] = history
        tag = f"h{hidden}_lr{lr:g}"
        save_csv(f"iris_history_{tag}.csv", [dict(epoch=int(e), loss=l, accuracy=a)
                                             for e, l, a in history])
        np.savez(RES / f"iris_weights_{tag}.npz", W1=net.W1, b1=net.b1,
                 W2=net.W2, b2=net.b2, predictions=net.forward(Xte)[3].argmax(1))
    for name, configs, label in [
        ("iris_width", settings[:3], lambda h, lr: f"h={h}, lr={lr:g}"),
        ("iris_lr", [(8, 0.01), (8, 0.1), (8, 1.0)],
         lambda h, lr: f"h={h}, lr={lr:g}")]:
        fig, axes = plt.subplots(1, 2, figsize=(10, 3.7))
        for h, lr in configs:
            hist = histories[(h, lr)]
            axes[0].plot(hist[:, 0], hist[:, 1], label=label(h, lr))
            axes[1].plot(hist[:, 0], hist[:, 2], label=label(h, lr))
        for ax, ylabel in zip(axes, ["Training cross-entropy", "Training accuracy"]):
            ax.set(xlabel="Epoch", ylabel=ylabel)
            ax.grid(alpha=0.25)
            ax.legend(fontsize=8)
        save_figure(fig, name)
    save_csv("iris_summary.csv", rows)
    np.savez(RES / "iris_split.npz", train=train, test=test,
             mean=scaler.mean_, scale=scaler.scale_)
    return rows
# END_IRIS_EXPERIMENT


def metrics(model, Xtr, fit_y, clean_y, Xte, eval_y, name, scenario):
    pred = model.predict(Xte)
    precision, recall, f1, _ = precision_recall_fscore_support(
        eval_y, pred, average="binary", pos_label=1, zero_division=0)
    return dict(scenario=scenario, model=name,
                train_accuracy_fit=accuracy_score(fit_y, model.predict(Xtr)),
                train_accuracy_clean=accuracy_score(clean_y, model.predict(Xtr)),
                test_accuracy=accuracy_score(eval_y, pred),
                precision=precision, recall=recall, f1=f1)


def boundary(ax, model, grid, xx, yy, X, y, title):
    zz = model.predict(grid).reshape(xx.shape)
    ax.contourf(xx, yy, zz, levels=[-0.5, 0.5, 1.5], cmap="coolwarm", alpha=0.3)
    if np.unique(zz).size == 2:
        ax.contour(xx, yy, zz, levels=[0.5], colors="black", linewidths=0.7)
    ax.scatter(X[:, 0], X[:, 1], c=y, cmap="coolwarm", vmin=0, vmax=1,
               s=10, edgecolors="white", linewidths=0.15)
    ax.set(title=title, xlabel="Standardized x1", ylabel="Standardized x2")


# BEGIN_MOONS_EXPERIMENT
def moons_experiment():
    X, y = make_moons(n_samples=1000, noise=0.20, random_state=SEED)
    train, test = train_test_split(np.arange(len(y)), test_size=0.2,
                                  stratify=y, random_state=SEED)
    scaler = StandardScaler().fit(X[train])
    Xtr, Xte = scaler.transform(X[train]), scaler.transform(X[test])
    ytr, yte = y[train].copy(), y[test].copy()
    noisy_train, noisy_test = ytr.copy(), yte.copy()
    # 独立的随机数流保证训练噪声与测试噪声分别生成。
    flip_train = np.random.default_rng(SEED + 2).choice(len(ytr), len(ytr) // 5, False)
    flip_test = np.random.default_rng(SEED + 3).choice(len(yte), len(yte) // 5, False)
    noisy_train[flip_train] = 1 - noisy_train[flip_train]
    noisy_test[flip_test] = 1 - noisy_test[flip_test]
    assert len(set(train) & set(test)) == 0
    assert np.count_nonzero(ytr != noisy_train) == 160
    assert np.count_nonzero(yte != noisy_test) == 40
    np.savez(RES / "moons_data.npz", X=X, y=y, train=train, test=test,
             noisy_train=noisy_train, noisy_test=noisy_test,
             flip_train=flip_train, flip_test=flip_test,
             mean=scaler.mean_, scale=scaler.scale_)
    axis1 = np.linspace(Xtr[:, 0].min() - 0.5, Xtr[:, 0].max() + 0.5, 220)
    axis2 = np.linspace(Xtr[:, 1].min() - 0.5, Xtr[:, 1].max() + 0.5, 220)
    xx, yy = np.meshgrid(axis1, axis2)
    grid = np.c_[xx.ravel(), yy.ravel()]
    Cs, gammas = [0.1, 1, 10, 100], [0.1, 1, 10]
    grid_rows = []
    fig, axes = plt.subplots(len(Cs), len(gammas), figsize=(11, 11))
    for i, C in enumerate(Cs):
        for j, gamma in enumerate(gammas):
            model = SVC(kernel="rbf", C=C, gamma=gamma).fit(Xtr, ytr)
            tr, te = model.score(Xtr, ytr), model.score(Xte, yte)
            grid_rows.append(dict(C=C, gamma=gamma, train_accuracy=tr,
                                  test_accuracy=te, support_vectors=len(model.support_)))
            boundary(axes[i, j], model, grid, xx, yy, Xte, yte,
                     f"C={C:g}, gamma={gamma:g}\ntrain={tr:.3f}, test={te:.3f}")
    save_figure(fig, "svm_parameters")
    save_csv("svm_parameters.csv", grid_rows)
    # 在查看测试结果前固定主比较参数，网格用于观察而非挑选测试最优值。
    factories = {
        "RBF SVM": lambda: SVC(kernel="rbf", C=1, gamma=1),
        "Linear SVM": lambda: SVC(kernel="linear", C=1),
        "BP MLP": lambda: MLPClassifier(hidden_layer_sizes=(10, 10),
            activation="relu", solver="adam", learning_rate_init=0.001,
            max_iter=2000, tol=1e-6, n_iter_no_change=50, random_state=SEED),
        # 按题目提示使用 DecisionTreeClassifier，并固定深度和叶样本数。
        "Entropy tree": lambda: DecisionTreeClassifier(
            criterion="entropy", max_depth=5, min_samples_leaf=5, random_state=SEED),
    }
    fitted, rows, details, warning_log = {}, [], {}, []
    for scenario, fit_y in [("clean", ytr), ("noisy_train", noisy_train)]:
        fitted[scenario] = {}
        for name, factory in factories.items():
            model = factory()
            with warnings.catch_warnings(record=True) as captured:
                warnings.simplefilter("always")
                model.fit(Xtr, fit_y)
            warning_log.extend(f"{scenario}/{name}: {w.message}" for w in captured)
            fitted[scenario][name] = model
            rows.append(metrics(model, Xtr, fit_y, ytr, Xte, yte, name, scenario))
            if scenario == "noisy_train":
                rows.append(metrics(model, Xtr, fit_y, ytr, Xte, noisy_test,
                                    name, "noisy_train_test"))
            pred = model.predict(Xte)
            np.save(RES / f"moons_prediction_{scenario}_{name.replace(' ', '_')}.npy", pred)
            key = f"{scenario}/{name}"
            details[key] = dict(parameters=model.get_params())
            if isinstance(model, MLPClassifier):
                details[key].update(iterations=int(model.n_iter_), loss=float(model.loss_))
            if hasattr(model, "support_"):
                details[key]["support_vectors"] = len(model.support_)
            if hasattr(model, "tree_"):
                details[key].update(depth=int(model.get_depth()), leaves=int(model.get_n_leaves()))
    names = ["RBF SVM", "BP MLP", "Entropy tree"]
    fig, axes = plt.subplots(2, 3, figsize=(12, 7))
    for i, scenario in enumerate(["clean", "noisy_train"]):
        for j, name in enumerate(names):
            model = fitted[scenario][name]
            acc = model.score(Xte, yte)
            boundary(axes[i, j], model, grid, xx, yy, Xte, yte,
                     f"{name} / {scenario}\nclean test acc={acc:.3f}")
    save_figure(fig, "model_boundaries")
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.8))
    for ax, name in zip(axes, ["Linear SVM", "RBF SVM"]):
        model = fitted["clean"][name]
        boundary(ax, model, grid, xx, yy, Xte, yte,
                 f"{name}: test acc={model.score(Xte, yte):.3f}")
    save_figure(fig, "svm_kernels")
    save_csv("moons_summary.csv", rows)
    return rows, grid_rows, details, warning_log
# END_MOONS_EXPERIMENT


def main():
    FIG.mkdir(exist_ok=True)
    RES.mkdir(exist_ok=True)
    iris = iris_experiment()
    moons, grid, details, warning_log = moons_experiment()
    result = dict(seed=SEED, versions=dict(python=platform.python_version(),
        numpy=np.__version__, sklearn=sklearn.__version__, matplotlib=matplotlib.__version__),
        iris=iris, moons=moons, svm_grid=grid, model_details=details, warnings=warning_log)
    (RES / "results.json").write_text(json.dumps(result, ensure_ascii=False, indent=2),
                                      encoding="utf-8")
    print(json.dumps(dict(iris=iris, moons=moons, warnings=warning_log), indent=2))


if __name__ == "__main__":
    main()
