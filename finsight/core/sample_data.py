"""
FinSight — Demo dataset
A FICTIONAL cement company with internally consistent two-year statements
(PKR thousands). Lets the full dashboard run with no PDF and no API key, so
the project can be demoed and tested offline.

Balance-sheet identity holds for both years: total assets = liabilities + equity.
"""

from models.financial_schema import (
    BalanceSheet,
    CashFlowStatement,
    ExtractedFinancials,
    FinancialPeriod,
    IncomeStatement,
)

DEMO_COMPANY = "Ravi Valley Cement (Demo)"
DEMO_SECTOR = "cement"


def demo_financials() -> ExtractedFinancials:
    current = FinancialPeriod(
        company_name=DEMO_COMPANY,
        reporting_period="FY2025",
        period_end_date="2025-06-30",
        income_statement=IncomeStatement(
            revenue=48_600_000, cost_of_goods_sold=36_450_000, gross_profit=12_150_000,
            operating_expenses=3_900_000, ebitda=10_350_000, depreciation_amortization=2_100_000,
            ebit=8_250_000, finance_costs=3_300_000, profit_before_tax=4_950_000,
            taxation=1_485_000, profit_after_tax=3_465_000, eps=9.90,
        ),
        balance_sheet=BalanceSheet(
            cash_and_equivalents=2_100_000, short_term_investments=900_000,
            trade_receivables=4_300_000, inventory=6_800_000, other_current_assets=1_400_000,
            total_current_assets=15_500_000, property_plant_equipment=52_000_000,
            intangible_assets=300_000, long_term_investments=2_200_000,
            total_non_current_assets=54_500_000, total_assets=70_000_000,
            short_term_borrowings=6_200_000, trade_payables=5_900_000,
            other_current_liabilities=1_800_000, current_portion_long_term_debt=2_100_000,
            total_current_liabilities=16_000_000, long_term_debt=18_500_000,
            deferred_liabilities=4_500_000, total_non_current_liabilities=23_000_000,
            total_liabilities=39_000_000, share_capital=3_500_000,
            reserves_surplus=27_500_000, total_equity=31_000_000,
        ),
        cash_flow=CashFlowStatement(
            cfo=6_900_000, cfi=-7_800_000, cff=300_000, capex=-7_400_000, net_change_in_cash=-600_000,
        ),
    )
    prior = FinancialPeriod(
        company_name=DEMO_COMPANY,
        reporting_period="FY2024",
        period_end_date="2024-06-30",
        income_statement=IncomeStatement(
            revenue=52_100_000, cost_of_goods_sold=37_000_000, gross_profit=15_100_000,
            operating_expenses=3_700_000, ebitda=13_400_000, depreciation_amortization=2_000_000,
            ebit=11_400_000, finance_costs=2_800_000, profit_before_tax=8_600_000,
            taxation=2_580_000, profit_after_tax=6_020_000, eps=17.20,
        ),
        balance_sheet=BalanceSheet(
            cash_and_equivalents=2_700_000, short_term_investments=1_100_000,
            trade_receivables=3_900_000, inventory=6_100_000, other_current_assets=1_200_000,
            total_current_assets=15_000_000, property_plant_equipment=47_500_000,
            intangible_assets=350_000, long_term_investments=2_150_000,
            total_non_current_assets=50_000_000, total_assets=65_000_000,
            short_term_borrowings=4_800_000, trade_payables=5_600_000,
            other_current_liabilities=1_700_000, current_portion_long_term_debt=1_900_000,
            total_current_liabilities=14_000_000, long_term_debt=16_600_000,
            deferred_liabilities=4_400_000, total_non_current_liabilities=21_000_000,
            total_liabilities=35_000_000, share_capital=3_500_000,
            reserves_surplus=26_500_000, total_equity=30_000_000,
        ),
        cash_flow=CashFlowStatement(
            cfo=8_800_000, cfi=-6_100_000, cff=-2_200_000, capex=-5_900_000, net_change_in_cash=500_000,
        ),
    )
    return ExtractedFinancials(
        company_name=DEMO_COMPANY,
        sector=DEMO_SECTOR,
        source_file="demo-dataset",
        extraction_date="2025-09-30",
        current_period=current,
        prior_period=prior,
        extraction_confidence=1.0,
        extraction_notes="Demo mode: fictional company, figures are illustrative and not extracted from a real report.",
    )
