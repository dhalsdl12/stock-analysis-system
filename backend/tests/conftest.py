"""테스트 공통 픽스처.

주 테스트 seam: 어댑터 경계에 고정 픽스처를 주입한 상태로 종합 리포트 API를
호출하고 반환 리포트를 검증한다. 외부 네트워크에 의존하지 않는다.
"""
from __future__ import annotations

import math
import sys
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

# Windows 이벤트 루프는 GC(__del__)에서 소켓 정리 중 무해한 예외를 던진다
# (ProactorEventLoop 의 ``_ssock`` AttributeError 등). 테스트 결과와 무관한
# CPython/Windows 노이즈이므로 unraisable 훅에서 조용히 무시한다. (기본 Proactor
# 정책 유지 — Selector 정책은 self-pipe socketpair 에서 WinError 10014 를 유발함.)
if sys.platform == "win32":
    _orig_unraisablehook = sys.unraisablehook

    def _quiet_unraisablehook(unraisable):  # noqa: ANN001
        exc = unraisable.exc_value
        if isinstance(exc, (AttributeError, OSError)):
            return
        _orig_unraisablehook(unraisable)

    sys.unraisablehook = _quiet_unraisablehook

from app.adapters.fixture_adapter import FixtureAdapter
from app.main import app, get_adapter_resolver
from app.models import (
    FinancialBaseline,
    FinancialMetrics,
    Market,
    OHLCVBar,
    OHLCVSeries,
    Quote,
    RawFinancials,
    RawHeadline,
)


def make_ohlcv(ticker: str, base: float, trend: float, n: int = 80) -> OHLCVSeries:
    """결정론적 OHLCV 시계열을 만든다. trend>0 상승, <0 하락."""
    bars = []
    prev = None
    day = date(2026, 1, 1)
    for i in range(n):
        while day.weekday() >= 5:  # 주말 건너뛰기
            day += timedelta(days=1)
        close = round(base * (1 + trend * i / n + 0.04 * math.sin(i / 6.0)), 0)
        open_ = prev if prev is not None else close
        bars.append(
            OHLCVBar(
                date=day.isoformat(),
                open=open_,
                high=round(max(open_, close) * 1.01, 0),
                low=round(min(open_, close) * 0.99, 0),
                close=close,
                volume=1_000_000 + i * 1000,
            )
        )
        prev = close
        day += timedelta(days=1)
    return OHLCVSeries(ticker=ticker, bars=bars)

# 고정 픽스처 — 이 입력에 대한 기대 출력을 테스트가 검증한다.
FIXTURE_QUOTES = {
    "005930": Quote(
        ticker="005930",
        name="삼성전자",
        market=Market.KRX,
        current_price=70000,
        currency="KRW",
        as_of="2026-06-24",
    ),
}

# 005930: PER/PBR 모두 기준 대비 낮음 → 저평가
FIXTURE_FINANCIALS = {
    "005930": RawFinancials(
        metrics=FinancialMetrics(
            per=10.0, pbr=1.2, roe=12.0, eps=7000, debt_ratio=35.0, dividend_yield=2.0
        ),
        baseline=FinancialBaseline(per=15.0, pbr=1.6, basis="동종 업종 평균"),
    ),
}

# 005930: 상승 추세 OHLCV → 매수 시그널
FIXTURE_OHLCV = {
    "005930": make_ohlcv("005930", base=70000, trend=0.25),
}

# 005930: 호재 우위 헤드라인 (호조/최대/상향 등) → 긍정 뉴스 점수
FIXTURE_NEWS = {
    "005930": [
        RawHeadline(title="삼성전자, 반도체 업황 호조로 분기 최대 실적 기대", source="한국경제", published="2시간 전"),
        RawHeadline(title="증권가, 삼성전자 목표주가 잇단 상향 조정", source="연합뉴스", published="5시간 전"),
    ],
}


@pytest.fixture(scope="session")
def app_client():
    """세션 전체에서 재사용하는 단일 TestClient.

    Windows 에서 요청마다 TestClient 를 새로 만들면 anyio 블로킹 포털이 매번
    이벤트 루프(self-pipe socketpair)를 생성/파괴하며 ``WinError 10014/10038`` 을
    산발적으로 던진다. 세션 스코프로 루프를 한 번만 만들어 그 표면을 없앤다.
    """
    with TestClient(app) as c:
        yield c


@pytest.fixture
def client(app_client):
    adapter = FixtureAdapter(FIXTURE_QUOTES, FIXTURE_FINANCIALS, FIXTURE_OHLCV, FIXTURE_NEWS)
    app.dependency_overrides[get_adapter_resolver] = lambda: (lambda market: adapter)
    yield app_client
    app.dependency_overrides.clear()
