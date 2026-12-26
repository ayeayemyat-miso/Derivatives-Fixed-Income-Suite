"""Taylor-type rule for the US federal funds rate, 1987 Q4 to 2006 Q4."""
from pathlib import Path

import pandas as pd
import statsmodels.api as sm
from statsmodels.stats.stattools import durbin_watson

DATA_FILE = Path(__file__).resolve().parents[1] / "data" / "taylor_rule.csv"


def load_data():
    """Quarterly fed funds rate, inflation and unemployment in %, and a dummy for 2000 onwards"""
    data = pd.read_csv(DATA_FILE, parse_dates=["date"], index_col="date")
    data["from_2000"] = (data.index.year >= 2000).astype(int)
    return data


def fit_rule(data, columns, lags=4):
    """
    OLS of the fed funds rate on the given columns. Standard errors are Newey-West
    (HAC), because the errors of neighbouring quarters are strongly related.
    """
    return sm.OLS(data["fed_funds"], sm.add_constant(data[columns])).fit(
        cov_type="HAC", cov_kwds={"maxlags": lags})


def coefficient_table(result):
    return pd.DataFrame({"Coefficient": result.params, "Std. error (HAC)": result.bse,
                         "t": result.tvalues, "p-value": result.pvalues})


def durbin_watson_stat(result):
    return float(durbin_watson(result.resid))
