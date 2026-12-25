"""Checks against the Excel/VBA workbook and against cases with known answers."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from utils import risk
from utils.black_model import black_1976_call, black_1976_put
from utils.bond import duration_macaulay, price_bond, ytm_bisection
from utils.mortgage import monthly_payment
from utils.term_structure import bootstrap_yield_curve, forward_rates, parse_treasury_csv


# ---------- Excel/VBA workbook results ----------

def test_bond_price_matches_excel():
    assert price_bond(1000, 0.06, 3, 0.056, 1) == pytest.approx(1010.7716716058655)


def test_duration_matches_excel():
    assert duration_macaulay(1000, 0.06, 3, 0.05, 1) == pytest.approx(2.835765042257075)


def test_ytm_reprices_the_bond():
    # Excel shows 0.046051; its bisection stops earlier, so compare to 0.01 of a point
    ytm = ytm_bisection(1000, 0.05, 3, 1010.77, 1)
    assert price_bond(1000, 0.05, 3, ytm, 1) == pytest.approx(1010.77, abs=1e-5)
    assert ytm == pytest.approx(0.046051025390625, abs=1e-4)


def test_black_1976_matches_excel():
    futures = (125 - 10) * np.exp(0.05)
    assert black_1976_call(futures, 105, 1, 0.05, 0.2) == pytest.approx(18.149769827918448)
    assert black_1976_put(futures, 105, 1, 0.05, 0.2) == pytest.approx(3.028859400493399)


def test_mortgage_payment_matches_excel():
    assert monthly_payment(150000, 0.05, 30) == pytest.approx(805.2324345182097)


def test_normal_var_matches_excel():
    # Excel: 10-day 99% VaR without the mean, from a daily standard deviation of 1.3939%
    x = np.random.default_rng(0).normal(size=250)
    returns = (x - x.mean()) / x.std(ddof=1) * 0.013938784336226976
    var = risk.normal_var(returns, 0.99, 10, include_mean=False)
    assert var == pytest.approx(-0.10254147419037457)


# ---------- VaR and CVaR ----------

RETURNS = pd.Series(np.arange(-50, 51) / 1000)  # -5.0% to +5.0%, so percentiles are exact


def test_historical_var_and_cvar_known_values():
    assert risk.historical_var(RETURNS, 0.95, 1) == pytest.approx(-0.045)
    assert risk.historical_cvar(RETURNS, 0.95, 1) == pytest.approx(-0.0475)


def test_historical_measures_scale_with_square_root_of_time():
    for measure in (risk.historical_var, risk.historical_cvar):
        assert measure(RETURNS, 0.95, 10) == pytest.approx(measure(RETURNS, 0.95, 1) * 10 ** 0.5)


def test_historical_var_is_close_to_normal_var_for_normal_returns():
    returns = np.random.default_rng(1).normal(0, 0.01, 200_000)
    assert risk.historical_var(returns, 0.99, 10) == pytest.approx(
        risk.normal_var(returns, 0.99, 10, include_mean=False), rel=0.02)


def test_diversification_benefit():
    assert risk.diversification_benefit([-0.10, -0.20], -0.12) == pytest.approx(20)
    assert risk.diversification_benefit([-0.10, -0.10], -0.10) == pytest.approx(0)


# ---------- Zero curve ----------

def test_bootstrap_recovers_a_known_curve():
    zeros = {0.5: 0.020, 1.0: 0.025, 1.5: 0.030, 2.0: 0.035, 2.5: 0.040, 3.0: 0.045}
    rows = []
    for maturity in zeros:
        times = np.arange(0.5, maturity + 0.25, 0.5)
        discount = np.array([np.exp(-zeros[t] * t) for t in times])
        rows.append({'maturity': maturity, 'coupon': 6.0,
                     'price': 3 * discount.sum() + 100 * discount[-1]})
    curve = bootstrap_yield_curve(pd.DataFrame(rows[::-1]))  # input order must not matter
    assert curve['zero_rate'].tolist() == pytest.approx(list(zeros.values()), abs=1e-9)


def test_bootstrap_with_gaps_reprices_every_bond():
    bonds = pd.DataFrame({'maturity': [0.5, 1, 2, 3, 5, 7, 10],
                          'coupon': [0, 0, 4, 4, 3.5, 4, 4.5],
                          'price': [98.5, 96, 101.5, 102, 100.5, 103, 105]})
    curve = bootstrap_yield_curve(bonds)
    for b in bonds.itertuples():
        times = np.arange(0.5, b.maturity + 0.25, 0.5)
        rates = np.interp(times, curve['maturity'], curve['zero_rate'])
        discount = np.exp(-rates * times)
        assert b.coupon / 2 * discount.sum() + 100 * discount[-1] == pytest.approx(b.price)


def test_bootstrap_rejects_bad_input():
    with pytest.raises(ValueError, match="only once"):
        bootstrap_yield_curve(pd.DataFrame({'maturity': [1, 1], 'coupon': [0, 0], 'price': [96, 97]}))
    with pytest.raises(ValueError, match="No zero rate"):
        bootstrap_yield_curve(pd.DataFrame({'maturity': [0.5], 'coupon': [0], 'price': [150]}))


def test_forward_rate():
    curve = pd.DataFrame({'maturity': [1, 2], 'zero_rate': [0.03, 0.04]})
    assert forward_rates(curve)['forward_rate'].iloc[0] == pytest.approx(0.05)


# ---------- US Treasury file ----------

def test_parse_treasury_csv_uses_latest_day_and_skips_blanks():
    text = 'Date,"3 Mo","2 Yr","10 Yr"\n12/23/2026,4.46,4.86,5.03\n12/24/2026,4.46,,5.04\n'
    day, curve = parse_treasury_csv(text)
    assert day.isoformat() == '2026-12-24'
    assert curve['Maturity (Years)'].tolist() == [0.25, 10]
    assert curve['Yield (%)'].tolist() == [4.46, 5.04]


def test_parse_treasury_csv_rejects_empty_file():
    with pytest.raises(ValueError):
        parse_treasury_csv('Date,"3 Mo"\n')
