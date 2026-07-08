"""어댑터 선택(의존성 주입).

기본은 시장 구분에 맞는 실제 어댑터를 반환한다. 환경변수
``STOCK_DATA_MODE=fixture`` 면 번들 샘플 데이터로 동작해, 네트워크 없이도
API와 대시보드를 데모할 수 있다. 테스트는 이 resolver를 오버라이드한다.
"""
from __future__ import annotations

import os
from pathlib import Path

from app.adapters.base import MarketDataAdapter
from app.adapters.fixture_adapter import FixtureAdapter
from app.adapters.pykrx_adapter import PykrxAdapter
from app.adapters.yfinance_adapter import YFinanceAdapter
from app.models import Market

SAMPLE_FIXTURES = Path(__file__).parent / "sample" / "fixtures.json"


def resolve_adapter(market: Market) -> MarketDataAdapter:
    """시장 구분에 맞는 데이터 소스 어댑터를 돌려준다."""
    if os.getenv("STOCK_DATA_MODE", "").lower() == "fixture":
        return FixtureAdapter.from_json(SAMPLE_FIXTURES)

    if market == Market.KRX:
        return PykrxAdapter()

    # 해외(US)는 yfinance 어댑터 (#8).
    return YFinanceAdapter(Market.US)
