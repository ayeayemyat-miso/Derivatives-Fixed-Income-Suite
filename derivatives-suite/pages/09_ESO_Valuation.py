import streamlit as st
import sys
import os
import numpy as np
import pandas as pd
import plotly.graph_objects as go

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from utils.eso_model import black_scholes, hull_white_eso

st.set_page_config(page_title="ESO Valuation", layout="wide")

st.title("🌟 Employee Stock Option (ESO) Valuation Tool")
st.markdown("""
Values employee stock options with the **Hull-White (2004)** binomial tree. It allows for vesting,
early exercise and employees leaving, which the Black-Scholes model does not.
""")

# ========== SIDEBAR INPUTS ==========
with st.sidebar:
    st.markdown("## 📊 Market Inputs")
    S = st.number_input("Current Stock Price ($)", 10.0, 500.0, 100.0, 5.0)
    K = st.number_input("Strike Price ($)", 10.0, 500.0, 100.0, 5.0)
    T = st.slider("Time to Maturity (years)", 1.0, 10.0, 5.0, 0.5)
    r = st.slider("Risk-Free Rate (%)", 0.0, 10.0, 4.0, 0.25) / 100
    sigma = st.slider("Volatility (%)", 10, 80, 35, 5) / 100
    q = st.slider("Dividend Yield (%)", 0.0, 8.0, 2.0, 0.25) / 100

    st.markdown("## 🏢 ESO-Specific Inputs")
    vesting = st.slider("Vesting Period (years)", 0.0, 4.0, 2.0, 0.5)
    multiple = st.slider("Early Exercise Multiple", 1.1, 3.0, 1.5, 0.1,
                         help="Employees exercise once the stock reaches this multiple of the strike price.")
    exit_rate = st.slider("Employee Exit Rate (% a year)", 0.0, 20.0, 5.0, 1.0,
                          help="Share of employees who leave each year.") / 100

if vesting > T:
    st.error("The vesting period cannot be longer than the time to maturity.")
    st.stop()

# ========== CALCULATIONS ==========
base = dict(S=S, K=K, T=T, r=r, sigma=sigma, q=q,
            vesting=vesting, exit_rate=exit_rate, multiple=multiple)


def eso_value_with(**changes):
    return hull_white_eso(**{**base, **changes})


bs_value = black_scholes(S, K, T, r, sigma, q, "call")
eso_value = eso_value_with()
no_exit_value = eso_value_with(exit_rate=0.0)
diff = eso_value - bs_value
pct_diff = diff / bs_value * 100 if bs_value > 0.005 else None

# ========== RESULTS DISPLAY ==========
st.subheader("📊 Valuation Results")

col1, col2, col3 = st.columns(3)

with col1:
    st.metric("📊 Black-Scholes Value", f"${bs_value:.2f}")
    st.caption("European option held to maturity")

with col2:
    st.metric("🎯 Hull-White ESO Value", f"${eso_value:.2f}")
    st.caption("With vesting, early exercise and exits")

with col3:
    st.metric("Difference", f"{'-' if diff < 0 else ''}${abs(diff):.2f}", delta=f"{pct_diff:.1f}%" if pct_diff is not None else None)
    st.caption("Effect of the employee features")

# ========== WHERE THE DIFFERENCE COMES FROM ==========
st.subheader("📖 Where the Difference Comes From")

st.dataframe(pd.DataFrame({
    "Step": [
        "Black-Scholes",
        f"Exercise at {multiple:.1f}x the strike, after {vesting:.1f} years of vesting",
        f"{exit_rate:.0%} of employees leave each year",
    ],
    "Change": ["", f"{no_exit_value - bs_value:+.2f}", f"{eso_value - no_exit_value:+.2f}"],
    "Value ($)": [f"{bs_value:.2f}", f"{no_exit_value:.2f}", f"{eso_value:.2f}"],
}), width="stretch", hide_index=True)

st.markdown(f"""
- After vesting, the model exercises once the stock reaches **\\${K * multiple:,.2f}**
  ({multiple:.1f} x the \\${K:,.2f} strike).
- About **{1 - np.exp(-exit_rate * vesting):.0%}** of employees leave before vesting and lose their options.
- Employees who leave after vesting exercise if the option is in the money. Otherwise it is lost.
""")

# ========== SENSITIVITY ANALYSIS ==========
st.subheader("📊 Sensitivity Analysis")

sensitivity_type = st.radio(
    "Select parameter to analyze:",
    ["Volatility", "Stock Price", "Exercise Multiple", "Vesting Period", "Exit Rate"],
    horizontal=True
)

# name: (model input, values, chart scale, axis title, current value, note)
options = {
    "Volatility": ("sigma", np.linspace(0.1, 0.8, 29), 100, "Volatility (%)", sigma,
                   "Higher volatility raises the option value."),
    "Stock Price": ("S", np.linspace(S * 0.5, S * 1.5, 41), 1, "Stock Price ($)", S,
                    "The ESO value rises with the stock price."),
    "Exercise Multiple": ("multiple", np.linspace(1.1, 3.0, 39), 1, "Early Exercise Multiple", multiple,
                          "A higher multiple means employees wait longer. This usually raises the value, "
                          "unless dividends are high."),
    "Vesting Period": ("vesting", np.linspace(0, min(5.0, T), 21), 1, "Vesting Period (years)", vesting,
                       "Vesting has two opposite effects: more employees leave with nothing, but the others "
                       "cannot exercise too early. The value can therefore move either way."),
    "Exit Rate": ("exit_rate", np.linspace(0, 0.20, 21), 100, "Employee Exit Rate (% a year)", exit_rate,
                  "A higher exit rate lowers the value."),
}
key, values, scale, axis_title, current, note = options[sensitivity_type]

fig = go.Figure()
if key in ("sigma", "S"):
    bs_vals = [black_scholes(**{**dict(S=S, K=K, T=T, r=r, sigma=sigma, q=q), key: v}) for v in values]
    fig.add_trace(go.Scatter(x=values * scale, y=bs_vals, name="Black-Scholes", mode="lines",
                             line=dict(color='blue', width=2)))
fig.add_trace(go.Scatter(x=values * scale, y=[eso_value_with(**{key: v}) for v in values],
                         name="Hull-White ESO", mode="lines", line=dict(color='green', width=2)))
fig.add_vline(x=current * scale, line_dash="dash", line_color="gray", annotation_text="Current")
fig.update_layout(title=f"ESO Value vs {sensitivity_type}", xaxis_title=axis_title,
                  yaxis_title="Option Value ($)", hovermode="x unified")
st.plotly_chart(fig, width="stretch")
st.caption(note)

# ========== WHAT-IF ==========
st.subheader("🔧 What If One Input Changes?")

scenarios = [
    ("Volatility +10 points", dict(sigma=sigma + 0.10)),
    ("Stock price +10%", dict(S=S * 1.10)),
    ("Exercise multiple +0.5", dict(multiple=multiple + 0.5)),
    ("Exit rate +5 points", dict(exit_rate=exit_rate + 0.05)),
]
if vesting + 1 <= T:
    scenarios.append(("Vesting +1 year", dict(vesting=vesting + 1)))

rows = []
for label, change in scenarios:
    new_value = eso_value_with(**change)
    rows.append({"Change": label, "ESO Value": f"${new_value:.2f}",
                 "Effect": f"{(new_value / eso_value - 1) * 100:+.1f}%" if eso_value > 0.005 else "n/a"})
st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)

# ========== METHOD ==========
with st.expander("📚 How the Model Works", expanded=False):
    st.markdown("""
    The stock price moves up or down in small steps, and the option is valued backwards from maturity:

    1. **At maturity:** the option is worth the stock price minus the strike, or zero.
    2. **Before vesting:** it cannot be exercised, and employees who leave lose it.
    3. **After vesting, stock at or above multiple x strike:** the employee exercises.
    4. **After vesting, stock below that level:** the employee holds, unless they leave. Leavers exercise
       if the option is in the money.

    The number of steps is chosen so that a layer of the tree sits on the exercise price. This stops the
    result from jumping when the number of steps changes.

    ### Limits
    - Volatility, interest rate, dividend yield and exit rate are constant.
    - All employees exercise at the same multiple.
    - Blackout periods and dilution are not included.

    ### References
    - Hull, J. and White, A. (2004), "How to Value Employee Stock Options", *Financial Analysts Journal*
    - Boyle, P. and Lau, S. H. (1994), "Bumping Up Against the Barrier with the Binomial Method",
      *Journal of Derivatives*
    - Byrne, B., Shang, Q. and Zhang, Y. (2018), "Accounting for Employee Stock Options: Accelerating
      Convergence", [SSRN 3098879](https://ssrn.com/abstract=3098879). Results were checked against the
      authors' [published VBA code](https://sites.google.com/view/brian-byrne-data-analytics/employee-stock-options).
    """)

st.markdown("---")
st.caption("Educational tool, not an accounting valuation. Part of the Derivatives & Fixed Income Suite.")
