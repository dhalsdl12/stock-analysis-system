"""yfinance 어댑터 매핑(#8) + 영문 뉴스 점수화(#5 보강) 테스트.

네트워크 없이 매핑 순수 로직만 검증한다(yfinance ``info`` 딕셔너리 / ``news``
구조를 흉내낸 입력 → 도메인 모델).
"""
from __future__ import annotations

import pytest

from app.adapters.yfinance_adapter import financials_from_info, news_from_ticker
from app.analysis.news import analyze_news
from app.models import NewsSentiment


def test_financials_maps_fields_and_ratio():
    info = {"trailingPE": 12.0, "priceToBook": 1.3, "returnOnEquity": 0.188,
            "trailingEps": 5000, "debtToEquity": 35.0, "dividendYield": 2.1}
    raw = financials_from_info(info, "KRX")
    assert raw.metrics.per == 12.0
    assert raw.metrics.pbr == 1.3
    assert raw.metrics.roe == 18.8          # 0.188 → % 변환
    assert raw.baseline.per == 12.0          # 시장 평균 근사(KRX)
    assert "근사" in raw.baseline.basis


def test_financials_falls_back_to_forward_pe():
    raw = financials_from_info({"forwardPE": 4.5, "returnOnEquity": 0.1}, "KRX")
    assert raw.metrics.per == 4.5            # trailing 없으면 forward 사용


def test_financials_raises_without_valuation_metrics():
    with pytest.raises(LookupError):
        financials_from_info({"returnOnEquity": 0.1}, "US")  # per/pbr 모두 없음


class _FakeTicker:
    def __init__(self, news):
        self.news = news


def test_news_parses_new_content_structure():
    ticker = _FakeTicker([
        {"id": "1", "content": {"title": "Samsung hits record profit",
                                 "provider": {"displayName": "Yahoo"}, "pubDate": "2026-07-07T20:31:48Z"}},
    ])
    heads = news_from_ticker(ticker)
    assert len(heads) == 1
    assert heads[0].title == "Samsung hits record profit"
    assert heads[0].source == "Yahoo"
    assert heads[0].published == "2026-07-07"


def test_english_keywords_are_scored():
    # 영문 헤드라인도 호재/악재로 점수화된다(대소문자 무시).
    news = analyze_news(_to_raw([
        "Samsung hits RECORD quarter, shares surge",   # record + surge → +2
        "Chip maker plunges on weak demand warning",   # plunge + weak + warning → -3
    ]))
    assert news.headlines[0].sentiment == NewsSentiment.POSITIVE
    assert news.headlines[1].sentiment == NewsSentiment.NEGATIVE


def _to_raw(titles):
    from app.models import RawHeadline
    return [RawHeadline(title=t, source="yf", published="") for t in titles]
