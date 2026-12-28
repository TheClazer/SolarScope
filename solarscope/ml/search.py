"""Local search that maximises a single-variable function f(x) on a grid: hill climbing, random restarts, annealing."""
import numpy as np


def hill_climb(f, start, n, step=1):
    """Steepest ascent: look at both neighbours, move to the better one, stop when neither is higher."""
    x, path = int(np.clip(start, 0, n - 1)), []
    while True:
        path.append(x)
        near = [k for k in (x - step, x + step) if 0 <= k < n]
        best = max(near, key=f)
        if f(best) <= f(x):
            return path
        x = best


def random_restart(f, n, restarts=6, step=1, seed=0):
    rng = np.random.default_rng(seed)
    return [hill_climb(f, s, n, step) for s in rng.integers(0, n, restarts)]


def simulated_annealing(f, start, n, step=1, t0=0.06, cooling=0.96, moves=140, seed=0):
    """Always accepts a better neighbour; accepts a worse one with probability exp(change / temperature)."""
    rng = np.random.default_rng(seed)
    x, t, path = int(np.clip(start, 0, n - 1)), t0, []
    for _ in range(moves):
        path.append(x)
        y = int(np.clip(x + rng.integers(1, 4) * step * rng.choice([-1, 1]), 0, n - 1))
        d = f(y) - f(x)
        if d > 0 or rng.random() < np.exp(d / t):
            x = y
        t *= cooling
    return path + [x]
