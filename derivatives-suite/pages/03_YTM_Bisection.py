import streamlit as st
import sys
import os
import numpy as np
import pandas as pd
import plotly.graph_objects as go

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from utils.bond import price_bond, yield_range, ytm_bisection

st.set_page_config(page_title="YTM Calculator", layout="wide")

st.title("🎯 Yield to Maturity Calculator")
st.markdown("Calculate YTM using the Bisection numerical method")

# Inputs
col1, col2 = st.columns(2)

with col1:
    face_value = st.number_input("Face Value ($)", 100, 100000, 1000, 100)
    coupon_rate = st.number_input("Coupon Rate (%)", 0.0, 15.0, 5.0, 0.1) / 100
    years = st.number_input("Years to Maturity", 1.0, 30.0, 10.0, 0.5)

with col2:
    market_price = st.number_input("Current Market Price ($)", 1.0, 200000.0, 950.0, 5.0,
                                   help="Full price, including any accrued interest")
    freq = st.selectbox("Coupon Frequency", [1, 2, 4, 12], index=1)

# Calculate YTM
try:
    low, high = yield_range(face_value, coupon_rate, years, market_price, freq)
except ValueError as e:
    st.error(f"{e} Check the price and the face value.")
    st.stop()

start_low, start_high = low, high
ytm = ytm_bisection(face_value, coupon_rate, years, market_price, freq)

# Verification price
calc_price = price_bond(face_value, coupon_rate, years, ytm, freq)

# Display
col_r1, col_r2 = st.columns(2)
col_r1.metric("Yield to Maturity", f"{ytm*100:.4f}%")
col_r2.metric("Calculated Price (verification)", f"${calc_price:,.2f}")

# Difference
st.metric("Price Difference", f"${abs(market_price - calc_price):.4f}", 
          delta="Should be near zero" if abs(market_price - calc_price) < 0.01 else "Check inputs")

if ytm < -0.000001:
    st.warning("The yield is negative: the price is higher than all the bond's payments added together.")

# Show bisection steps
st.subheader("📈 Bisection Method Convergence")

# Demonstrate bisection steps
convergence_data = []

for i in range(20):
    mid = (low + high) / 2
    p = price_bond(face_value, coupon_rate, years, mid, freq)
    convergence_data.append({'iteration': i+1, 'ytm': mid*100, 'price': p})
    
    if p > market_price:
        low = mid
    else:
        high = mid

df_convergence = pd.DataFrame(convergence_data)

fig = go.Figure()
fig.add_trace(go.Scatter(x=df_convergence['iteration'], y=df_convergence['ytm'], 
                         mode='lines+markers', name='YTM Estimate'))
fig.add_hline(y=ytm*100, line_dash="dash", line_color="red", annotation_text=f"Final YTM: {ytm*100:.4f}%")
fig.update_layout(title='Bisection Method Convergence', 
                  xaxis_title='Iteration', 
                  yaxis_title='YTM (%)')
st.plotly_chart(fig, width="stretch")

st.dataframe(df_convergence, width="stretch")

with st.expander("📚 How Bisection Works"):
    st.markdown(f"""
    **Bisection Method Steps:**
    
    1. Start with low = {start_low:.0%} and high = {start_high:.0%}. The range is made wider if the answer is outside 0% to 50%
    2. Calculate price at midpoint: mid = (low + high) / 2
    3. If price(mid) > market price → YTM too low → set low = mid
    4. If price(mid) < market price → YTM too high → set high = mid
    5. Repeat until convergence
    
    **Why Bisection?**
    - It always converges if the answer is inside the starting range, because the price falls as the yield rises
    - No derivatives needed
    - It is slower than Newton-Raphson, which can fail from a bad starting point
    """)