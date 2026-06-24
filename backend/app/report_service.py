"""종합 리포트 조립.

어댑터(주입됨)에서 받은 도메인 모델을 ``Report`` 로 조립한다. 이 함수가 주
테스트 seam의 핵심 — 어댑터에 픽스처를 주입한 상태에서 출력을 검증한다.
"""
from __future__ import annotations

from app.adapters.base import MarketDataAdapter
from app.analysis.financials import analyze_financials
from app.models import Report, StockIdentity


def build_report(ticker: str, adapter: MarketDataAdapter) -> Report:
    """종목 코드 + 주입된 어댑터로 종합 리포트를 조립한다.

    식별 정보 + 현재가는 항상 채운다. 재무(#3)는 어댑터가 제공하면 분석해
    붙이고, 일부 데이터(예: 재무) 수집에 실패해도 전체 리포트 생성을 막지
    않는다(해당 영역은 ``None``).
    """
    quote = adapter.get_quote(ticker)
    report = Report(
        identity=StockIdentity(ticker=quote.ticker, name=quote.name, market=quote.market),
        current_price=quote.current_price,
        currency=quote.currency,
        as_of=quote.as_of,
    )

    try:
        report.financials = analyze_financials(adapter.get_financials(ticker))
    except (KeyError, LookupError):
        report.financials = None

    return report
