"""차트 분석(기술적 지표 + 시그널) 테스트.

- 시그널 룰: 지표 조합 → 매수/매도/관망 (순수 함수, 결정론적).
- 지표 계산: 고정 OHLCV → 유효 범위의 지표.
- 리포트 API seam: 어댑터에 OHLCV 픽스처 주입 → 리포트의 차트 영역 검증.
"""
from __future__ import annotations

import pytest

from app.analysis.technical import analyze_technical, decide_signal
from app.models import OHLCVSeries, TechnicalIndicators, TechnicalSignal

from tests.conftest import make_ohlcv


def _ind(**kw) -> TechnicalIndicators:
    base = dict(
        ma5=110, ma20=105, ma60=100,  # 정배열
        rsi=50, macd=2.0, macd_signal=1.0,  # 매수 우위
        bb_upper=120, bb_middle=110, bb_lower=100, bb_position=50,
    )
    base.update(kw)
    return TechnicalIndicators(**base)


def test_all_bullish_components_yield_buy():
    signal, reasons = decide_signal(_ind(), last_close=112)
    assert signal == TechnicalSignal.BUY
    assert reasons


def test_all_bearish_components_yield_sell():
    ind = _ind(ma5=100, ma20=105, ma60=110, macd=1.0, macd_signal=2.0)  # 역배열 + MACD 약세
    signal, _ = decide_signal(ind, last_close=104)  # 종가 < MA20
    assert signal == TechnicalSignal.SELL


def test_mixed_momentum_yields_hold():
    # 추세는 위(MA/MACD)지만 과매수 + 밴드 상단 → 상쇄되어 관망
    ind = _ind(rsi=80, bb_position=90)
    signal, _ = decide_signal(ind, last_close=112)
    assert signal == TechnicalSignal.HOLD


def test_no_data_yields_hold():
    empty = TechnicalIndicators()
    signal, reasons = decide_signal(empty, last_close=None)
    assert signal == TechnicalSignal.HOLD
    assert "부족" in reasons[0]


def test_indicators_within_expected_ranges():
    result = analyze_technical(make_ohlcv("T", base=50000, trend=0.25))
    ind = result.indicators
    assert 0 <= ind.rsi <= 100
    assert ind.bb_lower <= ind.bb_middle <= ind.bb_upper
    assert 0 <= ind.bb_position <= 100
    assert result.signal in TechnicalSignal


def test_empty_series_raises():
    with pytest.raises(LookupError):
        analyze_technical(OHLCVSeries(ticker="T", bars=[]))


def test_chart_series_is_populated():
    result = analyze_technical(make_ohlcv("T", base=50000, trend=0.1, n=70))
    assert len(result.series) > 0
    last = result.series[-1]
    assert last.close > 0
    assert last.ma20 is not None  # 70봉이면 MA20 산출됨


def test_report_includes_technical_indicators_and_signal(client):
    data = client.get("/api/report", params={"ticker": "005930", "market": "KRX"}).json()

    tech = data["technical"]
    assert tech is not None
    assert tech["signal"] in ("매수", "매도", "관망")
    assert tech["indicators"]["rsi"] is not None
    assert tech["indicators"]["macd"] is not None
    assert len(tech["series"]) > 0
    assert tech["reasons"]


def test_report_technical_absent_when_adapter_lacks_ohlcv(app_client):
    # OHLCV 픽스처가 없는 티커는 차트 영역이 비지만 리포트는 정상 생성된다.
    from app.adapters.fixture_adapter import FixtureAdapter
    from app.main import app, get_adapter_resolver
    from app.models import Market, Quote
    from tests.conftest import FIXTURE_FINANCIALS

    quotes = {
        "000660": Quote(
            ticker="000660", name="SK하이닉스", market=Market.KRX,
            current_price=215000, currency="KRW", as_of="2026-06-24",
        )
    }
    adapter = FixtureAdapter(quotes, FIXTURE_FINANCIALS, ohlcv={})  # OHLCV 없음
    app.dependency_overrides[get_adapter_resolver] = lambda: (lambda market: adapter)
    try:
        data = app_client.get("/api/report", params={"ticker": "000660"}).json()
    finally:
        app.dependency_overrides.clear()

    assert data["current_price"] == 215000
    assert data["technical"] is None
