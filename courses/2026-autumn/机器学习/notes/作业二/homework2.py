"""机器学习作业二，第1、2题：仅用 NumPy 实现核心计算。"""
import numpy as np


def linear_regression(X_train, y_train):
    x = np.asarray(X_train, dtype=float)[:, 0]
    y = np.asarray(y_train, dtype=float)
    dx = x - x.mean()
    dy = y - y.mean()
    denominator = np.sum(dx ** 2)
    if denominator <= 0:
        raise ValueError("x must have positive variance")
    w = np.sum(dx * dy) / denominator
    b = y.mean() - w * x.mean()
    return float(w), float(b)


def MSE(y_true, y_pred):
    y_true = np.asarray(y_true, dtype=float)
    y_pred = np.asarray(y_pred, dtype=float)
    return float(np.mean((y_true - y_pred) ** 2))


def evaluate(y, p, threshold):
    y = np.asarray(y)
    p = np.asarray(p, dtype=float)
    positive = y == 1
    pred = p >= threshold
    TP = int(np.sum(positive & pred))
    FP = int(np.sum(~positive & pred))
    TN = int(np.sum(~positive & ~pred))
    FN = int(np.sum(positive & ~pred))
    total = TP + FP + TN + FN
    accuracy = (TP + TN) / total if total else 0.0
    precision = TP / (TP + FP) if TP + FP else 0.0
    recall = TP / (TP + FN) if TP + FN else 0.0
    return TP, FP, TN, FN, accuracy, precision, recall


if __name__ == "__main__":
    X_train = np.array([[0.], [1.], [2.], [3.]])
    y_train = np.array([1., 2., 2., 3.])
    X_test = np.array([[4.], [5.]])
    y_test = np.array([4., 4.])
    w, b = linear_regression(X_train, y_train)
    y_pred = w * X_test[:, 0] + b
    print("Q1:", w, b, y_pred, MSE(y_test, y_pred))

    y = np.array([0, 0, 0, 0, 0, 0, 0, 0, 1, 1])
    p = np.array([.05, .10, .15, .20, .25,
                  .30, .35, .55, .40, .80])
    for t in [0.5, 0.3]:
        print("Q2:", t, evaluate(y, p, t))
