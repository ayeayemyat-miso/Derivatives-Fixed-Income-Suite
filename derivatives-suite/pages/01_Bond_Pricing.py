import streamlit as st
import sys
import os
import numpy as np
import pandas as pd
import plotly.graph_objects as go

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from utils.bond import accrued_interest, price_bond, duration_macaulay, duration_modified

st.set_page_config(page_title="Bond Pricing", layout="wide")

st.title("🏷️ Bond Pricing Calculator")
st.markdown("Calculate bond price, Macaulay duration, and modified duration")

# Inputs
col1, col2 = st.columns(2)

with col1:
    face_value = st.number_input("Face Value ($)", 100, 100000, 1000, 100)
    coupon_rate = st.number_input("Coupon Rate (%)", 0.0, 15.0, 5.0, 0.1) / 100
    years = st.number_input("Years to Maturity", 1.0, 30.0, 10.0, 0.5)

with col2:
    ytm = st.number_input("Yield to Maturity (%)", 0.0, 20.0, 6.0, 0.1) / 100
    freq = st.selectbox("Coupon Frequency per Year", [1, 2, 4, 12], index=1)

# Calculate
price = price_bond(face_value, coupon_rate, years, ytm, freq)
mac_dur = duration_macaulay(face_value, coupon_rate, years, ytm, freq)
mod_dur = duration_modified(mac_dur, ytm, freq)

# Results
col_r1, col_r2, col_r3 = st.columns(3)
col_r1.metric("💰 Bond Price", f"${price:,.2f}")
col_r2.metric("⏱️ Macaulay Duration", f"{mac_dur:.2f} years")
col_r3.metric("⚡ Modified Duration", f"{mod_dur:.2f}")

accrued = accrued_interest(face_value, coupon_rate, years, freq)
if accrued > 0.005:
    st.caption(f"The maturity is between coupon dates, so the first coupon comes early. The price includes "
               f"\\${accrued:,.2f} of accrued interest.")

# Sensitivity Analysis
st.subheader("📊 Sensitivity Analysis")
sensitivity_type = st.radio("Show sensitivity to:", ["Yield to Maturity", "Maturity", "Coupon Rate"], horizontal=True)

if sensitivity_type == "Yield to Maturity":
    col_y1, col_y2 = st.columns(2)
    with col_y1:
        ytm_min = st.number_input("Min Yield (%)", 0.0, 10.0, 1.0, 0.5) / 100
    with col_y2:
        ytm_max = st.number_input("Max Yield (%)", 1.0, 20.0, 15.0, 0.5) / 100
    
    if ytm_min >= ytm_max:
        st.error("The minimum yield must be below the maximum yield.")
        st.stop()
    
    yields = np.linspace(ytm_min, ytm_max, 50)
    prices = [price_bond(face_value, coupon_rate, years, y, freq) for y in yields]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=yields*100, y=prices, mode='lines', name='Bond Price'))
    fig.update_layout(title='Price-Yield Relationship', xaxis_title='Yield (%)', yaxis_title='Price ($)')
    st.plotly_chart(fig, width="stretch")
    
elif sensitivity_type == "Maturity":
    maturities = np.linspace(1, 30, 30)
    prices = [price_bond(face_value, coupon_rate, m, ytm, freq) for m in maturities]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=maturities, y=prices, mode='lines+markers', name='Bond Price'))
    fig.update_layout(title='Price vs Maturity', xaxis_title='Years to Maturity', yaxis_title='Price ($)')
    st.plotly_chart(fig, width="stretch")
    
else:
    coupons = np.linspace(0, 0.12, 50)
    prices = [price_bond(face_value, c, years, ytm, freq) for c in coupons]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=coupons*100, y=prices, mode='lines', name='Bond Price'))
    fig.update_layout(title='Price vs Coupon Rate', xaxis_title='Coupon Rate (%)', yaxis_title='Price ($)')
    st.plotly_chart(fig, width="stretch")

# ========== COMPREHENSIVE INTERPRETATION SECTION ==========
st.subheader("📖 How to Interpret Bond Price and Duration")

with st.expander("🎓 Click to understand what these numbers mean", expanded=False):
    st.markdown("""
    ### What Do These Numbers Mean?
    
    **💰 Bond Price:**
    - **Price > Face Value** → Bond trades at **premium** (coupon rate > market yield)
    - **Price < Face Value** → Bond trades at **discount** (coupon rate < market yield)
    - **Price = Face Value** → Bond trades at **par**
    
    **⏱️ Macaulay Duration:**
    - Weighted average time to receive all cash flows (in years)
    - Example: 5.2 years means the payments arrive after 5.2 years on average, weighted by present value
    
    **⚡ Modified Duration:**
    - Measures **interest rate sensitivity**
    - Formula: **%ΔPrice ≈ -Modified Duration × ΔYield**
    - Example: Duration = 5 → 1% yield increase = 5% price decrease
    
    ---
    
    ### How to Use This Calculator
    
    **Try changing these inputs to see effects:**
    
    | Change | Effect on Price | Effect on Duration |
    |--------|----------------|-------------------|
    | Higher Yield | Price DECREASES | Duration DECREASES |
    | Higher Coupon | Price INCREASES | Duration DECREASES |
    | Longer Maturity | Price changes (depends on yield) | Duration usually INCREASES |
    
    **Example Analysis:**
    - If you expect rates to RISE → buy SHORT duration bonds
    - If you expect rates to FALL → buy LONG duration bonds
    """)

with st.expander("🏛️ Why Duration Matters for Financial Regulators", expanded=False):
    st.markdown("""
    ### SVB Bank Case (March 2023)
    
    **What happened:**
    - Silicon Valley Bank (SVB) held a large portfolio of long-dated securities, mostly agency mortgage-backed bonds
    - Its held-to-maturity portfolio had a duration of 6.2 years at the end of 2022
    - It was funded by deposits, most of them uninsured, which could be withdrawn at any time
    - Rates rose quickly in 2022, bond prices fell, and the bank had removed interest rate hedges
    
    **The Math (illustration):**
    - Duration = 6.2 and a rate rise of 3 percentage points
    - Approximate price change = -6.2 × 3% = **-18.6%**
    - This is only a rough guide: duration works best for small changes
    
    **Result:**
    - On 8 March 2023 SVB announced a \\$1.8 billion after-tax loss on the sale of \\$21 billion of securities
    - On 9 March customers withdrew more than \\$40 billion, and the bank was closed the next day
    
    **Lesson:** A bank needs to manage the gap between the duration of its assets and its liabilities, and to have enough
    cash if depositors leave.
    
    **What the Basel standard on Interest Rate Risk in the Banking Book (2016) says:**
    - Banks measure and publish the effect of common interest rate shock scenarios
    - Supervisors look closely at banks whose loss in economic value is above 15% of Tier 1 capital
    - It is part of supervisory review (Pillar 2). There is no fixed capital charge for every bank
    
    **Sources:** [Federal Reserve review of SVB (April 2023)](https://www.federalreserve.gov/publications/2023-April-SVB-Evolution-of-Silicon-Valley-Bank.htm),
    [Basel Committee (2016)](https://www.bis.org/bcbs/publ/d368.htm)
    """)

with st.expander("📚 Hopewell & Kaufman (1973) - Duration Properties", expanded=False):
    st.markdown("""
    **Key Findings from Hopewell & Kaufman (1973) - "Bond Price Volatility and Term to Maturity"**
    
    | Property | Relationship |
    |----------|--------------|
    | Duration vs Maturity | Usually increases, at a decreasing rate. For bonds far below par it can fall at very long maturities |
    | Duration vs Coupon | DECREASES as coupon increases |
    | Duration vs Yield | DECREASES as yield increases |
    | Zero-coupon bonds | Duration = Time to maturity |
    
    **Why This Matters:**
    - Duration is NOT simply time to maturity
    - Higher coupon bonds are LESS sensitive to rate changes
    - Lower yields mean longer durations, so bonds bought when yields were near zero
      (2020-2021) were more exposed when rates rose in 2022-2023
    """)

# Duration explanation (keeping original but enhanced)
with st.expander("📚 Understanding Duration (Quick Reference)", expanded=False):
    st.markdown("""
    **Duration measures interest rate risk:**
    
    - **Macaulay Duration**: Weighted average time to receive cash flows
    - **Modified Duration**: Approximate % change in price for 1% change in yield
    
    **Formula:** %ΔPrice ≈ -Modified Duration × ΔYield
    
    **Example:** If Modified Duration = 5, a 1% increase in yield → 5% price decrease
    
    **SVB Bank Case (2023):** Losses on long-dated securities, funded by deposits that could leave quickly, played a large part in the failure.
    """)

st.caption("📊 Bond pricing uses present value of future cash flows | Duration is key for risk management")