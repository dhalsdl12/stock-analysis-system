"""뉴스 분석(#5) 테스트.

- 키워드 룰: 고정 헤드라인 → 기대한 호재/악재 점수 (순수 함수, 결정론적).
- 리포트 seam: 뉴스 픽스처 주입 → 리포트 뉴스 영역 검증.
- 폴백: 뉴스 어댑터 실패/부재에도 시세·재무 리포트가 정상 생성.
"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.adapters.fixture_adapter import FixtureAdapter
from app.analysis.news import analyze_news
from app.main import app, get_adapter_resolver
from app.models import NewsSentiment, RawHeadline

from tests.conftest import FIXTURE_FINANCIALS, FIXTURE_OHLCV, FIXTURE_QUOTES


def _h(title: str) -> RawHeadline:
    return RawHeadline(title=title, source="테스트", published="방금")


def test_positive_keywords_yield_positive_score():
    news = analyze_news([_h("실적 호조로 최대 이익 기대"), _h("목표주가 상향")])
    assert news.score > 0
    assert news.sentiment == NewsSentiment.POSITIVE


def test_negative_keywords_yield_negative_score():
    news = analyze_news([_h("실적 쇼크에 급락"), _h("규제 우려 확산")])
    assert news.score < 0
    assert news.sentiment == NewsSentiment.NEGATIVE


def test_mixed_headlines_net_out():
    # 호재 1(개선) + 악재 1(부진) → 상쇄되어 중립
    news = analyze_news([_h("실적 개선 전망"), _h("가이던스 부진")])
    assert news.score == 0
    assert news.sentiment == NewsSentiment.NEUTRAL


def test_per_headline_sentiment_and_reasons():
    news = analyze_news([_h("반도체 호조로 최대 실적"), _h("차익 실현 매물에 하락")])
    assert news.headlines[0].sentiment == NewsSentiment.POSITIVE
    assert news.headlines[1].sentiment == NewsSentiment.NEGATIVE
    assert news.reasons  # 근거가 채워진다


def test_empty_headlines_raise():
    with pytest.raises(LookupError):
        analyze_news([])


def test_report_includes_news(client):
    data = client.get("/api/report", params={"ticker": "005930"}).json()
    news = data["news"]
    assert news is not None
    assert news["sentiment"] == "긍정"
    assert news["score"] > 0
    assert len(news["headlines"]) == 2


def test_report_built_when_news_adapter_fails(app_client):
    """뉴스 어댑터가 예외를 던져도 시세·재무 리포트는 정상 생성된다(폴백)."""

    class ExplodingNews(FixtureAdapter):
        def get_news(self, ticker):  # noqa: D401
            raise RuntimeError("뉴스 소스 차단됨")

    adapter = ExplodingNews(FIXTURE_QUOTES, FIXTURE_FINANCIALS, FIXTURE_OHLCV)
    app.dependency_overrides[get_adapter_resolver] = lambda: (lambda m: adapter)
    try:
        data = app_client.get("/api/report", params={"ticker": "005930"}).json()
    finally:
        app.dependency_overrides.clear()

    assert data["current_price"] == 70000
    assert data["news"] is None          # 뉴스만 비고
    assert data["financials"] is not None  # 재무는 정상
