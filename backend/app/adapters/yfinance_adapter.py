"""yfinance 어댑터 — 해외(US) 종목 (#8) + 국내 재무/뉴스 실시간 폴백 (#5 보강).

- 해외(US) 종목은 yfinance를 주 데이터 소스로 쓴다(#8).
- 국내(PYKRX)가 재무/뉴스를 못 주면 yfinance(``.KS``/``.KQ``)로 보강한다.

yfinance는 지연 임포트해, 라이브러리 미설치 환경에서도 픽스처 모드로 앱이
뜨게 한다. 도메인 모델은 다른 어댑터와 동일하게 반환한다.
"""
from __future__ import annotations

from datetime import datetime, timezone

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

# yfinance는 업종 평균 비교 기준을 주지 않으므로, 저평가/고평가 판단용 시장 평균을
# 근사값으로 둔다(룰 기반 V1 — 정확도보다 동작 우선). 라벨에 근사임을 명시한다.
_MARKET_BASELINE = {
    "KRX": {"per": 12.0, "pbr": 1.0},
    "US": {"per": 22.0, "pbr": 4.0},
}
_NEWS_LIMIT = 8


def _opt(value) -> float | None:
    """0/NaN을 결측으로 취급해 ``None`` 으로 정규화한다."""
    try:
        f = float(value)
    except (TypeError, ValueError):
        return None
    return None if (f != f or f == 0.0) else f


def _ticker(symbol: str):
    import yfinance as yf  # 지연 임포트

    return yf.Ticker(symbol)


def financials_from_info(info: dict, market: str) -> RawFinancials:
    """yfinance ``info`` 딕셔너리 → 재무 원자료.

    PER은 trailing을 우선하고 없으면 forward, PBR은 priceToBook를 쓴다. 둘 다
    없으면 ``LookupError`` (재무 영역을 비운다).
    """
    per = _opt(info.get("trailingPE")) or _opt(info.get("forwardPE"))
    pbr = _opt(info.get("priceToBook"))
    roe = _opt(info.get("returnOnEquity"))
    metrics = FinancialMetrics(
        per=per,
        pbr=pbr,
        roe=round(roe * 100, 2) if roe is not None else None,  # 비율 → %
        eps=_opt(info.get("trailingEps")),
        debt_ratio=_opt(info.get("debtToEquity")),
        dividend_yield=_opt(info.get("dividendYield")),
    )
    if metrics.per is None and metrics.pbr is None:
        raise LookupError("yfinance 재무 지표가 없습니다")

    base = _MARKET_BASELINE.get(market, _MARKET_BASELINE["US"])
    baseline = FinancialBaseline(per=base["per"], pbr=base["pbr"], basis="시장 평균 근사 (yfinance)")
    return RawFinancials(metrics=metrics, baseline=baseline)


def news_from_ticker(ticker) -> list[RawHeadline]:
    """yfinance 종목 뉴스 → 헤드라인 목록(신형 ``content`` 구조 우선, 구형 폴백)."""
    items = getattr(ticker, "news", None) or []
    out: list[RawHeadline] = []
    for it in items:
        c = it.get("content") if isinstance(it, dict) else None
        c = c if isinstance(c, dict) else it
        title = c.get("title") or (it.get("title") if isinstance(it, dict) else None)
        if not title:
            continue
        prov = c.get("provider")
        source = (prov.get("displayName") if isinstance(prov, dict) else None) or "Yahoo Finance"
        published = c.get("pubDate") or ""
        if not published and isinstance(it, dict) and it.get("providerPublishTime"):
            published = datetime.fromtimestamp(
                it["providerPublishTime"], tz=timezone.utc
            ).strftime("%Y-%m-%d")
        out.append(RawHeadline(title=title, source=source, published=published[:10]))
        if len(out) >= _NEWS_LIMIT:
            break
    return out


def financials_fallback(ticker: str, market: Market = Market.KRX) -> RawFinancials:
    """국내 티커의 yfinance 재무 폴백 (``.KS`` → ``.KQ`` 순서로 시도)."""
    for suffix in (".KS", ".KQ"):
        try:
            return financials_from_info(_ticker(ticker + suffix).info, market.value)
        except Exception:
            continue
    raise LookupError(f"yfinance 재무 폴백 실패: {ticker}")


def news_fallback(ticker: str) -> list[RawHeadline]:
    """국내 티커의 yfinance 뉴스 폴백 (``.KS`` → ``.KQ``). 실패 시 빈 목록."""
    for suffix in (".KS", ".KQ"):
        try:
            items = news_from_ticker(_ticker(ticker + suffix))
            if items:
                return items
        except Exception:
            continue
    return []


class YFinanceAdapter:
    """해외(US) 종목 데이터 소스 (#8). 국내 어댑터와 동일한 도메인 모델을 반환한다."""

    def __init__(self, market: Market = Market.US):
        self._market = market

    def get_quote(self, ticker: str) -> Quote:
        info = _ticker(ticker).info
        price = _opt(info.get("currentPrice")) or _opt(info.get("regularMarketPrice"))
        if price is None:
            raise LookupError(f"yfinance에 {ticker} 시세가 없습니다")
        name = info.get("shortName") or info.get("longName") or ticker
        as_of = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        return Quote(
            ticker=ticker,
            name=name,
            market=self._market,
            current_price=price,
            currency=info.get("currency", "USD"),
            as_of=as_of,
        )

    def get_financials(self, ticker: str) -> RawFinancials:
        return financials_from_info(_ticker(ticker).info, self._market.value)

    def get_ohlcv(self, ticker: str) -> OHLCVSeries:
        hist = _ticker(ticker).history(period="8mo")
        if hist is None or hist.empty:
            raise LookupError(f"yfinance에 {ticker} 시세가 없습니다")
        bars = [
            OHLCVBar(
                date=idx.strftime("%Y-%m-%d"),
                open=float(row["Open"]),
                high=float(row["High"]),
                low=float(row["Low"]),
                close=float(row["Close"]),
                volume=float(row["Volume"]),
            )
            for idx, row in hist.iterrows()
        ]
        return OHLCVSeries(ticker=ticker, bars=bars)

    def get_news(self, ticker: str) -> list[RawHeadline]:
        try:
            return news_from_ticker(_ticker(ticker))
        except Exception:
            return []
