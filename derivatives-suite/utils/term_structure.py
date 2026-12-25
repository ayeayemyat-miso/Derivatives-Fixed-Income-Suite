import io
import urllib.request
from datetime import date

import numpy as np
import pandas as pd
from scipy.optimize import brentq

TREASURY_URL = (
    "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/"
    "daily-treasury-rates.csv/{year}/all?type=daily_treasury_yield_curve"
    "&field_tdr_date_value={year}&page&_format=csv"
)

TREASURY_MATURITIES = {
    '1 Mo': 1 / 12, '2 Mo': 2 / 12, '3 Mo': 0.25, '4 Mo': 4 / 12, '6 Mo': 0.5,
    '1 Yr': 1, '2 Yr': 2, '3 Yr': 3, '5 Yr': 5, '7 Yr': 7,
    '10 Yr': 10, '20 Yr': 20, '30 Yr': 30,
}


def coupon_times(maturity):
    """Semi-annual payment times, counted back from maturity"""
    n = int(np.ceil(round(maturity * 2, 9)))
    return maturity - 0.5 * np.arange(n - 1, -1, -1)


def bootstrap_yield_curve(bond_data):
    """
    Bootstrap a zero-coupon curve from bond prices, shortest maturity first.

    Each bond's earlier cash flows are discounted with the zero rates already
    found, so only its own maturity's rate is solved for. Between maturities,
    zero rates are interpolated linearly.

    bond_data: DataFrame with columns ['maturity', 'coupon', 'price'], where
    coupon is the annual coupon per 100 face value, paid twice a year.
    Returns continuously compounded zero rates as decimals.
    """
    bonds = bond_data.sort_values('maturity')
    if bonds['maturity'].duplicated().any():
        raise ValueError("Each maturity can appear only once.")

    known_t, known_r = [], []
    for bond in bonds.itertuples(index=False):
        times = coupon_times(bond.maturity)
        cash_flows = np.full(len(times), bond.coupon / 2)
        cash_flows[-1] += 100

        def price_error(rate):
            rates = np.interp(times, known_t + [bond.maturity], known_r + [rate])
            return np.sum(cash_flows * np.exp(-rates * times)) - bond.price

        try:
            rate = brentq(price_error, -0.10, 1.0)
        except ValueError:
            raise ValueError(
                f"No zero rate between -10% and 100% fits the {bond.maturity:g}-year bond. "
                "Check its price and coupon."
            ) from None
        known_t.append(bond.maturity)
        known_r.append(rate)

    return pd.DataFrame({'maturity': known_t, 'zero_rate': known_r})


def forward_rates(zero_curve):
    """Calculate forward rates from zero curve"""
    forwards = []
    for i in range(len(zero_curve) - 1):
        t1 = zero_curve.iloc[i]['maturity']
        t2 = zero_curve.iloc[i + 1]['maturity']
        r1 = zero_curve.iloc[i]['zero_rate']
        r2 = zero_curve.iloc[i + 1]['zero_rate']

        forward = (r2 * t2 - r1 * t1) / (t2 - t1)
        forwards.append({'period': f'{t1}-{t2}', 'forward_rate': forward})

    return pd.DataFrame(forwards)


def parse_treasury_csv(text):
    """Return (date, curve) for the latest day in a US Treasury par yield CSV"""
    table = pd.read_csv(io.StringIO(text))
    if table.empty:
        raise ValueError("The US Treasury file has no rows.")
    table['Date'] = pd.to_datetime(table['Date'], format='%m/%d/%Y')
    latest = table.sort_values('Date').iloc[-1]
    curve = pd.DataFrame([
        {'Treasury': name, 'Maturity (Years)': years, 'Yield (%)': float(latest[name])}
        for name, years in TREASURY_MATURITIES.items()
        if name in table.columns and pd.notna(latest[name])
    ])
    if curve.empty:
        raise ValueError("The US Treasury file has no yields for the latest day.")
    return latest['Date'].date(), curve


def fetch_treasury_curve(today=None):
    """Download the latest official US Treasury par yield curve"""
    year = (today or date.today()).year
    error = None
    for y in (year, year - 1):  # early January may have no rows yet
        request = urllib.request.Request(
            TREASURY_URL.format(year=y), headers={'User-Agent': 'Mozilla/5.0'}
        )
        try:
            with urllib.request.urlopen(request, timeout=20) as response:
                return parse_treasury_csv(response.read().decode('utf-8'))
        except ValueError as e:
            error = e
    raise error
