import numpy as np
from scipy.stats import norm


def black_scholes(S, K, T, r, sigma, q=0, option_type="call"):
    """Standard Black-Scholes formula"""
    if T <= 0:
        return max(0, S - K) if option_type == "call" else max(0, K - S)

    d1 = (np.log(S / K) + (r - q + 0.5 * sigma ** 2) * T) / (sigma * np.sqrt(T))
    d2 = d1 - sigma * np.sqrt(T)

    if option_type == "call":
        value = S * np.exp(-q * T) * norm.cdf(d1) - K * np.exp(-r * T) * norm.cdf(d2)
    else:
        value = K * np.exp(-r * T) * norm.cdf(-d2) - S * np.exp(-q * T) * norm.cdf(-d1)

    return value


def barrier_steps(S, barrier, T, sigma, min_steps):
    """
    Smallest number of steps above min_steps that puts a layer of tree
    nodes on the exercise barrier (Boyle and Lau, 1994). Without this the value
    jumps around as the number of steps changes.
    """
    distance = np.log(barrier / S)
    if distance <= 0:
        return min_steps
    layer_steps = sigma ** 2 * T / distance ** 2
    layer = max(1, int(np.sqrt(min_steps / layer_steps)))
    while int(layer ** 2 * layer_steps) <= min_steps:
        layer += 1
    steps = int(layer ** 2 * layer_steps)
    # A barrier very close to the stock price would need a huge tree
    return steps if steps <= 5 * min_steps else min_steps


def hull_white_eso(S, K, T, r, sigma, q, vesting, exit_rate, multiple, min_steps=200):
    """
    Employee stock option value, Hull and White (2004) binomial tree.

    - Before vesting the option cannot be exercised, and leavers lose it.
    - After vesting it is exercised once the stock reaches multiple x strike.
    - Employees leave at exit_rate a year. After vesting, leavers exercise if
      the option is in the money.
    """
    steps = barrier_steps(S, K * multiple, T, sigma, min_steps)
    dt = T / steps
    up = np.exp(sigma * np.sqrt(dt))
    prob_up = (np.exp((r - q) * dt) - 1 / up) / (up - 1 / up)
    if not 0 <= prob_up <= 1:
        raise ValueError("The tree needs more steps for these inputs.")
    discount = np.exp(-r * dt)
    leave = exit_rate * dt

    value = np.maximum(S * up ** (2.0 * np.arange(steps + 1) - steps) - K, 0)
    for i in range(steps - 1, -1, -1):
        stock = S * up ** (2.0 * np.arange(i + 1) - i)
        hold = discount * (prob_up * value[1:] + (1 - prob_up) * value[:-1])
        value = (1 - leave) * hold
        if i * dt >= vesting - 1e-9:
            value = value + leave * np.maximum(stock - K, 0)
            value = np.where(stock >= K * multiple * (1 - 1e-12), stock - K, value)

    return float(value[0])
