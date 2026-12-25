import numpy as np
import pandas as pd
from scipy import stats


def calculate_returns(prices):
    """Calculate daily returns from price series"""
    return prices.pct_change().dropna()


def covariance_matrix(returns):
    """Calculate annualised variance-covariance matrix"""
    return returns.cov() * 252


def historical_var(returns, confidence_level=0.99, horizon=10):
    """
    Historical simulation VaR, as a return (a loss is negative).

    The daily percentile is scaled by the square root of the horizon, which
    assumes daily returns are independent with stable volatility.
    """
    daily_var = np.percentile(returns, (1 - confidence_level) * 100)
    return daily_var * np.sqrt(horizon)


def historical_cvar(returns, confidence_level=0.99, horizon=10):
    """Average of the daily returns at or below the daily VaR, scaled like the VaR"""
    returns = np.asarray(returns)
    daily_var = np.percentile(returns, (1 - confidence_level) * 100)
    return returns[returns <= daily_var].mean() * np.sqrt(horizon)


def normal_var(returns, confidence_level=0.99, horizon=10, include_mean=True):
    """Parametric (normal) VaR, as a return (a loss is negative)"""
    returns = pd.Series(np.asarray(returns))
    mu = returns.mean() * horizon if include_mean else 0.0
    sigma = returns.std() * np.sqrt(horizon)
    return mu - stats.norm.ppf(confidence_level) * sigma


def diversification_benefit(individual_vars, portfolio_var):
    """Percentage by which portfolio VaR is below the average individual VaR"""
    average = np.mean(np.abs(individual_vars))
    if average == 0:
        return 0.0
    return (average - abs(portfolio_var)) / average * 100
