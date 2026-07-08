"""픽스처 어댑터 — 고정 데이터를 주입한다.

테스트(결정론적 seam 검증)와 네트워크 없는 데모/개발에 쓴다. 외부 데이터
소스가 불안정하거나 차단돼도 리포트를 생성·테스트할 수 있게 한다.
"""
from __future__ import annotations

import json
from pathlib import Path

from app.models import OHLCVSeries, Quote, RawFinancials, RawHeadline


class FixtureAdapter:
    """메모리/JSON에 담긴 고정 도메인 모델을 반환하는 어댑터."""

    def __init__(
        self,
        quotes: dict[str, Quote],
        financials: dict[str, RawFinancials] | None = None,
        ohlcv: dict[str, OHLCVSeries] | None = None,
        news: dict[str, list[RawHeadline]] | None = None,
    ):
        self._quotes = quotes
        self._financials = financials or {}
        self._ohlcv = ohlcv or {}
        self._news = news or {}

    @classmethod
    def from_json(cls, path: str | Path) -> "FixtureAdapter":
        """티커별 ``{"quote", "financials", "ohlcv", "news"}`` 구조의 JSON을 읽는다."""
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        quotes = {ticker: Quote(**rec["quote"]) for ticker, rec in raw.items()}
        financials = {
            ticker: RawFinancials(**rec["financials"])
            for ticker, rec in raw.items()
            if rec.get("financials")
        }
        ohlcv = {
            ticker: OHLCVSeries(ticker=ticker, bars=rec["ohlcv"])
            for ticker, rec in raw.items()
            if rec.get("ohlcv")
        }
        news = {
            ticker: [RawHeadline(**h) for h in rec["news"]]
            for ticker, rec in raw.items()
            if rec.get("news")
        }
        return cls(quotes, financials, ohlcv, news)

    def available_tickers(self) -> list[str]:
        """픽스처에 존재하는 종목 코드 목록(추천 리스트 유니버스용)."""
        return list(self._quotes.keys())

    def get_quote(self, ticker: str) -> Quote:
        try:
            return self._quotes[ticker]
        except KeyError as exc:
            raise KeyError(f"{ticker} 픽스처를 찾을 수 없습니다") from exc

    def get_financials(self, ticker: str) -> RawFinancials:
        try:
            return self._financials[ticker]
        except KeyError as exc:
            raise KeyError(f"{ticker} 재무 픽스처를 찾을 수 없습니다") from exc

    def get_ohlcv(self, ticker: str) -> OHLCVSeries:
        try:
            return self._ohlcv[ticker]
        except KeyError as exc:
            raise KeyError(f"{ticker} OHLCV 픽스처를 찾을 수 없습니다") from exc

    def get_news(self, ticker: str) -> list[RawHeadline]:
        # 뉴스 픽스처가 없으면 빈 목록 → 리포트는 뉴스 없이 정상 생성(폴백).
        return self._news.get(ticker, [])
