import numpy as np


def cash_flows(face, coupon_rate, years, freq=2):
    """
    Payment times (in years) and amounts. Coupons are counted back from maturity,
    so if the maturity is not a whole number of periods the first one comes early.
    """
    periods = years * freq
    n_payments = max(1, int(np.ceil(periods - 1e-9)))
    times = (periods - np.arange(n_payments - 1, -1, -1)) / freq
    amounts = np.full(n_payments, face * coupon_rate / freq)
    amounts[-1] += face
    return times, amounts


def price_bond(face, coupon_rate, years, ytm, freq=2):
    """Present value of all payments (the full price, including accrued interest)"""
    times, amounts = cash_flows(face, coupon_rate, years, freq)
    return float(np.sum(amounts * (1 + ytm / freq) ** (-times * freq)))


def accrued_interest(face, coupon_rate, years, freq=2):
    """Part of the next coupon already earned; zero on a coupon date"""
    times, _ = cash_flows(face, coupon_rate, years, freq)
    return float(face * coupon_rate / freq * (1 - times[0] * freq))


def duration_macaulay(face, coupon_rate, years, ytm, freq=2):
    """Average time to the payments in years, weighted by present value"""
    times, amounts = cash_flows(face, coupon_rate, years, freq)
    values = amounts * (1 + ytm / freq) ** (-times * freq)
    return float(np.sum(times * values) / np.sum(values))


def duration_modified(mac_dur, ytm, freq=2):
    """Calculate modified duration"""
    return mac_dur / (1 + ytm/freq)


def yield_range(face, coupon_rate, years, price, freq=2):
    """Two yields with the answer between them: 0% to 50%, made wider if needed"""
    def price_at(ytm):
        return price_bond(face, coupon_rate, years, ytm, freq)

    low, high = 0.0, 0.5
    if price > price_at(low):
        low = -0.5
    while price < price_at(high) and high < 8:
        high *= 2
    if not price_at(high) <= price <= price_at(low):
        raise ValueError("No yield between -50% and 800% gives this price.")
    return low, high


def ytm_bisection(face, coupon_rate, years, price, freq=2, tol=1e-6, max_iter=100):
    """Find YTM using bisection method"""
    low, high = yield_range(face, coupon_rate, years, price, freq)

    for _ in range(max_iter):
        mid = (low + high) / 2
        p = price_bond(face, coupon_rate, years, mid, freq)

        if abs(p - price) < tol:
            return mid
        elif p > price:
            low = mid
        else:
            high = mid

    return (low + high) / 2
