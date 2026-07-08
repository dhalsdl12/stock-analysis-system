"""추천 합산 점수 + 리스트(#7) 테스트.

- 합산: 재무+차트+뉴스 점수 → 종합 추천 점수(있는 영역만 재정규화).
- 종합 리포트: 단일 리포트가 재무·차트·뉴스·목표가·추천을 모두 포함.
- 리스트: 여러 종목 고정 점수 → 기대한 정렬 순서.
"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.adapters.fixture_adapter import FixtureAdapter
from app.analysis.financials import analyze_financials
from app.analysis.news import analyze_news
from app.analysis.recommendation import recommend
from app.analysis.technical import analyze_technical
from app.main import app, get_adapter_resolver
from app.models import (
    FinancialBaseline,
    FinancialMetrics,
    Market,
    Quote,
    RawFinancials,
    RawHeadline,
)

from tests.conftest import make_ohlcv


def _fin(per, pbr, base_per, base_pbr, roe=10.0):
    return analyze_financials(
        RawFinancials(
            metrics=FinancialMetrics(per=per, pbr=pbr, roe=roe, eps=5000, debt_ratio=35, dividend_yield=2),
            baseline=FinancialBaseline(per=base_per, pbr=base_pbr, basis="테스트"),
        )
    )


def test_recommend_combines_three_components():
    fin = _fin(10, 1.2, 15, 1.6)                       # 저평가
    tech = analyze_technical(make_ohlcv("T", 50000, trend=0.25))  # 상승
    news = analyze_news([RawHeadline(title="호조 최대 실적 상향", source="s", published="p")])
    rec = recommend(fin, tech, news)
    assert rec is not None
    assert 0 <= rec.score <= 100
    assert rec.breakdown.financial is not None
    assert rec.breakdown.technical is not None
    assert rec.breakdown.news is not None
    assert set(rec.weights) == {"financial", "technical", "news"}


def test_recommend_renormalizes_when_news_missing():
    fin = _fin(10, 1.2, 15, 1.6)
    tech = analyze_technical(make_ohlcv("T", 50000, trend=0.25))
    rec = recommend(fin, tech, None)
    assert rec.breakdown.news is None
    # 재무:차트 = 0.40:0.35 → 재정규화 시 합 1.0
    assert rec.weights["financial"] == pytest.approx(0.40 / 0.75, abs=0.01)
    assert sum(rec.weights.values()) == pytest.approx(1.0, abs=0.01)


def test_recommend_none_when_all_absent():
    assert recommend(None, None, None) is None


def test_report_is_complete_with_all_sections(client):
    data = client.get("/api/report", params={"ticker": "005930"}).json()
    assert data["financials"] is not None
    assert data["technical"] is not None
    assert data["news"] is not None
    assert data["targets"] is not None
    assert data["recommendation"] is not None
    assert 0 <= data["recommendation"]["score"] <= 100


def _multi_adapter():
    """A(우량) > B(중간) > C(부실) 순서가 나오도록 구성한 3종목 어댑터."""
    quotes, fins, ohlcv, news = {}, {}, {}, {}
    specs = [
        ("AAA", 10, 1.1, 0.25, "호조 최대 실적 상향 순매수"),  # 저평가+상승+호재
        ("BBB", 15, 1.6, 0.0, "실적 부합 촉매 부재"),          # 적정+횡보+중립
        ("CCC", 40, 3.5, -0.2, "실적 쇼크 급락 규제 우려"),    # 고평가+하락+악재
    ]
    for code, per, pbr, trend, headline in specs:
        quotes[code] = Quote(ticker=code, name=code, market=Market.KRX,
                             current_price=10000, currency="KRW", as_of="2026-06-24")
        fins[code] = RawFinancials(
            metrics=FinancialMetrics(per=per, pbr=pbr, roe=12 if trend > 0 else 4,
                                     eps=5000, debt_ratio=35, dividend_yield=2),
            baseline=FinancialBaseline(per=15, pbr=1.6, basis="테스트"),
        )
        ohlcv[code] = make_ohlcv(code, 10000, trend=trend)
        news[code] = [RawHeadline(title=headline, source="s", published="p")]
    return FixtureAdapter(quotes, fins, ohlcv, news)


def test_recommendation_list_sorted_by_score(app_client):
    adapter = _multi_adapter()
    app.dependency_overrides[get_adapter_resolver] = lambda: (lambda m: adapter)
    try:
        data = app_client.get("/api/recommendations").json()
    finally:
        app.dependency_overrides.clear()

    codes = [it["identity"]["ticker"] for it in data["items"]]
    assert codes == ["AAA", "BBB", "CCC"]
    scores = [it["score"] for it in data["items"]]
    assert scores == sorted(scores, reverse=True)
    assert data["items"][0]["signal"] in ("매수", "매도", "관망")
