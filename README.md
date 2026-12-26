# 📊 Derivatives & Fixed Income Suite

[![Python](https://img.shields.io/badge/Python-3.12%2B-blue.svg)](https://www.python.org/)
[![Streamlit](https://img.shields.io/badge/Streamlit-1.56%2B-red.svg)](https://streamlit.io/)

Interactive web application for bond pricing, ESO valuation, risk management, and derivatives pricing.

## 🚀 Live Demo

[![Streamlit App](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)](https://derivatives-fixed-income-suite-z8lacpslxczvzvmnwmgr7p.streamlit.app/)

## ✨ Features

| Category | Tools |
|----------|-------|
| **Fixed Income** | Bond Pricing, Duration, YTM, Term Structure |
| **Mortgage** | Amortization, IO/PO Strips |
| **Risk** | VaR, CVaR, Portfolio Optimization |
| **Equity** | ESO Valuation (Hull-White tree: vesting, early exercise, exits) |
| **Derivatives** | Black (1976) Model |
| **Macro** | Taylor Rule estimated on US data, 1987-2006 |

## 🛠 Tech Stack

- **Frontend:** Streamlit, Plotly
- **Backend:** Python 3.12+
- **Data:** Pandas, NumPy, yfinance, US Treasury
- **Stats:** SciPy, statsmodels

## 📦 Installation

```bash
# Clone repository
git clone https://github.com/ayeayemyat-miso/Derivatives-Fixed-Income-Suite.git
cd Derivatives-Fixed-Income-Suite

# Install dependencies
pip install -r requirements.txt

# Run app
streamlit run derivatives-suite/app.py
```

## ✅ Tests

```bash
pip install pytest
pytest derivatives-suite/tests
```

The tests compare the code with the Excel/VBA workbook in this repository, with published results and with cases
that have known answers.

## 📚 Data and Credits

The Taylor Rule data comes from the workbook and was compared with [FRED](https://fred.stlouisfed.org/). That check
found one wrong value, now corrected in both: the fed funds rate for 2006 Q3 is 5.24%, not 6.15%.

The ESO tool uses the Hull and White (2004) model. Its results were checked against VBA code published by
Byrne, B., Shang, Q. and Zhang, Y. (2018), "Accounting for Employee Stock Options: Accelerating Convergence",
[SSRN 3098879](https://ssrn.com/abstract=3098879)
([code page](https://sites.google.com/view/brian-byrne-data-analytics/employee-stock-options)).
