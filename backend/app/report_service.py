"""종합 리포트 조립.

어댑터(주입됨)에서 받은 도메인 모델을 ``Report`` 로 조립한다. 이 함수가 주
테스트 seam의 핵심 — 어댑터에 픽스처를 주입한 상태에서 출력을 검증한다.
"""
from __future__ import annotations

from app.adapters.base import MarketDataAdapter
from app.models import Report, StockIdentity


def build_report(ticker: str, adapter: MarketDataAdapter) -> Report:
    """종목 코드 + 주입된 어댑터로 종합 리포트를 조립한다.

    워킹 스켈레톤은 식별 정보 + 현재가만 채운다. 이후 슬라이스가 재무/차트/
    뉴스/목표가/추천 영역을 이 함수에서 덧붙인다.
    """
    quote = adapter.get_quote(ticker)
    return Report(
        identity=StockIdentity(ticker=quote.ticker, name=quote.name, market=quote.market),
        current_price=quote.current_price,
        currency=quote.currency,
        as_of=quote.as_of,
    )
