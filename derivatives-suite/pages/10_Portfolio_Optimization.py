import streamlit as st
import sys
import os
import numpy as np
import pandas as pd
import yfinance as yf
import plotly.graph_objects as go

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from utils.portfolio import efficient_frontier, max_sharpe, min_variance, portfolio_stats

st.set_page_config(page_title="Portfolio Optimization", layout="wide")

st.title("⚖️ Modern Portfolio Theory")
st.markdown("Find the maximum Sharpe and minimum variance portfolios with an optimiser. "
            "Weights are long-only and add up to 100%.")


@st.cache_data(ttl=3600, show_spinner="Downloading data...")
def load_prices(stocks, period):
    data = yf.download(list(stocks), period=period, auto_adjust=True, progress=False)
    if data.empty:
        raise ValueError("Yahoo Finance returned no prices.")
    return data['Close']


# Stock selection
st.subheader("📊 Portfolio Selection")
tickers = st.multiselect(
    "Select stocks", 
    ['AAPL', 'MSFT', 'GOOGL', 'AMZN', 'META', 'TSLA', 'NVDA', 'JPM', 'V', 'JNJ', 'WMT', 'KO'],
    default=['AAPL', 'MSFT', 'GOOGL', 'AMZN', 'META']
)

col_in1, col_in2 = st.columns(2)
with col_in1:
    period = st.selectbox("Data Period", ["1y", "2y", "3y", "6mo"], index=0)
with col_in2:
    risk_free = st.number_input("Risk-Free Rate (% a year)", 0.0, 15.0, 4.0, 0.25) / 100

if len(tickers) >= 2:
    try:
        close = load_prices(tuple(sorted(tickers)), period)
    except Exception as e:
        st.error(f"Could not download prices. Please try again in a few minutes. ({e})")
        st.stop()

    # Yahoo returns the stocks in alphabetical order, so select them by name
    prices = close.reindex(columns=tickers).dropna(axis=1, how='all')
    missing = [t for t in tickers if t not in prices.columns]
    if missing:
        st.warning(f"No prices found for: {', '.join(missing)}. They are left out.")
    if len(prices.columns) < 2:
        st.error("Prices for at least 2 stocks are needed.")
        st.stop()

    # Calculate returns
    returns = prices.dropna().pct_change().dropna()

    # Check if we have enough data
    if len(returns) < 30:
        st.error("Not enough data available for selected period. Try a longer period.")
        st.stop()

    # Calculate annualized statistics
    mean_returns = returns.mean() * 252
    cov_matrix = returns.cov() * 252

    if mean_returns.max() <= risk_free:
        st.error("None of these stocks returned more than the risk-free rate in this period, "
                 "so there is no meaningful maximum Sharpe portfolio. Try other stocks or another period.")
        st.stop()

    try:
        portfolios = {
            'Max Sharpe': max_sharpe(mean_returns, cov_matrix, risk_free),
            'Min Variance': min_variance(mean_returns, cov_matrix),
            'Equal Weight': pd.Series(1 / len(mean_returns), index=mean_returns.index),
        }
        stats = {name: portfolio_stats(w, mean_returns, cov_matrix, risk_free)
                 for name, w in portfolios.items()}
        frontier = efficient_frontier(mean_returns, cov_matrix)
    except ValueError as e:
        st.error(f"{e} Try other stocks or another period.")
        st.stop()

    # Random portfolios are only a background for the chart
    n_portfolios = st.slider("Random portfolios shown on the chart", 500, 5000, 1000, 500)
    random_weights = np.random.default_rng(0).dirichlet(np.ones(len(mean_returns)), n_portfolios)
    random_ret = random_weights @ mean_returns.to_numpy()
    random_vol = np.sqrt(np.einsum('ij,jk,ik->i', random_weights, cov_matrix.to_numpy(), random_weights))
    random_sharpe = (random_ret - risk_free) / random_vol

    # Display
    st.subheader("📈 Efficient Frontier")

    fig = go.Figure()
    fig.add_trace(go.Scatter(x=random_vol*100, y=random_ret*100, mode='markers',
                             marker=dict(size=4, color=random_sharpe, colorscale='Viridis', showscale=True,
                                         opacity=0.6, colorbar=dict(title="Sharpe Ratio")),
                             text=[f'{v:.2f}' for v in random_sharpe],
                             name='Random Portfolios',
                             hovertemplate='Return: %{y:.2f}%<br>Risk: %{x:.2f}%<br>Sharpe: %{text}<extra></extra>'))
    fig.add_trace(go.Scatter(x=frontier['Volatility']*100, y=frontier['Return']*100, mode='lines',
                             line=dict(color='orange', width=3), name='Efficient Frontier'))
    for name, color, symbol in [('Max Sharpe', 'red', 'star'), ('Min Variance', 'green', 'circle')]:
        fig.add_trace(go.Scatter(x=[stats[name][1]*100], y=[stats[name][0]*100], mode='markers',
                                 marker=dict(size=15, color=color, symbol=symbol), name=name))
    fig.update_layout(title='Efficient Frontier',
                      xaxis_title='Annualized Volatility (%)',
                      yaxis_title='Annualized Return (%)',
                      hovermode='closest',
                      legend=dict(orientation='h', yanchor='bottom', y=1.02, x=0))
    st.plotly_chart(fig, width="stretch")

    # Optimal portfolio weights
    st.subheader("🎯 Optimal Portfolio Weights")

    weight_tables = {}
    for column, name, title in zip(st.columns(2), ['Max Sharpe', 'Min Variance'],
                                   ['**📈 Maximum Sharpe Ratio Portfolio**', '**🛡️ Minimum Variance Portfolio**']):
        with column:
            st.markdown(title)
            table = (portfolios[name] * 100).round(2).rename_axis('Stock').reset_index(name='Weight %')
            weight_tables[name] = table.sort_values('Weight %', ascending=False)
            st.dataframe(weight_tables[name], width="stretch", hide_index=True)
            st.metric("Annual Return (past data)", f"{stats[name][0]*100:.2f}%")
            st.metric("Annual Volatility", f"{stats[name][1]*100:.2f}%")
            st.metric("Sharpe Ratio", f"{stats[name][2]:.3f}")

    # Equal weights comparison
    st.subheader("📊 Strategy Comparison")
    comparison = pd.DataFrame(
        [(name, ret*100, vol*100, sharpe) for name, (ret, vol, sharpe) in stats.items()],
        columns=['Strategy', 'Return (%)', 'Risk (%)', 'Sharpe Ratio'])
    st.dataframe(comparison.round(3), width="stretch", hide_index=True)
    st.caption("The optimal weights are chosen with hindsight on this same period, so they look better "
               "than they would have been in practice. This is not a forecast or investment advice.")

    # Pie chart of optimal portfolio
    st.subheader("🥧 Optimal Portfolio Allocation")
    
    col_p1, col_p2 = st.columns(2)
    
    with col_p1:
        st.markdown("**Max Sharpe Portfolio**")
        fig_pie1 = go.Figure(data=[go.Pie(labels=weight_tables['Max Sharpe']['Stock'], values=weight_tables['Max Sharpe']['Weight %'], 
                                          hole=0.3, textinfo='percent', textposition='auto')])
        fig_pie1.update_layout(height=400)
        st.plotly_chart(fig_pie1, width="stretch")
    
    with col_p2:
        st.markdown("**Min Variance Portfolio**")
        fig_pie2 = go.Figure(data=[go.Pie(labels=weight_tables['Min Variance']['Stock'], values=weight_tables['Min Variance']['Weight %'],
                                          hole=0.3, textinfo='percent', textposition='auto')])
        fig_pie2.update_layout(height=400)
        st.plotly_chart(fig_pie2, width="stretch")
    
    # Correlation matrix heatmap
    st.subheader("📊 Correlation Matrix")
    corr_matrix = returns.corr()
    
    fig_heat = go.Figure(data=go.Heatmap(
        z=corr_matrix.values,
        x=corr_matrix.columns,
        y=corr_matrix.columns,
        colorscale='RdBu',
        zmin=-1, zmax=1,
        text=corr_matrix.round(2).values,
        texttemplate='%{text}',
        textfont={"size": 10}
    ))
    fig_heat.update_layout(title='Stock Return Correlations', height=500)
    st.plotly_chart(fig_heat, width="stretch")
    
    with st.expander("📚 Markowitz Modern Portfolio Theory"):
        st.markdown("""
        **Key Concepts:**
        
        1. **Diversification Benefit:** Portfolio risk < weighted average of individual risks
           - Correlation < 1 between stocks reduces portfolio risk
        
        2. **Efficient Frontier:** Set of optimal portfolios offering highest return for given risk
           - Portfolios below frontier are suboptimal
        
        3. **Sharpe Ratio:** (Return - Risk-free rate) / Volatility
           - Measures risk-adjusted return
           - Higher Sharpe = better risk/reward tradeoff
        
        **Your Portfolio Analysis:**
        
        - The **Max Sharpe portfolio** balances risk and return
        - The **Min Variance portfolio** minimizes risk regardless of return
        - Both are found with an optimiser (SLSQP), not picked from the random portfolios
        
        **Limitations:**
        - Uses only average return and volatility, so it ignores extreme losses
        - Sensitive to input parameters (estimation error)
        - Past returns may not predict future returns
        - Correlations change during market stress
        """)
    
    # Download info
    st.caption(f"📊 Data from Yahoo Finance | Period: {period} | {len(returns)} trading days")

else:
    st.warning("⚠️ Please select at least 2 stocks for portfolio optimization")
