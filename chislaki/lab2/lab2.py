import math
import os

import matplotlib.pyplot as plt
import numpy as np  # только для plot_surface


# u_tt + D·u_t = A·u_xx + B·u_x + C·u + f(x, t)
A, B, C, D = 1.0, 1.0, -1.0, 3.0
L = math.pi
T = 1.0
N, TAU = 20, 0.01  # основная сетка, τ/h ≈ 0.06
SLICES = (0.25, 0.5, 0.75, 1.0)
METHODS = {"Крест": 0.0, "Неявная": 1.0} 
BOUNDS = (1, 2, 3)  # 1 — двухточечная 1-го пор., 2 — трёхточечная 2-го пор., 3 — двухточечная 2-го пор.

# источник (внешняя сила) из правой части уравнения
def f(x, t):
    return -math.cos(x) * math.exp(-t)


# аналитическое решение
def exact(x, t):
    return math.exp(-t) * math.sin(x)


# граничные условия 
def phi0(t):
    return math.exp(-t)


def phil(t):
    return -math.exp(-t)


# прогонка
def sweep(a, b, c, d):
    p, q = [-c[0] / b[0]], [d[0] / b[0]]
    for i in range(1, len(d)):  # прямой ход
        den = b[i] + a[i] * p[-1]
        p.append(-c[i] / den)
        q.append((d[i] - a[i] * q[-1]) / den)
    u = [q[-1]]
    for i in range(len(d) - 2, -1, -1):  # обратный ход
        u.insert(0, p[i] * u[0] + q[i])
    return u



def solve(theta, bound, order, n=N, tau=TAU):
    # шаг по x: отрезок длины π делим на n частей
    h = L / n
    # координаты узлов сетки x_j = j·h
    x = [j * h for j in range(n + 1)]
    # u_tt + D·u_t после замены разностями: коэффициент при новом значении u[k+1]
    k0 = 1 / tau**2 + D / (2 * tau)
    # A·u_xx + B·u_x + C·u центральными разностями: коэффициенты при левом соседе, самой точке, правом соседе
    lo, mid, up = A / h**2 - B / (2 * h), -2 * A / h**2 + C, A / h**2 + B / (2 * h)
    # Тейлор: u¹ = u⁰ + τ·u_t + τ²/2·u_tt; член τ²/2 только для второго порядка (u_tt(x,0) = sin x из уравнения)
    extra = tau**2 / 2 if order == 2 else 0.0
    # два стартовых слоя: u⁰ = sin x из первого начального условия, u¹ = (1 - τ + extra)·sin x из второго (u_t = -sin x)
    u = [[math.sin(xj) for xj in x], [(1 - tau + extra) * math.sin(xj) for xj in x]]
    # шагаем по времени: из слоёв k и k-1 считаем слой k+1 (схема трёхслойная)
    for k in range(1, round(T / tau)):
        # v — текущий слой u^k, w — предыдущий u^(k-1)
        v, w = u[-1], u[-2]
        # момент времени нового слоя
        t = (k + 1) * tau
        # известная часть от u_tt + D·u_t (старые слои), её переносим вправо
        P = [(2 * v[j] - w[j]) / tau**2 + D * w[j] / (2 * tau) for j in range(n + 1)]
        # коэффициенты трёхдиагональной системы для внутренних точек: у креста (θ=0) остаётся только диагональ k0
        a, b, c = [-theta * lo] * (n + 1), [k0 - theta * mid] * (n + 1), [-theta * up] * (n + 1)
        # правая часть: старые слои + доля (1-θ) пространственной части на старом слое + источник f
        d = [0.0] + [P[j] + (1 - theta) * (lo * v[j - 1] + mid * v[j] + up * v[j + 1])
                     + theta * f(x[j], t) + (1 - theta) * f(x[j], t - tau) for j in range(1, n)] + [0.0]
        # заданные наклоны u_x на левом и правом концах в момент t
        p0, pl = phi0(t), phil(t)
        # Г1, двухточечная 1-го порядка: (u1 - u0)/h = φ0, справа (uN - uN-1)/h = φl
        if bound == 1:
            b[0], c[0], d[0] = -1 / h, 1 / h, p0
            a[n], b[n], d[n] = -1 / h, 1 / h, pl
        # Г2, трёхточечная 2-го порядка: (-3u0 + 4u1 - u2)/(2h) = φ0; e0, el — коэффициенты при лишней третьей точке
        elif bound == 2:
            b[0], c[0], d[0], e0 = -3 / (2 * h), 4 / (2 * h), p0, -1 / (2 * h)
            a[n], b[n], d[n], el = -4 / (2 * h), 3 / (2 * h), pl, 1 / (2 * h)
            # неявная: третья точка мешает прогонке, убираем её, вычитая уравнение соседней точки j=1 (справа j=n-1)
            if theta:
                # множитель, с которым вычитаем уравнение для j=1, чтобы u2 сократился
                r = e0 / c[1]
                b[0], c[0], d[0] = b[0] - r * a[1], c[0] - r * b[1], d[0] - r * d[1]
                # то же справа: сокращаем u[n-2] с помощью уравнения для j=n-1
                r = el / a[n - 1]
                a[n], b[n], d[n] = a[n] - r * b[n - 1], b[n] - r * c[n - 1], d[n] - r * d[n - 1]
            # крест: u2 и u[n-2] на новом слое уже известны (u = d/b), просто переносим их вправо
            else:
                d[0] -= e0 * d[2] / b[2]
                d[n] -= el * d[n - 2] / b[n - 2]
        # Г3, двухточечная 2-го порядка: Г1 плюс поправка h/2·u_xx, где u_xx выражено из самого уравнения
        else:
            # множитель поправки h/(2A)
            g = h / (2 * A)
            # левая граница: (u1 - u0)/h = φ0 + h/(2A)·(u_tt + D·u_t - B·φ0 - C·u0 - f)
            b[0], c[0], d[0] = -1 / h - g * (k0 - C), 1 / h, p0 - g * (P[0] + B * p0 + f(0, t))
            # правая граница: то же, поправка с обратным знаком
            a[n], b[n], d[n] = -1 / h, 1 / h + g * (k0 - C), pl + g * (P[n] + B * pl + f(L, t))
        # решаем систему прогонкой и добавляем новый слой в таблицу
        u.append(sweep(a, b, c, d))
    # возвращаем координаты и все слои по времени
    return x, u


# max|u - U| на слое k
def error(x, u, k, tau=TAU):
    return max(abs(u[k][j] - exact(x[j], k * tau)) for j in range(len(x)))


def main():
    os.makedirs("results", exist_ok=True)
    solutions = {name: solve(theta, 3, 2) for name, theta in METHODS.items()}

    # 1) поверхность u(x, t) (крест, граница 3, старт 2-го порядка)
    x, u = solutions["Крест"]
    t = [k * TAU for k in range(len(u))]
    axis = plt.figure(figsize=(8, 6)).add_subplot(projection="3d")
    axis.plot_surface(*np.meshgrid(x, t), np.array(u), cmap="viridis")
    axis.set(title="u(x, t), крест", xlabel="x", ylabel="t", zlabel="u")
    plt.savefig("results/surface.png", dpi=160)
    plt.close()

    # 2) четыре среза (граница 3, старт 2-го порядка) с погрешностью в легенде
    figure, axes = plt.subplots(2, 2, figsize=(12, 8))
    for axis, time in zip(axes.flat, SLICES):
        k = round(time / TAU)
        dense = [L * j / 200 for j in range(201)]
        axis.plot(dense, [exact(p, time) for p in dense], "k", label="Аналитическое")
        for name, (x, u) in solutions.items():
            axis.plot(x, u[k], "o--", ms=3, label=f"{name}, max|u-U| = {error(x, u, k):.1e}")
        axis.set(title=f"t = {time}", xlabel="x", ylabel="u")
        axis.grid()
        axis.legend(fontsize=8)
    figure.tight_layout()
    figure.savefig("results/slices.png", dpi=160)
    plt.close(figure)

    # 3) погрешность в моменты SLICES для всех схем и аппроксимаций на основной сетке
    print(f"Таблица 1. Погрешность max|u-U| в моменты t для всех 12 вариантов (h = π/{N}, tau = {TAU})\n{'схема, граница, старт':>21}" + "".join(f"{f't={s}':>12}" for s in SLICES))
    for name, theta in METHODS.items():
        for bound in BOUNDS:
            for order in (1, 2):
                x, u = solve(theta, bound, order)
                print(f"{name:>8} Г{bound} старт {order}" + "".join(f"{error(x, u, round(s / TAU)):>12.3e}" for s in SLICES))

    # 4) таблицы max|u-U| по всем слоям для разных h и tau
    for name, theta in METHODS.items():
        print(f"\nТаблица {2 if theta == 0 else 3}. Схема «{name.lower()}»: максимальная по времени погрешность при разных h и tau (Г — граница, ст. — порядок старта)\n{'h':>7} {'tau':>5} {'τ/h':>5}" + "".join(f"{f'Г{g}, ст.{o}':>11}" for g in BOUNDS for o in (1, 2)))
        for n in (10, 20, 40):
            for tau in (0.1, 0.05, 0.01):
                courant = math.sqrt(A) * tau * n / L
                row = f"{L / n:>7.4f} {tau:>5} {courant:>5.2f}"
                for bound in BOUNDS:
                    for order in (1, 2):
                        if theta == 0 and courant > 1:
                            row += f"{'неуст.':>11}"
                            continue
                        x, u = solve(theta, bound, order, n, tau)
                        row += f"{max(error(x, u, k, tau) for k in range(len(u))):>11.3e}"
                print(row)


if __name__ == "__main__":
    main()
