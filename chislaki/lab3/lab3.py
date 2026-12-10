import os

import matplotlib.pyplot as plt
import numpy as np  # только для plot_surface


# u_xx + u_yy = 0 в квадрате [0, 1] × [0, 1]
N = 20  # основная сетка, hx = hy = 0.05
EPS = 1e-6  # итерации до max|u^(s+1) - u^s| <= EPS
OMEGA = 1.5  # параметр верхней релаксации
METHODS = {"Либман": (False, 1.0), "Зейдель": (True, 1.0), "Релаксация": (True, OMEGA)}  # (берём ли новые значения, ω)


# аналитическое решение
def exact(x, y):
    return x + y


def solve(seidel, omega, nx=N, ny=N, eps=EPS):
    # шаги и узлы сетки x_i = i·hx, y_j = j·hy
    hx, hy = 1 / nx, 1 / ny
    x, y = [i * hx for i in range(nx + 1)], [j * hy for j in range(ny + 1)]
    # u[i][j] ≈ u(x_i, y_j); внутри начальное приближение — нули
    u = [[0.0] * (ny + 1) for _ in x]
    # граничные условия Дирихле
    for i in range(nx + 1):
        u[i][0], u[i][ny] = x[i], 1 + x[i]  # u(x, 0) = x, u(x, 1) = 1 + x
    for j in range(ny + 1):
        u[0][j], u[nx][j] = y[j], 1 + y[j]  # u(0, y) = y, u(1, y) = 1 + y
    # из (u[i-1] - 2u + u[i+1])/hx² + (u[j-1] - 2u + u[j+1])/hy² = 0 выражаем u[i][j]
    cx, cy = hy**2 / (2 * (hx**2 + hy**2)), hx**2 / (2 * (hx**2 + hy**2))
    history = []  # max|u - U| после каждой итерации
    while True:
        old = [row[:] for row in u]
        # Либман берёт соседей только со старой итерации, Зейдель и релаксация — уже обновлённые
        src = u if seidel else old
        for i in range(1, nx):
            for j in range(1, ny):
                new = cx * (src[i - 1][j] + src[i + 1][j]) + cy * (src[i][j - 1] + src[i][j + 1])
                # ω = 1 — обычный шаг, ω > 1 — шаг с «перелётом» (верхняя релаксация)
                u[i][j] = old[i][j] + omega * (new - old[i][j])
        history.append(error(x, y, u))
        if max(abs(u[i][j] - old[i][j]) for i in range(nx + 1) for j in range(ny + 1)) <= eps:
            return x, y, u, history


# max|u - U| по всем узлам
def error(x, y, u):
    return max(abs(u[i][j] - exact(x[i], y[j])) for i in range(len(x)) for j in range(len(y)))


def main():
    os.makedirs("results", exist_ok=True)
    solutions = {name: solve(*params) for name, params in METHODS.items()}

    # 1) поверхность u(x, y) (метод Зейделя)
    x, y, u, _ = solutions["Зейдель"]
    axis = plt.figure(figsize=(8, 6)).add_subplot(projection="3d")
    axis.plot_surface(*np.meshgrid(x, y, indexing="ij"), np.array(u), cmap="viridis")
    axis.set(title="u(x, y), метод Зейделя", xlabel="x", ylabel="y", zlabel="u")
    plt.savefig("results/surface.png", dpi=160)
    plt.close()

    # 2) погрешность в зависимости от номера итерации
    for name, (*_, history) in solutions.items():
        plt.semilogy(range(1, len(history) + 1), history, label=f"{name}: {len(history)} итераций")
    plt.title(f"Сходимость итераций, hx = hy = 1/{N}")
    plt.xlabel("номер итерации")
    plt.ylabel("max|u - U|")
    plt.grid()
    plt.legend()
    plt.savefig("results/convergence.png", dpi=160)
    plt.close()

    # 3) число итераций и погрешность на основной сетке
    print(f"Таблица 1. Основная сетка hx = hy = 1/{N}, eps = {EPS}, ω = {OMEGA}\n{'метод':>12}{'итераций':>10}{'max|u-U|':>12}")
    for name, (*_, history) in solutions.items():
        print(f"{name:>12}{len(history):>10}{history[-1]:>12.3e}")

    # 4) зависимость от hx и hy
    print(f"\nТаблица 2. Погрешность max|u-U| и число итераций при разных hx, hy\n{'hx':>7}{'hy':>7}" + "".join(f"{name:>22}" for name in METHODS))
    for nx in (10, 20, 40):
        for ny in (10, 20, 40):
            row = f"{1 / nx:>7.4f}{1 / ny:>7.4f}"
            for params in METHODS.values():
                history = solve(*params, nx, ny)[3]
                row += f"{history[-1]:>12.3e} ({len(history):>5})"
            print(row)


if __name__ == "__main__":
    main()
