"""픽스처 어댑터 — 고정 데이터를 주입한다.

테스트(결정론적 seam 검증)와 네트워크 없는 데모/개발에 쓴다. 외부 데이터
소스가 불안정하거나 차단돼도 리포트를 생성·테스트할 수 있게 한다.
"""
from __future__ import annotations

import json
from pathlib import Path

from app.models import Quote, RawFinancials


class FixtureAdapter:
    """메모리/JSON에 담긴 고정 도메인 모델을 반환하는 어댑터."""

    def __init__(
        self,
        quotes: dict[str, Quote],
        financials: dict[str, RawFinancials] | None = None,
    ):
        self._quotes = quotes
        self._financials = financials or {}

    @classmethod
    def from_json(cls, path: str | Path) -> "FixtureAdapter":
        """티커별 ``{"quote": ..., "financials": ...}`` 구조의 JSON을 읽는다."""
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        quotes = {ticker: Quote(**rec["quote"]) for ticker, rec in raw.items()}
        financials = {
            ticker: RawFinancials(**rec["financials"])
            for ticker, rec in raw.items()
            if rec.get("financials")
        }
        return cls(quotes, financials)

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
