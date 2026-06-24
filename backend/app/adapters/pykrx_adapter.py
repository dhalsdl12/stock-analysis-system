"""PYKRX 어댑터 — 국내(KRX) 시세 데이터.

실제 외부 호출은 V1 자동화 테스트 범위 밖이다(수동/탐색적 확인). pykrx는
지연 임포트해, 라이브러리 미설치 환경에서도 픽스처 모드로 앱이 뜨게 한다.
"""
from __future__ import annotations

from datetime import date, timedelta

from app.models import (
    FinancialBaseline,
    FinancialMetrics,
    Market,
    Quote,
    RawFinancials,
)

_FMT = "%Y%m%d"


def _opt(value) -> float | None:
    """0/NaN을 결측으로 취급해 ``None`` 으로 정규화한다."""
    try:
        f = float(value)
    except (TypeError, ValueError):
        return None
    if f != f or f == 0.0:  # NaN 또는 0
        return None
    return f


class PykrxAdapter:
    """국내 종목의 최근 종가를 현재가로 사용한다(V1은 일별 데이터 기준)."""

    def get_quote(self, ticker: str) -> Quote:
        from pykrx import stock  # 지연 임포트

        today = date.today()
        start = today - timedelta(days=14)  # 비거래일/연휴 여유
        df = stock.get_market_ohlcv_by_date(start.strftime(_FMT), today.strftime(_FMT), ticker)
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

    def get_financials(self, ticker: str) -> RawFinancials:
        """PYKRX 펀더멘털에서 지표를 뽑고, 과거 1년 평균을 비교 기준으로 쓴다.

        PYKRX는 PER/PBR/EPS/BPS/DIV를 제공한다. ROE는 EPS/BPS 근사로 계산하고,
        부채비율은 PYKRX 펀더멘털에 없어 ``None`` 으로 둔다.
        """
        from pykrx import stock  # 지연 임포트

        today = date.today()
        start = today - timedelta(days=365)
        df = stock.get_market_fundamental(start.strftime(_FMT), today.strftime(_FMT), ticker)
        if df is None or df.empty:
            raise LookupError(f"PYKRX에 {ticker} 재무 데이터가 없습니다")

        last = df.iloc[-1]
        per = _opt(last.get("PER"))
        pbr = _opt(last.get("PBR"))
        eps = _opt(last.get("EPS"))
        bps = _opt(last.get("BPS"))
        roe = round(eps / bps * 100, 2) if (eps and bps) else None

        metrics = FinancialMetrics(
            per=per,
            pbr=pbr,
            roe=roe,
            eps=eps,
            debt_ratio=None,  # PYKRX 펀더멘털 미제공
            dividend_yield=_opt(last.get("DIV")),
        )
        baseline = FinancialBaseline(
            per=_opt(df["PER"].mean()),
            pbr=_opt(df["PBR"].mean()),
            basis="과거 1년 평균",
        )
        return RawFinancials(metrics=metrics, baseline=baseline)
