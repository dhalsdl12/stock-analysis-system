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
    OHLCVBar,
    OHLCVSeries,
    Quote,
    RawFinancials,
    RawHeadline,
)

_FMT = "%Y%m%d"
# 국내 뉴스 유니버스 유틸 — 네이버 금융 종목 뉴스.
_NAVER_NEWS_URL = "https://finance.naver.com/item/news_news.naver?code={code}"
_NEWS_LIMIT = 8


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
        """국내 재무 원자료. PYKRX 우선, 실패 시 yfinance로 폴백한다.

        KRX 펀더멘털 API가 불안정/차단되는 경우가 있어(#5 폴백 설계) yfinance
        (``.KS``/``.KQ``)로 실시간 재무를 보강한다.
        """
        try:
            return self._financials_from_pykrx(ticker)
        except Exception:
            from app.adapters.yfinance_adapter import financials_fallback

            return financials_fallback(ticker, Market.KRX)

    def _financials_from_pykrx(self, ticker: str) -> RawFinancials:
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

    def get_ohlcv(self, ticker: str) -> OHLCVSeries:
        """최근 약 8개월 일별 OHLCV(MA60 계산에 충분)."""
        from pykrx import stock  # 지연 임포트

        today = date.today()
        start = today - timedelta(days=240)
        df = stock.get_market_ohlcv_by_date(start.strftime(_FMT), today.strftime(_FMT), ticker)
        if df is None or df.empty:
            raise LookupError(f"PYKRX에 {ticker} 시세가 없습니다")

        bars = [
            OHLCVBar(
                date=idx.strftime("%Y-%m-%d"),
                open=float(row["시가"]),
                high=float(row["고가"]),
                low=float(row["저가"]),
                close=float(row["종가"]),
                volume=float(row["거래량"]),
            )
            for idx, row in df.iterrows()
        ]
        return OHLCVSeries(ticker=ticker, bars=bars)

    def get_news(self, ticker: str) -> list[RawHeadline]:
        """네이버 금융 종목 뉴스 헤드라인(베스트에포트).

        크롤링은 구조 변경/차단에 취약하므로 어떤 실패든 빈 목록으로 폴백한다
        (뉴스 실패가 시세·재무 리포트를 막지 않는다, #5 폴백 설계). requests/
        bs4 미설치 환경에서도 앱이 뜨도록 지연 임포트한다.
        """
        try:
            import requests  # 지연 임포트
            from bs4 import BeautifulSoup

            resp = requests.get(
                _NAVER_NEWS_URL.format(code=ticker),
                headers={
                    "User-Agent": "Mozilla/5.0",
                    # Referer 없이는 뉴스 프레임이 빈 껍데기만 반환한다.
                    "Referer": f"https://finance.naver.com/item/news.naver?code={ticker}",
                },
                timeout=5,
            )
            resp.encoding = "euc-kr"  # 네이버 금융은 EUC-KR
            soup = BeautifulSoup(resp.text, "html.parser")
            headlines: list[RawHeadline] = []
            seen: set[str] = set()
            # 뉴스 제목 링크는 a.tit, 같은 행(tr)에 언론사(.info)·날짜(.date)가 있다.
            for a in soup.select("a.tit"):
                title = a.get_text(strip=True)
                if not title or title in seen:
                    continue
                seen.add(title)
                row = a.find_parent("tr")
                src_el = row.select_one(".info") if row else None
                date_el = row.select_one(".date") if row else None
                headlines.append(
                    RawHeadline(
                        title=title,
                        source=src_el.get_text(strip=True) if src_el else "네이버 금융",
                        published=date_el.get_text(strip=True) if date_el else "",
                    )
                )
                if len(headlines) >= _NEWS_LIMIT:
                    break
            if headlines:
                return headlines
        except Exception:
            pass  # 크롤 실패 → 아래 yfinance 폴백으로

        # 네이버 크롤이 비었거나 실패하면 yfinance 뉴스로 폴백한다(#5 보강).
        try:
            from app.adapters.yfinance_adapter import news_fallback

            return news_fallback(ticker)
        except Exception:
            return []  # 폴백: 뉴스 없이 리포트 생성
