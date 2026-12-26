"""Long-only portfolio optimisation (Markowitz). Weights are always labelled by stock."""
import numpy as np
import pandas as pd
from scipy.optimize import minimize


def portfolio_stats(weights, mean_returns, cov_matrix, risk_free=0.0):
    """Yearly return, volatility and Sharpe ratio. Inputs are matched by stock name."""
    weights = weights.reindex(mean_returns.index)
    cov = cov_matrix.loc[mean_returns.index, mean_returns.index]
    ret = float(weights @ mean_returns)
    vol = float(np.sqrt(weights @ cov @ weights))
    return ret, vol, (ret - risk_free) / vol


def _solve(objective, gradient, mean_returns, target=None, many_starts=False):
    names = mean_returns.index
    n = len(names)
    mean = mean_returns.to_numpy()
    constraints = [{'type': 'eq', 'fun': lambda w: w.sum() - 1, 'jac': np.ones_like}]
    if target is not None:
        constraints.append({'type': 'eq', 'fun': lambda w: w @ mean - target, 'jac': lambda w: mean})

    starts = [np.full(n, 1 / n)]
    if many_starts:  # also start from a tilt to each stock, then keep the best answer
        starts += [0.8 * row + 0.2 / n for row in np.eye(n)]
    results = [minimize(objective, start, jac=gradient, method='SLSQP', bounds=[(0, 1)] * n,
                        constraints=constraints, options={'ftol': 1e-12, 'maxiter': 500})
               for start in starts]
    results = [r for r in results if r.success]
    if not results:
        raise ValueError("The optimiser did not find a solution.")
    weights = np.clip(min(results, key=lambda r: r.fun).x, 0, None)
    return pd.Series(weights / weights.sum(), index=names)


def min_variance(mean_returns, cov_matrix, target=None):
    """Lowest-risk weights, optionally for a target yearly return."""
    cov = cov_matrix.loc[mean_returns.index, mean_returns.index].to_numpy()
    return _solve(lambda w: w @ cov @ w, lambda w: 2 * cov @ w, mean_returns, target)


def max_sharpe(mean_returns, cov_matrix, risk_free=0.0):
    """Weights with the highest Sharpe ratio."""
    if mean_returns.max() <= risk_free:
        raise ValueError("No selected stock returned more than the risk-free rate.")
    cov = cov_matrix.loc[mean_returns.index, mean_returns.index].to_numpy()
    mean = mean_returns.to_numpy()

    def objective(w):
        return -(w @ mean - risk_free) / np.sqrt(w @ cov @ w)

    def gradient(w):
        vol = np.sqrt(w @ cov @ w)
        return -mean / vol + (w @ mean - risk_free) * (cov @ w) / vol ** 3

    return _solve(objective, gradient, mean_returns, many_starts=True)


def efficient_frontier(mean_returns, cov_matrix, points=25):
    """Volatility and return from the minimum-variance portfolio up to the highest return."""
    lowest = portfolio_stats(min_variance(mean_returns, cov_matrix), mean_returns, cov_matrix)
    best = mean_returns.idxmax()
    rows = [(lowest[1], lowest[0])]
    for target in np.linspace(lowest[0], mean_returns.max(), points)[1:-1]:
        ret, vol, _ = portfolio_stats(min_variance(mean_returns, cov_matrix, target),
                                      mean_returns, cov_matrix)
        rows.append((vol, ret))
    rows.append((float(np.sqrt(cov_matrix.loc[best, best])), float(mean_returns.max())))
    return pd.DataFrame(rows, columns=['Volatility', 'Return'])
