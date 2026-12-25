import streamlit as st
import sys
import os
import pandas as pd
import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from utils.mortgage import refinancing_rate, strip_values

st.set_page_config(page_title="IO/PO Strips Analysis", layout="wide")

st.title("📊 IO/PO Strips Analysis")
st.markdown("Analyze Interest-Only and Principal-Only strips from mortgage pools")

# Payment frequency mapping
frequency_map = {
    "Monthly (12x/year)": 12,
    "Bi-Weekly (26x/year)": 26,
    "Weekly (52x/year)": 52,
    "Quarterly (4x/year)": 4,
    "Semi-Annual (2x/year)": 2,
    "Annual (1x/year)": 1
}

# Inputs
st.subheader("📋 Loan Parameters")

col1, col2, col3 = st.columns(3)

with col1:
    principal = st.number_input("Loan Amount ($)", 50000, 1000000, 300000, 25000)
    
with col2:
    annual_rate = st.number_input("Annual Interest Rate (%)", 1.0, 15.0, 5.0, 0.125) / 100
    
with col3:
    years = st.number_input("Loan Term (years)", 1, 40, 30, 1)

# Payment frequency selection
st.subheader("📅 Payment Schedule")
frequency_option = st.selectbox(
    "Payment Frequency",
    list(frequency_map.keys()),
    index=0
)

freq_per_year = frequency_map[frequency_option]
st.caption(f"💡 {frequency_option} = {freq_per_year} payments per year")

# Advanced options
with st.expander("⚙️ Advanced Options"):
    col_a1, col_a2 = st.columns(2)
    with col_a1:
        extra_payment = st.number_input("Extra Payment Amount ($)", 0, 5000, 0, 50)
        st.caption("Applied to principal each payment")
    with col_a2:
        show_years = st.slider("Show amortization for first (years)", 1, 10, 5)

def calculate_payment(principal, annual_rate, years, freq_per_year, extra_payment=0):
    """Calculate periodic payment with optional extra payment"""
    periods = years * freq_per_year
    periodic_rate = annual_rate / freq_per_year
    
    if periodic_rate == 0:
        base_payment = principal / periods
    else:
        base_payment = principal * (periodic_rate * (1 + periodic_rate) ** periods) / ((1 + periodic_rate) ** periods - 1)
    
    total_payment = base_payment + extra_payment
    return base_payment, total_payment, periods, periodic_rate

def amortization_schedule(principal, annual_rate, years, freq_per_year, extra_payment=0):
    """Generate full amortization schedule with frequency options"""
    base_payment, total_payment, periods, periodic_rate = calculate_payment(
        principal, annual_rate, years, freq_per_year, extra_payment
    )
    
    schedule = []
    balance = principal
    payment_num = 1
    total_interest_paid = 0
    total_principal_paid = 0
    
    while balance > 0 and payment_num <= periods:
        interest = balance * periodic_rate
        principal_paid = min(total_payment - interest, balance)
        
        if extra_payment > 0:
            principal_paid = min(base_payment - interest + extra_payment, balance)
        
        balance -= principal_paid
        
        year = (payment_num - 1) // freq_per_year + 1
        period_in_year = (payment_num - 1) % freq_per_year + 1
        
        schedule.append({
            'Payment #': payment_num,
            'Year': year,
            'Period': period_in_year,
            'Payment': interest + principal_paid,
            'Interest': interest,
            'Principal': principal_paid,
            'Balance': max(0, balance),
            'Cumulative Interest': total_interest_paid + interest,
            'Cumulative Principal': total_principal_paid + principal_paid
        })
        
        total_interest_paid += interest
        total_principal_paid += principal_paid
        payment_num += 1
        
        if balance <= 0:
            break
    
    return pd.DataFrame(schedule), base_payment, total_payment, total_interest_paid, total_principal_paid

# Calculate
schedule, base_payment, total_payment, total_interest, total_principal = amortization_schedule(
    principal, annual_rate, years, freq_per_year, extra_payment
)

# Display summary
st.subheader("📊 Loan Summary")

col_s1, col_s2, col_s3, col_s4 = st.columns(4)

with col_s1:
    st.metric("Periodic Payment", f"${total_payment:,.2f}")
    st.caption(f"({frequency_option})")

with col_s2:
    total_payments = schedule['Payment'].sum()
    st.metric("Total Payments", f"${total_payments:,.2f}")

with col_s3:
    st.metric("Total Interest", f"${total_interest:,.2f}")

with col_s4:
    actual_term_years = len(schedule) / freq_per_year
    st.metric("Actual Term", f"{actual_term_years:.1f} years")
    if extra_payment > 0:
        original_term_years = years
        years_saved = original_term_years - actual_term_years
        st.caption(f"💡 Saved {years_saved:.1f} years")

# Payment breakdown visualization
st.subheader("💰 Payment Breakdown Over Time")

show_periods = min(show_years * freq_per_year, len(schedule))
schedule_subset = schedule.head(show_periods)
schedule_subset['Year_Group'] = schedule_subset['Year']
yearly_summary = schedule_subset.groupby('Year_Group').agg({
    'Interest': 'sum',
    'Principal': 'sum',
    'Payment': 'first'
}).reset_index()

fig = go.Figure()
fig.add_trace(go.Bar(x=yearly_summary['Year_Group'], y=yearly_summary['Interest'], 
                     name='Interest', marker_color='#ff7f0e'))
fig.add_trace(go.Bar(x=yearly_summary['Year_Group'], y=yearly_summary['Principal'], 
                     name='Principal', marker_color='#2ca02c'))
fig.update_layout(title=f'Payment Breakdown (First {show_years} years)',
                  xaxis_title='Year',
                  yaxis_title='Amount ($)',
                  barmode='stack')
st.plotly_chart(fig, use_container_width=True)

# Loan balance over time
st.subheader("📉 Loan Balance Over Time")

balance_over_time = schedule[['Payment #', 'Year', 'Balance']].copy()
balance_over_time = balance_over_time[balance_over_time['Payment #'] % max(1, freq_per_year // 12) == 0]

fig2 = go.Figure()
fig2.add_trace(go.Scatter(x=balance_over_time['Year'], y=balance_over_time['Balance'], 
                          mode='lines', name='Remaining Balance', 
                          line=dict(color='blue', width=2)))
fig2.add_hline(y=principal/2, line_dash="dash", line_color="green", 
               annotation_text="Half Paid")
fig2.update_layout(title='Loan Balance Amortization',
                   xaxis_title='Year',
                   yaxis_title='Balance ($)')
st.plotly_chart(fig2, use_container_width=True)

# Amortization schedule (first X periods)
st.subheader(f"📅 Amortization Schedule (First {min(12, len(schedule))} {frequency_option.lower()})")

display_cols = ['Payment #', 'Year', 'Period', 'Payment', 'Interest', 'Principal', 'Balance']
display_schedule = schedule[display_cols].head(12).copy()

for col in ['Payment', 'Interest', 'Principal', 'Balance']:
    display_schedule[col] = display_schedule[col].apply(lambda x: f"${x:,.2f}")

st.dataframe(display_schedule, use_container_width=True)

if len(schedule) > 12:
    st.caption(f"Showing first 12 of {len(schedule)} total payments")

# IO/PO Strips Analysis
st.subheader("📊 IO/PO Strip Analysis")
st.markdown("The loan rate stays fixed at the rate above. Change the market rate and the "
            "refinancing assumptions to see how each strip reacts.")

col_m1, col_m2, col_m3 = st.columns(3)
with col_m1:
    market_rate = st.number_input("Market Mortgage Rate (%)", 0.5, 18.0, annual_rate * 100, 0.125,
                                  format="%.3f") / 100
with col_m2:
    base_cpr = st.slider("Normal prepayment (% of loans a year)", 0, 20, 6) / 100
with col_m3:
    peak_cpr = st.slider("Peak prepayment when rates fall (%)", 20, 70, 40) / 100

current_cpr = refinancing_rate(annual_rate, market_rate, base_cpr, peak_cpr)
io_value, po_value = strip_values(schedule, market_rate, freq_per_year, current_cpr)
io_plain, po_plain = strip_values(schedule, market_rate, freq_per_year)

col_io1, col_io2, col_io3 = st.columns(3)

with col_io1:
    st.metric("Interest-Only (IO) Strip Value", f"${io_value:,.0f}")
    st.caption(f"With no prepayment: ${io_plain:,.0f}")

with col_io2:
    st.metric("Principal-Only (PO) Strip Value", f"${po_value:,.0f}")
    st.caption(f"With no prepayment: ${po_plain:,.0f}")

with col_io3:
    st.metric("Prepayment Rate Used", f"{current_cpr:.1%} a year")
    st.caption("Share of loans repaid early each year (CPR)")

# IO/PO sensitivity
st.subheader("📈 IO/PO Interest Rate Sensitivity")

rate_range = np.linspace(max(0.005, annual_rate - 0.03), annual_rate + 0.03, 49)
with_refinancing = [strip_values(schedule, r, freq_per_year,
                                 refinancing_rate(annual_rate, r, base_cpr, peak_cpr))
                    for r in rate_range]
no_prepayment = [strip_values(schedule, r, freq_per_year) for r in rate_range]

fig3 = go.Figure()
for index, (name, color) in enumerate([("IO", "orange"), ("PO", "green")]):
    fig3.add_trace(go.Scatter(x=rate_range*100, y=[v[index] for v in with_refinancing],
                              name=f"{name} with refinancing", mode='lines',
                              line=dict(color=color, width=3)))
    fig3.add_trace(go.Scatter(x=rate_range*100, y=[v[index] for v in no_prepayment],
                              name=f"{name} with no prepayment", mode='lines',
                              line=dict(color=color, width=1.5, dash='dash')))
fig3.add_vline(x=annual_rate*100, line_dash="dot", line_color="gray",
               annotation_text="Loan Rate")
fig3.update_layout(title=f'Strip Values for a {annual_rate*100:.3g}% Loan as Market Rates Change',
                   xaxis_title='Market Mortgage Rate (%)',
                   yaxis_title='Strip Value ($)')
st.plotly_chart(fig3, use_container_width=True)
st.caption("The refinancing curve is an illustrative assumption, not fitted to real loan data.")

st.subheader("📖 How to Interpret This Graph")

with st.expander("🎓 Click to understand what IO/PO strips mean (Finance explanation)", expanded=False):
    st.markdown("""
    A mortgage pool can be split into two securities:

    - **🟠 IO strip:** receives only the interest payments
    - **🟢 PO strip:** receives only the principal payments

    A change in market rates has **two effects**:

    | Effect | When rates fall | IO | PO |
    |---|---|---|---|
    | **Discounting** (dashed lines) | Future cash is worth more today | Up | Up |
    | **Prepayment** (added in the solid lines) | Borrowers refinance and repay early | Down, because interest stops | Up, because principal comes back sooner |

    - **PO:** both effects work in the same direction, so it gains when rates fall.
    - **IO:** the effects work against each other. When refinancing is strong, IO loses value as rates fall.
    - Once rates are well above the loan rate, few borrowers refinance. Prepayment then hardly changes,
      so discounting takes over and IO can start to fall as rates rise further.

    **Hedging:** a mortgage loses value when rates rise. An IO strip can gain in that case, so it can offset
    part of the loss. Mortgage servicing income behaves like an IO strip, so a PO strip can offset its loss
    when rates fall.
    """)

# Comparison: Different payment frequencies
st.subheader("📊 Payment Frequency Comparison")

if st.checkbox("Compare different payment frequencies"):
    freq_comparison = []
    for freq_name, freq_num in frequency_map.items():
        _, base_pmt, total_pmt, interest_total, _ = amortization_schedule(
            principal, annual_rate, years, freq_num, 0
        )
        periods = years * freq_num
        freq_comparison.append({
            'Frequency': freq_name,
            'Payment Amount': f"${base_pmt:.2f}",
            'Total Interest': f"${interest_total:,.2f}",
            'Total Payments': f"${base_pmt * periods:,.2f}",
            '# of Payments': periods
        })
    
    st.dataframe(pd.DataFrame(freq_comparison), use_container_width=True)
    
    st.info("""
    **Key Insight:** At the same yearly rate, paying more often lowers total interest a little, because
    principal is repaid sooner. Each payment here is sized to clear the loan over the full term. Some lenders
    offer a different "bi-weekly" plan: half the monthly payment every two weeks. That adds up to 13 monthly
    payments a year and repays the loan faster.
    """)

# Educational content
with st.expander("📚 Understanding Mortgage Amortization (Technical)", expanded=False):
    st.markdown(f"""
    ### How Amortization Works
    
    **Payment Formula:**
    $$P = \\frac{{r \\times PV}}{{1 - (1 + r)^{{-n}}}}$$
    
    Where:
    - P = periodic payment
    - PV = Loan amount (${principal:,.0f})
    - r = periodic interest rate ({annual_rate*100:.2f}% / {freq_per_year} = {(annual_rate/freq_per_year)*100:.4f}%)
    - n = total number of payments ({years} years × {freq_per_year} = {years * freq_per_year})
    
    ### Your Loan Summary:
    - **Payment:** ${total_payment:,.2f} {frequency_option.lower()}
    - **Total Interest:** ${total_interest:,.2f}
    - **Interest as % of Loan:** {(total_interest/principal)*100:.1f}%
    - **Total Cost:** ${principal + total_interest:,.2f}
    
    ### IO/PO Strips Mathematical Formula:
    
    **IO Strip Value:** $$IO = \\sum_{{t=1}}^{{n}} \\frac{{I_t}}{{(1+r)^t}}$$

    **PO Strip Value:** $$PO = \\sum_{{t=1}}^{{n}} \\frac{{P_t}}{{(1+r)^t}}$$
    
    Where:
    - I_t = Interest from the loans still outstanding at time t
    - P_t = Scheduled principal plus early repayments at time t
    - r = Market rate per period
    - n = Total number of payments
    
    **Note:** IO Value + PO Value = Present Value of all payments from the pool
    """)

# Download option
st.subheader("📥 Export Data")

if st.button("Generate Full Amortization Schedule (CSV)"):
    csv = schedule.to_csv(index=False)
    st.download_button(
        label="Download CSV",
        data=csv,
        file_name=f"mortgage_amortization_{principal}_{years}years.csv",
        mime="text/csv"
    )

st.caption(f"📊 {len(schedule)} total payments | {frequency_option} | {'With' if extra_payment > 0 else 'Without'} extra payments")