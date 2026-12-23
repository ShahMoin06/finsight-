"""
FinSight — Composite Scoring Engine
Turns individual ratios into three analyst-friendly signals:

1. Altman Z''-Score (emerging-markets variant) — bankruptcy-risk zone.
2. DuPont decomposition — explains *why* ROE is what it is.
3. Financial Health Score (0-100) — one number, graded A-E, built from the
   same Healthy / Marginal / Concern thresholds used everywhere else.

Every function tolerates missing data: inputs that are None produce None
outputs (or are skipped), never exceptions.
"""

from dataclasses import dataclass, asdict, field
from typing import Optional

from core.ratio_engine import ComputedRatios
from utils.thresholds import ratio_status_class


# ---------------------------------------------------------------------------
# 1. Altman Z''-Score (Altman, 1995 — emerging markets / non-manufacturers)
# ---------------------------------------------------------------------------
#   Z'' = 3.25 + 6.56·X1 + 3.26·X2 + 6.72·X3 + 1.05·X4
#   X1 = working capital / total assets
#   X2 = retained earnings / total assets   (reserves & surplus used as proxy)
#   X3 = EBIT / total assets
#   X4 = book equity / total liabilities
# Zones (with the 3.25 EM constant): > 5.85 safe, 4.35-5.85 grey, < 4.35 distress.

Z_SAFE = 5.85
Z_DISTRESS = 4.35


@dataclass
class AltmanZ:
    score: Optional[float] = None
    zone: str = "insufficient_data"      # safe | grey | distress | insufficient_data
    components: dict = field(default_factory=dict)
    missing_inputs: list = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


def _ebit(inc) -> Optional[float]:
    """Disclosed EBIT, else PBT + finance costs."""
    if inc.ebit is not None:
        return inc.ebit
    if inc.profit_before_tax is not None and inc.finance_costs is not None:
        return inc.profit_before_tax + abs(inc.finance_costs)
    return None


def _total_liabilities(bs) -> Optional[float]:
    if bs.total_liabilities is not None:
        return bs.total_liabilities
    if bs.total_current_liabilities is not None and bs.total_non_current_liabilities is not None:
        return bs.total_current_liabilities + bs.total_non_current_liabilities
    if bs.total_assets is not None and bs.total_equity is not None:
        return bs.total_assets - bs.total_equity
    return None


def altman_z(period) -> AltmanZ:
    result = AltmanZ()
    if period is None:
        return result

    bs, inc = period.balance_sheet, period.income_statement
    ta = bs.total_assets
    tl = _total_liabilities(bs)
    ebit = _ebit(inc)

    inputs = {
        "total_assets": ta,
        "total_current_assets": bs.total_current_assets,
        "total_current_liabilities": bs.total_current_liabilities,
        "reserves_surplus": bs.reserves_surplus,
        "ebit": ebit,
        "total_equity": bs.total_equity,
        "total_liabilities": tl,
    }
    result.missing_inputs = [k for k, v in inputs.items() if v is None]
    if result.missing_inputs or not ta or not tl:
        if not result.missing_inputs:
            result.missing_inputs = ["total_assets" if not ta else "total_liabilities"]
        return result

    x1 = (bs.total_current_assets - bs.total_current_liabilities) / ta
    x2 = bs.reserves_surplus / ta
    x3 = ebit / ta
    x4 = bs.total_equity / tl

    score = 3.25 + 6.56 * x1 + 3.26 * x2 + 6.72 * x3 + 1.05 * x4
    result.score = round(score, 2)
    result.components = {
        "working_capital_to_assets": round(x1, 4),
        "retained_earnings_to_assets": round(x2, 4),
        "ebit_to_assets": round(x3, 4),
        "equity_to_liabilities": round(x4, 4),
    }
    result.zone = "safe" if score > Z_SAFE else "grey" if score >= Z_DISTRESS else "distress"
    return result


# ---------------------------------------------------------------------------
# 2. DuPont decomposition:  ROE = net margin × asset turnover × equity multiplier
# ---------------------------------------------------------------------------

@dataclass
class DuPont:
    net_margin: Optional[float] = None          # %
    asset_turnover: Optional[float] = None      # x
    equity_multiplier: Optional[float] = None   # x
    roe: Optional[float] = None                 # % (product of the three)
    driver: Optional[str] = None                # which lever dominates

    def to_dict(self) -> dict:
        return asdict(self)


# Typical PSX mid-cap levels; used only to name the dominant ROE driver.
_DUPONT_BASELINE = {"net_margin": 8.0, "asset_turnover": 0.8, "equity_multiplier": 2.0}
_DRIVER_LABEL = {
    "net_margin": "profitability (net margin)",
    "asset_turnover": "efficiency (asset turnover)",
    "equity_multiplier": "financial leverage (equity multiplier)",
}


def dupont(ratios: ComputedRatios) -> DuPont:
    d = DuPont(
        net_margin=ratios.net_margin,
        asset_turnover=ratios.asset_turnover,
        equity_multiplier=ratios.equity_multiplier,
    )
    if None in (d.net_margin, d.asset_turnover, d.equity_multiplier):
        return d

    d.roe = round(d.net_margin * d.asset_turnover * d.equity_multiplier, 2)
    relative = {k: getattr(d, k) / base for k, base in _DUPONT_BASELINE.items()}
    d.driver = _DRIVER_LABEL[max(relative, key=relative.get)]
    return d


# ---------------------------------------------------------------------------
# 3. Financial Health Score (0-100)
# ---------------------------------------------------------------------------

HEALTH_CATEGORIES = {
    "liquidity": ["current_ratio", "quick_ratio", "cash_ratio"],
    "profitability": ["gross_margin", "net_margin", "roa", "roe"],
    "leverage": ["debt_to_equity", "interest_coverage"],
    "efficiency": ["asset_turnover", "inventory_turnover", "receivables_turnover"],
}
_STATUS_POINTS = {"good": 100, "warn": 55, "danger": 15}
_HIGH_FLAG_PENALTY = 4       # each HIGH red flag costs 4 points
_MAX_FLAG_PENALTY = 20


@dataclass
class HealthScore:
    score: Optional[int] = None
    grade: Optional[str] = None
    categories: dict = field(default_factory=dict)   # category -> 0-100 or None
    ratios_used: int = 0
    flag_penalty: int = 0

    def to_dict(self) -> dict:
        return asdict(self)


def _grade(score: int) -> str:
    return "A" if score >= 80 else "B" if score >= 65 else "C" if score >= 50 else "D" if score >= 35 else "E"


def health_score(ratios: ComputedRatios, high_flags: int = 0) -> HealthScore:
    hs = HealthScore()
    category_scores = []
    for cat, keys in HEALTH_CATEGORIES.items():
        points = [
            _STATUS_POINTS[ratio_status_class(k, getattr(ratios, k))]
            for k in keys if getattr(ratios, k) is not None
        ]
        hs.ratios_used += len(points)
        hs.categories[cat] = round(sum(points) / len(points)) if points else None
        if points:
            category_scores.append(hs.categories[cat])

    # Need at least two categories with data for a meaningful composite.
    if len(category_scores) < 2:
        return hs

    hs.flag_penalty = min(_MAX_FLAG_PENALTY, high_flags * _HIGH_FLAG_PENALTY)
    hs.score = max(0, round(sum(category_scores) / len(category_scores)) - hs.flag_penalty)
    hs.grade = _grade(hs.score)
    return hs
