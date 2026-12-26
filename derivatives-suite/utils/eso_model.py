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

    Returns None if the stock is so close to the barrier that this would need a
    very large tree.
    """
    distance = np.log(barrier / S)
    layer_steps = sigma ** 2 * T / max(distance ** 2, 1e-12)
    layer = max(1, int(np.sqrt(min_steps / layer_steps)))
    # Round so that the layer lands on the barrier or just above it, never just below
    whole = int if distance > 0 else lambda x: int(np.ceil(x))
    while whole(layer ** 2 * layer_steps) <= min_steps:
        layer += 1
    steps = whole(layer ** 2 * layer_steps)
    return steps if steps <= 5 * min_steps else None


def _tree_values(S, K, T, r, sigma, q, vesting, exit_rate, barrier, steps, extra=0):
    """
    Values today at the stock prices S * up^extra, ..., S, ..., S * up^-extra
    (lowest first). With extra=0 this is the ordinary tree with one value.
    """
    dt = T / steps
    up = np.exp(sigma * np.sqrt(dt))
    prob_up = (np.exp((r - q) * dt) - 1 / up) / (up - 1 / up)
    if not 0 <= prob_up <= 1:
        raise ValueError("The tree needs more steps for these inputs.")
    discount = np.exp(-r * dt)
    leave = exit_rate * dt

    def stock_prices(step):
        size = step + extra
        return S * up ** (2.0 * np.arange(size + 1) - size)

    value = np.maximum(stock_prices(steps) - K, 0)
    for i in range(steps - 1, -1, -1):
        stock = stock_prices(i)
        hold = discount * (prob_up * value[1:] + (1 - prob_up) * value[:-1])
        value = (1 - leave) * hold
        if i * dt >= vesting - 1e-9:
            value = value + leave * np.maximum(stock - K, 0)
            value = np.where(stock >= barrier * (1 - 1e-12), stock - K, value)

    return stock_prices(0), value


def hull_white_eso(S, K, T, r, sigma, q, vesting, exit_rate, multiple, min_steps=200):
    """
    Employee stock option value, Hull and White (2004) binomial tree.

    - Before vesting the option cannot be exercised, and leavers lose it.
    - After vesting it is exercised once the stock reaches multiple x strike.
    - Employees leave at exit_rate a year. After vesting, leavers exercise if
      the option is in the money.
    """
    barrier = K * multiple
    if vesting <= 0 and S >= barrier:
        return float(S - K)

    steps = barrier_steps(S, barrier, T, sigma, min_steps)
    if steps is not None:
        _, value = _tree_values(S, K, T, r, sigma, q, vesting, exit_rate, barrier, steps)
        return float(value[0])

    # Stock very close to the barrier: put the nodes on the barrier instead of on
    # the stock price, and read the value off a curve through the nearest nodes.
    steps = 5 * min_steps
    prices, values = _tree_values(barrier, K, T, r, sigma, q, vesting, exit_rate, barrier, steps, extra=4)
    if S < barrier:
        prices, values = prices[:3], values[:3]
    else:
        prices, values = prices[2:], values[2:]
    curve = np.polyfit(np.log(prices / barrier), values, 2)
    return float(np.polyval(curve, np.log(S / barrier)))
