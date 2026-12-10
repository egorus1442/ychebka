import json
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.tri import Triangulation, LinearTriInterpolator

p1, T1, M1, beta_deg = 101325, 288, 3, 10
R, k = 287, 1.4
cv = R / (k - 1)
beta = np.radians(beta_deg)
L0, L, DZ = 0.05, 1.05, 0.01  # м: участок ENTER2, длина области, толщина


# ---------- Аналитическое решение (как в ЛР1) ----------
def newton(f, df, x0, eps=1e-6, max_iter=100):
    x = x0
    for n in range(1, max_iter + 1):
        x_new = x - f(x) / df(x)
        if abs(x_new - x) < eps or abs(f(x_new)) < eps:
            return x_new, n
        x = x_new
    return x, max_iter


def entropy(p, rho):
    return cv * np.log(p / rho ** k)


def analytic():
    K = (k + 1) / 2 * np.sin(beta)
    f = lambda t: np.sin(t) ** 2 - K * np.sin(t) / np.cos(t - beta) - 1 / M1 ** 2
    df = lambda t: np.sin(2 * t) - K * np.cos(beta) / np.cos(t - beta) ** 2
    theta, n = newton(f, df, np.radians(30))

    rho1 = p1 / (R * T1)
    v1 = M1 * np.sqrt(k * R * T1)
    v1n, v1t = v1 * np.sin(theta), v1 * np.cos(theta)
    u1 = 1 - np.sin(theta - beta) * np.cos(theta) / (np.sin(theta) * np.cos(theta - beta))
    rho2 = rho1 / (1 - u1)
    p2 = p1 + rho1 * u1 * v1n ** 2
    T2 = p2 / (rho2 * R)
    M2 = np.hypot(rho1 * v1n / rho2, v1t) / np.sqrt(k * R * T2)
    return dict(theta=np.degrees(theta), n=n, rho1=rho1, p2=p2, T2=T2, rho2=rho2, M2=M2,
                s1=entropy(p1, rho1), s2=entropy(p2, rho2))


# ---------- Геометрия (STEP) и сетка ----------
def make_step(H):
    import gmsh
    gmsh.initialize()
    gmsh.option.setNumber("General.Terminal", 0)
    occ = gmsh.model.occ
    pts = [(0, 0), (L0, 0), (L, (L - L0) * np.tan(beta)), (L, H), (0, H)]
    tags = [occ.addPoint(x * 1e3, y * 1e3, -DZ / 2 * 1e3) for x, y in pts]
    lines = [occ.addLine(tags[i], tags[(i + 1) % 5]) for i in range(5)]
    surf = occ.addPlaneSurface([occ.addCurveLoop(lines)])
    occ.extrude([(2, surf)], 0, 0, DZ * 1e3)
    occ.synchronize()
    gmsh.write("wedge.step")
    gmsh.finalize()


def make_mesh(ni, nj, H):
    x = np.linspace(0, L, ni + 1)
    yb = np.where(x > L0, (x - L0) * np.tan(beta), 0)
    eta = np.linspace(0, 1, nj + 1)
    X = np.repeat(x[:, None], nj + 1, 1)
    Y = yb[:, None] + (H - yb[:, None]) * eta[None, :]
    return X, Y


# ---------- Решатель: МКО, поток Русанова, локальный шаг по времени ----------
def prim(U):
    rho, u, v = U[0], U[1] / U[0], U[2] / U[0]
    p = (k - 1) * (U[3] - 0.5 * rho * (u * u + v * v))
    return rho, u, v, p


def rusanov(UL, UR, S):
    area = np.hypot(S[0], S[1])
    nx, ny = S[0] / area, S[1] / area
    F, smax = [], 0
    for U in (UL, UR):
        rho, u, v, p = prim(U)
        q = u * nx + v * ny
        F.append(np.array([rho * q, rho * u * q + p * nx, rho * v * q + p * ny, (U[3] + p) * q]))
        smax = np.maximum(smax, np.abs(q) + np.sqrt(k * p / rho))
    return (0.5 * (F[0] + F[1]) - 0.5 * smax * (UR - UL)) * area


def solve(ni, nj, H, cfl=0.5, max_iter=20000, tol=1e-6):
    X, Y = make_mesh(ni, nj, H)
    # грани по i (нормаль +x) и по j (нормаль +y), площадь = длина ребра * DZ
    Si = DZ * np.array([Y[:, 1:] - Y[:, :-1], -(X[:, 1:] - X[:, :-1])])
    Sj = DZ * np.array([-(Y[1:] - Y[:-1]), X[1:] - X[:-1]])
    V = DZ * 0.5 * ((X[1:, 1:] - X[:-1, :-1]) * (Y[:-1, 1:] - Y[1:, :-1])
                    - (X[:-1, 1:] - X[1:, :-1]) * (Y[1:, 1:] - Y[:-1, :-1]))
    nw = Sj[:, :, 0] / np.hypot(*Sj[:, :, 0])

    rho1, u1 = p1 / (R * T1), M1 * np.sqrt(k * R * T1)
    Uinf = np.array([rho1, rho1 * u1, 0, p1 / (k - 1) + 0.5 * rho1 * u1 ** 2])
    U = np.broadcast_to(Uinf[:, None, None], (4, ni, nj)).copy()

    hist = []
    for it in range(1, max_iter + 1):
        G = np.empty((4, ni + 2, nj + 2))
        G[:, 1:-1, 1:-1] = U
        G[:, 0, 1:-1] = Uinf[:, None]          # ENTER
        G[:, -1, 1:-1] = U[:, -1]              # EXIT (правая граница)
        G[:, 1:-1, -1] = U[:, :, -1]           # EXIT (верхняя граница)
        W = U[:, :, 0].copy()                  # WALL, ENTER2: отражение нормальной скорости
        vn = W[1] * nw[0] + W[2] * nw[1]
        W[1] -= 2 * vn * nw[0]
        W[2] -= 2 * vn * nw[1]
        G[:, 1:-1, 0] = W
        # грани SYMMETRYstart/end: w = 0, поток массы и энергии через них равен нулю

        Fi = rusanov(G[:, :-1, 1:-1], G[:, 1:, 1:-1], Si)
        Fj = rusanov(G[:, 1:-1, :-1], G[:, 1:-1, 1:], Sj)
        Res = Fi[:, 1:] - Fi[:, :-1] + Fj[:, :, 1:] - Fj[:, :, :-1]

        rho, u, v, p = prim(U)
        c = np.sqrt(k * p / rho)
        lam = 0
        for S in (0.5 * (Si[:, 1:] + Si[:, :-1]), 0.5 * (Sj[:, :, 1:] + Sj[:, :, :-1])):
            lam = lam + np.abs(u * S[0] + v * S[1]) + c * np.hypot(S[0], S[1])
        dt = cfl * V / lam

        U = U - dt / V * Res
        hist.append(np.sqrt(np.mean((Res[0] / V) ** 2)))
        if hist[-1] / hist[0] < tol:
            break

    rho, u, v, p = prim(U)
    T = p / (rho * R)
    return dict(X=X, Y=Y, ni=ni, nj=nj, cells=ni * nj, iters=it, cfl=cfl, res=np.array(hist) / hist[0],
                p=p, T=T, rho=rho, u=u, v=v, M=np.hypot(u, v) / np.sqrt(k * R * T), s=entropy(p, rho))


def centers(sol):
    X, Y = sol["X"], sol["Y"]
    return (0.25 * (X[:-1, :-1] + X[1:, :-1] + X[1:, 1:] + X[:-1, 1:]),
            0.25 * (Y[:-1, :-1] + Y[1:, :-1] + Y[1:, 1:] + Y[:-1, 1:]))


def shock_angle(sol, pm):
    xc, yc = centers(sol)
    xs, ys = [], []
    for i in np.nonzero((xc[:, 0] > 0.25) & (xc[:, 0] < 0.95))[0]:
        p = sol["p"][i]
        j = np.nonzero(p > pm)[0].max()
        xs.append(xc[i, 0] - L0)
        ys.append(yc[i, j] + (pm - p[j]) / (p[j + 1] - p[j]) * (yc[i, j + 1] - yc[i, j]))
    xs, ys = np.array(xs), np.array(ys)
    return np.degrees(np.arctan((xs * ys).sum() / (xs * xs).sum()))


def probe(sol, x, y):
    xc, yc = centers(sol)
    i, j = np.unravel_index(np.argmin((xc - x) ** 2 + (yc - y) ** 2), xc.shape)
    return i, j, xc[i, j], yc[i, j]


# ---------- Рисунки ----------
def color_levels(val, levels=21):
    from matplotlib.colors import BoundaryNorm
    lo, hi = np.percentile(val, [0.2, 99.8])
    lo, hi = lo - 0.02 * (hi - lo), hi + 0.02 * (hi - lo)
    return BoundaryNorm(np.linspace(lo, hi, levels), 256, extend="both")


def draw_field(ax, sol, val):
    pc = ax.pcolormesh(sol["X"], sol["Y"], val, cmap="jet", norm=color_levels(val))
    ax.fill([L0, L, L], [0, (L - L0) * np.tan(beta), 0], color="0.6")
    ax.set_aspect("equal")
    ax.set_xlabel("x, м")
    ax.set_ylabel("y, м")
    return pc


def plot_geometry(H):
    from mpl_toolkits.mplot3d.art3d import Poly3DCollection
    pts = np.array([(0, 0), (L0, 0), (L, (L - L0) * np.tan(beta)), (L, H), (0, H)]) * 1e3
    dz = 150  # толщина 10 мм показана увеличенной
    names = ["ENTER2", "WALL", "EXIT", "EXIT", "ENTER"]
    colors = {"ENTER": "tab:blue", "ENTER2": "tab:orange", "WALL": "0.55", "EXIT": "tab:green"}
    ax = plt.figure(figsize=(9, 4.5)).add_subplot(projection="3d", computed_zorder=False)
    for z in (dz / 2, -dz / 2):
        ax.add_collection3d(Poly3DCollection([[(x, z, y) for x, y in pts]], fc="#cfe0f3", alpha=0.35, ec="k"))
    for i in range(5):
        a, b = pts[i], pts[(i + 1) % 5]
        quad = [(a[0], -dz / 2, a[1]), (b[0], -dz / 2, b[1]), (b[0], dz / 2, b[1]), (a[0], dz / 2, a[1])]
        ax.add_collection3d(Poly3DCollection([quad], fc=colors[names[i]], alpha=0.8, ec="k"))
    for x, y, name in ((-60, 0.55 * H * 1e3, "ENTER"), (0, -45, "ENTER2"), (550, 40, "WALL"),
                       (450, H * 1e3 + 15, "EXIT"), (1060, 0.75 * H * 1e3, "EXIT"),
                       (330, 0.45 * H * 1e3, "SYMMETRYstart")):
        ax.text(x, -dz / 2, y, name, fontsize=8, bbox=dict(fc="w", ec="none", alpha=0.8))
    ax.set_xlim(0, 1050); ax.set_ylim(-dz, dz); ax.set_zlim(0, H * 1e3)
    ax.set_xlabel("X, мм"); ax.set_ylabel("Z, мм"); ax.set_zlabel("Y, мм")
    ax.set_box_aspect((1050, 2 * dz, H * 1e3), zoom=1.15)
    ax.view_init(18, -62)
    plt.tight_layout()
    plt.savefig("geometry.png", dpi=150)
    plt.close()


def plot_mesh(sol):
    X, Y = sol["X"], sol["Y"]
    fig, ax = plt.subplots(figsize=(10, 3.6))
    ax.plot(X[::4].T, Y[::4].T, "k-", lw=0.3)
    ax.plot(X[:, ::4], Y[:, ::4], "k-", lw=0.3)
    ax.set_aspect("equal")
    ax.set_xlabel("x, м"); ax.set_ylabel("y, м")
    ax.set_title(f"Сетка {sol['ni']}×{sol['nj']}×1 (показана каждая 4-я линия)", fontsize=9)
    plt.tight_layout()
    plt.savefig("mesh.png", dpi=150)
    plt.close()


def plot_fields(sol):
    for key, label in (("p", "p, Па"), ("T", "T, К"), ("rho", "ρ, кг/м³"), ("s", "s, Дж/(кг·К)"), ("M", "M, –")):
        fig, ax = plt.subplots(figsize=(10, 4.2))
        fig.colorbar(draw_field(ax, sol, sol[key]), ax=ax, pad=0.02).set_label(label)
        plt.tight_layout()
        plt.savefig(f"field_{key}.png", dpi=150)
        plt.close()


def plot_streamlines(sol):
    H = sol["Y"][0, -1]
    xc, yc = centers(sol)
    tri = Triangulation(xc.ravel(), yc.ravel())
    x, y = np.linspace(0, L, 500), np.linspace(0, H, 160)
    XX, YY = np.meshgrid(x, y)
    below = YY < (XX - L0) * np.tan(beta)
    u = np.ma.masked_where(below, LinearTriInterpolator(tri, sol["u"].ravel())(XX, YY))
    v = np.ma.masked_where(below, LinearTriInterpolator(tri, sol["v"].ravel())(XX, YY))
    fig, ax = plt.subplots(figsize=(10, 4.2))
    seeds = np.column_stack([np.full(20, 0.005), np.linspace(0.008, H - 0.008, 20)])
    ax.streamplot(x, y, u, v, color="k", linewidth=0.8, start_points=seeds, broken_streamlines=False)
    ax.plot([L0, L], [0, H], "r--", lw=1, label="КСУ (аналитически)")
    ax.fill([L0, L, L], [0, (L - L0) * np.tan(beta), 0], color="0.6")
    ax.set_aspect("equal")
    ax.set_xlim(0, L); ax.set_ylim(0, H)
    ax.set_xlabel("x, м"); ax.set_ylabel("y, м")
    ax.legend(loc="upper left")
    plt.tight_layout()
    plt.savefig("streamlines.png", dpi=150)
    plt.close()


def plot_probe(sol, i, j, xc, yc):
    fig, ax = plt.subplots(figsize=(11, 4.2))
    fig.colorbar(draw_field(ax, sol, sol["M"]), ax=ax, pad=0.01).set_label("M, –")
    ax.plot(xc, yc, "k+", ms=16, mew=2)
    txt = (f"Probe (ячейка i={i}, j={j})\nX  = {xc:.4f} м\nY  = {yc:.4f} м\n"
           f"VX = {sol['u'][i, j]:.2f} м/с\nVY = {sol['v'][i, j]:.2f} м/с\nP  = {sol['p'][i, j]:.1f} Па\n"
           f"RO = {sol['rho'][i, j]:.4f} кг/м³\nT  = {sol['T'][i, j]:.2f} К\nM  = {sol['M'][i, j]:.4f}\n"
           f"S  = {sol['s'][i, j]:.2f} Дж/(кг·К)")
    ax.text(1.17, 0.5, txt, transform=ax.transAxes, va="center", family="monospace", fontsize=8.5,
            bbox=dict(boxstyle="round", fc="w", ec="0.6"))
    plt.savefig("probe.png", dpi=150, bbox_inches="tight")
    plt.close()


def plot_residuals(runs, fname):
    fig, ax = plt.subplots(figsize=(8, 4.5))
    for lab, sol in runs:
        ax.semilogy(sol["res"], label=lab, lw=1)
    ax.set_xlabel("Итерация (NTime)")
    ax.set_ylabel("Нормированная невязка по плотности")
    ax.grid(which="both", lw=0.3)
    ax.legend()
    plt.tight_layout()
    plt.savefig(fname, dpi=150)
    plt.close()


def plot_grid_study(runs, A, x0=0.7):
    fig, ax = plt.subplots(figsize=(8, 4.5))
    for lab, sol in runs:
        xc, yc = centers(sol)
        i = np.argmin(np.abs(xc[:, 0] - x0))
        ax.plot(yc[i], sol["p"][i] / 1e3, label=lab, lw=1)
    yw, ys = (x0 - L0) * np.tan(beta), (x0 - L0) * np.tan(np.radians(A["theta"]))
    ax.plot([yw, ys, ys, runs[0][1]["Y"][0, -1]], np.array([A["p2"], A["p2"], p1, p1]) / 1e3,
            "k--", lw=1.2, label="аналитическое решение")
    ax.set_xlabel("y, м"); ax.set_ylabel("p, кПа")
    ax.set_title(f"Давление поперёк скачка в сечении x = {x0} м", fontsize=10)
    ax.grid(lw=0.3)
    ax.legend()
    plt.tight_layout()
    plt.savefig("grid_study.png", dpi=150)
    plt.close()


def plot_cfl_snapshots(runs, n_it):
    fig, axes = plt.subplots(len(runs), 1, figsize=(9, 2.9 * len(runs)))
    for ax, (lab, sol) in zip(axes, runs):
        fig.colorbar(draw_field(ax, sol, sol["p"] / 1e3), ax=ax, pad=0.01).set_label("p, кПа")
        draw_field(ax, sol, sol["p"] / 1e3)
        ax.set_title(f"{lab}: после {n_it} итераций", fontsize=9)
    plt.tight_layout()
    plt.savefig("cfl_snapshots.png", dpi=150)
    plt.close()


def compare(sol, A, xp, yp):
    i, j, _, _ = probe(sol, xp, yp)
    N = dict(theta=shock_angle(sol, 0.5 * (p1 + A["p2"])), p2=sol["p"][i, j], T2=sol["T"][i, j],
             rho2=sol["rho"][i, j], M2=sol["M"][i, j], s2=sol["s"][i, j])
    E = {key: abs(A[key] - N[key]) / abs(A[key]) * 100 for key in N}
    return N, E


if __name__ == "__main__":
    A = analytic()
    H = (L - L0) * np.tan(np.radians(A["theta"]))
    print(f"Аналитика: theta = {A['theta']:.4f}° ({A['n']} итер.), H = {H * 1e3:.2f} мм")
    print(f"  p2 = {A['p2']:.1f} Па, T2 = {A['T2']:.2f} К, rho2 = {A['rho2']:.4f} кг/м3, M2 = {A['M2']:.4f}, "
          f"ds = {A['s2'] - A['s1']:.2f} Дж/(кг*К)")
    make_step(H)
    plot_geometry(H)

    base = solve(420, 200, H, cfl=0.5)
    xp = 0.7
    yp = 0.5 * (xp - L0) * (np.tan(beta) + np.tan(np.radians(A["theta"])))
    i, j, xc, yc = probe(base, xp, yp)
    N, E = compare(base, A, xp, yp)
    s1 = base["s"][0, -1]
    print(f"\nСетка 420x200x1: ячеек {base['cells']}, итераций {base['iters']}, CFL = {base['cfl']}")
    print(f"  точка: x = {xc:.4f} м, y = {yc:.4f} м")
    for key in N:
        print(f"  {key}: числ. = {N[key]:.6g}, анал. = {A[key]:.6g}, погрешность = {E[key]:.3f} %")
    print(f"  ds = {N['s2'] - s1:.2f} Дж/(кг*К)")

    np.savetxt("residuals.csv", np.column_stack([np.arange(1, base["iters"] + 1), base["res"]]),
               delimiter=",", header="NTime,EPS_rho", comments="", fmt=["%d", "%.4e"])
    plot_mesh(base)
    plot_fields(base)
    plot_streamlines(base)
    plot_probe(base, i, j, xc, yc)
    plot_residuals([("сетка 420×200, CFL = 0.5", base)], "residuals.png")

    coarse = solve(210, 100, H, cfl=0.5)
    Nc, Ec = compare(coarse, A, xp, yp)
    print(f"\nСетка 210x100x1: итераций {coarse['iters']}, "
          + ", ".join(f"d{key} = {Ec[key]:.3f} %" for key in Ec))
    plot_grid_study([("210×100 (21 000 ячеек)", coarse), ("420×200 (84 000 ячеек)", base)], A)

    cfl_runs = [(f"CFL = {c}", coarse if c == 0.5 else solve(210, 100, H, cfl=c)) for c in (0.2, 0.5, 0.9)]
    for lab, sol in cfl_runs:
        print(f"  {lab}: итераций {sol['iters']}")
    plot_residuals(cfl_runs, "cfl_study.png")
    plot_cfl_snapshots([(f"CFL = {c}", solve(210, 100, H, cfl=c, max_iter=300, tol=0)) for c in (0.2, 0.9)], 300)

    json.dump(dict(analytic=A, H=H, numeric=N, errors=E, s1_num=s1, probe=dict(x=xc, y=yc),
                   base=dict(cells=base["cells"], iters=base["iters"], cfl=base["cfl"]),
                   coarse=dict(cells=coarse["cells"], iters=coarse["iters"], numeric=Nc, errors=Ec),
                   cfl=[dict(cfl=sol["cfl"], iters=sol["iters"]) for _, sol in cfl_runs]),
              open("results.json", "w"), ensure_ascii=False, indent=1, default=float)
