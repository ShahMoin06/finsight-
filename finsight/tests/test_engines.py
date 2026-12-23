import pytest

from core.llm_extractor import _coerce_numeric_tree, _try_parse_numeric
from core.ratio_engine import compute_ratios
from core.red_flag_engine import detect_red_flags
from core.scoring import Z_DISTRESS, Z_SAFE, altman_z, dupont, health_score
from models.financial_schema import BalanceSheet, FinancialPeriod, IncomeStatement


# ── demo dataset is internally consistent ──────────────────────────────────

def test_demo_balance_sheet_balances(demo):
    for period in (demo.current_period, demo.prior_period):
        bs = period.balance_sheet
        assert bs.total_assets == bs.total_liabilities + bs.total_equity
        assert bs.total_assets == bs.total_current_assets + bs.total_non_current_assets
        inc = period.income_statement
        assert inc.gross_profit == inc.revenue - inc.cost_of_goods_sold


# ── ratio engine ───────────────────────────────────────────────────────────

def test_core_ratios_on_demo(demo):
    r = compute_ratios(demo.current_period)
    assert r.current_ratio == pytest.approx(15_500 / 16_000, abs=1e-4)
    assert r.gross_margin == pytest.approx(25.0)
    assert r.debt_to_equity == pytest.approx((6_200 + 18_500 + 2_100) / 31_000, abs=1e-4)
    assert r.interest_coverage == pytest.approx(2.5)
    assert r.free_cash_flow == pytest.approx(6_900_000 - 7_400_000)


def test_missing_debt_is_unknown_not_zero():
    period = FinancialPeriod(balance_sheet=BalanceSheet(total_equity=100.0, total_assets=200.0))
    r = compute_ratios(period)
    assert r.debt_to_equity is None
    assert r.debt_to_assets is None


def test_interest_coverage_rebuilt_from_pbt_when_ebit_missing():
    period = FinancialPeriod(income_statement=IncomeStatement(profit_before_tax=900.0, finance_costs=-300.0))
    assert compute_ratios(period).interest_coverage == pytest.approx(4.0)


def test_zero_denominators_never_raise():
    period = FinancialPeriod(
        income_statement=IncomeStatement(revenue=0.0, profit_after_tax=10.0),
        balance_sheet=BalanceSheet(total_equity=0.0, total_assets=0.0, total_current_liabilities=0.0,
                                   total_current_assets=5.0),
    )
    r = compute_ratios(period)
    assert r.net_margin is None and r.roe is None and r.current_ratio is None


# ── red flags ──────────────────────────────────────────────────────────────

def test_demo_flags(demo):
    report = detect_red_flags(demo)
    titles = {f.title for f in report.flags}
    assert "Current Ratio Below 1.0" in titles          # 0.97x
    assert "Revenue Contraction" in titles              # -6.7% YoY
    assert "Negative Free Cash Flow" in titles
    priorities = [f.priority for f in report.flags]
    assert priorities == sorted(priorities, key=["HIGH", "MEDIUM", "LOW"].index)


# ── scoring ────────────────────────────────────────────────────────────────

def test_altman_z_formula(demo):
    z = altman_z(demo.current_period)
    ta = 70_000_000
    expected = (3.25 + 6.56 * (15_500_000 - 16_000_000) / ta + 3.26 * 27_500_000 / ta
                + 6.72 * 8_250_000 / ta + 1.05 * 31_000_000 / 39_000_000)
    assert z.score == pytest.approx(expected, abs=0.01)
    assert z.zone == ("safe" if expected > Z_SAFE else "grey" if expected >= Z_DISTRESS else "distress")
    assert not z.missing_inputs


def test_altman_z_reports_missing_inputs():
    z = altman_z(FinancialPeriod())
    assert z.score is None and z.zone == "insufficient_data"
    assert "total_assets" in z.missing_inputs


def test_dupont_multiplies_back_to_roe(demo):
    r = compute_ratios(demo.current_period)
    d = dupont(r)
    assert d.roe == pytest.approx(r.roe, rel=1e-3)
    assert d.driver


def test_health_score_range_and_penalty(demo):
    r = compute_ratios(demo.current_period)
    clean = health_score(r)
    penalised = health_score(r, high_flags=2)
    assert 0 <= clean.score <= 100 and clean.grade in "ABCDE"
    assert penalised.score == clean.score - 8


def test_health_score_needs_two_categories():
    r = compute_ratios(FinancialPeriod(balance_sheet=BalanceSheet(total_current_assets=2.0,
                                                                  total_current_liabilities=1.0)))
    assert health_score(r).score is None


# ── LLM output coercion ────────────────────────────────────────────────────

@pytest.mark.parametrize("raw, expected", [
    ("25,420,000", 25_420_000.0),
    ("(1,200)", -1_200.0),
    ("—", None),
    ("n/a", None),
    (42, 42),
])
def test_numeric_parsing(raw, expected):
    assert _try_parse_numeric(raw) == expected


def test_coercion_only_touches_numeric_fields():
    tree = _coerce_numeric_tree({"revenue": "1,000", "company_name": "1,000 Ltd"})
    assert tree == {"revenue": 1000.0, "company_name": "1,000 Ltd"}
