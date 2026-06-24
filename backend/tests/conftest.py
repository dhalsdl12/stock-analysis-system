"""테스트 공통 픽스처.

주 테스트 seam: 어댑터 경계에 고정 픽스처를 주입한 상태로 종합 리포트 API를
호출하고 반환 리포트를 검증한다. 외부 네트워크에 의존하지 않는다.
"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.adapters.fixture_adapter import FixtureAdapter
from app.main import app, get_adapter_resolver
from app.models import Market, Quote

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


@pytest.fixture
def client():
    adapter = FixtureAdapter(FIXTURE_QUOTES)
    app.dependency_overrides[get_adapter_resolver] = lambda: (lambda market: adapter)
    yield TestClient(app)
    app.dependency_overrides.clear()
