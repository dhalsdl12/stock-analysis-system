"""PYKRX 어댑터 — 국내(KRX) 시세 데이터.

실제 외부 호출은 V1 자동화 테스트 범위 밖이다(수동/탐색적 확인). pykrx는
지연 임포트해, 라이브러리 미설치 환경에서도 픽스처 모드로 앱이 뜨게 한다.
"""
from __future__ import annotations

from datetime import date, timedelta

from app.models import Market, Quote


class PykrxAdapter:
    """국내 종목의 최근 종가를 현재가로 사용한다(V1은 일별 데이터 기준)."""

    def get_quote(self, ticker: str) -> Quote:
        from pykrx import stock  # 지연 임포트

        today = date.today()
        start = today - timedelta(days=14)  # 비거래일/연휴 여유
        fmt = "%Y%m%d"
        df = stock.get_market_ohlcv_by_date(start.strftime(fmt), today.strftime(fmt), ticker)
        if df is None or df.empty:
            raise LookupError(f"PYKRX에 {ticker} 시세가 없습니다")

        last = df.iloc[-1]
        as_of = df.index[-1].strftime("%Y-%m-%d")
        name = stock.get_market_ticker_name(ticker)
        return Quote(
            ticker=ticker,
            name=name,
            market=Market.KRX,
            current_price=float(last["종가"]),
            currency="KRW",
            as_of=as_of,
        )
