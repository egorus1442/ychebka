import math
import os

import matplotlib.pyplot as plt
import numpy as np


A = 1.0
T = 0.1  # при t > 0.1 решение почти нулевое
N, TAU = 20, 0.001  # основная сетка, sigma = 0.4
SLICES = (0.01, 0.025, 0.05, 0.1)
METHODS = {"Явная": 0.0, "Неявная": 1.0, "Кранк-Николсон": 0.5}


# аналитическое решение
def exact(x, t):
    return math.exp(-4 * math.pi**2 * A * t) * math.sin(2 * math.pi * x)


# прогонка для системы a*u[i-1] + b*u[i] + c*u[i+1] = d[i]
def sweep(a, b, c, d):
    p, q = [-c / b], [d[0] / b]
    for i in range(1, len(d)):  # прямой ход
        den = b + a * p[-1]
        p.append(-c / den)
        q.append((d[i] - a * q[-1]) / den)
    u = [q[-1]]
    for i in range(len(d) - 2, -1, -1):  # обратный ход
        u.insert(0, p[i] * u[0] + q[i])
    return u


# взвешенная схема: theta=0 явная, theta=1 неявная, theta=0.5 Кранк-Николсон
def solve(theta, n=N, tau=TAU):
    h = 1 / n
    s = A * tau / h**2
    x = [j * h for j in range(n + 1)] # массив узлов сетки
    u = [[0.0] + [math.sin(2 * math.pi * xj) for xj in x[1:-1]] + [0.0]] # начальный слой сетки
    for _ in range(round(T / tau)):
        v = u[-1]
        d = [v[j] + (1 - theta) * s * (v[j + 1] - 2 * v[j] + v[j - 1]) for j in range(1, n)]
        u.append([0.0] + sweep(-theta * s, 1 + 2 * theta * s, -theta * s, d) + [0.0])
    return x, u


# max|u - U| на слое k
def error(x, u, k, tau=TAU):
    return max(abs(u[k][j] - exact(x[j], k * tau)) for j in range(len(x)))


def main():
    os.makedirs("results", exist_ok=True)
    solutions = {name: solve(theta) for name, theta in METHODS.items()}

    # 1) поверхность u(x, t) (Кранк-Николсон)
    x, u = solutions["Кранк-Николсон"]
    t = [k * TAU for k in range(len(u))]
    axis = plt.figure(figsize=(8, 6)).add_subplot(projection="3d")
    axis.plot_surface(*np.meshgrid(x, t), np.array(u), cmap="viridis")
    axis.set(title="u(x, t), Кранк-Николсон", xlabel="x", ylabel="t", zlabel="u")
    plt.savefig("results/surface.png", dpi=160)
    plt.close()

    # 2) четыре среза с погрешностью каждой схемы в легенде
    figure, axes = plt.subplots(2, 2, figsize=(12, 8))
    for axis, time in zip(axes.flat, SLICES):
        k = round(time / TAU)
        dense = [j / 200 for j in range(201)]
        axis.plot(dense, [exact(p, time) for p in dense], "k", label="Аналитическое")
        for name, (x, u) in solutions.items():
            axis.plot(x, u[k], "o--", ms=3, label=f"{name}, max|u-U| = {error(x, u, k):.1e}")
        axis.set(title=f"t = {time}", xlabel="x", ylabel="u")
        axis.grid()
        axis.legend(fontsize=8)
    figure.tight_layout()
    figure.savefig("results/slices.png", dpi=160)
    plt.close(figure)

    # погрешность в моменты SLICES на основной сетке
    print(f"Таблица 1. Погрешность max|u-U| в моменты t (h = {1 / N}, tau = {TAU})\n{'t':>6}" + "".join(f"{name:>16}" for name in METHODS))
    for time in SLICES:
        print(f"{time:>6}" + "".join(f"{error(x, u, round(time / TAU)):>16.3e}" for x, u in solutions.values()))
    print()

    # 3) таблица max|u-U| по всем слоям t ∈ [0, T] для разных h и tau
    print(f"Таблица 2. Максимальная по времени погрешность max|u-U| при разных h и tau\n{'h':>6} {'tau':>7} {'sigma':>6}" + "".join(f"{name:>16}" for name in METHODS))
    for n in (10, 20, 40):
        for tau in (0.001, 0.0005, 0.0001):
            sigma = A * tau * n**2
            row = f"{1 / n:>6} {tau:>7} {sigma:>6.2f}"
            for theta in METHODS.values():
                if theta == 0 and sigma > 0.5:
                    row += f"{'неустойчива':>16}"
                    continue
                x, u = solve(theta, n, tau)
                row += f"{max(error(x, u, k, tau) for k in range(len(u))):>16.3e}"
            print(row)


if __name__ == "__main__":
    main()
