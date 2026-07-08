"""기업 분석 — 재무 지표 기반 저평가/고평가 시그널 (룰 기반).

단순 수치를 넘어 상대적 위치를 보여준다: PER·PBR을 비교 기준(동종 업종 또는
과거 평균)과 대조해 종목별 저평가/적정/고평가 시그널과 그 근거를 산출한다.
V1은 모두 룰 기반(ML 아님).
"""
from __future__ import annotations

from app.models import Financials, RawFinancials, ValuationSignal

# 기준 대비 ±10% 밴드를 적정으로 본다.
_BAND = 0.10


def _round(x: float) -> float:
    return round(x, 2)


def analyze_financials(raw: RawFinancials) -> Financials:
    """재무 원자료 → 저평가/고평가 시그널 + 근거."""
    metrics, baseline = raw.metrics, raw.baseline
    reasons: list[str] = []
    score = 0

    def compare(name: str, value: float | None, base: float | None) -> None:
        nonlocal score
        if value is None or base is None:
            return
        if value <= base * (1 - _BAND):
            score += 1
            reasons.append(f"{name} {_round(value)} < 기준 {_round(base)} → 저평가")
        elif value >= base * (1 + _BAND):
            score -= 1
            reasons.append(f"{name} {_round(value)} > 기준 {_round(base)} → 고평가")
        else:
            reasons.append(f"{name} {_round(value)} ≈ 기준 {_round(base)} → 적정")

    compare("PER", metrics.per, baseline.per)
    compare("PBR", metrics.pbr, baseline.pbr)

    if not reasons:
        reasons.append("비교 기준 데이터가 없어 시그널을 산출할 수 없습니다")
        valuation = ValuationSignal.FAIR
    elif score > 0:
        valuation = ValuationSignal.UNDERVALUED
    elif score < 0:
        valuation = ValuationSignal.OVERVALUED
    else:
        valuation = ValuationSignal.FAIR

    return Financials(
        metrics=metrics,
        baseline=baseline,
        valuation=valuation,
        reasons=reasons,
    )
