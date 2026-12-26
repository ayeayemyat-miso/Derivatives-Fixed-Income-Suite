import streamlit as st

st.set_page_config(page_title="Derivatives & Fixed Income Suite", page_icon="📊", layout="wide")

st.title("📊 Derivatives & Fixed Income Suite")
st.markdown("Interactive tools for pricing bonds and options, measuring risk and studying monetary policy. "
            "Choose a tool below or from the menu on the left.")

SECTIONS = {
    "Fixed Income": [
        ("00_Annuity_PV", "💰", "Annuities", "Present value of ordinary, due and growing annuities"),
        ("01_Bond_Pricing", "🏷️", "Bond Pricing", "Price and duration, and how they react to yield, maturity and coupon"),
        ("02_Duration", "⏱️", "Duration", "Compare the duration estimate with the real price change"),
        ("03_YTM_Bisection", "🎯", "Yield to Maturity", "Find the yield from the price, step by step"),
        ("06_Term_Structure", "🔮", "Term Structure", "Latest US Treasury curve, bootstrapping and Nelson-Siegel"),
    ],
    "Mortgages": [
        ("04_Mortgage_Amortization", "🏠", "Mortgage Amortization", "Payments, interest and extra payments"),
        ("05_IO_PO_Strips", "✂️", "IO/PO Strips", "How refinancing changes interest-only and principal-only strips"),
    ],
    "Options": [
        ("08_Black_1976", "📈", "Black (1976)", "Options on bond futures, Greeks and a hedge example"),
        ("09_ESO_Valuation", "🌟", "Employee Stock Options", "Hull-White tree with vesting, early exercise and exits"),
    ],
    "Risk, Portfolios and Policy": [
        ("07_VaR_CVaR", "🎲", "VaR and CVaR", "Possible portfolio losses from real stock prices"),
        ("10_Portfolio_Optimization", "⚖️", "Portfolio Optimization", "Maximum Sharpe and minimum variance portfolios"),
        ("11_Taylor_Rule", "🎛️", "Taylor Rule", "Did the Fed set rates differently after 2000?"),
    ],
}

columns = st.columns(2)
for i, (section, pages) in enumerate(SECTIONS.items()):
    with columns[i % 2]:
        st.subheader(section)
        for file, icon, name, description in pages:
            st.page_link(f"pages/{file}.py", label=f"**{name}**", icon=icon)
            st.caption(description)

st.divider()
st.markdown("**Checks:** main formulas are tested against an Excel/VBA workbook, published results and cases with known "
            "answers. [Code and tests on GitHub](https://github.com/ayeayemyat-miso/Derivatives-Fixed-Income-Suite)")
st.caption("Educational tool, not investment advice.")
