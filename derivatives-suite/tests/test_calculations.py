"""Checks against the Excel/VBA workbook and against cases with known answers."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from utils import risk
from utils.black_model import black_1976_call, black_1976_greeks, black_1976_put
from utils.bond import accrued_interest, duration_macaulay, price_bond, ytm_bisection
from utils.eso_model import black_scholes, hull_white_eso
from utils.mortgage import amortization_schedule, monthly_payment, refinancing_rate, strip_values
from utils.portfolio import efficient_frontier, max_sharpe, min_variance, portfolio_stats
from utils.taylor import fit_rule, load_data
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


# ---------- Bonds: special cases ----------

def test_bond_price_at_and_near_zero_yield():
    # At zero yield the price is all payments added together
    for ytm in (0, 1e-18, -8.7e-19, 1e-10):
        assert price_bond(1000, 0.05, 10, ytm, 2) == pytest.approx(1500)


def test_maturity_between_coupon_dates():
    assert price_bond(1000, 0, 10.5, 0.06, 1) == pytest.approx(1000 / 1.06 ** 10.5)
    assert duration_macaulay(1000, 0, 10.5, 0.06, 1) == pytest.approx(10.5)
    assert accrued_interest(1000, 0.06, 10.5, 1) == pytest.approx(30)
    assert accrued_interest(1000, 0.06, 10, 2) == 0
    assert price_bond(1000, 0.06, 10.5, 0.05, 1) == pytest.approx(
        price_bond(1000, 0.06, 11, 0.05, 1) * 1.05 ** 0.5)


def test_duration_matches_a_small_yield_change():
    base = price_bond(1000, 0.05, 10, 0.06, 2)
    slope = (price_bond(1000, 0.05, 10, 0.0601, 2) - price_bond(1000, 0.05, 10, 0.0599, 2)) / 0.0002
    modified = duration_macaulay(1000, 0.05, 10, 0.06, 2) / 1.03
    assert modified == pytest.approx(-slope / base, rel=1e-5)


@pytest.mark.parametrize("face, price", [(1000, 1600), (100000, 2000), (1000, 1500)])
def test_ytm_outside_the_usual_range(face, price):
    ytm = ytm_bisection(face, 0.05, 10, price, 2)
    assert price_bond(face, 0.05, 10, ytm, 2) == pytest.approx(price, abs=1e-5)


def test_ytm_rejects_impossible_prices():
    with pytest.raises(ValueError):
        ytm_bisection(100000, 0, 1, 100, 1)


# ---------- Black (1976) Greeks ----------

def test_black_greeks_match_small_changes():
    F, K, T, r, sigma = 120.9, 100, 1, 0.05, 0.2
    call, put, vega = black_1976_greeks(F, K, T, r, sigma)
    for price, delta in ((black_1976_call, call), (black_1976_put, put)):
        assert delta == pytest.approx((price(F + .01, K, T, r, sigma) - price(F - .01, K, T, r, sigma)) / .02, abs=1e-6)
        assert vega == pytest.approx((price(F, K, T, r, .2001) - price(F, K, T, r, .1999)) / .02, abs=1e-6)


# ---------- Taylor Rule ----------

def test_taylor_rule_matches_excel():
    data = load_data()
    assert len(data) == 77 and data["from_2000"].sum() == 28
    simple = fit_rule(data, ["inflation", "unemployment"])
    assert simple.rsquared == pytest.approx(0.5552073666487835)
    assert simple.params.tolist() == pytest.approx([5.311660677807988, 1.424146014524769, -0.8975691974222951])
    shift = fit_rule(data, ["inflation", "unemployment", "from_2000"])
    assert shift.rsquared == pytest.approx(0.8482695667780619)
    assert shift.params.tolist() == pytest.approx(
        [9.20812261596594, 1.1987901634756433, -1.3041857578123492, -2.6720401181567763])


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


# ---------- Employee stock options (Hull-White 2004) ----------
# Expected values come from the VBA code published by Byrne, Shang and Zhang (2018),
# https://ssrn.com/abstract=3098879

ESO = dict(S=100, K=100, T=10, r=0.06, sigma=0.2, q=0, vesting=2, exit_rate=0.04, multiple=2)


@pytest.mark.parametrize("change, expected", [
    ({}, 34.96051946704915),
    ({"S": 40}, 3.995451721697814),
    ({"S": 90}, 28.871208827729344),
    ({"S": 140}, 61.11839346837023),
    ({"sigma": 0.5}, 45.881096901664144),
    ({"multiple": 1.2}, 21.046903337324608),
    ({"r": 0.03}, 28.54042685572318),
    ({"vesting": 5}, 34.34866941007184),
    ({"exit_rate": 0.15}, 23.78354669025663),
])
def test_eso_matches_published_vba(change, expected):
    assert hull_white_eso(**{**ESO, **change}, min_steps=50) == pytest.approx(expected, abs=1e-6)


def test_eso_without_employee_features_is_black_scholes():
    value = hull_white_eso(100, 100, 5, 0.04, 0.35, 0.02, 0, 0, 1000, min_steps=1000)
    assert value == pytest.approx(black_scholes(100, 100, 5, 0.04, 0.35, 0.02), abs=0.02)


@pytest.mark.parametrize("change, expected", [
    # From a separate finite-difference solver, for stock prices close to the exercise level
    ({"S": 149, "vesting": 0}, 49.448),
    ({"S": 105, "multiple": 1.1, "vesting": 0}, 9.195),
    ({"S": 149}, 56.346),
    ({"S": 150}, 57.059),
    ({"S": 152}, 58.493),
    ({"S": 200}, 95.131),
])
def test_eso_near_and_above_the_exercise_level(change, expected):
    base = dict(S=100, K=100, T=5, r=0.04, sigma=0.35, q=0.02, vesting=2, exit_rate=0.05, multiple=1.5)
    assert hull_white_eso(**{**base, **change}) == pytest.approx(expected, abs=0.03)


# ---------- IO/PO strips ----------

def test_strips_at_the_loan_rate_add_up_to_the_loan():
    loan = amortization_schedule(300000, 0.05, 30)
    io, po = strip_values(loan, 0.05, 12)
    assert (io, po) == pytest.approx((170771.10, 129228.90), abs=0.01)
    # At the loan rate, early repayment moves value between strips but not the total
    fast_io, fast_po = strip_values(loan, 0.05, 12, 0.2)
    assert fast_io + fast_po == pytest.approx(300000)
    assert fast_io < io


def test_strips_react_to_market_rates():
    loan = amortization_schedule(300000, 0.05, 30)
    low, high = strip_values(loan, 0.04, 12), strip_values(loan, 0.06, 12)
    assert low[0] > high[0] and low[1] > high[1]  # discounting only
    low = strip_values(loan, 0.04, 12, refinancing_rate(0.05, 0.04))
    high = strip_values(loan, 0.06, 12, refinancing_rate(0.05, 0.06))
    assert low[0] < high[0] and low[1] > high[1]  # refinancing hurts IO, helps PO


# ---------- Portfolio optimisation ----------

MEAN = pd.Series({"MSFT": 0.08, "AAPL": 0.12, "KO": 0.05})
COV = pd.DataFrame(np.diag([0.04, 0.09, 0.01]), index=MEAN.index, columns=MEAN.index)


def test_uncorrelated_portfolios_match_the_exact_formulas():
    # With no correlation: min variance ~ 1/variance, max Sharpe ~ excess return/variance
    inverse = 1 / pd.Series(np.diag(COV), index=MEAN.index)
    tangent = (MEAN - 0.02) * inverse
    assert np.allclose(min_variance(MEAN, COV), inverse / inverse.sum(), atol=1e-4)
    assert np.allclose(max_sharpe(MEAN, COV, 0.02), tangent / tangent.sum(), atol=1e-4)


def test_stock_order_does_not_change_the_answer():
    # Yahoo sorts stocks alphabetically; weights must stay with the right stock
    order = sorted(MEAN.index)
    first = max_sharpe(MEAN, COV, 0.02)
    second = max_sharpe(MEAN[order], COV.loc[order, order], 0.02)
    assert np.allclose(first, second[first.index], atol=1e-4)
    assert portfolio_stats(first, MEAN, COV) == pytest.approx(portfolio_stats(first[order], MEAN, COV))


def test_frontier_beats_random_portfolios():
    frontier = efficient_frontier(MEAN, COV)
    assert frontier["Volatility"].is_monotonic_increasing
    best = portfolio_stats(max_sharpe(MEAN, COV, 0.02), MEAN, COV, 0.02)[2]
    for row in np.random.default_rng(1).dirichlet(np.ones(3), 300):
        ret, vol, sharpe = portfolio_stats(pd.Series(row, index=MEAN.index), MEAN, COV, 0.02)
        assert sharpe <= best + 1e-9
        if ret >= frontier["Return"].iloc[0]:
            assert vol >= np.interp(ret, frontier["Return"], frontier["Volatility"]) - 1e-3


def test_max_sharpe_needs_a_return_above_the_risk_free_rate():
    with pytest.raises(ValueError):
        max_sharpe(MEAN, COV, 0.2)
