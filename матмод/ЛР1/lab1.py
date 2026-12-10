import time
import numpy as np
import matplotlib.pyplot as plt

EPS = 1e-6


def newton(f, df, x0, eps=EPS, max_iter=100):
    x = x0
    for n in range(1, max_iter + 1):
        x_new = x - f(x) / df(x)
        if abs(x_new - x) < eps or abs(f(x_new)) < eps:
            return x_new, n
        x = x_new
    return x, max_iter


def bisection(f, a, b, eps=EPS, max_iter=100):
    for n in range(1, max_iter + 1):
        x0 = (a + b) / 2
        if abs(f(x0)) < eps or (b - a) < 2 * eps:
            return x0, n
        if f(a) * f(x0) < 0:
            b = x0
        else:
            a = x0
    return (a + b) / 2, max_iter


def check_interval(f, df, d2f, a, b):
    x = np.linspace(a, b, 1000)
    print(f"  f(a)*f(b) < 0:        {f(a) * f(b) < 0}")
    print(f"  f' не меняет знак:    {np.all(df(x) > 0) or np.all(df(x) < 0)}")
    print(f"  f'' не меняет знак:   {np.all(d2f(x) > 0) or np.all(d2f(x) < 0)}")
    print(f"  f*f'' < (f')^2:       {np.all(f(x) * d2f(x) < df(x) ** 2)}")


def timing(func, *args, repeat=1000):
    t = time.perf_counter()
    for _ in range(repeat):
        func(*args)
    return (time.perf_counter() - t) / repeat


# ---------- Задание 1: угол КСУ методом Ньютона ----------
p1, T1, M1, beta = 101325, 295, 5, np.radians(10)
R, k = 287, 1.4

K = (k + 1) / 2 * np.sin(beta)


def f(t):
    return np.sin(t) ** 2 - K * np.sin(t) / np.cos(t - beta) - 1 / M1 ** 2


def df(t):
    return np.sin(2 * t) - K * np.cos(beta) / np.cos(t - beta) ** 2


def d2f(t):
    return 2 * np.cos(2 * t) - 2 * K * np.cos(beta) * np.sin(t - beta) / np.cos(t - beta) ** 3


a, b = np.arcsin(1 / M1), np.radians(30)
print("Задание 1. Проверка отрезка [%.2f°, %.2f°]:" % (np.degrees(a), np.degrees(b)))
check_interval(f, df, d2f, a, b)

theta, n_newton = newton(f, df, b)

rho1 = p1 / (R * T1)
a1 = np.sqrt(k * R * T1)
v1 = M1 * a1
v1n, v1t = v1 * np.sin(theta), v1 * np.cos(theta)

u1 = 1 - np.sin(theta - beta) * np.cos(theta) / (np.sin(theta) * np.cos(theta - beta))
rho2 = rho1 / (1 - u1)
p2 = p1 + rho1 * u1 * v1n ** 2
T2 = p2 / (rho2 * R)
v2n = rho1 * v1n / rho2
v2 = np.sqrt(v2n ** 2 + v1t ** 2)
a2 = np.sqrt(k * R * T2)
M2 = v2 / a2

print(f"  theta = {np.degrees(theta):.3g}°, итераций: {n_newton}")
print(f"  rho1 = {rho1:.3g} кг/м3, a1 = {a1:.3g} м/с, v1 = {v1:.3g} м/с")
print(f"  p2 = {p2:.3g} Па, T2 = {T2:.3g} К, rho2 = {rho2:.3g} кг/м3")
print(f"  v2 = {v2:.3g} м/с, a2 = {a2:.3g} м/с, M2 = {M2:.3g}",
      "(сверхзвуковое)" if M2 > 1 else "(дозвуковое)")

t = np.linspace(0.01, np.pi / 2, 500)
plt.plot(np.degrees(t), f(t))
plt.axhline(0, color="k", lw=0.8)
plt.axvline(np.degrees(theta), color="r", ls="--", label=f"θc = {np.degrees(theta):.3g}°")
plt.xlabel("θc, °")
plt.ylabel("f(θc)")
plt.grid()
plt.legend()
plt.savefig("task1.png", dpi=150)
plt.close()

# ---------- Задание 2: 2x^2 - 6 = 0 на [1, 4] методом половинного деления ----------
def g(x):
    return 2 * x ** 2 - 6


def dg(x):
    return 4 * x


def d2g(x):
    return 4


print("\nЗадание 2. Проверка отрезка [1, 4]:")
check_interval(g, dg, d2g, 1, 4)
x, n = bisection(g, 1, 4)
print(f"  x = {x:.3g}, итераций: {n}")

x_plot = np.linspace(1, 4, 300)
plt.plot(x_plot, g(x_plot))
plt.axhline(0, color="k", lw=0.8)
plt.axvline(x, color="r", ls="--", label=f"x = {x:.3g}")
plt.xlabel("x")
plt.ylabel("f(x)")
plt.grid()
plt.legend()
plt.savefig("task2.png", dpi=150)
plt.close()

# ---------- Задание 3: уравнение (4) методом половинного деления ----------
theta_b, n_bisection = bisection(f, a, b)
t_newton = timing(newton, f, df, b)
t_bisection = timing(bisection, f, a, b)

print("\nЗадание 3. Сравнение (реальное время, time.perf_counter):")
print(f"  Ньютон:   theta = {np.degrees(theta):.6f}°, итераций: {n_newton}, время: {t_newton * 1e6:.3g} мкс")
print(f"  МПД:      theta = {np.degrees(theta_b):.6f}°, итераций: {n_bisection}, время: {t_bisection * 1e6:.3g} мкс")
