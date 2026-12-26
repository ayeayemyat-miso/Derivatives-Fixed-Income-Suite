import streamlit as st
import sys
import os
import pandas as pd
import plotly.graph_objects as go

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from utils.taylor import coefficient_table, durbin_watson_stat, fit_rule, load_data

st.set_page_config(page_title="Taylor Rule Analysis", layout="wide")

st.title("🎛️ Taylor Rule Analysis")
st.markdown("Did the Federal Reserve set interest rates differently after 2000? This page estimates a "
            "Taylor-type rule on US data for the Greenspan years and the start of Bernanke's term (1987-2006).")

data = load_data()
LABELS = {"const": "Intercept", "inflation": "Inflation", "unemployment": "Unemployment",
          "from_2000": "From 2000 (dummy)"}

simple = fit_rule(data, ["inflation", "unemployment"])
shift = fit_rule(data, ["inflation", "unemployment", "from_2000"])
# The second rule at its pre-2000 level: what it says without the shift
pre_2000_rule = shift.fittedvalues - shift.params["from_2000"] * data["from_2000"]

# ========== RESULT ==========
st.subheader("📊 Main Result")
drop = shift.params["from_2000"]
col1, col2, col3 = st.columns(3)
col1.metric("Shift in the rate from 2000", f"{drop:.2f} points")
col2.metric("R² without the shift", f"{simple.rsquared:.3f}")
col3.metric("R² with the shift", f"{shift.rsquared:.3f}")
st.markdown(f"For the same inflation and unemployment, the fed funds rate was about **{-drop:.1f} percentage "
            f"points lower** from 2000 than before (t = {shift.tvalues['from_2000']:.1f}).")

# ========== CHART ==========
st.subheader("📈 Actual Rate and Estimated Rule")
fig = go.Figure()
fig.add_vrect(x0="2000-01-01", x1="2006-10-01", fillcolor="gray", opacity=0.12, line_width=0,
              annotation_text="From 2000", annotation_position="top left")
fig.add_trace(go.Scatter(x=data.index, y=data["fed_funds"], mode="lines", name="Actual fed funds rate",
                         line=dict(color="#1f77b4", width=3)))
fig.add_trace(go.Scatter(x=data.index, y=simple.fittedvalues, mode="lines", name="Rule without shift",
                         line=dict(color="#7f7f7f", width=2, dash="dot")))
fig.add_trace(go.Scatter(x=data.index, y=pre_2000_rule, mode="lines", name="Rule at its pre-2000 level",
                         line=dict(color="#d62728", width=2, dash="dash")))
fig.update_layout(xaxis_title="Year", yaxis_title="Interest rate (%)", hovermode="x unified",
                  yaxis_tickformat=".2f", legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0))
st.plotly_chart(fig, width="stretch")
st.caption("The space between the red and blue lines after 2000 is how far the rate was below the rule's old level.")

# ========== REGRESSIONS ==========
st.subheader("📋 Regression Results")
for column, title, result in zip(st.columns(2), ["Rule without shift", "Rule with a shift from 2000"],
                                 [simple, shift]):
    with column:
        st.markdown(f"**{title}**")
        st.dataframe(coefficient_table(result).rename(index=LABELS).round(3), width="stretch")
        st.caption(f"R² = {result.rsquared:.3f} | {int(result.nobs)} quarters | "
                   f"Durbin-Watson = {durbin_watson_stat(result):.2f}")

st.markdown("""
**How to read it**
- **Inflation above 1:** the rate moves by more than inflation, so the real rate rises. This is the Taylor principle.
- **Unemployment below 0:** the rate falls when unemployment rises.
""")

# ========== LIMITS ==========
with st.expander("⚠️ Limits of This Analysis", expanded=True):
    st.markdown("""
    - **Errors are strongly related over time** (Durbin-Watson is far below 2), partly because the Fed moves rates
      slowly. Newey-West standard errors allow for this, but the t-values should still be read with care.
    - **This is not Taylor's original rule.** Unemployment is used instead of the output gap, and the weights are
      estimated, not fixed at 0.5.
    - **The shift covers all of 2000-2006.** It does not show in which years, or why, the rate was lower.
    - **Data as published later**, not what the Fed could see at the time.
    """)

with st.expander("📚 Background: Taylor (1993) and the 'Off Track' Debate"):
    st.markdown("""
    **Taylor's original rule (1993):** i = 2 + π + 0.5(π - 2) + 0.5(output gap)

    **The debate:** Taylor (2007) argued that rates were too low from about 2002 to 2005 and that this fed the
    housing boom. Bernanke (2010) disagreed, saying that a rule based on expected inflation
    fits the Fed's choices much better.

    **References**
    - Taylor, J. (1993), "Discretion versus Policy Rules in Practice"
    - Taylor, J. (2007), "Housing and Monetary Policy"
    - Bernanke, B. (2010), "Monetary Policy and the Housing Bubble"
    """)

with st.expander("🗂️ Data"):
    st.dataframe(data.rename(columns={"fed_funds": "Fed funds (%)", "inflation": "Inflation (%)",
                                      "unemployment": "Unemployment (%)", "from_2000": "From 2000"}).round(2),
                 width="stretch")

st.caption("Data: US fed funds rate, yearly CPI inflation and unemployment, 1987 Q4 to 2006 Q4, from the project's "
           "Excel workbook and compared with FRED (Federal Reserve Bank of St. Louis). That check found "
           "one wrong value, now corrected: the fed funds rate for 2006 Q3 is 5.24%, not 6.15%.")
