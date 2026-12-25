import numpy as np
import pandas as pd

def monthly_payment(principal, annual_rate, years):
    """Calculate monthly mortgage payment"""
    monthly_rate = annual_rate / 12
    n_months = years * 12
    
    if monthly_rate == 0:
        return principal / n_months
    else:
        payment = principal * (monthly_rate * (1 + monthly_rate) ** n_months) / ((1 + monthly_rate) ** n_months - 1)
        return payment

def amortization_schedule(principal, annual_rate, years):
    """Generate full amortization schedule"""
    monthly_rate = annual_rate / 12
    n_months = years * 12
    payment = monthly_payment(principal, annual_rate, years)
    
    schedule = []
    balance = principal
    
    for month in range(1, n_months + 1):
        interest = balance * monthly_rate
        principal_paid = payment - interest
        balance -= principal_paid
        
        schedule.append({
            'Month': month,
            'Payment': payment,
            'Interest': interest,
            'Principal': principal_paid,
            'Balance': max(0, balance)
        })
        
        if balance <= 0:
            break
    
    return pd.DataFrame(schedule)

def strip_values(schedule, market_rate, periods_per_year, annual_prepayment=0.0):
    """
    Value today of the interest (IO) and principal (PO) from a pool of loans.

    schedule: one loan's Interest, Principal and Balance for each period.
    market_rate: yearly rate used to discount. The loan's own rate stays fixed.
    annual_prepayment: share of the loans repaid early each year (CPR).
    """
    period = np.arange(1, len(schedule) + 1)
    early = 1 - (1 - annual_prepayment) ** (1 / periods_per_year)
    remaining = (1 - early) ** (period - 1)
    discount = (1 + market_rate / periods_per_year) ** -period

    interest = remaining * schedule['Interest'].to_numpy()
    principal = remaining * (schedule['Principal'].to_numpy()
                             + early * schedule['Balance'].to_numpy())
    return float((interest * discount).sum()), float((principal * discount).sum())


def refinancing_rate(loan_rate, market_rate, base=0.06, peak=0.40):
    """
    Illustrative yearly prepayment rate, not fitted to real loans. It rises
    from base towards peak as the market rate falls below the loan rate, and
    is halfway when borrowers can save one percentage point.
    """
    saving = loan_rate - market_rate
    return base + (peak - base) / (1 + np.exp(-300 * (saving - 0.01)))
