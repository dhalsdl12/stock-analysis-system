"""기업 분석(재무 지표) 테스트.

- 분석 모듈: 고정 재무 데이터 → 기대 저평가/고평가 시그널.
- 리포트 API seam: 어댑터에 재무 픽스처 주입 → 리포트의 재무 영역 검증.
"""
from __future__ import annotations

import pytest

from app.analysis.financials import analyze_financials
from app.models import (
    FinancialBaseline,
    FinancialMetrics,
    RawFinancials,
    ValuationSignal,
)


def _raw(per, pbr, base_per=15.0, base_pbr=1.6):
    return RawFinancials(
        metrics=FinancialMetrics(per=per, pbr=pbr, roe=10.0, eps=5000),
        baseline=FinancialBaseline(per=base_per, pbr=base_pbr, basis="동종 업종 평균"),
    )


@pytest.mark.parametrize(
    "per, pbr, expected",
    [
        (10.0, 1.2, ValuationSignal.UNDERVALUED),  # 둘 다 기준보다 낮음
        (20.0, 2.2, ValuationSignal.OVERVALUED),   # 둘 다 기준보다 높음
        (15.0, 1.6, ValuationSignal.FAIR),         # 기준과 동일
        (10.0, 2.2, ValuationSignal.FAIR),          # 저평가·고평가 상쇄
    ],
)
def test_valuation_signal_rule(per, pbr, expected):
    result = analyze_financials(_raw(per, pbr))
    assert result.valuation == expected
    assert result.reasons  # 근거가 비어 있지 않다


def test_missing_baseline_yields_fair_with_reason():
    raw = RawFinancials(
        metrics=FinancialMetrics(per=10.0, pbr=1.0),
        baseline=FinancialBaseline(per=None, pbr=None, basis="데이터 없음"),
    )
    result = analyze_financials(raw)
    assert result.valuation == ValuationSignal.FAIR
    assert "산출할 수 없습니다" in result.reasons[0]


def test_report_includes_financial_metrics_and_signal(client):
    data = client.get("/api/report", params={"ticker": "005930", "market": "KRX"}).json()

    fin = data["financials"]
    assert fin is not None
    assert fin["metrics"]["per"] == 10.0
    assert fin["metrics"]["roe"] == 12.0
    assert fin["metrics"]["dividend_yield"] == 2.0
    assert fin["baseline"]["basis"] == "동종 업종 평균"
    assert fin["valuation"] == "저평가"
    assert any("PER" in r for r in fin["reasons"])


def test_report_financials_absent_when_adapter_lacks_data(client):
    # 재무 픽스처가 없는 티커는 재무 영역이 비지만 리포트 자체는 정상 생성된다.
    from tests.conftest import FIXTURE_QUOTES, FIXTURE_FINANCIALS
    from app.adapters.fixture_adapter import FixtureAdapter
    from app.main import app, get_adapter_resolver
    from app.models import Market, Quote
    from fastapi.testclient import TestClient

    quotes = dict(FIXTURE_QUOTES)
    quotes["000660"] = Quote(
        ticker="000660", name="SK하이닉스", market=Market.KRX,
        current_price=215000, currency="KRW", as_of="2026-06-24",
    )
    # 000660은 재무 픽스처에서 일부러 누락
    adapter = FixtureAdapter(quotes, FIXTURE_FINANCIALS)
    app.dependency_overrides[get_adapter_resolver] = lambda: (lambda market: adapter)
    try:
        data = TestClient(app).get("/api/report", params={"ticker": "000660"}).json()
    finally:
        app.dependency_overrides.clear()

    assert data["current_price"] == 215000  # 시세는 정상
    assert data["financials"] is None        # 재무만 비어 있음
