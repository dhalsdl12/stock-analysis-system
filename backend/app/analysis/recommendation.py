"""추천 합산 점수 — 재무 + 차트 + 뉴스 (#7).

각 영역을 0~100 점으로 정규화하고 가중 평균해 종합 추천 점수를 낸다. 일부
영역 데이터가 없으면 있는 영역만으로 가중치를 재정규화한다(일부 실패가 전체를
막지 않는다). 모두 룰 기반(ML 아님).
"""
from __future__ import annotations

from app.models import (
    Financials,
    News,
    Recommendation,
    ScoreBreakdown,
    Technical,
    ValuationSignal,
)

# 합산 가중치 (재무 40% + 차트 35% + 뉴스 25%).
WEIGHTS = {"financial": 0.40, "technical": 0.35, "news": 0.25}


def _clamp(x: float) -> float:
    return round(max(0.0, min(100.0, x)), 1)


def _financial_score(fin: Financials) -> float:
    """저평가/고평가 시그널 + 지표 품질을 0~100으로."""
    m = fin.metrics
    score = 50.0
    if fin.valuation == ValuationSignal.UNDERVALUED:
        score += 20
    elif fin.valuation == ValuationSignal.OVERVALUED:
        score -= 20
    if m.roe is not None:
        score += 12 if m.roe >= 15 else 8 if m.roe >= 10 else -8 if m.roe < 5 else 0
    if m.per is not None:
        score += 8 if m.per < 10 else 4 if m.per < 15 else -8 if m.per > 30 else 0
    if m.debt_ratio is not None:
        score += 5 if m.debt_ratio < 40 else -8 if m.debt_ratio > 60 else 0
    if m.dividend_yield is not None:
        score += 5 if m.dividend_yield >= 3 else 3 if m.dividend_yield >= 2 else 0
    return _clamp(score)


def _technical_score(tech: Technical) -> float:
    """decide_signal과 동일한 규칙 기여도(±1 × 5룰)를 0~100으로 매핑한다."""
    ind = tech.indicators
    last_close = tech.series[-1].close if tech.series else None
    score = 0
    if ind.ma5 is not None and ind.ma20 is not None and ind.ma60 is not None:
        if ind.ma5 > ind.ma20 > ind.ma60:
            score += 1
        elif ind.ma5 < ind.ma20 < ind.ma60:
            score -= 1
    if last_close is not None and ind.ma20 is not None:
        score += 1 if last_close > ind.ma20 else -1
    if ind.macd is not None and ind.macd_signal is not None:
        score += 1 if ind.macd > ind.macd_signal else -1
    if ind.rsi is not None:
        if ind.rsi < 30:
            score += 1
        elif ind.rsi > 70:
            score -= 1
    if ind.bb_position is not None:
        if ind.bb_position < 20:
            score += 1
        elif ind.bb_position > 80:
            score -= 1
    return _clamp(50 + score * 10)


def _news_score(news: News) -> float:
    """호재/악재 합산 점수를 0~100으로 매핑한다."""
    return _clamp(50 + news.score * 8)


def _grade(score: float) -> str:
    if score >= 75:
        return "우수"
    if score >= 60:
        return "양호"
    if score >= 45:
        return "보통"
    return "주의"


def recommend(
    financials: Financials | None,
    technical: Technical | None,
    news: News | None,
) -> Recommendation | None:
    """세 영역 점수를 합산해 추천 점수를 낸다. 모두 없으면 ``None``."""
    breakdown = ScoreBreakdown(
        financial=_financial_score(financials) if financials else None,
        technical=_technical_score(technical) if technical else None,
        news=_news_score(news) if news else None,
    )
    parts = {
        "financial": breakdown.financial,
        "technical": breakdown.technical,
        "news": breakdown.news,
    }
    present = {k: v for k, v in parts.items() if v is not None}
    if not present:
        return None

    # 있는 영역만으로 가중치 재정규화.
    wsum = sum(WEIGHTS[k] for k in present)
    total = round(sum(present[k] * WEIGHTS[k] for k in present) / wsum, 1)

    labels = {"financial": "재무", "technical": "차트", "news": "뉴스"}
    reasons = [
        f"{labels[k]} {present[k]:g}점 × 가중치 {WEIGHTS[k] / wsum:.0%}"
        for k in present
    ]
    reasons.append(f"합산 추천 점수 {total} → {_grade(total)}")

    return Recommendation(
        score=total,
        breakdown=breakdown,
        weights={k: round(WEIGHTS[k] / wsum, 3) for k in present},
        grade=_grade(total),
        reasons=reasons,
    )
